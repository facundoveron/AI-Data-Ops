import csv
import os
from pathlib import Path

import mlflow
from prefect import flow, task
from prefect.tasks import exponential_backoff

from ingestion.client import HttpClient
from models.cotizacion_model import Cotizacion
from utils import logger_config

BASE_URL = "https://api.coingecko.com/api/v3"

URLS_DICT = {"btc": "/simple/price"}

ARCHIVO = Path("data", "output", "cotizacion_btc.csv")


@task(
    task_run_name="Consulta de cotizacion de una moneda",
    retries=3,
    retry_delay_seconds=exponential_backoff(backoff_factor=10),
    timeout_seconds=30,
)
async def consultar_cotizacion(moneda: str) -> str:
    logger_config.logger.info(f"Consultando la cotizacion de {moneda}")

    endpoint = URLS_DICT[moneda]

    async with HttpClient(base_url=BASE_URL, timeout=15) as client:
        try:
            response = await client.get(
                endpoint, params={"ids": "bitcoin", "vs_currencies": "usd"}
            )

            logger_config.logger.info(f"Status: {response.status_code}")
            logger_config.logger.info(f"URL final: {response.url}")
            logger_config.logger.info(f"Contenido RAW: {response.text}")

            response.raise_for_status()

            data = response.json()

            logger_config.logger.info(f"Json recibido: {data}")

            return data
        except Exception as e:
            logger_config.logger.error(f"Error al obtener datos: {e}")
            raise


@task(task_run_name="Procesamiento de datos para guardar en csv")
def procesar_datos(data: str) -> Cotizacion:
    logger_config.logger.info(f"Procesando los datos: {data}")
    try:
        value = data["bitcoin"]["usd"]
        cotizacion = Cotizacion(moneda="bitcoin", cotizacion=value)

        logger_config.logger.info(f"Cotizacion obtenida: {cotizacion}")

        return cotizacion
    except Exception as e:
        logger_config.logger.error(f"Error al procesar datos: {e}")
        raise


@task(task_run_name="Enriquecimiento de datos")
def enriquecer_datos(data: Cotizacion) -> Cotizacion:
    logger_config.logger.info(
        f"Enriqueciendo datos para la cotizacion de {data.moneda}"
    )
    try:
        with open(ARCHIVO, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            ultima = None

            for fila in reader:
                ultima = fila

            if ultima is None:
                return None

            cotizacion_anterior = Cotizacion(
                moneda=ultima["moneda"], cotizacion=float(ultima["cotizacion"])
            )

            data.calcular_variacion_porcentual(cotizacion_anterior.cotizacion)

            return data

    except FileNotFoundError:
        logger_config.logger.info(f"No se encontro el archivo en la ruta: {ARCHIVO}")
        raise

    except Exception as e:
        logger_config.logger.error(f"Error al enriquecer datos: {e}")
        raise


@task(task_run_name="Guardar datos en csv")
def guardar_datos(data: Cotizacion) -> None:
    logger_config.logger.info("Guardando datos")

    try:
        archivo_existe = os.path.exists(ARCHIVO)

        with open(ARCHIVO, "a", newline="", encoding="utf-8") as f:
            campos = data.campos()
            writer = csv.DictWriter(f, fieldnames=campos)

            # Escribir encabezados solamente si el archivo es nuevo
            if not archivo_existe or os.path.getsize(ARCHIVO) == 0:
                writer.writeheader()

            writer.writerow(data.to_dict())

        logger_config.logger.info("Cotizacion guardada correctamente")

    except Exception as e:
        logger_config.logger.error(f"Error al guardar datos: {e}")
        raise


@flow(name="cotizacion-btc", retries=2, retry_delay_seconds=10, timeout_seconds=30)
async def flujo_main():

    with mlflow.start_run(run_name="cotizacion-btc"):
        mlflow.set_tag("pipeline", "cotizacion-btc")
        mlflow.set_tag("orchestrator", "prefect")
        mlflow.log_param("moneda", "bitcoin")
        mlflow.log_param("fuente", "coingecko")

        try:
            response = await consultar_cotizacion("btc")

            if response is not None:
                logger_config.logger.info(f"Respuesta: {response}")
                datos_procesado = procesar_datos(response)
                enriquecer_datos(datos_procesado)
                guardar_datos(datos_procesado)
            else:
                logger_config.logger.error(
                    "No se pudo obtener la cotizacion de la moneda"
                )
        except Exception as e:
            logger_config.logger.error(f"Error al ejecutar el flujo principal: {e}")
            mlflow.set_tag("estado", "failed")
            mlflow.set_tag("error", str(e))
            raise


if __name__ == "__main__":
    flujo_main.serve(cron="*/1 * * * *")

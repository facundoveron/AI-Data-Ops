from datetime import datetime


class Cotizacion:
    def __init__(self, moneda: str, cotizacion: float):
        self.moneda = moneda
        self.cotizacion = cotizacion
        self.created_at = datetime.now()
        self.variacion_porcentual = 0.0

    def calcular_variacion_porcentual(self, cotizacion_anterior: float) -> float:
        self.variacion_porcentual = (
            (self.cotizacion - cotizacion_anterior) / cotizacion_anterior * 100
        )

    def to_dict(self) -> dict:
        return {
            "moneda": self.moneda,
            "cotizacion": self.cotizacion,
            "created_at": self.created_at.isoformat(),
            "variacion_porcentual": self.variacion_porcentual,
        }

    def campos(self) -> list:
        return ["moneda", "cotizacion", "created_at", "variacion_porcentual"]

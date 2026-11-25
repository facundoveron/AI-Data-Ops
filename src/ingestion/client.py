from typing import Any
from types import TracebackType

import httpx


class HttpClientError(Exception):
    """Base exception for HTTP client errors."""


class HttpRequestError(HttpClientError):
    """Network or transport error."""


class HttpResponseError(HttpClientError):
    """HTTP response error."""


class HttpClient:

    def __init__(
        self,
        base_url: str,
        timeout: float = 10.0,
        headers: dict[str, str] | None = None,
    ):
        self._base_url = base_url
        self._timeout = timeout
        self._headers = headers or {}

        self._client: httpx.AsyncClient | None = None

    async def open(self) -> None:
        """Initialize the HTTP session."""

        if self._client is not None:
            return

        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(self._timeout),
            headers=self._headers,
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
            ),
        )

    async def close(self) -> None:
        """Release HTTP resources."""

        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self):
        await self.open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ):
        await self.close()

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError(
                "HttpClient is not initialized. "
                "Use 'async with' or call 'open()'."
            )

        return self._client

    async def request(
        self,
        method: str,
        endpoint: str,
        **kwargs: Any,
    ) -> httpx.Response:

        client = self._get_client()

        try:
            response = await client.request(
                method=method,
                url=endpoint,
                **kwargs,
            )

            response.raise_for_status()

            return response

        except httpx.HTTPStatusError as exc:
            raise HttpResponseError(
                f"HTTP error: {exc.response.status_code}"
            ) from exc

        except httpx.RequestError as exc:
            raise HttpRequestError(
                f"Request failed: {exc}"
            ) from exc

    async def get(self, endpoint: str, **kwargs):
        return await self.request("GET", endpoint, **kwargs)

    async def post(self, endpoint: str, **kwargs):
        return await self.request("POST", endpoint, **kwargs)

    async def put(self, endpoint: str, **kwargs):
        return await self.request("PUT", endpoint, **kwargs)

    async def patch(self, endpoint: str, **kwargs):
        return await self.request("PATCH", endpoint, **kwargs)

    async def delete(self, endpoint: str, **kwargs):
        return await self.request("DELETE", endpoint, **kwargs)

from __future__ import annotations

import asyncio
import random
import time
from typing import Callable, Optional

import httpx

from .errors import ApiConnectionError, ApiTimeoutError, error_code, parse_retry_after

RETRY_STATUSES = frozenset({408, 429, 502, 503, 504})
KEYED_STATUSES = frozenset({429, 500, 502, 503, 504})
IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "PUT", "DELETE", "OPTIONS"})
IDEMPOTENCY_HEADER = "TMV1-Idempotency-Key"
IN_FLIGHT_CODE = "IdempotencyKeyInFlight"
MAX_RETRIES_HEADER = "X-Trendai-Max-Retries"
MAX_WAIT = 60.0
_BASE_DELAY = 0.5
_MAX_DELAY = 8.0


def _connect_failure(exc: Exception) -> bool:
    return isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout))


def _keyed(request: httpx.Request) -> bool:
    return IDEMPOTENCY_HEADER in request.headers


def retryable_status(method: str, status: int, keyed: bool = False) -> bool:
    if keyed:
        return status in KEYED_STATUSES
    if status not in RETRY_STATUSES:
        return False
    return status == 429 or method.upper() in IDEMPOTENT_METHODS


def retryable_error(method: str, exc: Exception, keyed: bool = False) -> bool:
    if not isinstance(exc, httpx.TransportError):
        return False
    return keyed or _connect_failure(exc) or method.upper() in IDEMPOTENT_METHODS


def connection_error(exc: httpx.TransportError) -> ApiConnectionError:
    message = str(exc) or type(exc).__name__
    return ApiTimeoutError(message) if isinstance(exc, httpx.TimeoutException) else ApiConnectionError(message)


def _in_flight(response: httpx.Response) -> bool:
    if response.status_code != 409:
        return False
    try:
        return error_code(response.json()) == IN_FLIGHT_CODE
    except ValueError:
        return False


def _deleted_earlier(request: httpx.Request, attempt: int, response: httpx.Response) -> bool:
    return attempt > 0 and request.method.upper() == "DELETE" and response.status_code == 404


def _budget(request: httpx.Request, default: int) -> int:
    value = request.headers.pop(MAX_RETRIES_HEADER, None)
    return default if value is None else int(value)


def delay(attempt: int, response: Optional[httpx.Response]) -> float:
    if response is not None:
        wait = parse_retry_after(response.headers)
        if wait is not None:
            return min(wait, MAX_WAIT)
    return min(_BASE_DELAY * (2**attempt), _MAX_DELAY) * (0.5 + random.random() / 2)


class RetryTransport(httpx.BaseTransport):
    def __init__(self, inner: httpx.BaseTransport, *, max_retries: int, sleep: Callable[[float], None] = time.sleep) -> None:
        self._inner = inner
        self._max = max_retries
        self._sleep = sleep

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        limit = _budget(request, self._max)
        keyed = _keyed(request)
        attempt = 0
        while True:
            try:
                response = self._inner.handle_request(request)
            except Exception as exc:
                if attempt >= limit or not retryable_error(request.method, exc, keyed):
                    if isinstance(exc, httpx.TransportError):
                        raise connection_error(exc) from exc
                    raise
                self._sleep(delay(attempt, None))
                attempt += 1
                continue
            if _deleted_earlier(request, attempt, response):
                response.close()
                return httpx.Response(204, request=request)
            if attempt >= limit:
                return response
            if keyed and response.status_code == 409:
                response.read()
                if not _in_flight(response):
                    return response
            elif not retryable_status(request.method, response.status_code, keyed):
                return response
            wait = delay(attempt, response)
            response.close()
            self._sleep(wait)
            attempt += 1

    def close(self) -> None:
        self._inner.close()


class AsyncRetryTransport(httpx.AsyncBaseTransport):
    def __init__(self, inner: httpx.AsyncBaseTransport, *, max_retries: int, sleep: Optional[Callable[[float], "asyncio.Future[None] | object"]] = None) -> None:
        self._inner = inner
        self._max = max_retries
        self._sleep = sleep

    async def _pause(self, seconds: float) -> None:
        if self._sleep is not None:
            result = self._sleep(seconds)
            if asyncio.isfuture(result) or asyncio.iscoroutine(result):
                await result
            return
        await asyncio.sleep(seconds)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        limit = _budget(request, self._max)
        keyed = _keyed(request)
        attempt = 0
        while True:
            try:
                response = await self._inner.handle_async_request(request)
            except Exception as exc:
                if attempt >= limit or not retryable_error(request.method, exc, keyed):
                    if isinstance(exc, httpx.TransportError):
                        raise connection_error(exc) from exc
                    raise
                await self._pause(delay(attempt, None))
                attempt += 1
                continue
            if _deleted_earlier(request, attempt, response):
                await response.aclose()
                return httpx.Response(204, request=request)
            if attempt >= limit:
                return response
            if keyed and response.status_code == 409:
                await response.aread()
                if not _in_flight(response):
                    return response
            elif not retryable_status(request.method, response.status_code, keyed):
                return response
            wait = delay(attempt, response)
            await response.aclose()
            await self._pause(wait)
            attempt += 1

    async def aclose(self) -> None:
        await self._inner.aclose()

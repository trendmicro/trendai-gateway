from __future__ import annotations

import os
import platform
from dataclasses import dataclass
from typing import Callable, Dict, Mapping, Optional, Union

import httpx

from . import _names
from .transport import AsyncRetryTransport, RetryTransport

ApiKey = Union[str, Callable[[], str]]

_ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}


def user_agent(version: str, app: Optional[str]) -> str:
    system = platform.system().lower()
    arch = _ARCH.get(platform.machine().lower(), platform.machine().lower())
    extra = f"; app={app}" if app else ""
    return f"{_names.USER_AGENT_NAME}/{version} ({system}; {arch}{extra})"


@dataclass(frozen=True)
class Resolved:
    base_url: str
    api_key: ApiKey
    user_agent: str
    timeout: Union[float, httpx.Timeout]
    max_retries: int
    headers: Optional[Dict[str, str]]

    def request_headers(self) -> Dict[str, str]:
        """The headers every request carries, for requests the SDK sends itself."""
        credential = self.api_key() if callable(self.api_key) else self.api_key
        return {**(self.headers or {}), "Authorization": f"Bearer {credential}", "TMV1-User-Agent": self.user_agent, "Accept": "application/json"}


def resolve(
    *,
    version: str,
    regions: Mapping[str, str],
    region: Optional[str],
    base_url: Optional[str],
    api_key: Optional[ApiKey],
    timeout: Union[float, httpx.Timeout, None],
    max_retries: Optional[int],
    headers: Optional[Mapping[str, str]],
    app: Optional[str],
    environ: Optional[Mapping[str, str]] = None,
) -> Resolved:
    env = os.environ if environ is None else environ
    credential = api_key
    if credential is None:
        credential = env.get(_names.ENV_API_KEY) or None
    if credential is None:
        raise ValueError(f"no API credential, pass api_key or set {_names.ENV_API_KEY}")
    explicit_region = region or env.get(_names.ENV_REGION) or None
    explicit_url = base_url or env.get(_names.ENV_BASE_URL) or None
    if region and base_url:
        raise ValueError("pass region or base_url, not both")
    if base_url:
        url = base_url
    elif region:
        url = _region_url(regions, region)
    elif explicit_url:
        url = explicit_url
    elif explicit_region:
        url = _region_url(regions, explicit_region)
    else:
        raise ValueError(f"no region: pass region, or base_url for a self-hosted server, or set {_names.ENV_REGION}")
    return Resolved(
        base_url=url.rstrip("/"),
        api_key=credential,
        user_agent=user_agent(version, app),
        timeout=_names.DEFAULT_TIMEOUT if timeout is None else timeout,
        max_retries=_names.DEFAULT_RETRIES if max_retries is None else max_retries,
        headers=dict(headers) if headers else None,
    )


def _region_url(regions: Mapping[str, str], region: str) -> str:
    if region in regions:
        return regions[region]
    if not regions:
        raise ValueError("this build of the SDK knows no regions: pass base_url")
    raise ValueError(f"unknown region {region!r}: use one of {', '.join(sorted(regions))}")


def http_client(resolved: Resolved) -> httpx.Client:
    return httpx.Client(timeout=resolved.timeout, transport=RetryTransport(httpx.HTTPTransport(), max_retries=resolved.max_retries))


def async_http_client(resolved: Resolved) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=resolved.timeout, transport=AsyncRetryTransport(httpx.AsyncHTTPTransport(), max_retries=resolved.max_retries))

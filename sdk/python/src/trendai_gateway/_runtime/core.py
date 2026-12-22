from __future__ import annotations

from typing import Any, AsyncIterator, Awaitable, Callable, Dict, Iterator, NoReturn, Optional, Tuple, Type, TypeVar

import pydantic

import httpx

from .config import Resolved
from .errors import from_response, translate
from .filter import FILTER_HEADER, Filter, compile_order, filter_header
from .options import IfMatch, RequestOptions
from .pager import AsyncPager, Pager
from .transport import MAX_RETRIES_HEADER, connection_error

M = TypeVar("M", bound=pydantic.BaseModel)
T = TypeVar("T")


def versioned(cls: Type[M], data: Any, etag: Optional[str]) -> M:
    """`data` as the public model `cls`, which adds `etag`."""
    values = dict(data.__dict__)
    extra = getattr(data, "__pydantic_extra__", None)
    if extra:
        values.update(extra)
    return cls.model_construct(_fields_set=getattr(data, "model_fields_set", None), etag=etag, **values)


def _opts(options: Optional[RequestOptions]) -> Any:
    if not options:
        return None
    out: Dict[str, Any] = dict(options)
    retries = out.pop("max_retries", None)
    if retries is not None:
        out["additional_headers"] = {**out.get("additional_headers", {}), MAX_RETRIES_HEADER: str(retries)}
    return out


def _listing(filter: Optional[Filter], filter_raw: Optional[str], order: Any, request_options: Optional[RequestOptions], fields: Dict[str, Any]) -> Any:
    """The request options of a list call, with the filter header applied, and `order_by` set in `fields`."""
    options = _opts(request_options)
    header = filter_header(filter, filter_raw)
    if header is not None:
        options = dict(options or {})
        options["additional_headers"] = {**options.get("additional_headers", {}), FILTER_HEADER: header}
    ordered = compile_order(order)
    if ordered is not None:
        fields["order_by"] = ordered
    return options


def _header_values(received: Any, headers: Dict[str, Tuple[str, str]]) -> Dict[str, Any]:
    lowered = {k.lower(): v for k, v in received.items()}
    values: Dict[str, Any] = {}
    for name, (field, kind) in headers.items():
        value = lowered.get(name.lower())
        if value is not None:
            values[field] = int(value) if kind == "integer" else value
    return values


def _etag_of(value: IfMatch) -> Optional[str]:
    if value is None or value == "auto":
        return None
    if isinstance(value, str):
        return value
    tag = value.etag
    if not tag:
        raise ValueError("if_match is a model without an etag: pass a model read from the API, or a string")
    return tag


def _raise(exc: Exception) -> NoReturn:
    err = translate(exc)
    if err is not None:
        raise err from exc
    if isinstance(exc, httpx.TransportError):
        raise connection_error(exc) from exc
    raise exc


def _page_url(base_url: str, path: str, link: str) -> httpx.URL:
    """The URL of the page `link` points at: the link's query on the client's own base URL and `path`."""
    return httpx.URL(base_url.rstrip("/") + path).copy_with(query=httpx.URL(link).query)


def _follow_args(cfg: Resolved, options: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The keyword arguments of a follow-up request: the client's headers, then the call's, and the call's timeout."""
    opts = options or {}
    args: Dict[str, Any] = {"headers": {**cfg.request_headers(), **opts.get("additional_headers", {})}}
    timeout = opts.get("timeout")
    if timeout is not None:
        args["timeout"] = timeout
    return args


def _page(model: Any, response: httpx.Response) -> Any:
    """The list page `response` carries, as `model`, or the typed error it carries."""
    try:
        body: Any = response.json()
    except ValueError:
        body = None
    if response.status_code >= 300:
        raise from_response(response.status_code, dict(response.headers), body)
    return pydantic.TypeAdapter(model).validate_python(body)


class Runtime:
    """What every generated resource client shares, for the sync client."""

    def __init__(self, http: httpx.Client, cfg: Resolved) -> None:
        self._http = http
        self._cfg = cfg

    def follow(self, path: str, link: str, model: Any, options: Optional[Dict[str, Any]] = None) -> Any:
        try:
            return _page(model, self._http.get(_page_url(self._cfg.base_url, path, link), **_follow_args(self._cfg, options)))
        except Exception as exc:
            _raise(exc)

    def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            _raise(exc)

    def stream(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Iterator[Any]:
        def chunks() -> Iterator[Any]:
            try:
                yield from fn(*args, **kwargs)
            except Exception as exc:
                _raise(exc)

        return chunks()

    def list(
        self,
        fn: Callable[..., Any],
        *,
        path: str,
        filter: Optional[Filter],
        filter_raw: Optional[str],
        order: Any,
        request_options: Optional[RequestOptions],
        convert: Optional[Callable[[Any], Any]] = None,
        **fields: Any,
    ) -> Pager[Any]:
        options = _listing(filter, filter_raw, order, request_options, fields)
        try:
            first = fn(request_options=options, **fields)
        except Exception as exc:
            _raise(exc)
        return Pager(first, lambda link, model: self.follow(path, link, model, options), convert)

    def result(self, raw: Callable[..., Any], factory: Callable[..., T], headers: Dict[str, Tuple[str, str]], *args: Any, request_options: Optional[RequestOptions], **fields: Any) -> T:
        """Send a call and build its typed result from the data headers of the answer."""
        try:
            response = raw(*args, request_options=_opts(request_options), **fields)
        except Exception as exc:
            _raise(exc)
        return factory(**_header_values(response.headers, headers))

    def create(self, raw: Callable[..., Any], cls: Type[M], *, request_options: Optional[RequestOptions], **fields: Any) -> M:
        """Send a create. Returns the created resource, which carries the etag of the response."""
        try:
            response = raw(request_options=_opts(request_options), **fields)
        except Exception as exc:
            _raise(exc)
        return versioned(cls, response.data, response.headers.get("etag"))

    def get(self, raw: Callable[..., Any], cls: Type[M], *args: Any, request_options: Optional[RequestOptions]) -> M:
        try:
            response = raw(*args, request_options=_opts(request_options))
        except Exception as exc:
            _raise(exc)
        return versioned(cls, response.data, response.headers.get("etag"))

    def write(
        self,
        raw: Callable[..., Any],
        read: Optional[Callable[..., Any]],
        *args: Any,
        if_match: IfMatch,
        request_options: Optional[RequestOptions],
        **fields: Any,
    ) -> Optional[str]:
        """Send a write. `if_match="auto"` reads the resource for its etag first. Returns the new etag."""
        try:
            tag = self._resolve(read, args, if_match)
            kwargs = dict(fields)
            if tag is not None:
                kwargs["if_match"] = tag
            response = raw(*args, request_options=_opts(request_options), **kwargs)
        except Exception as exc:
            _raise(exc)
        return response.headers.get("etag")

    def action(
        self,
        raw: Callable[..., Any],
        read: Optional[Callable[..., Any]],
        cls: Type[M],
        *args: Any,
        if_match: IfMatch,
        request_options: Optional[RequestOptions],
        **fields: Any,
    ) -> M:
        """Send a write that answers with a resource. `if_match="auto"` reads the resource for its etag first. Returns the answer, which carries the new etag."""
        try:
            tag = self._resolve(read, args, if_match)
            kwargs = dict(fields)
            if tag is not None:
                kwargs["if_match"] = tag
            response = raw(*args, request_options=_opts(request_options), **kwargs)
        except Exception as exc:
            _raise(exc)
        return versioned(cls, response.data, response.headers.get("etag"))

    def preview(
        self,
        raw: Callable[..., Any],
        read: Optional[Callable[..., Any]],
        cls: Type[M],
        *args: Any,
        if_match: IfMatch = None,
        request_options: Optional[RequestOptions],
        **fields: Any,
    ) -> M:
        """Send a dry-run write. Returns the resource as it would read after the write, which has no etag."""
        try:
            tag = self._resolve(read, args, if_match)
            kwargs = dict(fields)
            if tag is not None:
                kwargs["if_match"] = tag
            response = raw(*args, request_options=_opts(request_options), **kwargs)
        except Exception as exc:
            _raise(exc)
        if response.data is None:
            raise RuntimeError("the server did not answer the preview with the resource")
        return versioned(cls, response.data, None)

    def _resolve(self, read: Optional[Callable[..., Any]], args: Any, if_match: IfMatch) -> Optional[str]:
        if if_match == "auto":
            if read is None:
                raise ValueError('if_match="auto" is not supported here: the resource cannot be read by its id')
            return read(*args).headers.get("etag")
        return _etag_of(if_match)


class AsyncRuntime:
    def __init__(self, http: httpx.AsyncClient, cfg: Resolved) -> None:
        self._http = http
        self._cfg = cfg

    async def follow(self, path: str, link: str, model: Any, options: Optional[Dict[str, Any]] = None) -> Any:
        try:
            return _page(model, await self._http.get(_page_url(self._cfg.base_url, path, link), **_follow_args(self._cfg, options)))
        except Exception as exc:
            _raise(exc)

    async def call(self, fn: Callable[..., Awaitable[Any]], *args: Any, **kwargs: Any) -> Any:
        try:
            return await fn(*args, **kwargs)
        except Exception as exc:
            _raise(exc)

    def stream(self, fn: Callable[..., AsyncIterator[Any]], *args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        async def chunks() -> AsyncIterator[Any]:
            try:
                async for chunk in fn(*args, **kwargs):
                    yield chunk
            except Exception as exc:
                _raise(exc)

        return chunks()

    async def list(
        self,
        fn: Callable[..., Awaitable[Any]],
        *,
        path: str,
        filter: Optional[Filter],
        filter_raw: Optional[str],
        order: Any,
        request_options: Optional[RequestOptions],
        convert: Optional[Callable[[Any], Any]] = None,
        **fields: Any,
    ) -> AsyncPager[Any]:
        options = _listing(filter, filter_raw, order, request_options, fields)
        try:
            first = await fn(request_options=options, **fields)
        except Exception as exc:
            _raise(exc)
        return AsyncPager(first, lambda link, model: self.follow(path, link, model, options), convert)

    async def result(self, raw: Callable[..., Awaitable[Any]], factory: Callable[..., T], headers: Dict[str, Tuple[str, str]], *args: Any, request_options: Optional[RequestOptions], **fields: Any) -> T:
        try:
            response = await raw(*args, request_options=_opts(request_options), **fields)
        except Exception as exc:
            _raise(exc)
        return factory(**_header_values(response.headers, headers))

    async def create(self, raw: Callable[..., Awaitable[Any]], cls: Type[M], *, request_options: Optional[RequestOptions], **fields: Any) -> M:
        try:
            response = await raw(request_options=_opts(request_options), **fields)
        except Exception as exc:
            _raise(exc)
        return versioned(cls, response.data, response.headers.get("etag"))

    async def get(self, raw: Callable[..., Awaitable[Any]], cls: Type[M], *args: Any, request_options: Optional[RequestOptions]) -> M:
        try:
            response = await raw(*args, request_options=_opts(request_options))
        except Exception as exc:
            _raise(exc)
        return versioned(cls, response.data, response.headers.get("etag"))

    async def write(
        self,
        raw: Callable[..., Awaitable[Any]],
        read: Optional[Callable[..., Awaitable[Any]]],
        *args: Any,
        if_match: IfMatch,
        request_options: Optional[RequestOptions],
        **fields: Any,
    ) -> Optional[str]:
        try:
            tag = await self._resolve(read, args, if_match)
            kwargs = dict(fields)
            if tag is not None:
                kwargs["if_match"] = tag
            response = await raw(*args, request_options=_opts(request_options), **kwargs)
        except Exception as exc:
            _raise(exc)
        return response.headers.get("etag")

    async def action(
        self,
        raw: Callable[..., Awaitable[Any]],
        read: Optional[Callable[..., Awaitable[Any]]],
        cls: Type[M],
        *args: Any,
        if_match: IfMatch,
        request_options: Optional[RequestOptions],
        **fields: Any,
    ) -> M:
        try:
            tag = await self._resolve(read, args, if_match)
            kwargs = dict(fields)
            if tag is not None:
                kwargs["if_match"] = tag
            response = await raw(*args, request_options=_opts(request_options), **kwargs)
        except Exception as exc:
            _raise(exc)
        return versioned(cls, response.data, response.headers.get("etag"))

    async def preview(
        self,
        raw: Callable[..., Awaitable[Any]],
        read: Optional[Callable[..., Awaitable[Any]]],
        cls: Type[M],
        *args: Any,
        if_match: IfMatch = None,
        request_options: Optional[RequestOptions],
        **fields: Any,
    ) -> M:
        """Send a dry-run write. Returns the resource as it would read after the write, which has no etag."""
        try:
            tag = await self._resolve(read, args, if_match)
            kwargs = dict(fields)
            if tag is not None:
                kwargs["if_match"] = tag
            response = await raw(*args, request_options=_opts(request_options), **kwargs)
        except Exception as exc:
            _raise(exc)
        if response.data is None:
            raise RuntimeError("the server did not answer the preview with the resource")
        return versioned(cls, response.data, None)

    async def _resolve(self, read: Optional[Callable[..., Awaitable[Any]]], args: Any, if_match: IfMatch) -> Optional[str]:
        if if_match == "auto":
            if read is None:
                raise ValueError('if_match="auto" is not supported here: the resource cannot be read by its id')
            return (await read(*args)).headers.get("etag")
        return _etag_of(if_match)


__all__ = ["Runtime", "AsyncRuntime", "versioned", "translate"]

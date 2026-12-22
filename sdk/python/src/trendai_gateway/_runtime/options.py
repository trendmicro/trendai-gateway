from __future__ import annotations

import uuid
from typing import Any, Dict, List, Literal, Optional, Protocol, TypedDict, Union, cast

import httpx
import pydantic
from typing_extensions import NotRequired

from .secret import Secret


OMIT: Any = ...
"""The default of an argument that was not passed. `None` clears a field, `OMIT` leaves it alone."""


class RequestOptions(TypedDict):
    timeout: NotRequired[Union[float, httpx.Timeout]]
    """Seconds each attempt may take, or an `httpx.Timeout`. Overrides the client's timeout."""
    max_retries: NotRequired[int]
    """Retries after a failed attempt. Overrides the client's `max_retries`."""
    additional_headers: NotRequired[Dict[str, str]]


class HasEtag(Protocol):
    @property
    def etag(self) -> Optional[str]: ...


IfMatch = Union[None, str, HasEtag, Literal["auto"]]


def _wire(value: Any) -> Any:
    if isinstance(value, Secret):
        return value.to_wire()
    if isinstance(value, pydantic.BaseModel):
        return _wire(value.model_dump(exclude_unset=True))
    if isinstance(value, dict):
        return {k: _wire(v) for k, v in cast("Dict[str, Any]", value).items()}
    if isinstance(value, list):
        return [_wire(v) for v in cast("List[Any]", value)]
    return value


def ref(value: Any) -> Any:
    """A reference as the API takes it: a bare id becomes `{"id": id}`."""
    if isinstance(value, str):
        return {"id": value}
    if isinstance(value, (list, tuple)):
        return [ref(v) for v in cast("List[Any]", value)]
    return value


def given(**fields: Any) -> Dict[str, Any]:
    """The keyword arguments that were passed, without the omitted ones, with a Secret as its wire form."""
    return {k: _wire(v) for k, v in fields.items() if v is not OMIT}


def flag(value: Optional[bool]) -> Optional[str]:
    """A boolean request flag as its header value."""
    return None if value is None else ("true" if value else "false")


def idempotency_key(value: Optional[str]) -> str:
    """The key the caller gave, or a fresh one. The same key is sent on every retry of the call."""
    return str(uuid.uuid4()) if value is None else value

from __future__ import annotations

import email.utils
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, cast


@dataclass(frozen=True)
class ErrorDetail:
    """One resource an error refers to. `kind` is an open set, so an unrecognised kind still has an id and a name to show. `action` is what a forced delete does to the resource: `deleted` or `unlinked`."""

    kind: str
    id: str
    name: str = ""
    action: str = ""


class ApiError(Exception):
    """An error response from the API."""

    def __init__(
        self,
        *,
        status: int,
        code: str = "",
        message: str = "",
        request_id: str = "",
        retry_after: Optional[float] = None,
        headers: Optional[Mapping[str, str]] = None,
        body: Any = None,
        target: str = "",
        inner_code: str = "",
        details: Optional[Sequence[ErrorDetail]] = None,
        plan_token: str = "",
    ) -> None:
        super().__init__(f"{status} {code}: {message}" if code else f"{status}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.request_id = request_id
        self.retry_after = retry_after
        self.headers = dict(headers or {})
        self.body = body
        self.target = target
        self.inner_code = inner_code
        self.details: List[ErrorDetail] = list(details or [])
        """The resources the error is about when it names more than one. A refused delete lists what the delete would do to each."""
        self.plan_token = plan_token
        """Identifies the plan `details` lists. Send it as `force_plan` to delete only that plan."""


class ApiConnectionError(ApiError):
    """No response arrived: the connection failed or the request could not be sent. `status` is 0."""

    def __init__(self, message: str = "") -> None:
        super().__init__(status=0, message=message)
        self.args = (message or "connection error",)


class ApiTimeoutError(ApiConnectionError):
    """The request timed out."""


class BadRequestError(ApiError):
    pass


class UnauthorizedError(ApiError):
    pass


class ForbiddenError(ApiError):
    pass


class NotFoundError(ApiError):
    pass


class ConflictError(ApiError):
    pass


class PreconditionFailedError(ApiError):
    pass


class RateLimitError(ApiError):
    pass


class InternalServerError(ApiError):
    pass


class ServiceUnavailableError(ApiError):
    pass


_BY_STATUS = {
    400: BadRequestError,
    401: UnauthorizedError,
    403: ForbiddenError,
    404: NotFoundError,
    409: ConflictError,
    412: PreconditionFailedError,
    429: RateLimitError,
    500: InternalServerError,
    503: ServiceUnavailableError,
}


def parse_retry_after(headers: Mapping[str, str]) -> Optional[float]:
    lowered = {k.lower(): v for k, v in headers.items()}
    ms = lowered.get("retry-after-ms")
    if ms:
        try:
            return max(float(ms) / 1000.0, 0.0)
        except ValueError:
            pass
    value = lowered.get("retry-after")
    if not value:
        return None
    try:
        return max(float(value), 0.0)
    except ValueError:
        pass
    parsed = email.utils.parsedate_to_datetime(value) if value else None
    if parsed is None:
        return None
    return max(parsed.timestamp() - time.time(), 0.0)


def request_id_of(headers: Mapping[str, str]) -> str:
    lowered = {k.lower(): v for k, v in headers.items()}
    return lowered.get("x-request-id") or lowered.get("x-svp-request-id") or ""


def _field(obj: Any, name: str) -> Any:
    if isinstance(obj, Mapping):
        mapping: Mapping[str, Any] = obj  # type: ignore[assignment]
        return mapping.get(name)
    value = getattr(obj, name, None)
    if value is None:
        value = getattr(obj, "".join("_" + c.lower() if c.isupper() else c for c in name), None)
    return value


def _details_of(raw: Any) -> List[ErrorDetail]:
    if not isinstance(raw, (list, tuple)):
        return []
    out: List[ErrorDetail] = []
    for d in cast("Sequence[Any]", raw):
        kind, id_ = _field(d, "kind"), _field(d, "id")
        if not isinstance(kind, str) or not isinstance(id_, str):
            continue
        name, action = _field(d, "name"), _field(d, "action")
        out.append(ErrorDetail(kind=kind, id=id_, name=name if isinstance(name, str) else "", action=action if isinstance(action, str) else ""))
    return out


def error_code(body: Any) -> str:
    """The `error.code` of an error body, or an empty string."""
    code = _field(_field(body, "error"), "code")
    return str(code) if code else ""


def from_response(status: int, headers: Mapping[str, str], body: Any) -> ApiError:
    envelope = _field(body, "error")
    inner = _field(envelope, "innererror")
    cls = _BY_STATUS.get(status, ApiError)
    code = _field(envelope, "code")
    return cls(
        status=status,
        code=str(code) if code else "",
        message=str(_field(envelope, "message") or ""),
        request_id=request_id_of(headers),
        retry_after=parse_retry_after(headers),
        headers=headers,
        body=body,
        target=str(_field(inner, "target") or ""),
        inner_code=str(_field(inner, "code") or ""),
        details=_details_of(_field(inner, "details")),
        plan_token=str(_field(inner, "planToken") or ""),
    )


def translate(exc: BaseException) -> Optional[ApiError]:
    """The public error for an error the generated client raised, or None."""
    status = getattr(exc, "status_code", None)
    if not isinstance(status, int):
        return None
    raw: Any = getattr(exc, "headers", None)
    headers: Dict[str, str] = dict(raw) if raw else {}
    return from_response(status, headers, getattr(exc, "body", None))

from __future__ import annotations

import datetime
import enum
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, Generic, List, Mapping, Optional, Sequence, Type, TypeVar, Union
from urllib.parse import quote

from typing_extensions import Self

from .options import OMIT

FILTER_HEADER = "TMV1-Filter"

_OPERATORS = ("eq", "contains", "startswith", "in", "gt", "ge", "lt", "le", "null")

_STRING_FUNCTIONS = ("contains", "startswith")

E = TypeVar("E", bound=enum.Enum)


_OR, _AND, _ATOM = 1, 2, 3

_LITERAL = re.compile(r"'(?:[^']|'')*'")
_AND_ONLY = re.compile(r"\b(?:appliesTo|flags)\b")


def _and_only(expression: str) -> bool:
    return bool(_AND_ONLY.search(_LITERAL.sub("''", expression)))

X = TypeVar("X", bound="Filter")


class Filter:
    """A compiled TMV1-Filter expression. An empty expression filters nothing.

    Expressions of one list combine with `|`, `&` and `~`.
    """

    def __init__(self, expression: str, level: int = _ATOM) -> None:
        self.expression = expression
        self._level = level

    def __str__(self) -> str:
        return self.expression

    def _wrap(self, level: int) -> str:
        return self.expression if self._level >= level else "(" + self.expression + ")"

    def _combine(self, other: Self, joiner: str, level: int) -> Self:
        if not self.expression or not other.expression:
            raise ValueError("an empty filter cannot be combined")
        return type(self)(self._wrap(level) + joiner + other._wrap(level), level)

    def __or__(self, other: Self) -> Self:
        if _and_only(self.expression) or _and_only(other.expression):
            raise ValueError("an appliesTo or flags term combines with and only, not with or")
        return self._combine(other, " or ", _OR)

    def __and__(self, other: Self) -> Self:
        return self._combine(other, " and ", _AND)

    def __invert__(self) -> Self:
        if not self.expression:
            raise ValueError("an empty filter cannot be negated")
        if _and_only(self.expression):
            raise ValueError("an appliesTo or flags term cannot be negated")
        return type(self)("not " + self._wrap(_ATOM), _ATOM)


def any_of(terms: Sequence[X]) -> X:
    """True when any of the expressions is. At least one is needed."""
    if not terms:
        raise ValueError("any_of needs at least one expression")
    first, *rest = terms
    for term in rest:
        first = first | term
    return first


def all_of(terms: Sequence[X]) -> X:
    """True when all of the expressions are. At least one is needed."""
    if not terms:
        raise ValueError("all_of needs at least one expression")
    first, *rest = terms
    for term in rest:
        first = first & term
    return first


def subject(kind: str, ref: str) -> str:
    """The `kind:id` text an `appliesTo` filter takes, such as `team:<id>` or `model:<id>`."""
    return f"{kind}:{ref}"


V = TypeVar("V")


class FieldOps(Generic[X]):
    """The operators of one filter field. Each yields an expression of the list."""

    def __init__(self, field: str, kind: str, make: Type[X]) -> None:
        self._field = field
        self._kind = kind
        self._make = make

    def _term(self, op: str, value: Any) -> X:
        if op == "null":
            return self._make(self._field + " eq null")
        if op == "in":
            if not value:
                raise ValueError("in needs at least one value")
            return self._make(self._field + " in (" + ",".join(_literal(self._kind, v) for v in value) + ")")
        if op in _STRING_FUNCTIONS:
            return self._make(op + "(" + self._field + "," + _literal(self._kind, value) + ")")
        return self._make(self._field + " " + op + " " + _literal(self._kind, value))


class EqOp(FieldOps[X], Generic[V, X]):
    def eq(self, value: V) -> X:
        return self._term("eq", value)


class ContainsOp(FieldOps[X], Generic[V, X]):
    def contains(self, value: V) -> X:
        return self._term("contains", value)


class StartsWithOp(FieldOps[X], Generic[V, X]):
    def starts_with(self, value: V) -> X:
        return self._term("startswith", value)


class InOp(FieldOps[X], Generic[V, X]):
    def in_(self, values: Sequence[V]) -> X:
        return self._term("in", list(values))


class NullOp(FieldOps[X], Generic[V, X]):
    def is_null(self) -> X:
        return self._term("null", True)


class GtOp(FieldOps[X], Generic[V, X]):
    def gt(self, value: V) -> X:
        return self._term("gt", value)


class GeOp(FieldOps[X], Generic[V, X]):
    def ge(self, value: V) -> X:
        return self._term("ge", value)


class LtOp(FieldOps[X], Generic[V, X]):
    def lt(self, value: V) -> X:
        return self._term("lt", value)


class LeOp(FieldOps[X], Generic[V, X]):
    def le(self, value: V) -> X:
        return self._term("le", value)


@dataclass(frozen=True)
class Term(Generic[E]):
    """One term of an orderBy: a sortable field and a direction."""

    field: E
    desc: bool


def asc(field: E) -> Term[E]:
    return Term(field, False)


def desc(field: E) -> Term[E]:
    return Term(field, True)


def compile_order(order: Union[E, Term[E], Sequence[Union[E, Term[E]]], None]) -> Optional[str]:
    """Compiles an order into the orderBy query parameter. A bare field sorts ascending."""
    if order is None:
        return None
    terms: Sequence[Union[E, Term[E]]] = [order] if isinstance(order, (enum.Enum, Term)) else order
    parts: List[str] = []
    for term in terms:
        if isinstance(term, Term):
            parts.append(str(term.field.value) + " desc" if term.desc else str(term.field.value))
        else:
            parts.append(str(term.value))
    return ",".join(parts)


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _literal(kind: str, value: Any) -> str:
    if kind == "string":
        return _quote(str(value))
    if kind == "number":
        text = repr(float(value))
        return text[:-2] if text.endswith(".0") else text
    if kind == "boolean":
        return "true" if value else "false"
    if isinstance(value, datetime.datetime):
        value = value.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return _quote(str(value))


def compile_filter(spec: Dict[str, str], filter: Mapping[str, Any], make: Callable[..., Any] = Filter) -> Any:
    for field in filter:
        if field not in spec:
            raise ValueError("unknown filter field " + field)
    terms: List[str] = []
    for field in sorted(spec):
        ops = filter.get(field)
        if not ops:
            continue
        for op in _OPERATORS:
            if op not in ops:
                continue
            value = ops[op]
            if op == "null":
                if value:
                    terms.append(field + " eq null")
            elif op == "in":
                if value:
                    terms.append(field + " in (" + ",".join(_literal(spec[field], v) for v in value) + ")")
            elif op in _STRING_FUNCTIONS:
                terms.append(op + "(" + field + "," + _literal(spec[field], value) + ")")
            else:
                terms.append(field + " " + op + " " + _literal(spec[field], value))
    return make(" and ".join(terms), _AND if len(terms) > 1 else _ATOM)


def body_filter(filter: Any, compile: Callable[[Any], Any]) -> Any:
    """The `filter` of a request body: text as given, a typed filter or an expression as the expression it compiles to, `OMIT` when that is empty."""
    if filter is None:
        return OMIT
    if filter is OMIT or isinstance(filter, str):
        return filter
    return str(compile(filter)) or OMIT


def filter_header(filter: Optional[Filter], filter_raw: Optional[str]) -> Optional[str]:
    """The TMV1-Filter value of a request, from a typed filter or a raw expression, percent-encoded."""
    if filter is not None and filter_raw is not None:
        raise ValueError("pass filter or filter_raw, not both")
    expression = (filter.expression or None) if filter is not None else filter_raw
    return None if expression is None else _encode_filter(expression)


_READABLE = "".join(chr(c) for c in range(0x20, 0x7F) if c != 0x25)


def _encode_filter(expression: str) -> str:
    """Percent-encode an expression for the TMV1-Filter header, which the server
    decodes once as UTF-8: every "%", control character and non-ASCII byte
    becomes %XX, and the rest of the expression stays readable."""
    return quote(expression, safe=_READABLE)

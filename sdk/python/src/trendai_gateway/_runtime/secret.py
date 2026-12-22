from __future__ import annotations

import os
from typing import Any, Callable, Dict, Optional, TypeVar

_T = TypeVar("_T")


class Secret:
    """Where the API gets a secret from.

    Exactly one of a literal value, an environment variable name or a file path.
    `env` and `file` are read on the gateway, not by this process, and a literal
    is stored encrypted by the server. A secret never shows its value when it is
    printed, logged or serialized by `repr`.
    """

    __slots__ = ("_kind", "_wire")

    def __init__(self, kind: str, wire: Dict[str, str]) -> None:
        self._kind = kind
        self._wire = wire

    @classmethod
    def value(cls, value: str) -> "Secret":
        """A literal the server encrypts at rest."""
        if not value:
            raise ValueError("a secret value must not be empty")
        return cls("value", {"value": value})

    @classmethod
    def value_from_env(cls, name: str, *, environ: Optional[Dict[str, str]] = None) -> "Secret":
        """The value of an environment variable of this process, sent as a literal."""
        source = os.environ if environ is None else environ
        found = source.get(name)
        if not found:
            raise ValueError(f"environment variable {name} is not set")
        return cls("value", {"value": found})

    @classmethod
    def env(cls, name: str) -> "Secret":
        """An environment variable the gateway reads."""
        if not name:
            raise ValueError("an environment variable name must not be empty")
        return cls("env", {"env": name})

    @classmethod
    def file(cls, path: str) -> "Secret":
        """A file the gateway reads."""
        if not path:
            raise ValueError("a file path must not be empty")
        return cls("file", {"file": path})

    @property
    def kind(self) -> str:
        return self._kind

    def to_wire(self) -> Dict[str, str]:
        return dict(self._wire)

    def build(self, factory: Callable[..., _T]) -> _T:
        return factory(**self._wire)

    def __repr__(self) -> str:
        shown = "***" if self._kind == "value" else next(iter(self._wire.values()))
        return f"Secret.{self._kind}({shown})"

    __str__ = __repr__

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Secret) and self._wire == other._wire

    def __hash__(self) -> int:
        return hash(tuple(sorted(self._wire.items())))

    def __reduce__(self) -> Any:
        raise TypeError("a Secret cannot be pickled")

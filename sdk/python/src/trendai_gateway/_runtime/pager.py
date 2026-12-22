from __future__ import annotations

from contextlib import aclosing
from dataclasses import dataclass
from typing import Any, AsyncGenerator, AsyncIterator, Awaitable, Callable, Generic, Iterator, List, Optional, Protocol, TypeVar


T = TypeVar("T")


class _SyncPage(Protocol[T]):
    @property
    def items(self) -> Optional[List[T]]: ...

    @property
    def response(self) -> Any: ...

    def iter_pages(self) -> Iterator[Any]: ...


class _AsyncPage(Protocol[T]):
    @property
    def items(self) -> Optional[List[T]]: ...

    @property
    def response(self) -> Any: ...

    def iter_pages(self) -> AsyncIterator[Any]: ...


@dataclass(frozen=True)
class Page(Generic[T]):
    items: List[T]
    total: Optional[int]


def _items_of(response: Any) -> List[Any]:
    items: Optional[List[Any]] = response.items
    return items or []


def _total(response: Any) -> Optional[int]:
    value = getattr(response, "total_count", None)
    return value if isinstance(value, int) else None


def _check_progress(link: str, followed: Optional[str]) -> None:
    if link == followed:
        raise RuntimeError(f"the server returned the same next_link twice: {link}")


def _spent(limit: Optional[int], taken: int) -> bool:
    if limit is not None and limit < 0:
        raise ValueError("limit must not be negative")
    return limit is not None and taken >= limit


class Pager(Generic[T]):
    """Iterates every item of a list across its pages. `total` is the count of
    matching items reported with the first page, when the server computed it."""

    def __init__(self, first: _SyncPage[Any], follow: Callable[[str, Any], Any], convert: Optional[Callable[[Any], T]] = None) -> None:
        self._first = first
        self._follow = follow
        self._convert = convert

    @property
    def total(self) -> Optional[int]:
        return _total(self._first.response)

    @property
    def first_response(self) -> Any:
        """The body of the first page, for what a response carries besides its items, such as the measures of a report."""
        return self._first.response

    def __iter__(self) -> Iterator[T]:
        for page in self.iter_pages():
            yield from page.items

    def iter_pages(self) -> Iterator[Page[T]]:
        total = self.total
        response: Any = self._first.response
        followed: Optional[str] = None
        while True:
            yield Page([self._one(i) for i in _items_of(response)], total)
            link = getattr(response, "next_link", None)
            if not link:
                return
            _check_progress(link, followed)
            followed = link
            response = self._follow(link, type(response))

    def to_list(self, limit: Optional[int] = None) -> List[T]:
        """The items as a list. Stops after `limit` items without fetching further pages."""
        out: List[T] = []
        if _spent(limit, 0):
            return out
        for item in self:
            out.append(item)
            if _spent(limit, len(out)):
                break
        return out

    def first(self) -> Optional[T]:
        """The first item, or None when the list is empty."""
        items = self.to_list(1)
        return items[0] if items else None

    def _one(self, item: Any) -> T:
        return self._convert(item) if self._convert is not None else item


class AsyncPager(Generic[T]):
    def __init__(self, first: _AsyncPage[Any], follow: Callable[[str, Any], Awaitable[Any]], convert: Optional[Callable[[Any], T]] = None) -> None:
        self._first = first
        self._follow = follow
        self._convert = convert

    @property
    def total(self) -> Optional[int]:
        return _total(self._first.response)

    @property
    def first_response(self) -> Any:
        """The body of the first page, for what a response carries besides its items, such as the measures of a report."""
        return self._first.response

    def __aiter__(self) -> AsyncIterator[T]:
        return self._items()

    async def _items(self) -> AsyncGenerator[T, None]:
        async for page in self.iter_pages():
            for item in page.items:
                yield item

    async def iter_pages(self) -> AsyncIterator[Page[T]]:
        total = self.total
        response: Any = self._first.response
        followed: Optional[str] = None
        while True:
            yield Page([self._one(i) for i in _items_of(response)], total)
            link = getattr(response, "next_link", None)
            if not link:
                return
            _check_progress(link, followed)
            followed = link
            response = await self._follow(link, type(response))

    def _one(self, item: Any) -> T:
        return self._convert(item) if self._convert is not None else item

    async def to_list(self, limit: Optional[int] = None) -> List[T]:
        """The items as a list. Stops after `limit` items without fetching further pages."""
        out: List[T] = []
        if _spent(limit, 0):
            return out
        async with aclosing(self._items()) as items:
            async for item in items:
                out.append(item)
                if _spent(limit, len(out)):
                    break
        return out

    async def first(self) -> Optional[T]:
        """The first item, or None when the list is empty."""
        items = await self.to_list(1)
        return items[0] if items else None

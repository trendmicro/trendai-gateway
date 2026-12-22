from __future__ import annotations

import typing

from trendai_gateway.client import AsyncTrendAIGateway, TrendAIGateway
from trendai_gateway.types import EventContentBody, EventContentEntry, EventContentResult

EVENT_CONTENT_BATCH = 1000
"""The most ids one request to ``POST /events/content`` takes, one search page."""


def _unique(ids: typing.Iterable[str]) -> typing.List[str]:
    return list(dict.fromkeys(ids))


def _batches(ids: typing.Iterable[str]) -> typing.Iterator[typing.List[str]]:
    unique = _unique(ids)
    for start in range(0, len(unique), EVENT_CONTENT_BATCH):
        yield unique[start : start + EVENT_CONTENT_BATCH]


def _next(res: EventContentResult, asked: typing.List[str]) -> typing.List[str]:
    if not res.truncated:
        return []
    remaining = list(res.remaining or [])
    if not remaining or len(remaining) >= len(asked):
        raise RuntimeError("the server returned no event of the ids it left out")
    return remaining


class _Merge:
    def __init__(self) -> None:
        self.events: typing.List[EventContentEntry] = []
        self.bodies: typing.Dict[str, EventContentBody] = {}
        self.missing: typing.List[str] = []

    def add(self, res: EventContentResult) -> None:
        self.events.extend(res.events)
        self.bodies.update(res.bodies)
        self.missing.extend(res.missing)

    def result(self) -> EventContentResult:
        return EventContentResult(events=self.events, bodies=self.bodies, missing=self.missing)


def fetch_event_content(client: TrendAIGateway, ids: typing.Iterable[str]) -> EventContentResult:
    """Reads the content of any number of events: batches of one search page, each followed until the server's byte budget
    has let every id through, merged into one result with each body once. ``truncated`` and ``remaining`` are never set."""
    merged = _Merge()
    for batch in _batches(ids):
        rest = batch
        while rest:
            res = client.events.get_event_content(ids=rest)
            merged.add(res)
            rest = _next(res, rest)
    return merged.result()


async def fetch_event_content_async(client: AsyncTrendAIGateway, ids: typing.Iterable[str]) -> EventContentResult:
    """``fetch_event_content`` for ``AsyncTrendAIGateway``."""
    merged = _Merge()
    for batch in _batches(ids):
        rest = batch
        while rest:
            res = await client.events.get_event_content(ids=rest)
            merged.add(res)
            rest = _next(res, rest)
    return merged.result()

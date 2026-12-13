"""Adapter contract. One adapter per source; each yields plain dataclasses."""
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Optional

from .fetcher import Fetcher


@dataclass
class PersonRef:
    name: str
    source_ref: Optional[str] = None   # the site's own person ID, if it has one
    nationality: Optional[str] = None  # ISO alpha-2


@dataclass
class EntryResult:
    driver: Optional[PersonRef]
    codriver: PersonRef
    car_number: Optional[str] = None
    car: Optional[str] = None
    class_: Optional[str] = None
    overall_pos: Optional[int] = None
    class_pos: Optional[int] = None
    status: str = "finished"           # finished / retired / dns / dsq
    total_time_ms: Optional[int] = None
    championship_points: Optional[float] = None


@dataclass
class EventResult:
    source_ref: str                    # stable ID of the event on that site
    url: str
    name: str
    event_date: date
    country: Optional[str] = None
    surface: Optional[str] = None
    championship: Optional[str] = None
    field_size: Optional[int] = None
    entries: list[EntryResult] = field(default_factory=list)


class SourceAdapter:
    slug: str = ""

    def __init__(self, fetcher: Fetcher):
        self.fetcher = fetcher

    def list_events(self, since: date) -> Iterable[tuple[str, str]]:
        """Yield (source_ref, url) for events on or after `since`. Must use self.fetcher."""
        raise NotImplementedError

    def parse_event(self, source_ref: str, url: str) -> EventResult:
        """Fetch and parse one event page into an EventResult."""
        raise NotImplementedError

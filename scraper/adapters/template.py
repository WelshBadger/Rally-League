"""Template adapter showing the shape of a real one. Not tied to any live site.

Copy this to adapters/<slug>.py and fill in the three parts marked TODO once you've
inspected the source's page structure and confirmed its terms.
"""
from datetime import date
from typing import Iterable

from bs4 import BeautifulSoup

from ..base import EntryResult, EventResult, PersonRef, SourceAdapter


class TemplateAdapter(SourceAdapter):
    slug = "template"
    INDEX_URL = "https://example.invalid/results"  # TODO: the source's season/event index

    def list_events(self, since: date) -> Iterable[tuple[str, str]]:
        html = self.fetcher.get(self.INDEX_URL, use_cache=False)  # index must stay fresh
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.select("a.event"):  # TODO: real selector
            yield a["href"].rstrip("/").split("/")[-1], a["href"]

    def parse_event(self, source_ref: str, url: str) -> EventResult:
        soup = BeautifulSoup(self.fetcher.get(url), "html.parser")
        ev = EventResult(
            source_ref=source_ref, url=url,
            name=soup.select_one("h1").get_text(strip=True),   # TODO
            event_date=date.today(),                           # TODO: parse the real date
        )
        for row in soup.select("table.results tr"):            # TODO
            cells = [c.get_text(strip=True) for c in row.select("td")]
            if len(cells) < 4:
                continue
            ev.entries.append(EntryResult(
                driver=PersonRef(name=cells[1]),
                codriver=PersonRef(name=cells[2]),
                overall_pos=int(cells[0]) if cells[0].isdigit() else None,
                car=cells[3],
            ))
        ev.field_size = len(ev.entries)
        return ev

"""Adapter for Tynemouth Computer Services' results software, as hosted by the BTRDA at
results.btrdarallyresults.co.uk (same software runs other UK organisers' results sites).

Page shapes (verified in a browser, Dec 2026):
  index          {BASE}/                         <select> of events, option value = EventID
  stage select   {BASE}/event_stage_select.php?OverallPositions=Results+to+a+stage&EventID=N
  overall        {BASE}/overall.php?EventID=N&StageID=S&selection=all&button=Fetch+Overall+Positions
The overall table uses semantic cell classes (oapos, classpos, carno, driver, dnat,
codriver, cnat, car, class, penalty). Nationality is a flag <img title="GBR"> and is
often blank, so blank means unknown (NOT assumed UK).

Starters = finishers (overall table after the last stage) + retirements/DSQ/DNS from
{BASE}/retirements.php?Retirements=Retirements&EventID=N (cells: carno, driver, dnat,
codriver, cnat, class, car, control, reason). Status is finished / retired / dsq / dns;
the ranking must count finished+retired+dsq as starters and ignore dns.

Limitation: the site has no person IDs, so people get a per-site key from their
normalised name; same-name people will collapse and need the reviewed merge step.
"""
import re
from datetime import date
from typing import Iterable

from bs4 import BeautifulSoup

from ..base import EntryResult, EventResult, PersonRef, SourceAdapter
from ..names import normalise_name

BASE = "https://results.btrdarallyresults.co.uk/results"   # default host; subclasses override
ISO3_TO_2 = {"GBR": "GB", "IRL": "IE", "ISL": "IS", "FRA": "FR", "GER": "DE", "DEU": "DE",
             "ESP": "ES", "ITA": "IT", "NLD": "NL", "NED": "NL", "BEL": "BE", "NOR": "NO",
             "SWE": "SE", "FIN": "FI", "EST": "EE", "LAT": "LV", "LVA": "LV", "POL": "PL"}
MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], 1)}
DATE_RE = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?(?:\s*(?:/|&|-|and)\s*(\d{1,2})(?:st|nd|rd|th)?)?"
                     r"\s+([A-Za-z]+)\s+(\d{4})")


def parse_time_ms(s: str):
    m = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{2})(?:\.(\d+))?", s.strip())
    if not m:
        return None
    h, mi, sec, frac = int(m.group(1) or 0), int(m.group(2)), int(m.group(3)), m.group(4)
    ms = int((frac + "00")[:3]) if frac else 0
    return ((h * 60 + mi) * 60 + sec) * 1000 + ms


def parse_event_date(text: str):
    for m in DATE_RE.finditer(text):
        month = MONTHS.get(m.group(3).lower())
        if month:
            return date(int(m.group(4)), month, int(m.group(2) or m.group(1)))
    return None


def _person(name: str, nat_cell) -> PersonRef:
    img = nat_cell.find("img") if nat_cell else None
    iso3 = (img.get("title") or "").strip().upper() if img else ""
    return PersonRef(name=name, source_ref="n:" + normalise_name(name),
                     nationality=ISO3_TO_2.get(iso3))


def _text(row, cls):
    c = row.find("td", class_=cls)
    return " ".join(c.get_text(" ", strip=True).split()) if c else ""


def parse_overall(html: str) -> list[EntryResult]:
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for row in soup.select("table.tcs tr"):
        if not row.find("td", class_="codriver"):
            continue
        cod = _text(row, "codriver")
        if not cod:
            continue
        drv = _text(row, "driver")
        pos, cpos = _text(row, "oapos"), _text(row, "classpos")
        out.append(EntryResult(
            driver=_person(drv, row.find("td", class_="dnat")) if drv else None,
            codriver=_person(cod, row.find("td", class_="cnat")),
            car_number=_text(row, "carno") or None, car=_text(row, "car") or None,
            class_=_text(row, "class") or None,
            overall_pos=int(pos) if pos.isdigit() else None,
            class_pos=int(cpos) if cpos.isdigit() else None,
            total_time_ms=parse_time_ms(_text(row, "penalty")),
        ))
    return out


def classify_reason(reason: str) -> str:
    r = reason.lower()
    if re.search(r"did not start|\bdns\b|non[- ]?start|withdrawn|withdrew|not start", r):
        return "dns"
    if re.search(r"disqualif|excluded|\bdsq\b", r):
        return "dsq"
    return "retired"


def parse_retirements(html: str) -> list[EntryResult]:
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for row in soup.select("table.tcs tr"):
        if not row.find("td", class_="codriver"):
            continue
        cod, drv = _text(row, "codriver"), _text(row, "driver")
        if not cod:
            continue
        out.append(EntryResult(
            driver=_person(drv, row.find("td", class_="dnat")) if drv else None,
            codriver=_person(cod, row.find("td", class_="cnat")),
            car_number=_text(row, "carno") or None, car=_text(row, "car") or None,
            class_=_text(row, "class") or None,
            status=classify_reason(_text(row, "reason") + " " + _text(row, "control")),
        ))
    return out


class TynecompAdapter(SourceAdapter):
    slug = "tynecomp"
    base = BASE

    def list_events(self, since: date) -> Iterable[tuple[str, str]]:
        soup = BeautifulSoup(self.fetcher.get(self.base + "/", use_cache=False), "html.parser")
        selects = soup.find_all("select")
        # Some hosts also have a MeetingID dropdown: only the EventID one holds events.
        selects.sort(key=lambda x: x.get("name") != "EventID")
        for sel in selects:
            opts = [o for o in sel.find_all("option") if (o.get("value") or "").isdigit()]
            if len(opts) > 3:
                for o in opts:   # date filtering happens in parse_event (list has no dates)
                    yield o["value"], f"{self.base}/index.php?EventID={o['value']}"
                return

    def parse_event(self, source_ref: str, url: str) -> EventResult:
        stages = BeautifulSoup(self.fetcher.get(
            f"{self.base}/event_stage_select.php?OverallPositions=Results+to+a+stage&EventID={source_ref}"),
            "html.parser")
        ids = [int(o["value"]) for o in stages.find_all("option") if (o.get("value") or "").isdigit()]
        if not ids:
            raise ValueError(f"event {source_ref}: no stages listed")
        page = f"{self.base}/overall.php?EventID={source_ref}&StageID={max(ids)}&selection=all&button=Fetch+Overall+Positions"
        html = self.fetcher.get(page)
        title = BeautifulSoup(html, "html.parser").title.get_text(strip=True)
        name = re.split(r"\.\s*Overall Positions", title)[0].strip()
        when = parse_event_date(BeautifulSoup(html, "html.parser").get_text(" ", strip=True))
        if when is None:
            raise ValueError(f"event {source_ref}: could not read event date")
        entries = parse_overall(html)
        seen = {e.car_number for e in entries}
        retired = parse_retirements(self.fetcher.get(
            f"{self.base}/retirements.php?Retirements=Retirements&EventID={source_ref}"))
        entries += [e for e in retired if e.car_number not in seen]
        ev = EventResult(source_ref=source_ref, url=page, name=name, event_date=when,
                         country="GB", entries=entries)
        ev.field_size = len(ev.entries)
        return ev

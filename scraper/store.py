"""Supabase writer. Uses the service-role key (server side only)."""
import uuid
from datetime import date, datetime, timedelta, timezone


from . import config
from .base import EventResult, PersonRef
from .dedupe import DATE_WINDOW_DAYS, is_same_event
from .names import normalise_name  # noqa: F401


def _chunks(items: list, n: int):
    return (items[i:i + n] for i in range(0, len(items), n))


def get_client():
    from supabase import create_client
    if not config.SUPABASE_URL or not config.SUPABASE_SERVICE_KEY:
        raise RuntimeError("Set SUPABASE_URL and SUPABASE_SERVICE_KEY")
    from urllib.parse import urlparse
    u = urlparse(config.SUPABASE_URL.strip())
    print(f"Supabase URL check: scheme={u.scheme!r} host={u.hostname!r} path={u.path!r}")
    if u.scheme != "https" or not (u.hostname or "").endswith(".supabase.co") or u.path not in ("", "/"):
        raise RuntimeError("SUPABASE_URL must look like https://<project-id>.supabase.co (nothing after .supabase.co)")
    return create_client(config.SUPABASE_URL.strip().rstrip("/"), config.SUPABASE_SERVICE_KEY.strip())




class Store:
    def __init__(self, client=None):
        self.db = client or get_client()
        self._source_ids: dict[str, int] = {}

    def source_id(self, slug: str) -> int:
        if slug not in self._source_ids:
            rows = self.db.table("sources").select("id").eq("slug", slug).limit(1).execute().data
            if not isinstance(rows, list):
                raise RuntimeError(f"Unexpected reply from Supabase ({type(rows).__name__}): {str(rows)[:200]!r}")
            if not rows:
                raise RuntimeError(f"No row in 'sources' for slug '{slug}'. Run rally_league_schema.sql in Supabase.")
            self._source_ids[slug] = rows[0]["id"]
        return self._source_ids[slug]

    # ---- people ---------------------------------------------------------
    def person_ids(self, slug: str, refs: list[PersonRef]) -> dict[str, str]:
        """Find or create everyone in one go. Returns {source_ref: person_id}. Matches on the site's
        own reference; merging the same human across different software is a separate, reviewed step."""
        sid = self.source_id(config.IDENTITY_GROUP.get(slug, slug))
        people: dict[str, PersonRef] = {}
        for p in refs:
            if p.source_ref not in people or (p.nationality and not people[p.source_ref].nationality):
                people[p.source_ref] = p
        keys, out = list(people), {}
        for chunk in _chunks(keys, 80):
            for r in (self.db.table("person_source_ids").select("person_id,source_ref")
                      .eq("source_id", sid).in_("source_ref", chunk).execute().data):
                out[r["source_ref"]] = r["person_id"]
        # A flag seen on this event fills in a blank nationality; it never overwrites one.
        for k in [k for k in out if people[k].nationality]:
            (self.db.table("people").update({"nationality": people[k].nationality})
             .eq("id", out[k]).is_("nationality", "null").execute())
        new = {k: str(uuid.uuid4()) for k in keys if k not in out}
        for chunk in _chunks(list(new), 200):
            self.db.table("people").insert([{"id": new[k], "full_name": people[k].name,
                                             "nationality": people[k].nationality}
                                            for k in chunk]).execute()
            self.db.table("person_source_ids").insert([
                {"person_id": new[k], "source_id": sid, "source_ref": k,
                 "name_seen": people[k].name} for k in chunk]).execute()
        return out | new

    # ---- events ---------------------------------------------------------
    def already_scraped(self, slug: str, source_ref: str) -> bool:
        rows = (self.db.table("event_source_refs").select("last_scraped_at")
                .eq("source_id", self.source_id(slug)).eq("source_ref", source_ref).execute().data)
        return bool(rows and rows[0]["last_scraped_at"])

    def _discard_unfinished(self, sid: int, source_ref: str):
        """An event whose save was interrupted has a reference without a timestamp: start it again."""
        rows = (self.db.table("event_source_refs").select("event_id,last_scraped_at")
                .eq("source_id", sid).eq("source_ref", source_ref).execute().data)
        if rows and not rows[0]["last_scraped_at"]:
            self.db.table("events").delete().eq("id", rows[0]["event_id"]).execute()

    def _find_duplicate(self, ev: EventResult, codriver_ids: set) -> str | None:
        lo = (ev.event_date - timedelta(days=DATE_WINDOW_DAYS)).isoformat()
        hi = (ev.event_date + timedelta(days=DATE_WINDOW_DAYS)).isoformat()
        cands = (self.db.table("events").select("id,event_date")
                 .gte("event_date", lo).lte("event_date", hi).execute().data)
        for c in cands:
            rows = (self.db.table("entries").select("codriver_id")
                    .eq("event_id", c["id"]).execute().data)
            if is_same_event(codriver_ids, {r["codriver_id"] for r in rows},
                             ev.event_date, date.fromisoformat(c["event_date"])):
                return c["id"]
        return None

    def save_event(self, slug: str, ev: EventResult) -> tuple[str, bool]:
        """Returns (event_id, created). created=False means it was already stored from another site."""
        if not ev.entries:
            raise ValueError("no crews listed")
        sid = self.source_id(slug)
        self._discard_unfinished(sid, ev.source_ref)
        # resolve people first so duplicates can be spotted by shared co-drivers, not by name
        ids = self.person_ids(slug, [p for e in ev.entries for p in (e.driver, e.codriver) if p])
        now = datetime.now(timezone.utc).isoformat()
        ref = {"source_id": sid, "source_ref": ev.source_ref, "url": ev.url}
        dup = self._find_duplicate(ev, {ids[e.codriver.source_ref] for e in ev.entries})
        if dup:
            self.db.table("event_source_refs").upsert(
                ref | {"event_id": dup, "last_scraped_at": now}).execute()
            return dup, False

        eid = str(uuid.uuid4())
        entries, results, seen = [], [], set()
        for e in ev.entries:
            crew = (ids[e.driver.source_ref] if e.driver else None, ids[e.codriver.source_ref])
            if crew in seen:   # same crew listed twice: keep the first (finishers come first)
                continue
            seen.add(crew)
            entry_id = str(uuid.uuid4())
            entries.append({"id": entry_id, "event_id": eid, "driver_id": crew[0],
                            "codriver_id": crew[1], "car_number": e.car_number, "car": e.car,
                            "class": e.class_})
            results.append({"entry_id": entry_id, "overall_pos": e.overall_pos,
                            "class_pos": e.class_pos, "status": e.status,
                            "total_time_ms": e.total_time_ms,
                            "championship_points": e.championship_points, "source_id": sid})
        for r in results:
            r["field_size"] = len(entries)
        self.db.table("events").insert({
            "id": eid, "name": ev.name, "event_date": ev.event_date.isoformat(),
            "country": ev.country, "surface": ev.surface}).execute()
        self.db.table("event_source_refs").upsert(
            ref | {"event_id": eid, "last_scraped_at": None}).execute()
        for chunk in _chunks(entries, 200):
            self.db.table("entries").insert(chunk).execute()
        for chunk in _chunks(results, 200):
            self.db.table("results").insert(chunk).execute()
        # Timestamp last: only a fully saved event counts as done.
        self.db.table("event_source_refs").upsert(
            ref | {"event_id": eid, "last_scraped_at": now}).execute()
        return eid, True

    # ---- run log --------------------------------------------------------
    def start_run(self, slug: str) -> int:
        return self.db.table("scrape_runs").insert(
            {"source_id": self.source_id(slug)}).execute().data[0]["id"]

    def finish_run(self, run_id: int, found: int, new: int, status: str, error: str | None = None):
        self.db.table("scrape_runs").update({
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "events_found": found, "events_new": new, "status": status, "error": error,
        }).eq("id", run_id).execute()

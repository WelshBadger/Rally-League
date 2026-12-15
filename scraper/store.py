"""Supabase writer. Uses the service-role key (server side only)."""
from datetime import date, datetime, timedelta, timezone

from supabase import Client, create_client

from . import config
from .base import EventResult, PersonRef
from .dedupe import DATE_WINDOW_DAYS, is_same_event
from .names import normalise_name  # noqa: F401


def get_client() -> Client:
    if not config.SUPABASE_URL or not config.SUPABASE_SERVICE_KEY:
        raise RuntimeError("Set SUPABASE_URL and SUPABASE_SERVICE_KEY")
    from urllib.parse import urlparse
    u = urlparse(config.SUPABASE_URL.strip())
    print(f"Supabase URL check: scheme={u.scheme!r} host={u.hostname!r} path={u.path!r}")
    if u.scheme != "https" or not (u.hostname or "").endswith(".supabase.co") or u.path not in ("", "/"):
        raise RuntimeError("SUPABASE_URL must look like https://<project-id>.supabase.co (nothing after .supabase.co)")
    return create_client(config.SUPABASE_URL.strip().rstrip("/"), config.SUPABASE_SERVICE_KEY.strip())




class Store:
    def __init__(self, client: Client | None = None):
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
    def person_id(self, slug: str, p: PersonRef) -> str:
        """Find or create a person. Matches by the site's own ID first, never by name alone."""
        sid = self.source_id(config.IDENTITY_GROUP.get(slug, slug))
        if p.source_ref:
            hit = (self.db.table("person_source_ids").select("person_id")
                   .eq("source_id", sid).eq("source_ref", p.source_ref).execute().data)
            if hit:
                return hit[0]["person_id"]
        person = self.db.table("people").insert(
            {"full_name": p.name, "nationality": p.nationality}).execute().data[0]
        if p.source_ref:
            self.db.table("person_source_ids").insert({
                "person_id": person["id"], "source_id": sid,
                "source_ref": p.source_ref, "name_seen": p.name}).execute()
        # NOTE: cross-site merging of the same human is a separate, reviewed step
        # (name similarity alone is not safe: many co-drivers share names).
        return person["id"]

    # ---- events ---------------------------------------------------------
    def already_scraped(self, slug: str, source_ref: str) -> bool:
        sid = self.source_id(slug)
        rows = (self.db.table("event_source_refs").select("last_scraped_at")
                .eq("source_id", sid).eq("source_ref", source_ref).execute().data)
        return bool(rows and rows[0]["last_scraped_at"])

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
        sid = self.source_id(slug)
        # resolve people first so duplicates can be spotted by shared co-drivers, not by name
        cod_ids = {id(e): self.person_id(slug, e.codriver) for e in ev.entries}
        dup = self._find_duplicate(ev, set(cod_ids.values()))
        now = datetime.now(timezone.utc).isoformat()
        if dup:
            self.db.table("event_source_refs").upsert({
                "event_id": dup, "source_id": sid, "source_ref": ev.source_ref, "url": ev.url,
                "last_scraped_at": now}).execute()
            return dup, False
        event = self.db.table("events").insert({
            "name": ev.name, "event_date": ev.event_date.isoformat(),
            "country": ev.country, "surface": ev.surface}).execute().data[0]
        eid = event["id"]
        self.db.table("event_source_refs").upsert({
            "event_id": eid, "source_id": sid, "source_ref": ev.source_ref, "url": ev.url,
            "last_scraped_at": now}).execute()

        for e in ev.entries:
            driver_id = self.person_id(slug, e.driver) if e.driver else None
            codriver_id = cod_ids[id(e)]
            entry = self.db.table("entries").upsert({
                "event_id": eid, "driver_id": driver_id, "codriver_id": codriver_id,
                "car_number": e.car_number, "car": e.car, "class": e.class_}).execute().data[0]
            self.db.table("results").upsert({
                "entry_id": entry["id"], "overall_pos": e.overall_pos, "class_pos": e.class_pos,
                "status": e.status, "total_time_ms": e.total_time_ms,
                "field_size": ev.field_size, "championship_points": e.championship_points,
                "source_id": sid}).execute()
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

"""Supabase writer. Uses the service-role key (server side only)."""
from datetime import datetime, timezone

from supabase import Client, create_client

from . import config
from .base import EventResult, PersonRef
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
        sid = self.source_id(slug)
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

    def save_event(self, slug: str, ev: EventResult) -> str:
        sid = self.source_id(slug)
        event = self.db.table("events").insert({
            "name": ev.name, "event_date": ev.event_date.isoformat(),
            "country": ev.country, "surface": ev.surface}).execute().data[0]
        eid = event["id"]
        self.db.table("event_source_refs").upsert({
            "event_id": eid, "source_id": sid, "source_ref": ev.source_ref, "url": ev.url,
            "last_scraped_at": datetime.now(timezone.utc).isoformat()}).execute()

        for e in ev.entries:
            driver_id = self.person_id(slug, e.driver) if e.driver else None
            codriver_id = self.person_id(slug, e.codriver)
            entry = self.db.table("entries").upsert({
                "event_id": eid, "driver_id": driver_id, "codriver_id": codriver_id,
                "car_number": e.car_number, "car": e.car, "class": e.class_}).execute().data[0]
            self.db.table("results").upsert({
                "entry_id": entry["id"], "overall_pos": e.overall_pos, "class_pos": e.class_pos,
                "status": e.status, "total_time_ms": e.total_time_ms,
                "field_size": ev.field_size, "championship_points": e.championship_points,
                "source_id": sid}).execute()
        return eid

    # ---- run log --------------------------------------------------------
    def start_run(self, slug: str) -> int:
        return self.db.table("scrape_runs").insert(
            {"source_id": self.source_id(slug)}).execute().data[0]["id"]

    def finish_run(self, run_id: int, found: int, new: int, status: str, error: str | None = None):
        self.db.table("scrape_runs").update({
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "events_found": found, "events_new": new, "status": status, "error": error,
        }).eq("id", run_id).execute()

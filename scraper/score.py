"""Recalculate every co-driver's points from stored results.  python -m scraper.score

Reads results, writes the points_ledger table (wipes and rewrites this scoring version, so
it is safe to run any time, e.g. after each scrape). Leaderboards are read by the site
from the league_table() SQL function.
"""
from collections import Counter

from . import scoring

PAGE = 1000
SELECT = ("entry_id,overall_pos,class_pos,status,"
          "entries!inner(codriver_id,event_id,events!inner(name,event_date,country),"
          "people!entries_codriver_id_fkey(nationality))")


def fetch_results(db):
    # Ordered: without it, pages can overlap and rows be missed or counted twice.
    start = 0
    while True:
        rows = db.table("results").select(SELECT).order("entry_id").range(start, start + PAGE - 1).execute().data
        yield from rows
        if len(rows) < PAGE:
            return
        start += PAGE


def ledger_rows(results):
    """Turn joined result rows into points_ledger rows."""
    results = list(results)
    starters = Counter(r["entries"]["event_id"] for r in results if r["status"] in scoring.STARTERS)
    out = []
    for r in results:
        e = r["entries"]
        ev = e["events"]
        nat = (e.get("people") or {}).get("nationality")
        for kind, pts in scoring.score_result(r["status"], r["overall_pos"], r["class_pos"],
                                              ev["country"], nat,
                                              scoring.is_small_event(ev.get("name"), starters[e["event_id"]])):
            out.append({"codriver_id": e["codriver_id"], "event_id": e["event_id"],
                        "award_date": ev["event_date"], "kind": kind, "points": pts,
                        "version": scoring.VERSION})
    return out


def championship_rows(db):
    out = []
    for s in db.table("championship_standings").select("*").execute().data:
        for kind, pts in scoring.score_championship(s["level"], s["overall_pos"], s.get("class_pos")):
            out.append({"codriver_id": s["codriver_id"], "event_id": None,
                        "award_date": f"{s['season']}-12-31", "kind": kind, "points": pts,
                        "version": scoring.VERSION})
    return out


def main():
    from .store import get_client
    db = get_client()
    rows = ledger_rows(fetch_results(db)) + championship_rows(db)
    db.table("points_ledger").delete().eq("version", scoring.VERSION).execute()
    for i in range(0, len(rows), 500):
        db.table("points_ledger").insert(rows[i:i + 500]).execute()
    print(f"points_ledger rewritten: {len(rows)} rows, version {scoring.VERSION}")


if __name__ == "__main__":
    main()

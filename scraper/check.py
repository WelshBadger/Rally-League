"""Check the key and the database before a long run.  python -m scraper.check   (exit 2 = bad key)"""
import sys

from .store import get_client


def main() -> int:
    db = get_client()
    try:
        sources = db.table("sources").select("id,slug").execute().data
    except Exception as e:
        print(f"Supabase refused the key: {e}")
        return 2
    try:
        print("League starts:", db.rpc("league_start", {}).execute().data)
    except Exception as e:
        print(f"Could not read the league start date. Has sql/004_league_start.sql been run? ({e})")
        return 3
    for s in sources:
        n = (db.table("event_source_refs").select("event_id", count="exact")
             .eq("source_id", s["id"]).limit(1).execute().count)
        if n:
            print(f"Stored so far from {s['slug']}: {n} events")
    return 0


if __name__ == "__main__":
    sys.exit(main())

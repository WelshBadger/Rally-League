"""Entry point. Run after each rally weekend:  python -m scraper.run [--since YYYY-MM-DD] [--source slug]

For every enabled source: check robots.txt, find events since the last run, skip anything
already stored, parse the rest, and log the run. A source that blocks us is skipped, never bypassed.
"""
import argparse
import sys
from datetime import date

from . import config
from .adapters import REGISTRY
from .fetcher import BlockedByRobots, Fetcher
from .store import Store


def run_source(slug: str, since: date, fetcher: Fetcher, store: Store) -> tuple[int, int]:
    print(f"[{slug}] starting: fetching event list...", flush=True)
    adapter = REGISTRY[slug](fetcher)
    run_id = store.start_run(slug)
    found = new = 0
    try:
        for source_ref, url in adapter.list_events(since):
            found += 1
            if store.already_scraped(slug, source_ref):
                print(f"[{slug}] #{found} event {source_ref}: already stored, skipping", flush=True)
                continue
            try:
                ev = adapter.parse_event(source_ref, url)
                if ev.event_date < since:
                    print(f"[{slug}] #{found} event {source_ref}: {ev.event_date} is before {since}, "
                          f"not stored", flush=True)
                    continue
                _, created = store.save_event(slug, ev)
            except BlockedByRobots:
                raise
            except Exception as e:  # one bad event must not stop the run
                print(f"[{slug}] #{found} event {source_ref}: FAILED ({e}), continuing", flush=True)
                continue
            if not created:
                print(f"[{slug}] #{found} event {source_ref}: '{ev.name}' ({ev.event_date}) already "
                      f"stored from another site, linked not duplicated", flush=True)
                continue
            new += 1
            print(f"[{slug}] #{found} event {source_ref}: saved '{ev.name}' ({ev.event_date}), "
                  f"{len(ev.entries)} entries", flush=True)
        store.finish_run(run_id, found, new, "ok")
    except BlockedByRobots as e:
        store.finish_run(run_id, found, new, "failed", f"Blocked by robots.txt: {e}")
        print(f"[{slug}] blocked by robots.txt, skipping: {e}")
    except Exception as e:  # keep other sources running
        store.finish_run(run_id, found, new, "failed", str(e))
        print(f"[{slug}] failed: {e}", file=sys.stderr)
    return found, new


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", help="YYYY-MM-DD (default: config.COLLECT_SINCE)")
    ap.add_argument("--source", help="run a single source slug")
    args = ap.parse_args()

    since = date.fromisoformat(args.since or config.COLLECT_SINCE)
    slugs = [args.source] if args.source else [s for s, on in config.SOURCES_ENABLED.items() if on]
    slugs = [s for s in slugs if s in REGISTRY]
    if not slugs:
        print("No enabled sources with an adapter. Nothing to do.")
        return 0

    fetcher, store = Fetcher(), Store()
    for slug in slugs:
        found, new = run_source(slug, since, fetcher, store)
        print(f"[{slug}] events found: {found}, new: {new}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

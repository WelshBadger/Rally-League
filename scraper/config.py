"""Central config. Secrets come from environment variables, never the repo."""
import os

SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")  # service role, scraper only

USER_AGENT = os.environ.get(
    "SCRAPER_USER_AGENT",
    "RallyLeagueBot/0.1 (+contact: set-your-email-here)",  # identify yourself honestly
)

MIN_SECONDS_BETWEEN_REQUESTS = float(os.environ.get("SCRAPER_DELAY", "3.0"))
CACHE_DIR = os.environ.get("SCRAPER_CACHE_DIR", ".cache")
REQUEST_TIMEOUT = 30

# Sources are OFF until their terms and robots rules have been checked by a human.
# Flip to True only after review. A source can still be blocked at runtime by robots.txt.
SOURCES_ENABLED = {
    # Tynemouth Computer Services (rallyresults.org, tynecomp.co.uk, results.djames.org.uk,
    # results.btrdarallyresults.co.uk). Verbal permission from TCS reported by Carl (2026-11-15);
    # no written terms yet. TODO: get a confirming email and record rate limit / attribution here.
    # Adapter tested offline against a real page fixture; robots.txt is still enforced at runtime.
    "tynecomp": True,
    "ewrc": False,            # robots/terms block automated access: needs permission or a licensed feed
    "juwra": False,           # WRC-level only: verify terms before enabling
    "rallyresults-uk": False, # not yet verified
    "shannon-it": False,      # not yet verified
}

# Only UK co-drivers are ranked (events can be worldwide)
UK_NATIONALITIES = {"GB", "UK"}

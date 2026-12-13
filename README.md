# Rally League scraper

Pulls results into the Rally League Supabase project after each rally weekend. Co-driver first:
every entry stores the co-driver; rankings are UK co-drivers only, events can be anywhere.

## Rules the code enforces
- Every request checks robots.txt first. Disallowed (or unreadable) means skipped, no override.
- 3 s minimum between requests per host (or the site's Crawl-delay if longer), pages cached on disk.
- Sources are OFF in `scraper/config.py` until terms and robots rules have been reviewed by a person.
- eWRC is OFF: it blocks automated access. Ask them for permission or a licensed feed first.

## Setup
1. Run `rally_league_schema.sql` in the new Supabase project's SQL editor.
2. GitHub repo secrets: `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` (service role key, never in the front end).
   Repo variable: `SCRAPER_USER_AGENT` e.g. `RallyLeagueBot/0.1 (+your-email)`.
3. Locally: `pip install -r requirements.txt`, then `python -m scraper.run --source <slug>`.
4. Tests: `python -m unittest discover tests`.

## Adding a source
Copy `scraper/adapters/template.py`, fill in the three TODO parts, register it in
`adapters/__init__.py`, and flip it to True in `config.SOURCES_ENABLED` once reviewed.

## Schedule
GitHub Actions runs Sunday 22:00 UTC and Monday 07:00 UTC, and on demand from the Actions tab.
Already-stored events are skipped, so reruns are cheap.

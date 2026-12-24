#!/bin/bash
# Rally League update: collect new results, then rebuild the points.   bash update.sh
# The Supabase secret key is kept in the Mac's Keychain, never in this folder.
# To replace it: copy the new key, then   bash update.sh --new-key
cd "$(dirname "$0")" || exit 1
source .venv/bin/activate || exit 1
export SUPABASE_URL=https://ebdpxibcfxkxupvibfkv.supabase.co
export SCRAPER_USER_AGENT="RallyLeague/1.0 (supabase@carlwilliamson.co.uk)"
ITEM=(-a rally-league -s rally-league-supabase)

[ "$1" = "--new-key" ] && security delete-generic-password "${ITEM[@]}" >/dev/null 2>&1
SUPABASE_SERVICE_KEY=$(security find-generic-password "${ITEM[@]}" -w 2>/dev/null)
NEW=""
if [ -z "$SUPABASE_SERVICE_KEY" ]; then
  SUPABASE_SERVICE_KEY=$(pbpaste | tr -d '[:space:]')
  case "$SUPABASE_SERVICE_KEY" in
    sb_secret_*sb_secret_*) echo "STOP: the key was copied twice. Copy it once, then run this again."; exit 1;;
    sb_secret_*) NEW=1;;
    *) echo "STOP: no key on the clipboard. Click the copy icon next to the Supabase secret key, then run this again."; exit 1;;
  esac
fi
export SUPABASE_SERVICE_KEY

python -m scraper.check; rc=$?
if [ $rc -eq 2 ]; then
  echo "STOP: that key did not work. Copy the key again, then run:  bash update.sh --new-key"; exit 1
elif [ $rc -ne 0 ]; then
  echo "STOP: see the message above."; exit 1
fi
if [ -n "$NEW" ]; then
  security add-generic-password -U "${ITEM[@]}" -w "$SUPABASE_SERVICE_KEY" && echo "Key saved in your Mac's Keychain."
  pbcopy </dev/null
fi

caffeinate -is python -m scraper.run || exit 1
python -m scraper.score && echo "ALL DONE"

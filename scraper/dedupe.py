"""Cross-source duplicate detection (pure, no database).

The same rally often appears on more than one results site. An incoming event is a duplicate of an
existing one when the dates are within DATE_WINDOW_DAYS and most of the smaller crew list is shared.
Names are never compared here: callers compare resolved co-driver ids, which are shared across all
sites running the same software (see config.IDENTITY_GROUP).
"""
from datetime import date

DATE_WINDOW_DAYS = 2
MIN_OVERLAP = 0.6   # share of the smaller entry list that must match
MIN_CREW = 5        # tiny fields are too easy to match by accident


def is_same_event(incoming: set, existing: set, d1: date, d2: date) -> bool:
    if abs((d1 - d2).days) > DATE_WINDOW_DAYS:
        return False
    smaller = min(len(incoming), len(existing))
    if smaller < MIN_CREW:
        return False
    return len(incoming & existing) / smaller >= MIN_OVERLAP

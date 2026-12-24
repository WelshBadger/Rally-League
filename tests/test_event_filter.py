from datetime import date

from scraper.adapters.tynecomp import events_since, is_placeholder, parse_event_date


def test_year_typo_is_not_read_as_2002():
    assert parse_event_date("5th - 7th June 20026 final at 16:00 on 07 June 2026") == date(2026, 6, 7)


def test_events_since_keeps_undated_events_near_the_boundary():
    opts = [("9", "A 2016"), ("8", "B"), ("7", "C 2015"), ("6", "D"), ("5", "E 2014"), ("4", "F"), ("3", "G 2013")]
    assert events_since(opts, 2015) == ["9", "8", "7", "6"]


def test_placeholders():
    assert is_placeholder("T.B.A.") and is_placeholder("TBC") and not is_placeholder("Tom Noon")

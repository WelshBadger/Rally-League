from datetime import date

from scraper.dedupe import is_same_event

A = {f"p{i}" for i in range(20)}


def test_same_weekend_shared_crews_is_duplicate():
    assert is_same_event(A, {f"p{i}" for i in range(2, 22)}, date(2024, 3, 9), date(2024, 3, 9))


def test_dates_a_day_apart_still_match():
    assert is_same_event(A, A, date(2024, 3, 9), date(2024, 3, 10))


def test_far_apart_dates_never_match():
    assert not is_same_event(A, A, date(2024, 3, 9), date(2024, 4, 9))


def test_different_rally_same_weekend_is_not_duplicate():
    other = {f"q{i}" for i in range(20)} | {"p1", "p2"}
    assert not is_same_event(A, other, date(2024, 3, 9), date(2024, 3, 9))


def test_tiny_fields_are_not_matched():
    assert not is_same_event({"a", "b", "c"}, {"a", "b", "c"}, date(2024, 3, 9), date(2024, 3, 9))

from datetime import date
from pathlib import Path

from scraper.adapters.tynecomp import parse_event_date, parse_overall, parse_retirements, parse_time_ms

HTML = (Path(__file__).parent / "fixtures" / "tynecomp_overall.html").read_text()


def test_rows_parsed():
    e = parse_overall(HTML)
    assert len(e) == 5
    assert e[0].codriver.name == "Patrick Walsh" and e[0].codriver.nationality == "GB"
    assert e[1].codriver.nationality == "IE"
    assert e[2].codriver.nationality is None          # blank flag = unknown, not UK
    assert e[3].codriver.nationality == "IS"
    assert e[0].overall_pos == 1 and e[0].class_ == "B14" and e[0].total_time_ms == 2733000


def test_same_name_gets_same_key():
    assert parse_overall(HTML)[4].codriver.source_ref == "n:carl williamson"


def test_dates_and_times():
    assert parse_event_date("Malcolm Wilson Rally 2024 8/9th March 2024 Stage") == date(2024, 3, 9)
    assert parse_event_date("14th June 2025") == date(2025, 6, 14)
    assert parse_time_ms("1:04:31") == 3871000 and parse_time_ms("") is None


def test_retirements_and_dns():
    r = parse_retirements((Path(__file__).parent / "fixtures" / "tynecomp_retirements.html").read_text())
    assert [e.status for e in r] == ["retired", "retired", "dns", "retired"]
    assert r[1].codriver.nationality == "IE" and r[0].car_number == "4"

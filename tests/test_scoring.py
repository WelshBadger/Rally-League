from scraper import score, scoring as s


def pts(*a):
    return sum(p for _, p in s.score_result(*a))


def test_scales():
    assert [s.scale(n, s.RALLY_TOP) for n in (1, 2, 3, 4, 5, 6, 7, 18, 40)] == [25, 20, 18, 15, 14, 13, 12, 1, 1]
    assert [s.scale(n, s.INTL_RALLY_TOP) for n in (1, 2, 3, 4, 5)] == [50, 35, 25, 24, 23]
    assert [s.scale(n, s.WORLD_CHAMP_TOP) for n in (1, 4, 5)] == [250, 100, 99]
    assert s.scale(None, s.RALLY_TOP) == 0


def test_home_rally_win():
    # start 2 + finish 5 + class win 5 + rally win 25
    assert pts("finished", 1, 1, "GB", "GB") == 37


def test_international_stacks():
    # Irish crew, 2nd overall + 2nd in class on a UK rally: 2+5+3+20+35
    assert pts("finished", 2, 2, "GB", "IE") == 65


def test_blank_nationality_is_home():
    assert pts("finished", 1, 1, "GB", None) == 37


def test_non_finishers():
    assert pts("retired", None, None, "GB", "GB") == 2
    assert pts("dsq", None, None, "GB", "GB") == 2
    assert pts("dns", None, None, "GB", "GB") == 0


def test_small_class_still_counts():
    assert ("class", 5) in s.score_result("finished", 9, 1, "GB", "GB")


def test_championship():
    assert s.score_championship("national", 1, 1) == [("championship_national", 50), ("championship_class", 15)]
    assert s.score_championship("national", 5, None) == [("championship_national", 23)]
    assert s.score_championship("international", 3) == [("championship_international", 50)]


def test_ledger_rows():
    rows = score.ledger_rows([{
        "status": "finished", "overall_pos": 3, "class_pos": 3,
        "entries": {"codriver_id": "c1", "event_id": "e1",
                    "events": {"event_date": "2024-03-09", "country": "GB"},
                    "people": {"nationality": "GB"}}}])
    assert sum(r["points"] for r in rows) == 2 + 5 + 1 + 18
    assert all(r["codriver_id"] == "c1" and r["award_date"] == "2024-03-09" for r in rows)

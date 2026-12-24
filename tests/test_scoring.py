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
    assert sum(r["points"] for r in rows) == 2 + 5 + 1 + 9   # one starter = small event, so 18 is halved
    assert all(r["codriver_id"] == "c1" and r["award_date"] == "2024-03-09" for r in rows)


def _field(n, name, extra_dns=0):
    def row(i, status, pos):
        return {"status": status, "overall_pos": pos, "class_pos": None,
                "entries": {"codriver_id": i, "event_id": "e", "people": {"nationality": "GB"},
                            "events": {"name": name, "event_date": "2024-01-01", "country": "GB"}}}
    return ([row(i, "finished", i + 1) for i in range(n)] +
            [row(100 + i, "dns", None) for i in range(extra_dns)])


def _winner(rows):
    return {r["kind"]: r["points"] for r in rows if r["codriver_id"] == 0}


def test_small_event_halves_position_points_only():
    assert _winner(score.ledger_rows(_field(12, "Mini Challenge"))) == {"start": 2, "finish": 5, "overall_small": 13}


def test_twenty_starters_is_full_points_and_non_starters_do_not_count():
    assert _winner(score.ledger_rows(_field(20, "Stages")))["overall"] == 25
    assert "overall_small" in _winner(score.ledger_rows(_field(19, "Stages", extra_dns=5)))


def test_small_championship_round_keeps_full_points():
    assert _winner(score.ledger_rows(_field(16, "Beatson's Jim Clark Rally (BRC)")))["overall"] == 25


def test_small_last_place_still_scores_one():
    assert ("overall_small", 1) in s.score_result("finished", 40, None, "GB", "GB", small=True)


def test_top_level_names():
    for n in ("Visit Conwy Cambrian Rally 2022 - National", "Visit Conwy Cambrian National Rally 2023",
              "Trackrod Rally Yorkshire 2023", "Severn Valley National Stages Rally - BRC"):
        assert not s.is_small_event(n, 8)
    for n in ("Trackrod Mini Challenge 2023", "Visit Conwy Cambrian Mini Challenge Rally 2023",
              "Visit Conwy Cambrian Rally 2022 - Bowler Defenders"):
        assert s.is_small_event(n, 8)

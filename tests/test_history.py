import json
from datetime import date
from types import SimpleNamespace

import pytest

from golazo.data import history, http
from golazo.errors import GolazoError
from tests.conftest import FIXTURES

TEXT = (FIXTURES / "E0_2627.csv").read_text("utf-8-sig")
HEAD = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR\n"


def test_season_code_and_current_season():
    assert history.season_code(2026) == "2627"
    assert history.season_code(1999) == "9900"
    assert history.current_season(date(2026, 12, 28)) == 2026
    assert history.current_season(date(2027, 3, 1)) == 2026
    assert history.current_season(date(2027, 6, 30)) == 2026
    assert history.current_season(date(2027, 7, 1)) == 2027


@pytest.mark.parametrize("season", [26, 1992, 2100])
def test_a_season_that_is_not_a_four_digit_year_is_an_error(season):
    with pytest.raises(GolazoError, match=f"^season must be the four-digit year it starts in, not {season}$"):
        history.season_code(season)


def test_the_first_and_last_seasons_accepted():
    assert (history.season_code(1993), history.season_code(2099)) == ("9394", "9900")


def test_parse_first_row():
    rows = history.parse_season("eng.1", TEXT, strict=True)
    assert len(rows) == 160
    assert rows[0] == history.MatchRow(
        "eng.1", date(2026, 8, 21), "359", "388", 3, 0, 2, 0, 20, 4, 6, 1, 8, 2, 0, 0, 1.88, 0.2
    )
    assert (rows[-1].date, rows[-1].home, rows[-1].away) == (date(2026, 12, 21), "363", "362")


def test_a_season_without_xg_columns():
    text = (FIXTURES / "E0_2526_head.csv").read_text("utf-8-sig")
    rows = history.parse_season("eng.1", text, strict=False)
    assert len(rows) == 40
    assert (rows[0].home, rows[0].away, rows[0].home_goals, rows[0].away_goals) == ("364", "349", 4, 2)
    assert all(row.home_xg is None and row.away_xg is None for row in rows)


def test_an_unmapped_team_in_an_old_season_keeps_its_file_name():
    rows = history.parse_season("eng.1", HEAD + "E0,15/08/2025,20:00,Burnley,Arsenal,0,1,A\n", strict=False)
    assert (rows[0].home, rows[0].away) == ("csv:Burnley", "359")
    assert rows[0].home_sot is None


def test_an_unmapped_team_in_the_current_season_is_an_error():
    with pytest.raises(GolazoError, match=r"'Burnley' has no mapping; .*python scripts/build_names\.py eng\.1"):
        history.parse_season("eng.1", HEAD + "E0,15/08/2026,20:00,Burnley,Arsenal,0,1,A\n", strict=True)


def test_a_row_with_no_score_is_skipped():
    rows = history.parse_season("eng.1", HEAD + "E0,15/08/2026,20:00,Chelsea,Arsenal,,,\n", strict=True)
    assert rows == []


def test_odds_and_devig():
    odds = history.parse_odds("eng.1", TEXT)
    line = odds[(date(2026, 12, 20), "366", "384")]
    assert line == history.Odds((2.56, 3.07, 2.9), (2.21, 1.63))
    assert history.devig(line.result) == pytest.approx((0.3681, 0.3070, 0.3249), abs=1e-4)
    assert history.devig(line.over25)[0] == pytest.approx(0.4245, abs=1e-4)


def test_load_season_fetches_the_right_file(web):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    assert len(history.load_season("eng.1", 2026, current=True)) == 160
    assert web.calls == ["https://www.football-data.co.uk/mmz4281/2627/E0.csv"]


def test_only_a_past_season_is_cached(web):
    web.add("mmz4281/2526/E0.csv", "E0_2526_head.csv")
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    for _ in range(2):
        history.load_season("eng.1", 2025, current=False)
        history.load_season("eng.1", 2026, current=True)
    assert len(web.calls) == 3


def test_a_page_that_is_not_a_season_file_is_an_error_and_is_not_kept(web):
    web.add("mmz4281/2526/E0.csv", b"<html><body>Not found</body></html>")
    for _ in range(2):
        with pytest.raises(GolazoError, match="eng.1: .*2526/E0.csv is not a season file"):
            history.load_season("eng.1", 2025, current=False)
    assert len(web.calls) == 2


def test_a_two_digit_year_is_read():
    rows = history.parse_season("eng.1", HEAD + "E0,15/08/25,20:00,Chelsea,Arsenal,0,1,A\n", strict=True)
    assert rows[0].date == date(2025, 8, 15)


def test_a_malformed_cell_is_an_error_that_names_the_line():
    with pytest.raises(GolazoError, match="eng.1: season file line 2: .*'x'"):
        history.parse_season("eng.1", HEAD + "E0,15/08/2025,20:00,Chelsea,Arsenal,x,1,A\n", strict=True)


def test_odds_fall_back_to_the_earlier_prices_as_a_set():
    text = (
        "Date,HomeTeam,AwayTeam,FTHG,FTAG,AvgH,AvgD,AvgA,AvgCH,AvgCD,AvgCA,AvgC>2.5,AvgC<2.5\n"
        "15/08/2025,Chelsea,Burnley,0,1,2.0,3.0,4.0,2.1,,4.1,,\n"
    )
    odds = history.parse_odds("eng.1", text)
    assert odds == {
        (date(2025, 8, 15), "363", "csv:Burnley"): history.Odds((2.0, 3.0, 4.0), None, frozenset({"result"}))
    }


def test_load_odds_reads_the_file_and_rejects_a_bad_page(web):
    web.add("mmz4281/2526/E0.csv", b"")
    with pytest.raises(GolazoError, match="eng.1: .*2526/E0.csv is not a season file"):
        history.load_odds("eng.1", 2025, current=False)
    web.add("mmz4281/2526/E0.csv", "E0_2526_head.csv")
    assert len(history.load_odds("eng.1", 2025, current=False)) == 40


@pytest.mark.parametrize(
    ("earlier", "expected"),
    [("1.9,2.0", ((1.9, 2.0), frozenset({"over2.5"}))), (",", (None,)), ("1.9,1.0", (None,))],
)
def test_an_impossible_price_counts_as_missing(earlier, expected):
    text = (
        "Date,HomeTeam,AwayTeam,FTHG,FTAG,AvgCH,AvgCD,AvgCA,AvgC>2.5,AvgC<2.5,Avg>2.5,Avg<2.5\n"
        f"15/08/2025,Chelsea,Arsenal,0,1,2.1,3.1,4.1,0.42,2.83,{earlier}\n"
    )
    odds = history.parse_odds("eng.1", text)
    assert odds == {(date(2025, 8, 15), "363", "359"): history.Odds((2.1, 3.1, 4.1), *expected)}


@pytest.mark.parametrize("page", [b"<html>" + b"x" * 200_000, b"<html>\r<body>\rNot found"])
def test_a_page_the_csv_reader_refuses_is_not_kept(web, page):
    web.add("mmz4281/2526/E0.csv", page)
    for _ in range(2):
        with pytest.raises(GolazoError, match="eng.1: .*2526/E0.csv is not a season file"):
            history.load_season("eng.1", 2025, current=False)
    assert len(web.calls) == 2


def test_a_file_with_bare_carriage_returns_is_read():
    rows = history.parse_season("eng.1", TEXT.replace("\n", "\r"), strict=True)
    assert rows == history.parse_season("eng.1", TEXT, strict=True)


@pytest.mark.parametrize("cell", ["x", "9" * 200_000])
@pytest.mark.parametrize("load", [history.load_season, history.load_odds])
def test_a_bad_line_in_a_fetched_file_names_the_line_and_the_url(web, load, cell):
    row = f"E0,x/08/2025,20:00,Chelsea,Arsenal,{cell},1,A\n"
    web.add("mmz4281/2526/E0.csv", (HEAD + row).encode())
    with pytest.raises(GolazoError, match=r"eng.1: season file line 2: .*2526/E0.csv"):
        load("eng.1", 2025, current=False)


def board_days(web, empty=("21", "22", "23", "24", "25", "26", "28")):
    for day in empty:
        web.add(f"eng.1/scoreboard?dates=202612{day}", b'{"events": []}')


def test_top_up_adds_finished_matches_from_the_last_row_on(web):
    board_days(web)
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    rows = history.parse_season("eng.1", TEXT, strict=True)
    topped = history.top_up("eng.1", rows, date(2026, 12, 28))
    assert len(topped) == 163
    added = topped[-1]
    assert (added.date, added.home, added.away) == (date(2026, 12, 27), "384", "359")
    assert (added.home_goals, added.away_goals, added.ht_home, added.ht_away) == (1, 1, 0, 0)
    assert (added.home_sot, added.away_sot, added.home_corners, added.away_corners) == (1, 7, 1, 9)
    assert added.home_xg is None


def test_top_up_does_not_add_a_match_twice(web):
    board_days(web)
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    rows = history.parse_season("eng.1", TEXT, strict=True)
    once = history.top_up("eng.1", rows, date(2026, 12, 28))
    assert len(history.top_up("eng.1", once[:-1], date(2026, 12, 28))) == 163


def test_top_up_skips_a_postponed_match(web):
    board_days(web)
    board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    board["events"][0]["status"]["type"]["name"] = "STATUS_POSTPONED"
    web.add("eng.1/scoreboard?dates=20261227", json.dumps(board).encode())
    rows = history.parse_season("eng.1", TEXT, strict=True)
    assert len(history.top_up("eng.1", rows, date(2026, 12, 28))) == 162


def test_top_up_from_an_empty_file_starts_in_august(web):
    web.add("eng.1/scoreboard?dates=", b'{"events": []}')
    assert history.top_up("eng.1", [], date(2026, 8, 3)) == []
    assert [url[-8:] for url in web.calls] == ["20260801", "20260802", "20260803"]


def test_top_up_caches_only_days_before_yesterday(web):
    board_days(web)
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    rows = history.parse_season("eng.1", TEXT, strict=True)
    history.top_up("eng.1", rows, date(2026, 12, 28))
    history.top_up("eng.1", rows, date(2026, 12, 28))
    assert len(web.calls) == 8 + 2


def test_top_up_knows_a_match_the_file_dates_a_day_off(web):
    board_days(web, empty=("26", "28"))
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    rows = history.parse_season("eng.1", HEAD + "E0,26/12/2026,20:00,Crystal Palace,Arsenal,1,1,D\n", strict=True)
    topped = history.top_up("eng.1", rows, date(2026, 12, 28))
    assert [(row.home, row.away) for row in topped] == [("384", "359"), ("388", "363"), ("360", "393")]
    assert len(rows) == 1


def test_top_up_adds_a_match_listed_on_two_days_once(web):
    board_days(web, empty=("21", "22", "23", "24", "25", "26"))
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    web.add("eng.1/scoreboard?dates=20261228", "scoreboard_post.json")
    rows = history.parse_season("eng.1", TEXT, strict=True)
    assert len(history.top_up("eng.1", rows, date(2026, 12, 28))) == 163


def test_top_up_counts_half_time_goals_and_reds(web):
    board_days(web)
    board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    chelsea_goal, card = board["events"][0]["competitions"][0]["details"][:2]
    chelsea_goal["clock"]["displayValue"] = "45'+2'"
    card["redCard"] = True
    # A goal missing from the details leaves the half-time score unknown, not lower.
    del board["events"][1]["competitions"][0]["details"][1]
    web.add("eng.1/scoreboard?dates=20261227", json.dumps(board).encode())
    rows = history.parse_season("eng.1", TEXT, strict=True)
    chelsea, united = history.top_up("eng.1", rows, date(2026, 12, 28))[160:162]
    assert (chelsea.ht_home, chelsea.ht_away, chelsea.home_reds, chelsea.away_reds) == (0, 1, 0, 1)
    assert (united.home_goals, united.ht_home, united.ht_away) == (2, None, None)


@pytest.mark.parametrize("load", [history.load_season, history.load_odds])
def test_a_malformed_cached_file_says_which_copy_to_delete(web, load):
    bad, good = (HEAD + f"E0,{day}/08/2025,20:00,Chelsea,Arsenal,0,1,A\n" for day in ("x", "15"))
    web.add("mmz4281/2526/E0.csv", bad.encode())
    web.add("mmz4281/2627/E0.csv", bad.encode())
    with pytest.raises(GolazoError) as err:
        load("eng.1", 2025, current=False)
    kept = http.cache_path(web.calls[0])
    assert str(err.value).endswith(
        f"; the copy kept in the cache is at fault: once the source is corrected, delete {kept} and run again"
    )
    web.add("mmz4281/2526/E0.csv", good.encode())
    with pytest.raises(GolazoError):
        load("eng.1", 2025, current=False)
    kept.unlink()
    assert len(load("eng.1", 2025, current=False)) == 1
    # The current season's file is fetched every time, so there is no copy to delete.
    with pytest.raises(GolazoError) as err:
        load("eng.1", 2026, current=True)
    assert "2627/E0.csv" in str(err.value) and "cache" not in str(err.value)


def refused(monkeypatch, status: int) -> None:
    reply = SimpleNamespace(status_code=status, content=b"")
    monkeypatch.setattr("golazo.data.http.requests.get", lambda *args, **kwargs: reply)


def test_a_season_file_that_is_not_there_is_explained(monkeypatch):
    refused(monkeypatch, 404)
    url = "https://www.football-data.co.uk/mmz4281"
    with pytest.raises(GolazoError) as err:
        history.load_season("eng.1", 2027, current=True)
    assert str(err.value) == (
        f"eng.1: football-data has no file for the season 2027/28 yet ({url}/2728/E0.csv: HTTP 404);"
        " this works again once football-data publishes it"
    )
    with pytest.raises(GolazoError) as err:
        history.load_season("eng.1", 1999, current=False)
    assert str(err.value) == f"eng.1: football-data has no file for the season 1999/00 ({url}/9900/E0.csv: HTTP 404)"


def test_a_refused_season_file_is_named(monkeypatch):
    refused(monkeypatch, 403)
    with pytest.raises(GolazoError, match="^eng.1: season file 2026/27: https://.*: HTTP 403; the site refuses"):
        history.load_season("eng.1", 2026, current=True)


@pytest.mark.parametrize(
    "cell, xg",
    [("nan", None), ("inf", None), ("-inf", None), ("-0.1", None), ("0", 0.0), ("0.00", 0.0), ("1.77", 1.77)],
)
def test_an_impossible_xg_counts_as_missing(cell, xg):
    head = HEAD.rstrip("\n") + ",HxG,AxG\n"
    match = "E0,15/08/2026,20:00,Chelsea,Arsenal,0,1,A,"
    home = history.parse_season("eng.1", f"{head}{match}{cell},0.5\n", strict=True)[0]
    assert (home.home_xg, home.away_xg) == (xg, 0.5)
    away = history.parse_season("eng.1", f"{head}{match}0.5,{cell}\n", strict=True)[0]
    assert (away.home_xg, away.away_xg) == (0.5, xg)


def test_an_xg_that_is_not_a_number_is_an_error():
    text = HEAD.rstrip("\n") + ",HxG,AxG\nE0,15/08/2026,20:00,Chelsea,Arsenal,0,1,A,n/a,0.5\n"
    with pytest.raises(GolazoError, match="season file line 2"):
        history.parse_season("eng.1", text, strict=True)

from datetime import date

import pytest

from golazo.data import history
from golazo.errors import GolazoError
from tests.conftest import FIXTURES

TEXT = (FIXTURES / "E0_2627.csv").read_text("utf-8-sig")
HEAD = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR\n"


def test_season_code_and_current_season():
    assert history.season_code(2026) == "2627"
    assert history.season_code(1999) == "9900"
    assert history.current_season(date(2026, 12, 28)) == 2026
    assert history.current_season(date(2027, 3, 1)) == 2026
    assert history.current_season(date(2027, 7, 1)) == 2027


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
    with pytest.raises(GolazoError, match="Burnley"):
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
    assert odds == {(date(2025, 8, 15), "363", "csv:Burnley"): history.Odds((2.0, 3.0, 4.0), None)}


def test_load_odds_reads_the_file_and_rejects_a_bad_page(web):
    web.add("mmz4281/2526/E0.csv", b"")
    with pytest.raises(GolazoError, match="eng.1: .*2526/E0.csv is not a season file"):
        history.load_odds("eng.1", 2025, current=False)
    web.add("mmz4281/2526/E0.csv", "E0_2526_head.csv")
    assert len(history.load_odds("eng.1", 2025, current=False)) == 40


@pytest.mark.parametrize(
    ("earlier", "expected"), [("1.9,2.0", (1.9, 2.0)), (",", None), ("1.9,1.0", None)]
)
def test_an_impossible_price_counts_as_missing(earlier, expected):
    text = (
        "Date,HomeTeam,AwayTeam,FTHG,FTAG,AvgCH,AvgCD,AvgCA,AvgC>2.5,AvgC<2.5,Avg>2.5,Avg<2.5\n"
        f"15/08/2025,Chelsea,Arsenal,0,1,2.1,3.1,4.1,0.42,2.83,{earlier}\n"
    )
    odds = history.parse_odds("eng.1", text)
    assert odds == {(date(2025, 8, 15), "363", "359"): history.Odds((2.1, 3.1, 4.1), expected)}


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

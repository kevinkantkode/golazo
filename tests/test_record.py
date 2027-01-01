import csv
import io
import json
from datetime import UTC, date, datetime

import pytest

from golazo import cli, price, record
from golazo.data import history, names
from golazo.errors import GolazoError
from tests.conftest import FIXTURES
from tests.factory import write_run

NOW = datetime(2026, 12, 27, 18, 5, tzinfo=UTC)
KEYS = {
    "schema",
    "event_id",
    "league",
    "home",
    "away",
    "kickoff_utc",
    "state",
    "priced_at_utc",
    "minute",
    "home_goals",
    "away_goals",
    "changed",
    "baseline",
    "adjusted",
    "most_likely",
    "rulings",
    "fragile",
    "fit",
}


def priced_run(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    (run / "read.md").write_text("The read.\n")
    return run


def test_record(tmp_path):
    run = priced_run(tmp_path)
    record.record_run(run)
    data = json.loads((run / "record.json").read_text())
    assert set(data) == KEYS
    assert (data["schema"], data["event_id"], data["league"], data["state"]) == (
        1,
        "401878735",
        "eng.1",
        "pre-confirmed",
    )
    assert data["home"] == {"id": "384", "name": "Crystal Palace"}
    assert data["kickoff_utc"] == "2026-12-27T19:00:00+00:00"
    assert data["changed"] is False and data["fragile"] == 1 and data["most_likely"] == "away"
    assert data["adjusted"]["p_away"] == pytest.approx(0.5167, abs=6e-4)
    assert len(data["rulings"]) == 3


def test_record_refuses_to_overwrite(tmp_path):
    run = priced_run(tmp_path)
    record.record_run(run)
    with pytest.raises(GolazoError, match="already recorded; open a new run with golazo open$"):
        record.record_run(run)


@pytest.mark.parametrize("missing", ["priced.json", "priced.md", "read.md"])
def test_record_needs_a_finished_run(tmp_path, capsys, missing):
    run = priced_run(tmp_path)
    (run / missing).unlink()
    assert cli.main(["record", str(run)]) == 1
    assert missing in capsys.readouterr().err
    assert not (run / "record.json").exists()


def test_record_says_how_to_finish_a_price_that_was_cut_off(tmp_path):
    run = priced_run(tmp_path)
    (run / "priced.md").unlink()
    with pytest.raises(GolazoError, match="priced.md is missing, so the prices are not whole; run golazo price first$"):
        record.record_run(run)


def probs(home, draw, away, over, both):
    return dict(p_home=home, p_draw=draw, p_away=away, p_over25=over, p_btts=both, rate_home=1.2, rate_away=1.1)


def a_record(root, name, *, home, away, kickoff, state="pre-confirmed", fragile=1, most_likely="home", **changes):
    folder = root / "runs" / "eng.1" / name / f"180500-{state}"
    folder.mkdir(parents=True)
    data = {
        "schema": 1,
        "event_id": name,
        "league": "eng.1",
        "home": home,
        "away": away,
        "kickoff_utc": kickoff,
        "state": state,
        "priced_at_utc": kickoff,
        "minute": None,
        "home_goals": None,
        "away_goals": None,
        "changed": False,
        "baseline": probs(0.40, 0.30, 0.30, 0.5, 0.5),
        "adjusted": probs(0.35, 0.35, 0.30, 0.6, 0.6),
        "most_likely": most_likely,
        "rulings": [],
        "fragile": fragile,
        "fit": {},
    }
    (folder / "record.json").write_text(json.dumps(data | changes))


@pytest.fixture
def scored(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "sunderland-v-palace",
        home={"id": "366", "name": "Sunderland"},
        away={"id": "384", "name": "Crystal Palace"},
        kickoff="2026-12-20T15:00:00+00:00",
    )
    a_record(
        tmp_path,
        "fulham-v-arsenal",
        home={"id": "370", "name": "Fulham"},
        away={"id": "359", "name": "Arsenal"},
        kickoff="2026-12-30T19:30:00+00:00",
        state="pre-expected",
        fragile=0,
    )
    before = sorted(str(p) for p in tmp_path.rglob("*"))
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert sorted(str(p) for p in tmp_path.rglob("*")) == before
    return report


def rows(report, section):
    body = report.split(section)[1].split("\n\n")[0]
    return [line.split() for line in body.strip().splitlines()[1:]]


def test_score_header(scored):
    assert scored.splitlines()[0] == "SCORE runs=2 scored=1 pending=1"


def test_score_by_state(scored):
    table = rows(scored, "By state\n")
    assert table[0] == ["pre-confirmed", "1", "result", "1.2040", "1.0498", "1.1811"]
    assert table[1] == ["pre-confirmed", "1", "over2.5", "0.6931", "0.5108", "0.8569"]
    assert table[2] == ["pre-confirmed", "1", "btts", "0.6931", "0.5108", "N/A"]


def test_score_wild_card(scored):
    table = rows(scored, "Wild card\n")
    assert table[0] == ["yes", "1", "1.0498", "1.00", "0.65"]
    assert table[1] == ["no", "0", "N/A", "N/A", "N/A"]


def test_score_pending(scored):
    assert rows(scored, "Pending\n") == [["eng.1", "2026-12-30", "Fulham", "v", "Arsenal", "pre-expected", "N/A"]]


def test_score_outside_the_repository(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["score"]) == 1
    shown = capsys.readouterr()
    assert shown == ("", f"{tmp_path}: no runs folder here; go to the golazo repository and try again\n")


def test_score_with_no_runs(tmp_path):
    (tmp_path / "runs").mkdir()
    assert record.score_report(tmp_path, today=date(2026, 12, 28)).splitlines()[0] == "SCORE runs=0 scored=0 pending=0"


def test_live_runs_have_no_market_column(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "sunderland-v-palace",
        home={"id": "366", "name": "Sunderland"},
        away={"id": "384", "name": "Crystal Palace"},
        kickoff="2026-12-20T15:00:00+00:00",
        state="half-time",
    )
    table = rows(record.score_report(tmp_path, today=date(2026, 12, 28)), "By state\n")
    assert table[0] == ["half-time", "1", "result", "1.2040", "1.0498", "N/A"]


def table(report, section):
    return rows(report, f"{section}\n")


SUNDERLAND = {"id": "366", "name": "Sunderland"}
PALACE = {"id": "384", "name": "Crystal Palace"}
ARSENAL = {"id": "359", "name": "Arsenal"}
UNITED = {"id": "360", "name": "Manchester United"}
GAPS = "Largest gaps"


def test_an_away_win_to_nil_under_two_goals(web, tmp_path):
    """Forest 0-1 Arsenal: every outcome is the opposite of the 2-2 draw's or of a home win's."""
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "forest-v-arsenal",
        home={"id": "393", "name": "Nottingham Forest"},
        away=ARSENAL,
        kickoff="2026-10-18T15:30:00+00:00",
        most_likely="away",
        baseline=probs(0.20, 0.25, 0.55, 0.38, 0.42),
        adjusted=probs(0.15, 0.25, 0.60, 0.30, 0.35),
    )
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    # The chances of what happened: 0.55, 0.60 and 0.6307; 0.62, 0.70 and 0.4973; 0.58 and 0.65.
    assert table(report, "By state") == [
        ["pre-confirmed", "1", "result", "0.5978", "0.5108", "0.4610"],
        ["pre-confirmed", "1", "over2.5", "0.4780", "0.3567", "0.6985"],
        ["pre-confirmed", "1", "btts", "0.5447", "0.4308", "N/A"],
    ]
    assert table(report, "Wild card")[0] == ["yes", "1", "0.5108", "0.00", "0.40"]


@pytest.mark.parametrize(
    ("changes", "named"),
    [
        ({"league": "xxx.1"}, "league"),
        ({"state": "paused"}, "state"),
        ({"state": None}, "state"),
        ({"most_likely": "nobody"}, "most_likely"),
        ({"fragile": None}, "fragile"),
        ({"event_id": []}, "event_id"),
        ({"priced_at_utc": None}, "priced_at_utc"),
        ({"kickoff_utc": "soon"}, "kickoff_utc"),
        ({"kickoff_utc": None}, "kickoff_utc"),
        # In UTC this is in the year 0, which has no date.
        ({"kickoff_utc": "0001-01-01T00:00:00+05:00"}, "kickoff_utc"),
        ({"home": {}}, "home.id"),
        ({"away": {"id": "384"}}, "away.name"),
        ({"home": {"id": 366, "name": "Sunderland"}}, "home.id"),
        ({"baseline": {}}, "baseline.p_home"),
        ({"adjusted": None}, "adjusted.p_home"),
        ({"adjusted": probs(0.35, 0.35, 0.30, None, 0.6)}, "adjusted.p_over25"),
        ({"adjusted": probs(0.35, 0.35, 0.30, 0.6, 60.0)}, "adjusted.p_btts"),
    ],
)
def test_a_damaged_record_is_named(tmp_path, changes, named):
    teams = {"home": SUNDERLAND, "away": PALACE, "kickoff": "2026-12-20T15:00:00+00:00"}
    a_record(tmp_path, "whole", **teams)
    a_record(tmp_path, "damaged", **teams)
    path = next((tmp_path / "runs").rglob("damaged/*/record.json"))
    path.write_text(json.dumps(json.loads(path.read_text()) | changes))
    with pytest.raises(GolazoError) as stop:
        record.score_report(tmp_path, today=date(2026, 12, 28))
    assert str(path.parent) in str(stop.value)
    assert "record.json" in str(stop.value) and named in str(stop.value)


def test_a_settled_market_may_sum_to_a_hair_over_one(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "sunderland-v-palace",
        home=SUNDERLAND,
        away=PALACE,
        kickoff="2026-12-20T15:00:00+00:00",
        state="live-80",
        adjusted=probs(0.1, 0.8, 0.1, 1.0000000000000002, 1.0),
    )
    over = table(record.score_report(tmp_path, today=date(2026, 12, 28)), "By state")[1]
    assert over == ["live", "1", "over2.5", "0.6931", "0.0000", "N/A"]


def season_file(home, away, cells):
    """The saved season file with these cells of one match replaced."""
    reader = csv.DictReader(io.StringIO((FIXTURES / "E0_2627.csv").read_text("utf-8-sig")))
    out = io.StringIO()
    writer = csv.DictWriter(out, reader.fieldnames)
    writer.writeheader()
    for row in reader:
        writer.writerow(row | cells if (row["HomeTeam"], row["AwayTeam"]) == (home, away) else row)
    return out.getvalue().encode()


@pytest.fixture
def no_odds(web, tmp_path):
    """Arsenal 3-2 Manchester United on 20 December has a result in the season file and no usable prices."""
    # One set is missing and the other is impossible.
    cells = {"AvgCH": "", "AvgH": "", "AvgC>2.5": "0.42", "Avg>2.5": "0.42"}
    web.add("mmz4281/2627/E0.csv", season_file("Arsenal", "Man United", cells))
    a_record(tmp_path, "arsenal-v-united", home=ARSENAL, away=UNITED, kickoff="2026-12-20T16:30:00+00:00")
    return tmp_path


def test_a_run_without_closing_odds_leaves_the_compared_markets(no_odds):
    a_record(no_odds, "sunderland-v-palace", home=SUNDERLAND, away=PALACE, kickoff="2026-12-20T15:00:00+00:00")
    report = record.score_report(no_odds, today=date(2026, 12, 28))
    assert report.splitlines()[0] == "SCORE runs=2 scored=2 pending=0"
    assert table(report, "By state") == [
        ["pre-confirmed", "1", "result", "1.2040", "1.0498", "1.1811"],
        ["pre-confirmed", "1", "over2.5", "0.6931", "0.5108", "0.8569"],
        ["pre-confirmed", "2", "btts", "0.6931", "0.5108", "N/A"],
    ]
    assert table(report, "No closing odds") == [["pre-confirmed", "1", "result"], ["pre-confirmed", "1", "over2.5"]]
    assert table(report, "Wild card")[0][:2] == ["yes", "2"]


def test_a_state_with_no_closing_odds_at_all(no_odds):
    report = record.score_report(no_odds, today=date(2026, 12, 28))
    assert table(report, "By state")[0] == ["pre-confirmed", "0", "result", "N/A", "N/A", "N/A"]


def test_every_live_minute_is_one_state_after_half_time(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    for state in ("live-63", "live-71", "half-time", "pre-confirmed", "pre-expected"):
        a_record(
            tmp_path,
            "sunderland-v-palace",
            home=SUNDERLAND,
            away=PALACE,
            kickoff="2026-12-20T15:00:00+00:00",
            state=state,
        )
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert [row[:3] for row in table(report, "By state") if row[2] == "btts"] == [
        ["pre-expected", "1", "btts"],
        ["pre-confirmed", "1", "btts"],
        ["half-time", "1", "btts"],
        ["live", "2", "btts"],
    ]
    assert "No closing odds" not in report


def test_a_played_match_is_pending_until_the_season_file_has_it(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(tmp_path, "palace-v-arsenal", home=PALACE, away=ARSENAL, kickoff="2026-12-27T19:00:00+00:00")
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert report.splitlines()[0] == "SCORE runs=1 scored=0 pending=1"
    assert all("football-data" in url for url in web.calls)


def test_a_row_dated_a_day_off_is_the_same_match(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    for name, kickoff in (("near", "2026-12-21T00:30:00+00:00"), ("far", "2026-12-23T15:00:00+00:00")):
        a_record(tmp_path, name, home=SUNDERLAND, away=PALACE, kickoff=kickoff)
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert report.splitlines()[0] == "SCORE runs=2 scored=1 pending=1"
    # Once for the rows and once for the odds, however many runs the season has.
    assert len(web.calls) == 2


def test_an_earlier_season_is_read_from_its_own_file(web, tmp_path):
    web.add("mmz4281/2526/E0.csv", "E0_2526_head.csv")
    a_record(tmp_path, "sunderland-v-palace", home=SUNDERLAND, away=PALACE, kickoff="2026-05-20T15:00:00+00:00")
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert table(report, "Pending") == [
        ["eng.1", "2026-05-20", "Sunderland", "v", "Crystal", "Palace", "pre-confirmed", "222"]
    ]


def test_record_that_cannot_be_written_leaves_nothing(tmp_path, monkeypatch):
    run = priced_run(tmp_path)
    before = sorted(run.iterdir())

    def refuse(self, target):
        raise OSError("disk full")

    monkeypatch.setattr("pathlib.Path.replace", refuse)
    with pytest.raises(GolazoError, match="cannot write record.json: disk full"):
        record.record_run(run)
    assert sorted(run.iterdir()) == before


def test_commands(tmp_path, capsys, monkeypatch):
    run = priced_run(tmp_path)
    assert cli.main(["record", str(run)]) == 0
    assert capsys.readouterr().out == f"{run / 'record.json'}\n"
    (tmp_path / "elsewhere" / "runs").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "elsewhere")
    assert cli.main(["score"]) == 0
    assert capsys.readouterr().out == (
        "SCORE runs=0 scored=0 pending=0\n\n"
        "By state\nstate n market baseline adjusted closing\n\n"
        "Largest gaps\nleague date match score side baseline adjusted closing closer\n\n"
        "Wild card\nfragile n adjusted failed expected\nyes 0 N/A N/A N/A\nno 0 N/A N/A N/A\n\n"
        "Pending\nleague date match state days_since_kickoff\n"
    )


def test_runs_compared_with_earlier_prices_are_counted(web, tmp_path):
    cells = {"AvgCH": "", "AvgH": "2.0", "AvgD": "4.0", "AvgA": "4.0"}
    web.add("mmz4281/2627/E0.csv", season_file("Sunderland", "Crystal Palace", cells))
    for name, home, away in (("one", SUNDERLAND, PALACE), ("two", ARSENAL, UNITED)):
        a_record(tmp_path, name, home=home, away=away, kickoff="2026-12-20T15:00:00+00:00")
    a_record(tmp_path, "three", home=SUNDERLAND, away=PALACE, kickoff="2026-12-20T15:00:00+00:00", state="live-60")
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    before, over, _, live, *_ = report.split("By state\n")[1].splitlines()[1:]
    assert before.startswith("pre-confirmed 2 result ") and before.endswith(" (earlier prices for 1 of 2)")
    # Its own market only, and no closing figure is given in play.
    assert over.startswith("pre-confirmed 2 over2.5 ") and "earlier" not in over
    assert live.startswith("live 1 result ") and live.endswith(" N/A")


def test_every_committed_record_can_still_be_read():
    # golazo score stops at the first record it cannot read, so one change of form would lose the whole report.
    paths = sorted((FIXTURES.parent.parent / "runs").rglob("record.json"))
    assert paths
    for path in paths:
        record._read_record(path)


def test_score_largest_gaps(scored):
    # Sunderland 2-2 Crystal Palace. The draw had 35.0% from us and 30.7% from the market.
    assert table(scored, GAPS) == [
        [
            "eng.1",
            "2026-12-20",
            "Sunderland",
            "v",
            "Crystal",
            "Palace",
            "2-2",
            "Sunderland",
            "40.0",
            "35.0",
            "36.8",
            "ours",
        ]
    ]


def test_the_largest_gap_can_be_the_away_side(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "forest-v-arsenal",
        home={"id": "393", "name": "Nottingham Forest"},
        away=ARSENAL,
        kickoff="2026-10-18T15:30:00+00:00",
        baseline=probs(0.20, 0.25, 0.55, 0.38, 0.42),
        adjusted=probs(0.15, 0.25, 0.60, 0.30, 0.35),
    )
    assert table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS) == [
        [
            "eng.1",
            "2026-10-18",
            "Nottingham",
            "Forest",
            "v",
            "Arsenal",
            "0-1",
            "Arsenal",
            "55.0",
            "60.0",
            "63.1",
            "market",
        ]
    ]


def test_a_match_has_one_gap_from_its_last_run_before_kickoff(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    teams = {"home": SUNDERLAND, "away": PALACE, "kickoff": "2026-12-20T15:00:00+00:00", "event_id": "1"}
    # The folders sort the other way round from the times.
    for name, at, state, home in (
        ("a", "2026-12-20T14:00:00+00:00", "pre-confirmed", 0.50),
        ("b", "2026-12-20T09:00:00+00:00", "pre-expected", 0.60),
        ("c", "2026-12-20T16:00:00+00:00", "live-60", 0.90),
    ):
        chances = probs(home, 0.05, 0.95 - home, 0.5, 0.5)
        a_record(tmp_path, name, **teams, state=state, priced_at_utc=at, baseline=chances, adjusted=chances)
    [row] = table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS)
    assert row[-4:] == ["50.0", "50.0", "36.8", "market"]


def test_equal_chances_are_a_tie(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "sunderland-v-palace",
        home=SUNDERLAND,
        away=PALACE,
        kickoff="2026-12-20T15:00:00+00:00",
        adjusted=probs(0.34, 0.307, 0.353, 0.5, 0.5),
    )
    assert table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS)[0][-1] == "tie"


def test_the_ten_largest_gaps_come_largest_first(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    played = history.load_season("eng.1", 2026, current=True)[:11]
    odds = history.load_odds("eng.1", 2026, current=True)
    for points, row in enumerate(played, start=1):
        home, draw, away = history.devig(odds[row.date, row.home, row.away].result)
        chances = probs(home + points / 100, draw - points / 100, away, 0.5, 0.5)
        teams = [{"id": one, "name": names.by_espn_id("eng.1", one).name} for one in (row.home, row.away)]
        kickoff = f"{row.date}T15:00:00+00:00"
        a_record(
            tmp_path, f"m{points}", home=teams[0], away=teams[1], kickoff=kickoff, baseline=chances, adjusted=chances
        )
    found = table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS)
    gaps = [float(row[-4]) - float(row[-2]) for row in found]
    assert gaps == pytest.approx(list(range(11, 1, -1)), abs=0.11)


def test_a_match_without_closing_odds_has_no_gap(no_odds):
    assert table(record.score_report(no_odds, today=date(2026, 12, 28)), GAPS) == []


def test_a_gap_to_earlier_prices_says_so(web, tmp_path):
    cells = {"AvgCH": "", "AvgH": "2.0", "AvgD": "4.0", "AvgA": "4.0"}
    web.add("mmz4281/2627/E0.csv", season_file("Sunderland", "Crystal Palace", cells))
    a_record(tmp_path, "one", home=SUNDERLAND, away=PALACE, kickoff="2026-12-20T15:00:00+00:00")
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert " Sunderland 40.0 35.0 50.0 ours (earlier prices)\n" in report


def test_the_adjusted_price_counts_for_the_order_and_the_side(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    at = "2026-12-20T15:00:00+00:00"
    even = probs(0.78, 0.12, 0.10, 0.5, 0.5)
    a_record(tmp_path, "one", home=ARSENAL, away=UNITED, kickoff=at, baseline=even, adjusted=even)
    a_record(
        tmp_path,
        "two",
        home=SUNDERLAND,
        away=PALACE,
        kickoff=at,
        state="pre-expected",
        baseline=probs(0.42, 0.30, 0.28, 0.5, 0.5),
        adjusted=probs(0.35, 0.20, 0.45, 0.5, 0.5),
    )
    # The closing odds are 32.5 for Palace and 67.9 for Arsenal: 12.5 points by the adjusted price, and 10.1.
    found = table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS)
    assert [row[-4:-1] for row in found] == [["28.0", "45.0", "32.5"], ["78.0", "78.0", "67.9"]]

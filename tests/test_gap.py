import json

import pytest

from golazo import cli, gap
from tests.factory import write_run

HULL = {"home": {"id": "306", "name": "Hull City"}, "away": {"id": "357", "name": "Leeds United"}}
ROUTE = "eng.1/summary?event=401878735"
NO_ODDS = "GAP N/A: ESPN has no usable odds for this match\n"


def recorded(folder, *, state="pre-confirmed", record=None, baseline=None):
    folder.mkdir()
    run = write_run(folder, state=state, baseline=baseline)
    adjusted = {"p_home": 0.224, "p_draw": 0.259, "p_away": 0.517}
    (run / "record.json").write_text(json.dumps(record or {"adjusted": adjusted}))
    return run


def files(run):
    return {path.name: path.read_bytes() for path in run.iterdir()}


@pytest.mark.parametrize(
    ("market", "ours", "expected"),
    [
        ((0.33, 0.27, 0.40), [(0.21, 0.35, 0.44)], (0, 12.0)),
        ((0.329, 0.271, 0.40), [(0.21, 0.35, 0.44)], (0, 11.9)),
        ((0.20, 0.27, 0.53), [(0.28, 0.27, 0.45), (0.31, 0.28, 0.41)], (2, 12.0)),
        # The draw is not a side.
        ((0.30, 0.40, 0.30), [(0.32, 0.37, 0.31)], (0, 2.0)),
        ((0.40, 0.30, 0.30), [(0.35, 0.30, 0.35)], (0, 5.0)),
    ],
)
def test_the_widest_gap(market, ours, expected):
    assert gap.widest(market, ours) == expected


def test_a_large_gap_warns():
    line = gap.describe(HULL, (0.191, 0.269, 0.540), (0.329, 0.319, 0.352), (0.291, 0.322, 0.387))
    assert line == (
        "GAP WARNING Leeds United: market 54.0%, baseline 35.2% (18.8 points), adjusted 38.7% (15.3 points)"
    )


def test_the_adjusted_price_alone_can_warn():
    line = gap.describe(HULL, (0.20, 0.27, 0.53), (0.28, 0.27, 0.45), (0.31, 0.28, 0.41))
    assert line == ("GAP WARNING Leeds United: market 53.0%, baseline 45.0% (8.0 points), adjusted 41.0% (12.0 points)")


def test_a_small_gap_is_still_a_line():
    line = gap.describe(HULL, (0.329, 0.271, 0.40), (0.21, 0.35, 0.44), None)
    assert line == "GAP Hull City: market 32.9%, baseline 21.0% (11.9 points)"


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (
            "pre-confirmed",
            "GAP WARNING Arsenal: market 64.1%, baseline 55.0% (9.1 points), adjusted 51.7% (12.4 points)\n",
        ),
        ("half-time", "GAP Arsenal: market 64.1%, baseline 55.0% (9.1 points)\n"),
        ("live-60", "GAP Arsenal: market 64.1%, baseline 55.0% (9.1 points)\n"),
    ],
)
def test_the_command_prints_one_line_and_writes_nothing(web, tmp_path, capsys, state, expected):
    web.add(ROUTE, "summary_pre.json")
    run = recorded(tmp_path / "run", state=state)
    before = files(run)
    assert cli.main(["gap", str(run)]) == 0
    assert capsys.readouterr() == (expected, "")
    assert files(run) == before and not (tmp_path / "cache").exists()


def test_a_baseline_without_the_saved_reasons_still_has_a_gap(web, tmp_path, capsys):
    web.add(ROUTE, "summary_pre.json")
    run = recorded(tmp_path / "run")
    path = run / "baseline.json"
    old = json.loads(path.read_text())
    del old["reasons_in_the_rates"]
    path.write_text(json.dumps(old))
    assert cli.main(["gap", str(run)]) == 0
    assert capsys.readouterr().out.startswith("GAP")


def test_no_odds_is_said(web, tmp_path, capsys):
    web.add(ROUTE, "summary_post.json")
    assert cli.main(["gap", str(recorded(tmp_path / "run"))]) == 0
    assert capsys.readouterr() == (NO_ODDS, "")


def test_a_run_that_is_not_recorded_is_refused_before_the_odds_are_fetched(web, tmp_path, capsys):
    run = recorded(tmp_path / "run")
    (run / "record.json").unlink()
    assert cli.main(["gap", str(run)]) == 1
    assert capsys.readouterr() == ("", f"{run}: record.json is missing; run golazo record first\n")
    assert web.calls == []


def test_a_feed_that_cannot_be_read_leaves_the_run(web, tmp_path, capsys):
    web.add(ROUTE, b"<html>")
    run = recorded(tmp_path / "run")
    before = files(run)
    assert cli.main(["gap", str(run)]) == 1
    shown = capsys.readouterr()
    assert shown.out == "" and "not JSON" in shown.err
    assert files(run) == before


@pytest.mark.parametrize(
    "record",
    [
        {"x": 1},
        {"adjusted": None},
        {"adjusted": {"p_home": "0.2", "p_draw": 0, "p_away": 0}},
        {"adjusted": {"p_home": 22.4, "p_draw": 25.9, "p_away": 51.7}},
        {"adjusted": {"p_home": -0.1, "p_draw": 0.5, "p_away": 0.6}},
        {"adjusted": {"p_home": float("nan"), "p_draw": 0.3, "p_away": 0.5}},
        {"adjusted": {"p_home": 10**400, "p_draw": 0.3, "p_away": 0.5}},
    ],
)
def test_a_damaged_record_is_named(web, tmp_path, capsys, record):
    web.add(ROUTE, "summary_pre.json")
    assert cli.main(["gap", str(recorded(tmp_path / "run", record=record))]) == 1
    assert "record.json is not as golazo record writes it" in capsys.readouterr().err


def test_the_baseline_has_the_low_score_correction(web, tmp_path, capsys):
    web.add(ROUTE, "summary_pre.json")
    assert cli.main(["gap", str(recorded(tmp_path / "run", state="half-time", baseline={"rho": -0.14}))]) == 0
    assert capsys.readouterr().out == "GAP Arsenal: market 64.1%, baseline 53.4% (10.7 points)\n"

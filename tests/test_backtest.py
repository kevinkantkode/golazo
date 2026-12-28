import math
from dataclasses import replace
from datetime import date, timedelta

import pytest

from golazo import backtest, cli, model
from golazo.backtest import BacktestLine
from golazo.data.history import MatchRow, Odds
from golazo.errors import GolazoError
from golazo.model import FitSettings
from tests.conftest import FIXTURES

TEAMS = ["a", "b", "c", "d"]


def season(start: date) -> list[MatchRow]:
    rows, day = [], start
    for i, home in enumerate(TEAMS):
        for j, away in enumerate(TEAMS):
            if home != away:
                rows.append(MatchRow("x", day, home, away, (i + 2 * j) % 4, (2 * i + j) % 3,
                                     None, None, None, None, None, None, None, None, None, None, None, None))
                day += timedelta(days=7)
    return rows


EARLIER, SEASON = season(date(2024, 8, 1)), season(date(2025, 8, 1))
ODDS = {(r.date, r.home, r.away): Odds((2.0, 4.0, 4.0), (2.0, 2.0)) for r in SEASON}
SETTINGS = FitSettings(365, 1.0)


def outcome(r):
    return 0 if r.home_goals > r.away_goals else 1 if r.home_goals == r.away_goals else 2


def test_log_loss():
    assert backtest.log_loss((0.5, 0.3, 0.2), 0) == pytest.approx(-math.log(0.5))
    assert backtest.log_loss((0.5, 0.3, 0.2), 2) == pytest.approx(-math.log(0.2))


def test_closing_line_uses_odds_with_the_margin_removed():
    result, over = backtest.run("x", SEASON, EARLIER, ODDS, SETTINGS, model.DEFAULT_PRIOR)
    expected = sum(-math.log((0.5, 0.25, 0.25)[outcome(r)]) for r in SEASON) / len(SEASON)
    assert (result.market, result.n) == ("result", 12)
    assert result.closing == pytest.approx(expected)
    assert (over.market, over.closing) == ("over2.5", pytest.approx(-math.log(0.5)))


def test_base_rates_are_the_season_shares():
    result, _ = backtest.run("x", SEASON, EARLIER, ODDS, SETTINGS, model.DEFAULT_PRIOR)
    shares = [sum(outcome(r) == k for r in SEASON) / len(SEASON) for k in range(3)]
    expected = sum(-math.log(shares[outcome(r)]) for r in SEASON) / len(SEASON)
    assert result.base_rates == pytest.approx(expected)


def test_each_match_day_is_fitted_as_of_that_day(monkeypatch):
    seen = []
    real = model.fit

    def spy(league, rows, as_of, settings, **kwargs):
        seen.append(as_of)
        return real(league, rows, as_of, settings, **kwargs)

    monkeypatch.setattr("golazo.backtest.fit", spy)
    backtest.run("x", SEASON, EARLIER, ODDS, SETTINGS, model.DEFAULT_PRIOR)
    assert seen == sorted({r.date for r in SEASON})


def test_a_match_without_odds_is_left_out():
    fewer = dict(list(ODDS.items())[1:])
    result, over = backtest.run("x", SEASON, EARLIER, fewer, SETTINGS, model.DEFAULT_PRIOR)
    assert (result.n, over.n) == (11, 11)


def test_baseline_is_a_finite_log_loss():
    result, over = backtest.run("x", SEASON, EARLIER, ODDS, SETTINGS, model.DEFAULT_PRIOR)
    assert 0 < result.baseline < 5 and 0 < over.baseline < 5


def test_report_format():
    lines = (BacktestLine("result", 380, 0.9612, 0.9893, 1.0521),
             BacktestLine("over2.5", 380, 0.6712, 0.6855, 0.6921))
    assert backtest.report("eng.1", 2025, FitSettings(365, 0.6), lines) == (
        "BACKTEST eng.1 2025 half_life=365 goal_weight=0.6\n"
        "result   n=380 closing=0.9612 baseline=0.9893 base_rates=1.0521 gap=+2.9%\n"
        "over2.5  n=380 closing=0.6712 baseline=0.6855 base_rates=0.6921 gap=+2.1%\n"
    )


def test_command(monkeypatch, capsys):
    monkeypatch.setattr("golazo.backtest.load_season", lambda league, year, current: {2024: EARLIER, 2025: SEASON}[year])
    monkeypatch.setattr("golazo.backtest.load_odds", lambda league, year, current: ODDS)
    assert cli.main(["backtest", "eng.1", "2025", "--half-life", "200", "--goal-weight", "0.8"]) == 0
    assert capsys.readouterr().out.startswith("BACKTEST eng.1 2025 half_life=200 goal_weight=0.8\nresult   n=12 ")


def test_command_rejects_an_unknown_league(capsys):
    assert cli.main(["backtest", "xyz.1", "2025"]) == 1
    assert "xyz.1" in capsys.readouterr().err


def test_each_market_leaves_out_its_own_missing_odds():
    first, second, third = list(ODDS)[:3]
    no_result, no_over = Odds(None, (2.0, 2.0)), Odds((2.0, 4.0, 4.0), None)
    odds = {**ODDS, first: no_result, second: no_result, third: no_over}
    result, over = backtest.run("x", SEASON, EARLIER, odds, SETTINGS, model.DEFAULT_PRIOR)
    assert (result.n, over.n) == (10, 11)


@pytest.mark.parametrize(("odds", "market"), [
    ({}, "result"),
    ({key: Odds(None, (2.0, 2.0)) for key in ODDS}, "result"),
    ({key: Odds((2.0, 4.0, 4.0), None) for key in ODDS}, "over2.5"),
])
def test_a_market_with_no_closing_odds_at_all_is_an_error(odds, market):
    with pytest.raises(GolazoError, match=f"x: no match has closing odds for {market}"):
        backtest.run("x", SEASON, EARLIER, odds, SETTINGS, model.DEFAULT_PRIOR)


def test_a_match_is_priced_from_earlier_days_only():
    # Match 6 is the only one scored, and match 7 is played on the same day.
    rows = [*SEASON[:7], replace(SEASON[7], date=SEASON[6].date), *SEASON[8:]]
    scored = rows[6]
    # Extra home goals then leave both of its outcomes as they were, so only a refit can move its loss.
    assert (scored.home_goals, scored.away_goals) == (2, 1)
    odds = {(scored.date, scored.home, scored.away): Odds((2.0, 4.0, 4.0), (2.0, 2.0))}

    def baselines(changed: range) -> list[float]:
        season_rows = [replace(r, home_goals=r.home_goals + 6) if i in changed else r for i, r in enumerate(rows)]
        lines = backtest.run("x", season_rows, EARLIER, odds, SETTINGS, model.DEFAULT_PRIOR)
        return [line.baseline for line in lines]

    untouched = baselines(range(0))
    assert baselines(range(6, 7)) == untouched  # the match itself
    assert baselines(range(7, 8)) == untouched  # the same day
    assert baselines(range(8, 12)) == untouched  # later days
    assert all(a != b for a, b in zip(baselines(range(5, 6)), untouched, strict=True))  # the day before


def test_a_promoted_team_starts_from_the_prior(monkeypatch):
    seen = []
    real = model.fit

    def spy(*args, **kwargs):
        seen.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr("golazo.backtest.fit", spy)
    earlier = [r for r in EARLIER if "d" not in (r.home, r.away)]
    backtest.run("x", SEASON, earlier, ODDS, SETTINGS, (0.8, 1.2))
    assert seen == [{"promoted": frozenset({"d"}), "prior": (0.8, 1.2)}] * len(SEASON)


def test_command_uses_the_saved_settings_unless_told_otherwise(monkeypatch, capsys):
    monkeypatch.setattr("golazo.backtest.load_season", lambda league, year, current: {2024: EARLIER, 2025: SEASON}[year])
    monkeypatch.setattr("golazo.backtest.load_odds", lambda league, year, current: ODDS)
    monkeypatch.setattr("golazo.backtest.load_settings", lambda: (FitSettings(300, 0.7), (0.8, 1.2)))
    for options, printed in ([], "half_life=300 goal_weight=0.7"), (["--goal-weight", "0"], "half_life=300 goal_weight=0"):
        assert cli.main(["backtest", "eng.1", "2025", *options]) == 0
        assert capsys.readouterr().out.startswith(f"BACKTEST eng.1 2025 {printed}\n")


def test_command_rejects_a_half_life_of_zero(capsys):
    assert cli.main(["backtest", "eng.1", "2025", "--half-life", "0"]) == 1
    assert capsys.readouterr().err == "half-life must be above 0 days\n"


def test_only_a_completed_season_is_cached(web):
    this_season = (FIXTURES / "E0_2627.csv").read_bytes()
    web.add("mmz4281/2627/E0.csv", this_season)
    web.add("mmz4281/2526/E0.csv", this_season.replace(b"/2026,", b"/2025,"))
    web.add("mmz4281/2425/E0.csv", this_season.replace(b"/2026,", b"/2024,"))

    def fetches(season: int, today: date) -> list[str]:
        web.calls.clear()
        backtest.season_report("eng.1", season, None, None, today=today)
        return [url.split("/")[-2] for url in web.calls]

    in_season, next_season = date(2026, 12, 28), date(2027, 7, 1)
    # Twice a run, because the rows and the odds are loaded separately.
    assert fetches(2026, in_season) == ["2627", "2526", "2627"]
    assert fetches(2026, in_season) == ["2627", "2627"]
    assert fetches(2025, in_season) == ["2425"]
    assert fetches(2025, in_season) == []
    # The half-season file was never kept, so the finished one is fetched, and then kept.
    assert fetches(2026, next_season) == ["2627"]
    assert fetches(2026, next_season) == []


def test_an_earlier_season_still_in_progress_is_not_cached(monkeypatch):
    seen = []

    def load(league, year, current):
        seen.append((year, current))
        return {2024: EARLIER, 2025: SEASON}[year]

    monkeypatch.setattr("golazo.backtest.load_season", load)
    monkeypatch.setattr("golazo.backtest.load_odds", lambda league, year, current: ODDS)
    backtest.season_report("eng.1", 2025, None, None, today=date(2025, 3, 1))
    assert seen == [(2025, True), (2024, True)]


def test_command_rejects_a_two_digit_season(web, capsys):
    # Served, so that without the check the run would succeed and cache the unfinished season.
    this_season = (FIXTURES / "E0_2627.csv").read_bytes()
    web.add("mmz4281/2627/E0.csv", this_season)
    web.add("mmz4281/2526/E0.csv", this_season.replace(b"/2026,", b"/2025,"))
    assert cli.main(["backtest", "eng.1", "26"]) == 1
    assert capsys.readouterr().err == "season must be the four-digit year it starts in, not 26\n"
    assert web.calls == []

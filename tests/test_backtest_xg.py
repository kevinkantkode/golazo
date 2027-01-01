from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date

import pytest

from golazo import backtest, model, shotxg
from golazo.errors import GolazoError
from golazo.model import FitSettings
from scripts import backtest_xg as evidence
from scripts import fit_shot_xg as refit
from scripts.fit_shot_xg import Match, Shot
from tests.test_backtest import EARLIER, SEASON

OCTOBER = date(2025, 10, 1)


def shot(side, kind="shot-blocked", x=88.5, y=50.0):
    return Shot(side, kind, x, y, False, 0.0 if x is None else 1.0)


def match(day, *shots, season=2025, home="1", away="2", score=(1, 0)):
    return Match(day.toordinal(), "eng.1", shots, None, season, home, away, score)


def test_the_figure_of_a_side_is_the_sum_of_its_shots():
    spot = shotxg.shot_value(88.5, 50.0)
    found = match(OCTOBER, shot(0), shot(0, "penalty---saved"), shot(1), shot(1, "shot-off-target", None, None))
    # A shot without a position counts as the average miss.
    assert evidence.figure(found, shotxg.CONSTANTS, 0.07) == pytest.approx((spot + shotxg.PENALTY, spot + 0.07))


@pytest.mark.parametrize("shots", [(), (shot(None),), (shot(0), shot(None))])
def test_a_match_without_usable_shots_has_no_figure(shots):
    assert evidence.figure(match(OCTOBER, *shots), shotxg.CONSTANTS, 0.07) is None


def test_a_side_without_a_shot_has_a_figure_of_zero():
    assert evidence.figure(match(OCTOBER, shot(0)), shotxg.CONSTANTS, 0.07)[1] == 0.0


def test_the_constants_of_a_month_never_see_a_shot_of_that_month_or_later(monkeypatch):
    seen = []

    def fit(rows, start=None):
        seen.append(len(rows))
        return shotxg.CONSTANTS

    monkeypatch.setattr(refit, "fit", fit)
    unplaced = shot(1, "shot-off-target", None, None)
    matches = [
        match(date(2024, 11, 2), shot(0), season=2024, home="3"),
        match(date(2025, 9, 30), shot(0, "goal", 94.0), unplaced),
        match(OCTOBER, shot(0, x=70.0), shot(0, x=70.0), shot(1, x=70.0), home="4"),
        match(date(2025, 11, 1), shot(0, x=70.0), home="5"),
    ]
    found = evidence.figures(matches, OCTOBER.toordinal(), 2025)
    assert seen == [2]
    # A match of the month has a figure all the same: a later day of the month is priced from it.
    assert {key[2] for key in found} >= {"1", "3", "4"}
    # A shot without a position is the average miss before the month: no goal, and no later miss.
    assert found[2025, "eng.1", "1", "2"][1] == pytest.approx(shotxg.shot_value(88.5, 50.0))


def test_only_the_season_and_the_one_before_it_get_figures(monkeypatch):
    monkeypatch.setattr(refit, "fit", lambda rows, start=None: shotxg.CONSTANTS)
    matches = [match(date(year, 9, 1), shot(0), season=year) for year in (2023, 2024, 2025)]
    assert {key[0] for key in evidence.figures(matches, OCTOBER.toordinal(), 2025)} == {2024, 2025}


def test_a_club_under_another_name_is_found_by_its_dates_and_scores():
    rows = [
        replace(SEASON[0], date=date(2025, 9, day), home=home, away=away, home_goals=goals, away_goals=0)
        for day, home, away, goals in ((1, "csv:Gone Down", "359", 3), (8, "384", "csv:Gone Down", 1))
    ]
    matches = [
        match(date(2025, 9, 2), home="77", away="359", score=(3, 0)),  # the feed dates it a day later
        match(date(2025, 9, 1), home="384", away="5", score=(3, 0)),
        match(date(2025, 9, 8), home="384", away="77", score=(1, 0)),
    ]
    assert evidence.club_ids(rows, matches)["csv:Gone Down"] == "77"


def test_a_row_gets_the_figures_of_its_match_or_none():
    rows = [replace(SEASON[0], league="eng.1", home_xg=9.0, away_xg=9.0), replace(SEASON[1], league="eng.1")]
    ids = {rows[0].home: "1", rows[0].away: "2", rows[1].home: "1", rows[1].away: "3"}
    first, second = evidence.with_figures(rows, 2025, ids, {(2025, "eng.1", "1", "2"): (1.4, 0.6)})
    assert (first.home_xg, first.away_xg) == (1.4, 0.6)
    assert (second.home_xg, second.away_xg) == (None, None)


def test_the_losses_are_those_of_the_backtest():
    settings, days = FitSettings(365, 1.0), sorted({r.date for r in SEASON})
    found = evidence.losses(evidence.price("x", [*EARLIER, *SEASON], days, settings, frozenset(), model.DEFAULT_PRIOR))
    odds = {(r.date, r.home, r.away): backtest.Odds((2.0, 4.0, 4.0), (2.0, 2.0)) for r in SEASON}
    lines = backtest.run("x", SEASON, EARLIER, odds, settings, model.DEFAULT_PRIOR).lines
    assert [sum(each) / len(found) for each in zip(*found, strict=True)] == pytest.approx([x.baseline for x in lines])


def test_favourites_are_counted_on_the_sides_the_first_prices_choose():
    won, lost = replace(SEASON[0], home_goals=2, away_goals=0), replace(SEASON[1], home_goals=2, away_goals=0)
    first = [evidence.Priced(won, (0.7, 0.2, 0.1), 0.5), evidence.Priced(lost, (0.1, 0.3, 0.6), 0.5)]
    second = [evidence.Priced(won, (0.5, 0.3, 0.2), 0.5), evidence.Priced(lost, (0.1, 0.2, 0.7), 0.5)]
    # A home side that won and an away side that lost.
    assert evidence.favourites(first, second) == (2, pytest.approx(0.6), 0.5)


def test_a_season_without_any_figure_stops_the_run_and_names_the_fetch(monkeypatch):
    # Stored shots without clubs give no figure, and a run over them would make xG look weaker than it is.
    monkeypatch.setattr(evidence, "SEASONS", range(2025, 2026))
    files = {2024: EARLIER, 2025: SEASON}
    monkeypatch.setattr(evidence, "_load", lambda season: dict.fromkeys(evidence.LEAGUES, files[season]))
    monkeypatch.setattr(evidence, "_shots", list)
    monkeypatch.setattr(evidence, "_month", lambda season, month: {})
    monkeypatch.setattr(evidence, "ProcessPoolExecutor", ThreadPoolExecutor)
    with pytest.raises(GolazoError, match=r"2025/26.*python scripts/fit_shot_xg\.py fetch 2025"):
        evidence.shots_report([0.4])

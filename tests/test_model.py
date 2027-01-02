import json
from dataclasses import fields, replace
from datetime import date, timedelta

import pytest

from golazo import model
from golazo.data import history
from golazo.data.history import MatchRow
from golazo.errors import GolazoError
from golazo.model import FitSettings
from tests.conftest import FIXTURES

ROWS = history.parse_season("eng.1", (FIXTURES / "E0_2627.csv").read_text("utf-8-sig"), strict=True)
AS_OF = date(2026, 12, 22)
NO_DECAY = 1e9


def row(day, home, away, hg, ag, sot=(None, None)):
    return MatchRow(
        "x", day, home, away, hg, ag, None, None, None, None, sot[0], sot[1], None, None, None, None, None, None
    )


def fitted_for(f, team):
    home = sum(f.rates(r.home, r.away)[0] for r in ROWS if r.home == team)
    away = sum(f.rates(r.home, r.away)[1] for r in ROWS if r.away == team)
    return home + away


def fitted_against(f, team):
    home = sum(f.rates(r.home, r.away)[1] for r in ROWS if r.home == team)
    away = sum(f.rates(r.home, r.away)[0] for r in ROWS if r.away == team)
    return home + away


def test_weight_halves_at_the_half_life():
    assert model.weight(0, 365) == 1.0
    assert model.weight(365, 365) == 0.5
    assert model.weight(730, 365) == 0.25


def test_goals_only_fit_reproduces_every_team_total():
    f = model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 1.0))
    assert fitted_for(f, "359") == pytest.approx(28, abs=1e-6)
    assert fitted_against(f, "359") == pytest.approx(14, abs=1e-6)
    assert fitted_for(f, "384") == pytest.approx(22, abs=1e-6)
    assert fitted_against(f, "384") == pytest.approx(38, abs=1e-6)
    assert sum(f.rates(r.home, r.away)[0] for r in ROWS) == pytest.approx(253, abs=1e-6)
    assert sum(f.attack.values()) / len(f.attack) == pytest.approx(1.0)
    assert f.home_advantage > 1.0


def test_shots_on_target_only_fit():
    f = model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 0.0))
    assert f.goals_per_sot == pytest.approx(453 / 1423)
    assert fitted_for(f, "359") == pytest.approx(81 * 453 / 1423, abs=1e-6)


def test_blend():
    f = model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 0.5))
    assert fitted_for(f, "359") == pytest.approx(0.5 * 28 + 0.5 * 81 * 453 / 1423, abs=1e-6)


def test_rows_on_or_after_as_of_are_ignored():
    cut = date(2026, 10, 1)
    whole = model.fit("eng.1", ROWS, cut, FitSettings(365, 1.0))
    early = model.fit("eng.1", [r for r in ROWS if r.date < cut], cut, FitSettings(365, 1.0))
    assert whole.attack == early.attack and whole.home_advantage == early.home_advantage


def test_recent_matches_count_more():
    old, new = date(2025, 1, 1), date(2026, 12, 1)
    rows = [row(old, "a", "b", 0, 0), row(old, "b", "a", 0, 0), row(new, "a", "b", 4, 0), row(new, "b", "a", 0, 4)]
    slow = model.fit("x", rows, date(2026, 12, 2), FitSettings(NO_DECAY, 1.0))
    fast = model.fit("x", rows, date(2026, 12, 2), FitSettings(30, 1.0))
    assert sum(fast.rates("a", "b")) > sum(slow.rates("a", "b"))


def test_a_row_without_shots_on_target_falls_back_to_goals():
    rows = [row(date(2026, 8, 1), "a", "b", 2, 1), row(date(2026, 8, 8), "b", "a", 1, 1)]
    f = model.fit("x", rows, date(2026, 9, 1), FitSettings(NO_DECAY, 0.0))
    assert sum(f.rates(r.home, r.away)[0] + f.rates(r.home, r.away)[1] for r in rows) == pytest.approx(5)


def test_a_promoted_team_with_no_rows_gets_the_prior():
    f = model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 1.0), promoted=frozenset({"new"}), prior=(0.8, 1.2))
    others = [v for k, v in f.defence.items() if k != "new"]
    assert f.attack["new"] == pytest.approx(0.8)
    assert f.defence["new"] == pytest.approx(1.2 * sum(others) / len(others))
    assert all(rate > 0 for rate in f.rates("new", "359"))


def test_promoted_teams_do_not_affect_each_other():
    new, settings = frozenset({"388", "306"}), FitSettings(NO_DECAY, 1.0)
    plain = model.fit("eng.1", ROWS, AS_OF, settings)
    f = model.fit("eng.1", ROWS, AS_OF, settings, promoted=new, prior=(0.8, 1.2))
    settled = [v for k, v in plain.defence.items() if k not in new]
    d = sum(settled) / len(settled)
    for team in new:
        assert f.defence[team] == pytest.approx((16 * plain.defence[team] + 6 * 1.2 * d) / 22, abs=1e-6)


def test_an_unknown_team_is_an_error():
    f = model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 1.0))
    with pytest.raises(GolazoError, match="nobody"):
        f.rates("nobody", "359")


def test_rho_sign_follows_the_low_scores():
    draws = [(0, 0, 1.2, 1.0, 1.0)] * 10 + [(1, 1, 1.2, 1.0, 1.0)] * 10
    ones = [(1, 0, 1.2, 1.0, 1.0)] * 10 + [(0, 1, 1.2, 1.0, 1.0)] * 10
    assert model.fit_rho(draws) < 0
    assert model.fit_rho(ones) > 0
    assert model.fit_rho([(3, 2, 1.2, 1.0, 1.0)] * 5) == 0.0
    assert -0.2 <= model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 1.0)).rho <= 0.2


def test_promoted_prior():
    assert model.promoted_prior([]) == model.DEFAULT_PRIOR
    d = date(2025, 8, 1)
    first = [row(d, "a", "b", 1, 1), row(d, "b", "c", 1, 1), row(d, "c", "a", 1, 1)]
    second = [
        row(d, "a", "b", 2, 1),
        row(d, "b", "a", 1, 2),
        row(d, "a", "n", 4, 0),
        row(d, "n", "a", 0, 3),
        row(d, "b", "n", 3, 1),
        row(d, "n", "b", 1, 2),
    ]
    attack, defence = model.promoted_prior([first, second])
    assert attack < 1.0 < defence


def test_settings_file_loads():
    settings, prior = model.load_settings()
    assert settings.half_life_days > 0 and 0 <= settings.goal_weight <= 1
    attack, defence = prior
    # A promoted team scores less than the rest and concedes more.
    assert 0 < attack < 1 < defence


def test_tau():
    assert model.tau(0, 0, 1.5, 0.8, 0.1) == pytest.approx(1 - 1.5 * 0.8 * 0.1)
    assert model.tau(0, 1, 1.5, 0.8, 0.1) == pytest.approx(1 + 1.5 * 0.1)
    assert model.tau(1, 0, 1.5, 0.8, 0.1) == pytest.approx(1 + 0.8 * 0.1)
    assert model.tau(1, 1, 1.5, 0.8, 0.1) == pytest.approx(1 - 0.1)
    assert model.tau(2, 0, 1.5, 0.8, 0.1) == model.tau(1, 2, 1.5, 0.8, 0.1) == 1.0


def test_a_promoted_teams_attack_moves_with_its_rows():
    settings = FitSettings(NO_DECAY, 1.0)
    plain = model.fit("eng.1", ROWS, AS_OF, settings)
    f = model.fit("eng.1", ROWS, AS_OF, settings, promoted=frozenset({"388"}), prior=(0.8, 1.2))
    assert f.attack["388"] == pytest.approx((16 * plain.attack["388"] + 6 * 0.8) / 22, abs=1e-6)


def test_promoted_prior_is_relative_to_the_settled_teams():
    # Goals are exactly attack x defence, with attack 2, 2, 1 and defence 1, 1, 2 for a, b, n.
    d = date(2025, 8, 1)
    first = [row(d, "a", "b", 1, 1)]
    second = [
        row(d, "a", "b", 2, 2),
        row(d, "b", "a", 2, 2),
        row(d, "a", "n", 4, 1),
        row(d, "n", "a", 1, 4),
        row(d, "b", "n", 4, 1),
        row(d, "n", "b", 1, 4),
    ]
    assert model.promoted_prior([first, second]) == pytest.approx((0.6, 2.0))


def test_nothing_to_fit_is_an_error():
    settings, day = FitSettings(365, 1.0), date(2026, 8, 1)
    with pytest.raises(GolazoError, match="x: no goals before 2026-08-01"):
        model.fit("x", [row(day, "a", "b", 1, 0)], day, settings)
    with pytest.raises(GolazoError, match="x: no goals before 2026-08-02"):
        model.fit("x", [row(day, "a", "b", 0, 0)], date(2026, 8, 2), settings)
    with pytest.raises(GolazoError, match="x: every team is promoted"):
        model.fit("x", [row(day, "a", "b", 1, 0)], date(2026, 8, 2), settings, promoted=frozenset("ab"))


def test_a_fit_that_does_not_settle_is_an_error():
    # Nineteen matches: the strengths run away instead of settling, one defence past 60.
    with pytest.raises(
        GolazoError, match="eng.1: the fit did not settle in 200 rounds before 2026-08-31: too few matches"
    ):
        model.fit("eng.1", ROWS, date(2026, 8, 31), FitSettings(365, 1.0))


def test_missing_settings_file_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setattr("golazo.model.resources.files", lambda package: tmp_path)
    with pytest.raises(
        GolazoError, match="^golazo/fit_settings.json: is missing; correct the file, or restore it with git$"
    ):
        model.load_settings()


@pytest.mark.parametrize("days", [0, -1, float("nan")])
def test_a_half_life_must_be_above_zero(days):
    with pytest.raises(GolazoError, match="^half-life must be above 0 days$"):
        FitSettings(days, 0.6)


@pytest.mark.parametrize("goal_weight", [-0.1, 1.1, float("nan")])
def test_a_goal_weight_must_be_a_share(goal_weight):
    with pytest.raises(GolazoError, match="^goal weight must be between 0 and 1$"):
        FitSettings(365, goal_weight)


WHOLE = {"half_life_days": 240, "goal_weight": 0.6, "xg_weight": 0.3, "promoted_prior": [0.8, 1.2]}


@pytest.mark.parametrize(
    "text, reason",
    [
        ("{", "is not JSON"),
        ("[]", "'half_life_days' must be a number, and is missing"),
        *(
            (json.dumps({k: v for k, v in WHOLE.items() if k != key}), f"'{key}' must be .*, and is missing")
            for key in WHOLE
        ),
        (json.dumps(WHOLE | {"half_life_days": "240"}), "'half_life_days' must be a number, not '240'"),
        (json.dumps(WHOLE | {"goal_weight": None}), "'goal_weight' must be a number, not None"),
        (json.dumps(WHOLE | {"goal_weight": True}), "'goal_weight' must be a number, not True"),
        (json.dumps(WHOLE | {"xg_weight": "0.4"}), "'xg_weight' must be a number, not '0.4'"),
        (
            json.dumps(WHOLE | {"promoted_prior": 0.8}),
            "'promoted_prior' must be a list of two numbers above 0, not 0.8",
        ),
        (json.dumps(WHOLE | {"promoted_prior": [0.8]}), "'promoted_prior' must be a list of two numbers above 0"),
        (json.dumps(WHOLE | {"promoted_prior": [0.8, "1"]}), "'promoted_prior' must be a list of two numbers above 0"),
        (json.dumps(WHOLE | {"promoted_prior": [0.8, 0]}), "'promoted_prior' must be a list of two numbers above 0"),
        (json.dumps(WHOLE | {"promoted_prior": [0.8, float("nan")]}), "'promoted_prior' must be a list of two"),
        (json.dumps(WHOLE | {"half_life_days": 0}), "half-life must be above 0 days"),
    ],
)
def test_a_settings_file_that_cannot_be_used_is_named(monkeypatch, tmp_path, text, reason):
    monkeypatch.setattr("golazo.model.resources.files", lambda package: tmp_path)
    (tmp_path / "fit_settings.json").write_text(text)
    with pytest.raises(GolazoError, match=rf"^golazo/fit_settings\.json: {reason}"):
        model.load_settings()
    (tmp_path / "fit_settings.json").write_text(json.dumps(WHOLE))
    assert model.load_settings() == (FitSettings(240, 0.6, 0.3), (0.8, 1.2))


def test_the_search_for_rho_stops_at_its_bound():
    assert model.fit_rho([(1, 1, 1.2, 1.0, 1.0)]) == -model.RHO_BOUND
    assert model.fit_rho([(1, 0, 1.2, 1.0, 1.0)]) == model.RHO_BOUND == 0.2


def strengths(f):
    return f.attack, f.defence, f.home_advantage, f.rho


def test_xg_takes_its_share_of_the_blend():
    f = model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 0.5, 0.4))
    xg = sum(r.home_xg for r in ROWS if r.home == "359") + sum(r.away_xg for r in ROWS if r.away == "359")
    goals_and_shots = 0.5 * 28 + 0.5 * 81 * 453 / 1423
    assert fitted_for(f, "359") == pytest.approx(0.6 * goals_and_shots + 0.4 * xg, abs=1e-6)


def test_matches_with_and_without_xg_are_fitted_together():
    mixed = [replace(r, home_xg=None, away_xg=None) if i % 2 else r for i, r in enumerate(ROWS)]
    f = model.fit("eng.1", mixed, AS_OF, FitSettings(NO_DECAY, 1.0, 0.4))
    wanted = 0.0
    for r in mixed:
        if "359" in (r.home, r.away):
            goals, xg = (r.home_goals, r.home_xg) if r.home == "359" else (r.away_goals, r.away_xg)
            wanted += goals if xg is None else 0.6 * goals + 0.4 * xg
    assert fitted_for(f, "359") == pytest.approx(wanted, abs=1e-6)


@pytest.mark.parametrize("xg", [(None, None), (1.2, None), (None, 0.7)])
def test_a_match_without_xg_for_both_sides_is_fitted_as_before(xg):
    bare = [replace(r, home_xg=xg[0], away_xg=xg[1]) for r in ROWS]
    before = model.fit("eng.1", bare, AS_OF, FitSettings(365, 0.6))
    assert strengths(model.fit("eng.1", bare, AS_OF, FitSettings(365, 0.6, 0.4))) == strengths(before)


def test_a_weight_of_zero_is_the_fit_without_xg():
    bare = [replace(r, home_xg=None, away_xg=None) for r in ROWS]
    assert strengths(model.fit("eng.1", ROWS, AS_OF, FitSettings(365, 0.6, 0.0))) == strengths(
        model.fit("eng.1", bare, AS_OF, FitSettings(365, 0.6))
    )


def test_an_xg_of_zero_is_an_xg():
    nil = replace(ROWS[0], home_xg=0.0, away_xg=0.0)
    assert model.has_xg(nil) and not model.has_xg(replace(nil, away_xg=None))


def test_an_xg_of_zero_counts_in_the_fit():
    nil = [replace(r, home_xg=0.0) for r in ROWS]
    f = model.fit("eng.1", nil, AS_OF, FitSettings(NO_DECAY, 1.0, 0.4))
    assert sum(f.rates(r.home, r.away)[0] for r in ROWS) == pytest.approx(0.6 * 253, abs=1e-6)


@pytest.mark.parametrize("xg_weight", [-0.1, 1.1, float("nan")])
def test_an_xg_weight_must_be_a_share(xg_weight):
    with pytest.raises(GolazoError, match="^xG weight must be between 0 and 1$"):
        FitSettings(365, 0.6, xg_weight)


def test_only_goals_shots_on_target_xg_the_sides_and_the_date_move_the_strengths():
    first, *rest = ROWS

    def strengths(changed):
        found = model.fit("eng.1", [changed, *rest], AS_OF, FitSettings(240, 0.6, 0.4))
        return found.attack, found.defence, found.home_advantage

    def other(name):
        value = getattr(first, name)
        if name == "league":
            return "ger.1"
        if name == "date":
            return value - timedelta(days=90)
        if name in ("home", "away"):
            return next(r.home for r in ROWS if r.home not in (first.home, first.away))
        return (value or 0) + 3

    moving = {
        field.name
        for field in fields(MatchRow)
        if strengths(replace(first, **{field.name: other(field.name)})) != strengths(first)
    }
    # A new name here needs an entry in the sheet's list of what the rates hold.
    assert moving == {"date", "home", "away"} | {
        f"{side}_{figure}" for side in ("home", "away") for figure in ("goals", "sot", "xg")
    }

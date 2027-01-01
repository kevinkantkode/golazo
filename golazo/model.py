import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from importlib import resources
from statistics import fmean
from typing import Any

from golazo.data.history import MatchRow
from golazo.errors import GolazoError

# ponytail: a guess at how promoted teams compare. The commands use the pair in fit_settings.json, which
# `promoted_prior` computed from past seasons; this one stands in when `promoted_prior` finds no promoted
# team in the seasons it is given, or `fit` is called without a prior. Upgrade: more past seasons.
DEFAULT_PRIOR = (0.85, 1.15)

# ponytail: one typical figure for every league, used only when no row has shots on target.
# Upgrade: carry the league's own ratio over from an earlier season.
FALLBACK_GOALS_PER_SOT = 0.3

# ponytail: the prior counts as six matches in every league and at every half-life, untested.
# Upgrade: choose it with `backtest`, like the half-life.
PRIOR_MATCHES = 6

# ponytail: the search for rho stops here either way, so a league that needs more is held at the bound:
# 20 of the 98 fits of ger.1 2024/25 are, at -0.20, and none of the other nine league seasons of 2024/25
# and 2025/26. `backtest` prints the count. Upgrade: none known. A search twice as wide, over 2019/20
# to 2025/26, took rho to -0.24 at the lowest and was a little worse in every market rho touches.
RHO_BOUND = 0.2

SETTINGS_FILE = "fit_settings.json"

MAX_ROUNDS = 200
TOLERANCE = 1e-10


@dataclass(frozen=True)
class FitSettings:
    half_life_days: float
    goal_weight: float
    xg_weight: float = 0.0

    def __post_init__(self) -> None:
        # Written as "not in range" so that nan, which fails every comparison, is refused too.
        if not self.half_life_days > 0:
            raise GolazoError("half-life must be above 0 days")
        if not 0 <= self.goal_weight <= 1:
            raise GolazoError("goal weight must be between 0 and 1")
        if not 0 <= self.xg_weight <= 1:
            raise GolazoError("xG weight must be between 0 and 1")


@dataclass(frozen=True)
class Fit:
    league: str
    as_of: date
    settings: FitSettings
    attack: dict[str, float]
    defence: dict[str, float]
    home_advantage: float
    rho: float
    goals_per_sot: float

    def rates(self, home: str, away: str) -> tuple[float, float]:
        for team in (home, away):
            if team not in self.attack:
                raise GolazoError(f"no strength for team '{team}'")
        return (
            self.attack[home] * self.defence[away] * self.home_advantage,
            self.attack[away] * self.defence[home],
        )


@dataclass(frozen=True)
class _Game:
    home: str
    away: str
    home_y: float
    away_y: float
    weight: float


def weight(days_ago: float, half_life_days: float) -> float:
    share: float = 0.5 ** (days_ago / half_life_days)
    return share


def has_xg(row: MatchRow) -> bool:
    return row.home_xg is not None and row.away_xg is not None


def fit(
    league: str,
    rows: Sequence[MatchRow],
    as_of: date,
    settings: FitSettings,
    *,
    promoted: frozenset[str] = frozenset(),
    prior: tuple[float, float] = DEFAULT_PRIOR,
) -> Fit:
    kept = [(r, weight((as_of - r.date).days, settings.half_life_days)) for r in rows if r.date < as_of]
    goals_per_sot = _goals_per_sot(kept)

    # ponytail: one xG weight for the five leagues, chosen on shot xG, because the season files have xG
    # from 2026/27 on only. docs/baseline-xg.md has the measurement. Upgrade: choose it again on the
    # files' own xG, with scripts/backtest_xg.py, once two seasons of them have it.
    def observed(goals: int, sot: int | None, xg: float | None) -> float:
        base = goals if sot is None else settings.goal_weight * goals + (1 - settings.goal_weight) * goals_per_sot * sot
        return base if xg is None else (1 - settings.xg_weight) * base + settings.xg_weight * xg

    games = [
        _Game(
            r.home,
            r.away,
            observed(r.home_goals, r.home_sot, r.home_xg if has_xg(r) else None),
            observed(r.away_goals, r.away_sot, r.away_xg if has_xg(r) else None),
            w,
        )
        for r, w in kept
    ]
    # Without a single goal every strength is zero, and the scale between them is undefined.
    if not any(g.weight * (g.home_y + g.away_y) for g in games):
        raise GolazoError(f"{league}: no goals before {as_of} to fit from")

    attack, defence, home_advantage = _strengths(league, as_of, games)
    settled_defence = _settled_defence(league, defence, promoted)
    for team in sorted(promoted):
        # A team with no rows has no strengths yet; its zero weight cancels the 0.0 below.
        played = sum(g.weight for g in games if team in (g.home, g.away))
        total = played + PRIOR_MATCHES
        attack[team] = (played * attack.get(team, 0.0) + PRIOR_MATCHES * prior[0]) / total
        defence[team] = (played * defence.get(team, 0.0) + PRIOR_MATCHES * prior[1] * settled_defence) / total

    strengths = Fit(league, as_of, settings, attack, defence, home_advantage, 0.0, goals_per_sot)
    rho = fit_rho([(r.home_goals, r.away_goals, *strengths.rates(r.home, r.away), w) for r, w in kept])
    return replace(strengths, rho=rho)


def tau(home_goals: int, away_goals: int, home_rate: float, away_rate: float, rho: float) -> float:
    """The Dixon and Coles factor on a score's probability. A negative rho lifts 0-0 and 1-1."""
    match home_goals, away_goals:
        case 0, 0:
            return 1 - home_rate * away_rate * rho
        case 0, 1:
            return 1 + home_rate * rho
        case 1, 0:
            return 1 + away_rate * rho
        case 1, 1:
            return 1 - rho
        case _:
            return 1.0


def fit_rho(samples: Sequence[tuple[int, int, float, float, float]]) -> float:
    def log_likelihood(rho: float) -> float:
        total = 0.0
        for home_goals, away_goals, home_rate, away_rate, w in samples:
            factor = tau(home_goals, away_goals, home_rate, away_rate, rho)
            # ponytail: one impossible match rules out a rho whatever its weight, so an old match with
            # an extreme rate can limit rho for the league. Not seen on real seasons.
            # Upgrade: leave out a match whose weight is negligible.
            if factor <= 0:
                return -math.inf
            total += w * math.log(factor)
        return total

    steps = round(100 * RHO_BOUND)
    # max keeps the first of equals, so a tie goes to the value nearest zero.
    return max(sorted((n / 100 for n in range(-steps, steps + 1)), key=abs), key=log_likelihood)


def promoted_prior(seasons: Sequence[Sequence[MatchRow]]) -> tuple[float, float]:
    attacks: list[float] = []
    defences: list[float] = []
    for before, rows in zip(seasons, seasons[1:], strict=False):
        new = _teams(rows) - _teams(before)
        if not new:
            continue
        as_of = max(r.date for r in rows) + timedelta(days=1)
        season = fit(rows[0].league, rows, as_of, FitSettings(1e9, 1.0))
        settled_defence = _settled_defence(season.league, season.defence, new)
        attacks += [season.attack[team] for team in sorted(new)]
        defences += [season.defence[team] / settled_defence for team in sorted(new)]
    return (fmean(attacks), fmean(defences)) if attacks else DEFAULT_PRIOR


def load_settings() -> tuple[FitSettings, tuple[float, float]]:
    try:
        saved = json.loads((resources.files("golazo") / SETTINGS_FILE).read_text("utf-8"))
    except FileNotFoundError as exc:
        raise _bad_settings("is missing") from exc
    except ValueError as exc:
        raise _bad_settings(f"is not JSON ({exc})") from exc

    def setting(key: str, wanted: str, usable: Callable[[Any], bool]) -> Any:
        if not isinstance(saved, dict) or key not in saved:
            raise _bad_settings(f"'{key}' must be {wanted}, and is missing")
        if not usable(saved[key]):
            raise _bad_settings(f"'{key}' must be {wanted}, not {saved[key]!r}")
        return saved[key]

    half_life_days = setting("half_life_days", "a number", _is_number)
    goal_weight = setting("goal_weight", "a number", _is_number)
    xg_weight = setting("xg_weight", "a number", _is_number)
    attack, defence = setting(
        "promoted_prior",
        "a list of two numbers above 0",
        lambda pair: isinstance(pair, list) and len(pair) == 2 and all(_is_number(one) and one > 0 for one in pair),
    )
    try:
        return FitSettings(half_life_days, goal_weight, xg_weight), (attack, defence)
    except GolazoError as exc:
        raise _bad_settings(str(exc)) from exc


def _bad_settings(reason: str) -> GolazoError:
    return GolazoError(f"golazo/{SETTINGS_FILE}: {reason}; correct the file, or restore it with git")


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _teams(rows: Sequence[MatchRow]) -> frozenset[str]:
    return frozenset(team for r in rows for team in (r.home, r.away))


def _goals_per_sot(kept: Sequence[tuple[MatchRow, float]]) -> float:
    goals = shots = 0.0
    for r, w in kept:
        for side_goals, side_sot in ((r.home_goals, r.home_sot), (r.away_goals, r.away_sot)):
            if side_sot is not None:
                goals += w * side_goals
                shots += w * side_sot
    return goals / shots if shots else FALLBACK_GOALS_PER_SOT


def _settled_defence(league: str, defence: dict[str, float], promoted: frozenset[str]) -> float:
    settled = [value for team, value in defence.items() if team not in promoted]
    if not settled:
        raise GolazoError(f"{league}: every team is promoted, so there is none to compare them with")
    return fmean(settled)


def _strengths(league: str, as_of: date, games: Sequence[_Game]) -> tuple[dict[str, float], dict[str, float], float]:
    """Attack, defence and home advantage at which every team's fitted totals match its observed ones."""
    teams = list(dict.fromkeys(team for g in games for team in (g.home, g.away)))
    scored, conceded = dict.fromkeys(teams, 0.0), dict.fromkeys(teams, 0.0)
    for g in games:
        scored[g.home] += g.weight * g.home_y
        conceded[g.away] += g.weight * g.home_y
        scored[g.away] += g.weight * g.away_y
        conceded[g.home] += g.weight * g.away_y
    home_total = sum(g.weight * g.home_y for g in games)
    away_mean = sum(g.weight * g.away_y for g in games) / sum(g.weight for g in games)

    attack, defence, home_advantage = dict.fromkeys(teams, 1.0), dict.fromkeys(teams, away_mean), 1.0
    for _ in range(MAX_ROUNDS):
        previous = [*attack.values(), *defence.values(), home_advantage]

        faced = dict.fromkeys(teams, 0.0)
        for g in games:
            faced[g.home] += g.weight * defence[g.away] * home_advantage
            faced[g.away] += g.weight * defence[g.home]
        attack = {t: scored[t] / faced[t] if faced[t] else attack[t] for t in teams}

        faced = dict.fromkeys(teams, 0.0)
        for g in games:
            faced[g.away] += g.weight * attack[g.home] * home_advantage
            faced[g.home] += g.weight * attack[g.away]
        defence = {t: conceded[t] / faced[t] if faced[t] else defence[t] for t in teams}

        even = sum(g.weight * attack[g.home] * defence[g.away] for g in games)
        home_advantage = home_total / even if even else home_advantage

        # Doubling every attack and halving every defence gives the same rates, so pin the scale.
        scale = fmean(attack.values())
        attack = {t: value / scale for t, value in attack.items()}
        defence = {t: value * scale for t, value in defence.items()}

        current = [*attack.values(), *defence.values(), home_advantage]
        if max(abs(a - b) for a, b in zip(current, previous, strict=True)) <= TOLERANCE:
            return attack, defence, home_advantage
    raise GolazoError(f"{league}: the fit did not settle in {MAX_ROUNDS} rounds before {as_of}: too few matches")

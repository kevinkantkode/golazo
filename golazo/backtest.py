import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from statistics import fmean

from golazo.data.history import (
    FIRST_ODDS_SEASON,
    FIRST_SEASON,
    MatchRow,
    Odds,
    current_season,
    devig,
    load_odds,
    load_season,
    season_name,
)
from golazo.data.names import LEAGUES
from golazo.errors import GolazoError
from golazo.grid import markets, score_grid
from golazo.model import RHO_BOUND, FitSettings, fit, has_xg, load_settings


@dataclass(frozen=True)
class BacktestLine:
    """earlier counts the matches set against prices from before the close, for want of closing ones."""

    market: str
    n: int
    closing: float
    baseline: float
    base_rates: float
    earlier: int = 0

    @property
    def gap(self) -> float:
        return self.baseline / self.closing - 1


@dataclass(frozen=True)
class Backtest:
    """The result line and the over 2.5 line, the number of fits, and how many had rho at its bound.

    Of the matches the last fit read, xg_rows has how many have xG and how many there are, for the season itself,
    and xg_rows_before the same for the season before it.
    """

    lines: tuple[BacktestLine, BacktestLine]
    fits: int
    at_bound: int
    xg_rows: tuple[int, int]
    xg_rows_before: tuple[int, int]


@dataclass(frozen=True)
class _Forecast:
    closing: tuple[float, ...]
    baseline: tuple[float, ...]
    outcome: int
    earlier: bool


def log_loss(probabilities: Sequence[float], outcome: int) -> float:
    return -math.log(max(probabilities[outcome], 1e-12))


def result_outcome(row: MatchRow) -> int:
    return 0 if row.home_goals > row.away_goals else 1 if row.home_goals == row.away_goals else 2


def over25_outcome(row: MatchRow) -> int:
    return 0 if row.home_goals + row.away_goals >= 3 else 1


def run(
    league: str,
    season_rows: Sequence[MatchRow],
    earlier_rows: Sequence[MatchRow],
    odds: Mapping[tuple[date, str, str], Odds],
    settings: FitSettings,
    prior: tuple[float, float],
) -> Backtest:
    rows = [*earlier_rows, *season_rows]
    known = {team for r in earlier_rows for team in (r.home, r.away)}
    promoted = frozenset(team for r in season_rows for team in (r.home, r.away)) - known
    days: defaultdict[date, list[MatchRow]] = defaultdict(list)
    for r in season_rows:
        days[r.date].append(r)

    result: list[_Forecast] = []
    over: list[_Forecast] = []
    at_bound = 0
    for day in sorted(days):
        # `fit` keeps only rows dated before `day`, so the day's own scores never reach its prices.
        strengths = fit(league, rows, day, settings, promoted=promoted, prior=prior)
        at_bound += abs(strengths.rho) == RHO_BOUND
        for r in days[day]:
            closing = odds.get((r.date, r.home, r.away))
            if closing is None:
                continue
            priced = markets(score_grid(*strengths.rates(r.home, r.away), strengths.rho))
            if closing.result is not None:
                result.append(
                    _Forecast(
                        devig(closing.result),
                        (priced.home, priced.draw, priced.away),
                        result_outcome(r),
                        "result" in closing.earlier,
                    )
                )
            if closing.over25 is not None:
                over.append(
                    _Forecast(
                        devig(closing.over25),
                        (priced.over25, 1 - priced.over25),
                        over25_outcome(r),
                        "over2.5" in closing.earlier,
                    )
                )
    lines = _line(league, "result", result), _line(league, "over2.5", over)
    # `_line` has refused a season without a match day by now.
    last = max(days)

    def with_xg(season: Sequence[MatchRow]) -> tuple[int, int]:
        read = [r for r in season if r.date < last]
        return sum(map(has_xg, read)), len(read)

    # Each season on its own, as on the sheet, or a file that lost its xG would hide behind the season before.
    return Backtest(
        lines,
        fits=len(days),
        at_bound=at_bound,
        xg_rows=with_xg(season_rows),
        xg_rows_before=with_xg(earlier_rows),
    )


def earlier_note(earlier: int, n: int) -> str:
    """Goes after a closing figure, so that prices from before the close do not pass for closing ones."""
    return f" (earlier prices for {earlier} of {n})" if earlier else ""


def report(league: str, season: int, settings: FitSettings, found: Backtest) -> str:
    head = (
        f"BACKTEST {league} {season} half_life={settings.half_life_days:g}"
        f" goal_weight={settings.goal_weight:g} xg_weight={settings.xg_weight:g}\n"
    )
    lines = "".join(
        f"{line.market:<8} n={line.n} closing={line.closing:.4f}{earlier_note(line.earlier, line.n)}"
        f" baseline={line.baseline:.4f} base_rates={line.base_rates:.4f} gap={line.gap:+.1%}\n"
        for line in found.lines
    )
    (xg, rows), (xg_before, before) = found.xg_rows, found.xg_rows_before
    counts = f"fits={found.fits} rho_at_bound={found.at_bound} xg_rows={xg}/{rows} xg_rows_before={xg_before}/{before}"
    return f"{head}{lines}{counts}\n"


def season_report(
    league: str,
    season: int,
    half_life_days: float | None,
    goal_weight: float | None,
    xg_weight: float | None,
    *,
    today: date,
) -> str:
    """Backtest one season. A setting that is None comes from the settings file."""
    if league not in LEAGUES:
        raise GolazoError(f"unknown league '{league}'; use one of {', '.join(LEAGUES)}")
    settings, prior = load_settings()
    if half_life_days is not None:
        settings = replace(settings, half_life_days=half_life_days)
    if goal_weight is not None:
        settings = replace(settings, goal_weight=goal_weight)
    if xg_weight is not None:
        settings = replace(settings, xg_weight=xg_weight)
    if season == FIRST_SEASON:
        raise GolazoError(
            f"season {season} cannot be backtested: the fit needs the season before it, and the files"
            f" start in {season_name(season)}; choose a season from {season_name(FIRST_ODDS_SEASON)} on,"
            " the first with closing odds in its file"
        )
    # A cached file is never fetched again, so a season still in progress must not reach the cache.
    in_progress = current_season(today)
    season_rows = load_season(league, season, current=season >= in_progress)
    earlier_rows = load_season(league, season - 1, current=season - 1 >= in_progress)
    odds = load_odds(league, season, current=season >= in_progress)
    return report(league, season, settings, run(league, season_rows, earlier_rows, odds, settings, prior))


def _line(league: str, market: str, forecasts: Sequence[_Forecast]) -> BacktestLine:
    if not forecasts:
        raise GolazoError(
            f"{league}: no match has closing odds for {market}; the season files have them from"
            f" {season_name(FIRST_ODDS_SEASON)} on, so choose one of those seasons"
        )
    outcomes = [f.outcome for f in forecasts]
    shares = [outcomes.count(k) / len(outcomes) for k in range(len(forecasts[0].closing))]
    return BacktestLine(
        market=market,
        n=len(forecasts),
        closing=fmean(log_loss(f.closing, f.outcome) for f in forecasts),
        baseline=fmean(log_loss(f.baseline, f.outcome) for f in forecasts),
        base_rates=fmean(log_loss(shares, outcome) for outcome in outcomes),
        earlier=sum(f.earlier for f in forecasts),
    )

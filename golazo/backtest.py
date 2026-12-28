import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from statistics import fmean

from golazo.data.history import MatchRow, Odds, current_season, devig, load_odds, load_season
from golazo.data.names import LEAGUES
from golazo.errors import GolazoError
from golazo.grid import markets, score_grid
from golazo.model import FitSettings, fit, load_settings


@dataclass(frozen=True)
class BacktestLine:
    market: str
    n: int
    closing: float
    baseline: float
    base_rates: float

    @property
    def gap(self) -> float:
        return self.baseline / self.closing - 1


@dataclass(frozen=True)
class _Forecast:
    closing: tuple[float, ...]
    baseline: tuple[float, ...]
    outcome: int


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
) -> tuple[BacktestLine, BacktestLine]:
    rows = [*earlier_rows, *season_rows]
    known = {team for r in earlier_rows for team in (r.home, r.away)}
    promoted = frozenset(team for r in season_rows for team in (r.home, r.away)) - known
    days: defaultdict[date, list[MatchRow]] = defaultdict(list)
    for r in season_rows:
        days[r.date].append(r)

    result: list[_Forecast] = []
    over: list[_Forecast] = []
    for day in sorted(days):
        # `fit` keeps only rows dated before `day`, so the day's own scores never reach its prices.
        strengths = fit(league, rows, day, settings, promoted=promoted, prior=prior)
        for r in days[day]:
            closing = odds.get((r.date, r.home, r.away))
            if closing is None:
                continue
            priced = markets(score_grid(*strengths.rates(r.home, r.away), strengths.rho))
            if closing.result is not None:
                result.append(
                    _Forecast(
                        devig(closing.result), (priced.home, priced.draw, priced.away), result_outcome(r)
                    )
                )
            if closing.over25 is not None:
                over.append(
                    _Forecast(
                        devig(closing.over25), (priced.over25, 1 - priced.over25), over25_outcome(r)
                    )
                )
    return _line(league, "result", result), _line(league, "over2.5", over)


def report(league: str, season: int, settings: FitSettings, lines: Sequence[BacktestLine]) -> str:
    head = (
        f"BACKTEST {league} {season}"
        f" half_life={settings.half_life_days:g} goal_weight={settings.goal_weight:g}\n"
    )
    return head + "".join(
        f"{line.market:<8} n={line.n} closing={line.closing:.4f} baseline={line.baseline:.4f}"
        f" base_rates={line.base_rates:.4f} gap={line.gap:+.1%}\n"
        for line in lines
    )


def season_report(
    league: str,
    season: int,
    half_life_days: float | None,
    goal_weight: float | None,
    *,
    today: date | None = None,
) -> str:
    """Backtest one season. A setting that is None comes from the settings file."""
    if league not in LEAGUES:
        raise GolazoError(f"unknown league '{league}'")
    settings, prior = load_settings()
    if half_life_days is not None:
        settings = replace(settings, half_life_days=half_life_days)
    if goal_weight is not None:
        settings = replace(settings, goal_weight=goal_weight)
    # A cached file is never fetched again, so a season still in progress must not reach the cache.
    in_progress = current_season(today or date.today())
    season_rows = load_season(league, season, current=season >= in_progress)
    earlier_rows = load_season(league, season - 1, current=season - 1 >= in_progress)
    odds = load_odds(league, season, current=season >= in_progress)
    return report(league, season, settings, run(league, season_rows, earlier_rows, odds, settings, prior))


def _line(league: str, market: str, forecasts: Sequence[_Forecast]) -> BacktestLine:
    if not forecasts:
        raise GolazoError(f"{league}: no match has closing odds for {market}")
    outcomes = [f.outcome for f in forecasts]
    shares = [outcomes.count(k) / len(outcomes) for k in range(len(forecasts[0].closing))]
    return BacktestLine(
        market=market,
        n=len(forecasts),
        closing=fmean(log_loss(f.closing, f.outcome) for f in forecasts),
        baseline=fmean(log_loss(f.baseline, f.outcome) for f in forecasts),
        base_rates=fmean(log_loss(shares, outcome) for outcome in outcomes),
    )

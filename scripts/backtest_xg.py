"""Back-test xG in the baseline. docs/baseline-xg.md says when, and what was measured.

Usage, from the root of the repository:
       python -m scripts.backtest_xg shots [WEIGHT ...]
       python -m scripts.backtest_xg file SEASON [WEIGHT ...]

Each match day is priced from earlier matches only, and each xG weight, 0.4 when none is given, is set against a
weight of 0 on the same matches. Half-life, goal weight and promoted prior are those of golazo/fit_settings.json.
shots covers 2019/20 to 2025/26, with shot xG rebuilt from the shots in scripts/shots/ in place of the season
files' own. file takes the xG of one season's files as they give it, where SEASON is the year it starts in.
The season files come through golazo's cache. Both commands take about a minute or less.
"""

import functools
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date
from statistics import fmean
from typing import NamedTuple

from golazo import model, shotxg
from golazo.backtest import log_loss, over25_outcome, result_outcome
from golazo.data import history
from golazo.data.history import MatchRow
from golazo.data.names import LEAGUES
from golazo.errors import GolazoError
from golazo.grid import markets, score_grid
from golazo.model import FitSettings
from scripts import fit_shot_xg as refit

# shot xG for home and away, by season, league, home id and away id.
Figures = dict[tuple[int, str, str, str], tuple[float, float]]
# 2018/19 is the first season with the side of each shot, so it is only ever the season before.
SEASONS = range(2019, 2026)
# The rule was fixed before any result was seen: choose on these, and judge once on the others.
GROUPS = (("chosen on", range(2019, 2024)), ("judged on", range(2024, 2026)))
WEIGHT = 0.4
FAVOURITE = 0.6


class Priced(NamedTuple):
    row: MatchRow
    result: tuple[float, float, float]
    over25: float


def figure(match: refit.Match, constants: Sequence[float], miss: float) -> tuple[float, float] | None:
    """shot xG for home and away. A match without shots, or whose shots have no side, has none."""
    if not match.shots or any(shot.side is None for shot in match.shots):
        return None
    sums = list(refit.totals(constants, match))
    # totals leaves out a shot without a position. Nearly every one is a miss, so it counts as the average miss.
    # Not in 2018/19, where 287 of 1,870 such shots were goals. That touches only the prices of 2019/20 with xG
    # in both seasons.
    for shot in match.shots:
        if shot.side is not None and shot.x is None and not shot.kind.startswith("penalty"):
            sums[shot.side] += miss
    return sums[0], sums[1]


def figures(matches: Sequence[refit.Match], first: int, season: int) -> Figures:
    """The figures of a season and the one before, with constants fitted on the shots of the days before first."""
    constants = refit.fit(refit.rows(matches, first, refit.HALF_LIFE), shotxg.CONSTANTS)
    miss = fmean(
        shotxg.shot_value(shot.x, shot.y, header=shot.header, constants=constants)
        for match in matches
        if match.day < first
        for shot in match.shots
        if shot.x is not None and shot.y is not None and not shot.kind.startswith(("goal", "penalty"))
    )
    found: Figures = {}
    for match in matches:
        if match.season in (season, season - 1) and match.home is not None and match.away is not None:
            value = figure(match, constants, miss)
            if value is not None:
                found[match.season, match.league, match.home, match.away] = value
    return found


def club_ids(rows: Sequence[MatchRow], matches: Sequence[refit.Match]) -> dict[str, str]:
    """The ESPN id of each name in one league season: the id that shares the most dates and scores with it."""
    played: defaultdict[tuple[int, tuple[int, int]], list[refit.Match]] = defaultdict(list)
    for match in matches:
        if match.score is not None:
            played[match.day, match.score].append(match)
    shared: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        # The league file and the feed can date a match a day apart.
        for day in range(row.date.toordinal() - 1, row.date.toordinal() + 2):
            for match in played.get((day, (row.home_goals, row.away_goals)), ()):
                if match.home is not None and match.away is not None:
                    shared[row.home][match.home] += 1
                    shared[row.away][match.away] += 1
    return {name: found.most_common(1)[0][0] for name, found in shared.items()}


def with_figures(rows: Sequence[MatchRow], season: int, ids: Mapping[str, str], found: Figures) -> list[MatchRow]:
    """The rows with shot xG in place of the file's own, and none where there is no figure."""
    changed = []
    for row in rows:
        value = found.get((season, row.league, ids.get(row.home, ""), ids.get(row.away, "")))
        home, away = value or (None, None)
        changed.append(replace(row, home_xg=home, away_xg=away))
    return changed


def price(
    league: str,
    rows: Sequence[MatchRow],
    days: Sequence[date],
    settings: FitSettings,
    promoted: frozenset[str],
    prior: tuple[float, float],
) -> list[Priced]:
    """Every row of each day, also one without closing odds, from the rows dated before it."""
    priced = []
    for day in days:
        # `fit` keeps only rows dated before `day`.
        strengths = model.fit(league, rows, day, settings, promoted=promoted, prior=prior)
        for row in rows:
            if row.date == day:
                found = markets(score_grid(*strengths.rates(row.home, row.away), strengths.rho))
                priced.append(Priced(row, (found.home, found.draw, found.away), found.over25))
    return priced


def losses(priced: Sequence[Priced]) -> list[tuple[float, float]]:
    """The log loss of the result and of over 2.5, match by match."""
    return [
        (
            log_loss(each.result, result_outcome(each.row)),
            log_loss((each.over25, 1 - each.over25), over25_outcome(each.row)),
        )
        for each in priced
    ]


def favourites(chosen: Sequence[Priced], priced: Sequence[Priced]) -> tuple[int, float, float]:
    """The sides that `chosen` puts at 60% or more to win: how many, what `priced` says of them, what they won."""
    sides = [
        (other.result[side], result_outcome(other.row) == side)
        for first, other in zip(chosen, priced, strict=True)
        for side in (0, 2)
        if first.result[side] >= FAVOURITE
    ]
    return len(sides), fmean(said for said, _ in sides), fmean(won for _, won in sides)


def change(priced: Sequence[Priced], base: Sequence[Priced]) -> str:
    """The change in log loss against `base`, which holds the same matches in the same order."""
    assert [each.row.date for each in priced] == [each.row.date for each in base]
    new, old = losses(priced), losses(base)
    result, over = (refit.against([each[i] for each in new], [each[i] for each in old]) for i in (0, 1))
    return f"{len(priced):5d} matches  result {result}  over 2.5 {over}"


@functools.cache
def _shots() -> list[refit.Match]:
    """Read once in each worker process, not sent to it with every job."""
    return refit.load(refit.SHOTS, None)


def _month(season: int, month: date) -> Figures:
    return figures(_shots(), month.toordinal(), season)


def _season(
    league: str,
    season: int,
    before: Sequence[MatchRow],
    rows: Sequence[MatchRow],
    matches: Sequence[refit.Match],
    months: Mapping[date, Figures],
    settings: FitSettings,
    prior: tuple[float, float],
    weights: Sequence[float],
) -> tuple[int, list[Priced], dict[tuple[float, bool], list[Priced]]]:
    """One league season: the rows with a figure, the prices at a weight of 0, and those with xG.

    The prices with xG are by weight and by whether the season before has xG too.
    """
    ids_before = club_ids(before, [match for match in matches if match.season == season - 1])
    ids = club_ids(rows, [match for match in matches if match.season == season])
    promoted = _promoted(before, rows)
    days = sorted({row.date for row in rows})
    base = price(league, [*before, *rows], days, replace(settings, xg_weight=0), promoted, prior)
    joined = 0
    priced: dict[tuple[float, bool], list[Priced]] = defaultdict(list)
    for month, found in sorted(months.items()):
        in_month = [day for day in days if day.replace(day=1) == month]
        if not in_month:
            continue
        valued = with_figures(rows, season, ids, found)
        joined += sum(model.has_xg(row) for row in valued if row.date.replace(day=1) == month)
        earlier = {
            True: with_figures(before, season - 1, ids_before, found),
            False: [replace(row, home_xg=None, away_xg=None) for row in before],
        }
        for weight in weights:
            for both, old in earlier.items():
                setting = replace(settings, xg_weight=weight)
                priced[weight, both] += price(league, [*old, *valued], in_month, setting, promoted, prior)
    return joined, base, priced


def _promoted(before: Sequence[MatchRow], rows: Sequence[MatchRow]) -> frozenset[str]:
    return frozenset(team for row in rows for team in (row.home, row.away)) - {
        team for row in before for team in (row.home, row.away)
    }


def _load(season: int) -> dict[str, list[MatchRow]]:
    # A cached file is never fetched again, so a season still in progress must not reach the cache.
    current = season >= history.current_season(date.today())
    return {league: history.load_season(league, season, current=current) for league in LEAGUES}


def shots_report(weights: Sequence[float]) -> None:
    settings, prior = model.load_settings()
    files = {season: _load(season) for season in (SEASONS[0] - 1, *SEASONS)}
    matches = _shots()
    months = {season: sorted({r.date.replace(day=1) for rows in files[season].values() for r in rows}) for season in SEASONS}  # fmt: skip
    with ProcessPoolExecutor() as pool:
        asked = {(season, month): pool.submit(_month, season, month) for season in SEASONS for month in months[season]}
        jobs = {
            (league, season): pool.submit(
                _season,
                league,
                season,
                files[season - 1][league],
                files[season][league],
                [m for m in matches if m.league == league and m.season in (season - 1, season)],
                {month: asked[season, month].result() for month in months[season]},
                settings,
                prior,
                weights,
            )
            for season in SEASONS
            for league in LEAGUES
        }
        done = {key: job.result() for key, job in jobs.items()}

    for season in SEASONS:
        # A figure for some seasons and none for another would print, and make xG look weaker than it is.
        if not any(done[league, season][0] for league in LEAGUES):
            raise GolazoError(
                f"no match of {_name(season)} has a shot xG: its stored shots are missing, or lack the clubs or the"
                f" score; run python scripts/fit_shot_xg.py fetch {season}, then run this again"
            )

    def pooled(seasons: range, key: tuple[float, bool] | None) -> list[Priced]:
        return [
            each
            for (_, season), (_, base, priced) in done.items()
            if season in seasons
            for each in (base if key is None else priced[key])
        ]

    everything = pooled(SEASONS, None)
    joined = sum(count for count, _, _ in done.values())
    print(f"shot xG, {_name(SEASONS[0])} to {_name(SEASONS[-1])}, half-life {settings.half_life_days:g} days,", end="")
    print(f" goal weight {settings.goal_weight:g}. {joined:,} of {len(everything):,} rows priced have a figure.")
    print("Change in log loss against an xG weight of 0, with one standard error. Below zero is better.")
    for weight in weights:
        print(f"\nxG weight {weight:g}")
        for both, known in ((True, "both seasons"), (False, "present season")):
            for group, seasons in GROUPS:
                label = f"{group} {_name(seasons[0])} to {_name(seasons[-1])}, xG in {known}"
                print(f"   {label:52s} {change(pooled(seasons, (weight, both)), pooled(seasons, None))}")
    for weight in weights:
        # The files have xG in one season until August 2027 and in both from then on, and the cost differs.
        for both, known in ((False, "the present season only"), (True, "both seasons")):
            which = f"xG weight {weight:g} in {known}, all seasons"
            _print_favourites(which, everything, pooled(SEASONS, (weight, both)))


def _print_favourites(which: str, without: Sequence[Priced], with_xg: Sequence[Priced]) -> None:
    """The cost to favourites: the same sides with and without xG, and the sides that the fit with xG puts there."""
    print(f"\nSides at {FAVOURITE:.0%} or more to win, {which}")
    for label, chosen, priced in (
        ("put there without xG, priced without xG", without, without),
        ("put there without xG, priced with xG", without, with_xg),
        ("put there with xG", with_xg, with_xg),
    ):
        # Early in a season there may be none.
        if not any(each.result[side] >= FAVOURITE for each in chosen for side in (0, 2)):
            print(f"   {label:40s}     0 sides")
            continue
        n, said, won = favourites(chosen, priced)
        error = math.sqrt(won * (1 - won) / n)
        print(f"   {label:40s} {n:5d} sides  said {said:.1%}  won {won:.1%} (se {error:.1%})")


def file_report(season: int, weights: Sequence[float]) -> None:
    settings, prior = model.load_settings()
    files, earlier = _load(season), _load(season - 1)
    known = {league: sum(map(model.has_xg, rows)) for league, rows in files.items()}
    total = sum(map(len, files.values()))
    if not any(known.values()):
        raise GolazoError(f"no match of {_name(season)} has xG in its season file, so there is nothing to measure")
    with ProcessPoolExecutor() as pool:
        jobs = {
            weight: [
                pool.submit(
                    price,
                    league,
                    [*earlier[league], *files[league]],
                    sorted({row.date for row in files[league]}),
                    replace(settings, xg_weight=weight),
                    _promoted(earlier[league], files[league]),
                    prior,
                )
                for league in LEAGUES
            ]
            for weight in (0.0, *weights)
        }
        priced = {weight: [each for job in found for each in job.result()] for weight, found in jobs.items()}
    # A league whose file gives no xG adds matches that cannot differ, which makes the change look smaller.
    each_league = ", ".join(f"{league} {known[league]} of {len(files[league])}" for league in LEAGUES)
    before = sum(model.has_xg(row) for rows in earlier.values() for row in rows)
    print(f"The season files' own xG, {_name(season)}, half-life {settings.half_life_days:g} days,", end="")
    print(f" goal weight {settings.goal_weight:g}.")
    print(f"{sum(known.values())} of {total} matches priced have xG: {each_league}.")
    print(f"{before} of {sum(map(len, earlier.values()))} matches of the season before have it.")
    print("Change in log loss against an xG weight of 0, with one standard error. Below zero is better.")
    for weight in weights:
        print(f"   xG weight {weight:<4g} {change(priced[weight], priced[0.0])}")
    for weight in weights:
        _print_favourites(f"xG weight {weight:g}", priced[0.0], priced[weight])


def _name(season: int) -> str:
    return history.season_name(season)


def main(args: Sequence[str]) -> None:
    usage = "usage: python -m scripts.backtest_xg shots [WEIGHT ...] | file SEASON [WEIGHT ...]"
    command, rest = (args[0], list(args[1:])) if args else ("", [])
    season = None
    if command == "file" and rest and rest[0].isdecimal():
        season = int(rest.pop(0))
    elif command != "shots":
        sys.exit(usage)
    try:
        weights = list(dict.fromkeys(map(float, rest))) or [WEIGHT]
    except ValueError:
        sys.exit(usage)
    # A weight out of range is refused here, before any file is read.
    for weight in weights:
        FitSettings(1.0, 1.0, weight)
    if season is None:
        shots_report(weights)
    else:
        file_report(season, weights)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except GolazoError as exc:
        sys.exit(str(exc))

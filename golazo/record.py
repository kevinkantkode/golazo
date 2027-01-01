"""Records what a run said, and scores the records against what happened. No run reads the report."""

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from statistics import fmean
from typing import Any

from golazo import rundir
from golazo.backtest import earlier_note, log_loss, over25_outcome, result_outcome
from golazo.data.history import (
    MatchRow,
    Odds,
    current_season,
    devig,
    load_odds,
    load_season,
    same_match,
)
from golazo.data.names import LEAGUES
from golazo.errors import GolazoError
from golazo.gap import widest
from golazo.live import percent
from golazo.rundir import MatchTeam
from golazo.sheet import fmt

MATCH_KEYS = ("event_id", "league", "home", "away", "kickoff_utc", "state")
PRICED_KEYS = (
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
)
STATES = ("pre-expected", "pre-confirmed", "half-time", "live")
RESULTS = ("home", "draw", "away")
MOST_GAPS = 10
CHANCES = ("p_home", "p_draw", "p_away", "p_over25", "p_btts")


@dataclass(frozen=True)
class _Scored:
    """One run's log loss by market. `closing` has no key for a market without closing odds, and
    `earlier` holds the markets for which it is over prices from before the close. `market` is the
    chances of the result in those odds, without the margin."""

    record: Mapping[str, Any]
    row: MatchRow
    market: tuple[float, ...] | None
    result: str
    baseline: Mapping[str, float]
    adjusted: Mapping[str, float]
    closing: Mapping[str, float]
    earlier: frozenset[str]


def record_run(run_dir: Path) -> None:
    if rundir.has_file(run_dir, "record.json"):
        raise GolazoError(f"{run_dir}: already recorded; {rundir.NEW_RUN}")
    match = rundir.read_match(run_dir)
    # As write_pair says: priced.json without priced.md is what a price that was cut off leaves.
    if not rundir.has_file(run_dir, "priced.md"):
        raise GolazoError(f"{run_dir}: priced.md is missing, so the prices are not whole; run golazo price first")
    priced = rundir.read_object(run_dir, "priced.json", PRICED_KEYS)
    if not rundir.has_file(run_dir, "read.md"):
        raise GolazoError(f"{run_dir}: read.md is missing")
    record = {
        "schema": 1,
        **{key: match[key] for key in MATCH_KEYS},
        **{key: priced[key] for key in PRICED_KEYS},
        "changed": bool(priced["changed"]),
    }
    path = run_dir / "record.json"
    partial = path.with_name("record.json.tmp")
    try:
        partial.write_text(json.dumps(record, indent=2) + "\n", "utf-8")
        partial.replace(path)
    except OSError as exc:
        with suppress(OSError):
            partial.unlink()
        raise GolazoError(f"{run_dir}: cannot write record.json: {exc}") from exc


def score_report(root: Path, *, today: date) -> str:
    if not (root / "runs").is_dir():
        raise GolazoError(f"{root}: no runs folder here; go to the golazo repository and try again")
    records = [_read_record(path) for path in sorted((root / "runs").rglob("record.json"))]
    seasons: defaultdict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        seasons[record["league"], current_season(_day(record))].append(record)
    scored: list[_Scored] = []
    pending: list[dict[str, Any]] = []
    for (league, season), members in seasons.items():
        # As in backtest: a season still in progress must not reach the cache.
        current = season >= current_season(today)
        rows = load_season(league, season, current=current)
        odds = load_odds(league, season, current=current)
        for record in members:
            row = _row(rows, record)
            if row is None:
                pending.append(record)
            else:
                scored.append(_score(record, row, odds.get((row.date, row.home, row.away))))

    by_state, without_odds = _by_state(scored)
    sections = [
        ["By state", "state n market baseline adjusted closing", *by_state],
        *([["No closing odds", "state n market", *without_odds]] if without_odds else []),
        ["Largest gaps", "league date match score side baseline adjusted closing closer", *_gaps(scored)],
        ["Wild card", "fragile n adjusted failed expected", *_wild_card(scored)],
        [
            "Pending",
            "league date match state days_since_kickoff",
            *(
                f"{r['league']} {_day(r)} {r['home']['name']} v {r['away']['name']} {r['state']}"
                f" {_days_since_kickoff(r, today)}"
                for r in pending
            ),
        ],
    ]
    head = f"SCORE runs={len(records)} scored={len(scored)} pending={len(pending)}\n"
    return head + "".join("\n" + "\n".join(section) + "\n" for section in sections)


def _read_record(path: Path) -> dict[str, Any]:
    """One record, with everything the report reads from it checked, so that a damaged one is named."""
    record = rundir.read_object(path.parent, path.name, ("schema", *MATCH_KEYS, *PRICED_KEYS))
    for side in ("home", "away"):
        rundir.require_keys(path.parent, path.name, record, side, MatchTeam.__annotations__)
    for column in ("baseline", "adjusted"):
        rundir.require_keys(path.parent, path.name, record, column, CHANCES)
    try:
        _day(record)
    except (TypeError, ValueError, OverflowError) as exc:
        raise GolazoError(f"{path}: kickoff_utc is not usable: {exc}") from exc
    usable = {
        "league": record["league"] in tuple(LEAGUES),
        "state": isinstance(record["state"], str) and _state(record["state"]) in STATES,
        # Text, because the runs of one match are put in order by it.
        "priced_at_utc": isinstance(record["priced_at_utc"], str),
        "most_likely": record["most_likely"] in RESULTS,
        "fragile": isinstance(record["fragile"], int),
    }
    for side in ("home", "away"):
        usable |= {f"{side}.{key}": isinstance(value, str) for key, value in record[side].items()}
    for column in ("baseline", "adjusted"):
        usable |= {f"{column}.{key}": _is_chance(record[column][key]) for key in CHANCES}
    for field, ok in usable.items():
        if not ok:
            raise GolazoError(f"{path}: {field} is not usable")
    return record


def _is_chance(value: object) -> bool:
    # A market settled in play is a sum of grid cells. Before Python 3.12 it can round to a hair over one.
    return isinstance(value, (int, float)) and 0 <= round(value, 9) <= 1


def _day(record: Mapping[str, Any]) -> date:
    return datetime.fromisoformat(record["kickoff_utc"]).astimezone(UTC).date()


def _days_since_kickoff(record: Mapping[str, Any], today: date) -> str:
    days = (today - _day(record)).days
    return fmt(days if days >= 0 else None)


def _row(rows: Sequence[MatchRow], record: Mapping[str, Any]) -> MatchRow | None:
    home, away, day = record["home"]["id"], record["away"]["id"], _day(record)
    return next((row for row in rows if same_match(row, home, away, day)), None)


def _score(record: Mapping[str, Any], row: MatchRow, odds: Odds | None) -> _Scored:
    outcomes = {
        "result": result_outcome(row),
        "over2.5": over25_outcome(row),
        "btts": 0 if row.home_goals and row.away_goals else 1,
    }

    def losses(chances: Mapping[str, Sequence[float]]) -> dict[str, float]:
        return {market: log_loss(each, outcomes[market]) for market, each in chances.items()}

    prices = {"result": odds.result, "over2.5": odds.over25} if odds else {}
    return _Scored(
        record=record,
        row=row,
        market=devig(odds.result) if odds and odds.result else None,
        result=RESULTS[outcomes["result"]],
        baseline=losses(_chances(record["baseline"])),
        adjusted=losses(_chances(record["adjusted"])),
        closing=losses({market: devig(each) for market, each in prices.items() if each}),
        earlier=odds.earlier if odds else frozenset(),
    )


def _chances(column: Mapping[str, float]) -> dict[str, tuple[float, ...]]:
    return {
        "result": (column["p_home"], column["p_draw"], column["p_away"]),
        "over2.5": (column["p_over25"], 1 - column["p_over25"]),
        "btts": (column["p_btts"], 1 - column["p_btts"]),
    }


def _by_state(scored: Sequence[_Scored]) -> tuple[list[str], list[str]]:
    """The table's rows, and a row for each count of runs left out for want of closing odds."""
    rows: list[str] = []
    left_out: list[str] = []
    for state in STATES:
        runs = [run for run in scored if _state(run.record["state"]) == state]
        if not runs:
            continue
        for market in ("result", "over2.5", "btts"):
            # Closing odds describe a match from kickoff, so a later run is not compared with them.
            compared = state.startswith("pre-") and market != "btts"
            # All three columns are over the same runs, or they could not be compared.
            kept = [run for run in runs if market in run.closing] if compared else runs
            baseline = _mean(run.baseline[market] for run in kept)
            adjusted = _mean(run.adjusted[market] for run in kept)
            closing = _mean(run.closing[market] for run in kept) if compared else None
            figures = " ".join(fmt(figure, 4) for figure in (baseline, adjusted, closing))
            before_close = sum(market in run.earlier for run in kept) if compared else 0
            note = earlier_note(before_close, len(kept))
            rows.append(f"{state} {len(kept)} {market} {figures}{note}")
            if len(kept) < len(runs):
                left_out.append(f"{state} {len(runs) - len(kept)} {market}")
    return rows, left_out


def _gaps(scored: Sequence[_Scored]) -> list[str]:
    """The matches where our price was furthest from the closing odds, each from its last run before kickoff."""
    # A live run's prices are for the rest of the match, and the closing odds are not.
    before = [run for run in scored if run.record["state"].startswith("pre-")]
    last = {run.record["event_id"]: run for run in sorted(before, key=lambda run: run.record["priced_at_utc"])}
    found: list[tuple[float, str]] = []
    for run in last.values():
        if run.market is None:
            continue
        record, row = run.record, run.row
        baseline, adjusted = (_chances(record[column])["result"] for column in ("baseline", "adjusted"))
        side, size = widest(run.market, (baseline, adjusted))
        ours, theirs = (float(percent(each[RESULTS.index(run.result)])) for each in (adjusted, run.market))
        closer = "tie" if ours == theirs else "ours" if ours > theirs else "market"
        home, away = record["home"]["name"], record["away"]["name"]
        line = (
            f"{record['league']} {_day(record)} {home} v {away} {row.home_goals}-{row.away_goals}"
            f" {away if side else home} {' '.join(percent(each[side]) for each in (baseline, adjusted, run.market))}"
            f" {closer}{' (earlier prices)' if 'result' in run.earlier else ''}"
        )
        found.append((size, line))
    return [line for _, line in sorted(found, key=lambda gap: gap[0], reverse=True)[:MOST_GAPS]]


def _state(state: str) -> str:
    return "live" if rundir.is_live(state) and state != "half-time" else state


def _wild_card(scored: Sequence[_Scored]) -> list[str]:
    rows = []
    for label, flagged in (("yes", True), ("no", False)):
        runs = [run for run in scored if (run.record["fragile"] > 0) is flagged]
        adjusted = _mean(run.adjusted["result"] for run in runs)
        failed = _mean(float(run.result != run.record["most_likely"]) for run in runs)
        expected = _mean(1 - run.record["adjusted"][f"p_{run.record['most_likely']}"] for run in runs)
        rows.append(f"{label} {len(runs)} {fmt(adjusted, 4)} {fmt(failed)} {fmt(expected)}")
    return rows


def _mean(figures: Iterable[float]) -> float | None:
    found = list(figures)
    return fmean(found) if found else None

"""Prices a run: the baseline moved by the judge's rulings. No other module gives the owner a probability."""

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from golazo import formats, live, rulings, rundir
from golazo.errors import GolazoError
from golazo.grid import Markets, markets, score_grid
from golazo.live import GOALS_LEFT, LiveState, percent
from golazo.remainder import (
    Branch,
    goals_left,
    live_branches,
    next_goal,
    pre_match_branches,
    remainder,
)
from golazo.sheet import REASONS, fmt, table_lines

# ponytail: one share of a side's goals for its starters, and the same minutes for each of them;
# the rest is for substitutes and own goals. Upgrade: each player's expected minutes.
STARTERS_CARRY = 0.85
# ponytail: one share for the players on the pitch, whatever the minute. Upgrade: a share that
# grows as the substitutions run out.
ON_PITCH_CARRY = 0.9
FULL_MATCH = "full-match goal rate, sendings-off not counted"


# ponytail: goals follow a Poisson count. In play the low-score correction bends that a little: a
# player with two fifths of his side's goals can be out by about a point, up to 1.3 for a strong side
# that trails. Upgrade: sum 1 - (1 - his share) ** goals over the grid of the goals still to come.
def scorers(
    players: Sequence[Mapping[str, Any]], on_pitch: Sequence[str], team_rate: float, carried: float
) -> list[tuple[str, float]]:
    figures = [
        (player["name"], player["figure"])
        for player in players
        if player["id"] in on_pitch and player["figure"] is not None
    ]
    total = sum(figure for _, figure in figures)
    likeliest = sorted(figures, key=lambda item: item[1], reverse=True)[:3]
    return [(name, 1 - math.exp(-team_rate * carried * figure / total)) for name, figure in likeliest if figure > 0]


@dataclass(frozen=True)
class _Moment:
    """What is priced: the match from kickoff, or the rest of it. The rates are the goals still expected."""

    before: Markets
    after: Markets
    rates: tuple[float, float]
    adjusted_rates: tuple[float, float]
    branches: Sequence[Branch]
    players: Mapping[str, Sequence[Mapping[str, Any]]]
    on_pitch: Mapping[str, Sequence[str] | None]
    live: LiveState | None = None
    changed: Sequence[str] = ()
    note: Sequence[str] = ()
    next_goal: tuple[float, float, float] | None = None


def _at_kickoff(
    state: str,
    baseline: Mapping[str, Any],
    rates: tuple[float, float],
    adjusted_rates: tuple[float, float],
) -> _Moment:
    return _Moment(
        before=markets(score_grid(*rates, baseline["rho"])),
        after=markets(score_grid(*adjusted_rates, baseline["rho"])),
        rates=rates,
        adjusted_rates=adjusted_rates,
        branches=pre_match_branches(*adjusted_rates, rho=baseline["rho"], timing=baseline["timing"]),
        players=baseline["players"],
        # A team sheet that came out after the run was opened does not change what the run is.
        on_pitch=baseline["eleven"] if state == "pre-confirmed" else {"home": None, "away": None},
    )


def _in_play(
    match: Mapping[str, Any],
    earlier: Mapping[str, Any],
    baseline: Mapping[str, Any],
    rates: tuple[float, float],
    adjusted_rates: tuple[float, float],
) -> _Moment:
    fetched, state = live.read_live(match)
    sides = {"home": fetched.home, "away": fetched.away}
    here = live.here(baseline, state.minute, state.reds)
    rho, score = baseline["rho"], (state.home_goals, state.away_goals)
    before = remainder(*rates, rho=rho, score=score, **here)
    after = remainder(*adjusted_rates, rho=rho, score=score, **here)
    return _Moment(
        before=markets(before),
        after=markets(after),
        rates=goals_left(before, score),
        adjusted_rates=goals_left(after, score),
        branches=live_branches(*adjusted_rates, rho=rho, score=score, **here),
        # The match sheet names a player the baseline has never heard of. The baseline comes last,
        # so its entry, with the figure, is the one that counts.
        players={
            venue: [
                *({"id": p.athlete_id, "name": p.name, "figure": None} for p in side.players),
                *baseline["players"][venue],
            ]
            for venue, side in sides.items()
        },
        on_pitch=state.on_pitch,
        live=state,
        changed=live.changes(earlier, state, {s.team_id: s.name for s in sides.values()}),
        note=live.added_time_note(fetched, state),
        next_goal=next_goal(*adjusted_rates, rho=rho, score=score, **here),
    )


def price_run(run_dir: Path, *, now: datetime) -> None:
    match = rundir.read_match(run_dir)
    if rundir.has_file(run_dir, "priced.md"):
        raise GolazoError(f"{run_dir}: already priced; {rundir.NEW_RUN}")
    state = match["state"]
    is_live = rundir.is_live(state)
    baseline = rundir.read_baseline(run_dir, match["event_id"])
    earlier = live.read_state(run_dir, match) if is_live else {}
    applied = rulings.load(run_dir, live=is_live)
    fragile, warnings = _fragile(run_dir, match, baseline)

    rates = (baseline["rates"]["home"], baseline["rates"]["away"])
    adjusted_rates = rulings.adjusted_rates(*rates, applied)
    moment = (
        _in_play(match, earlier, baseline, rates, adjusted_rates)
        if is_live
        else _at_kickoff(state, baseline, rates, adjusted_rates)
    )
    before, after, at = moment.before, moment.after, moment.live
    unrated = {venue: _unrated(moment.players[venue], ids or ()) for venue, ids in moment.on_pitch.items()}
    corners = _corners(match, baseline["corners"])

    priced_at = now.isoformat(timespec="seconds")
    result = " ".join(map(percent, (after.home, after.draw, after.away)))
    sections = {
        "Rates": [
            *_rates(match, GOALS_LEFT, moment.rates, moment.adjusted_rates),
            "",
            *_rates(match, FULL_MATCH, rates, adjusted_rates),
            *(["", *moment.note] if moment.note else []),
        ]
        if at
        else _rates(match, "goal rate", rates, adjusted_rates),
        "Markets": _markets(before, after),
        **({"Next goal": [live.next_goal_line(moment.next_goal)]} if moment.next_goal else {}),
        "Scorers": _scorers(match, moment, unrated),
        **({"Corners": corners} if corners else {}),
        "Branches": _branches(moment.branches),
        "Rulings": _lines(run_dir / "rulings.md", "RULING ") or ["none"],
        "Fragile": fragile or ["none"],
        "Fit": [
            f"half-life in days: {fmt(baseline['fit']['half_life_days'])}",
            f"goal weight: {fmt(baseline['fit']['goal_weight'])}",
            f"xG weight: {fmt(baseline['fit']['xg_weight'])}",
            f"version: {baseline['fit']['version']}",
        ],
    }
    kickoff = datetime.fromisoformat(match["kickoff_utc"])
    late = not is_live and now > kickoff
    where = f" minute {at.minute} score {at.home_goals}-{at.away_goals}" if at else ""
    lines = [
        f"PRICED {match['event_id']} {state} {result}",
        f"PRICED_AT {priced_at}{where}",
        *(
            [
                f"PRICED_LATE the kickoff time, {kickoff.astimezone(UTC):%Y-%m-%d %H:%M} UTC, has passed:"
                " these are prices from before kickoff"
            ]
            if late
            else []
        ),
        *(f"CHANGED {change}" for change in moment.changed),
    ]
    for heading, body in sections.items():
        lines += ["", f"## {heading}", "", *body]

    priced = {
        "event_id": match["event_id"],
        "state": state,
        "priced_at_utc": priced_at,
        "minute": at.minute if at else None,
        "home_goals": at.home_goals if at else None,
        "away_goals": at.away_goals if at else None,
        "changed": moment.changed,
        # In a live run these rates are the goals still expected, and the minute above says from when.
        "baseline": _column(before, moment.rates),
        "adjusted": _column(after, moment.adjusted_rates),
        "most_likely": before.most_likely,
        "unrated": unrated,
        "rulings": [
            {
                "verdict": ruling.verdict,
                "target": ruling.target,
                "size": ruling.size,
                "kind": ruling.kind,
                "reason": ruling.reason,
                "case": f"{ruling.case}#{ruling.index}",
            }
            for ruling in applied.rulings
        ],
        "fragile": warnings,
        "fit": baseline["fit"],
    }
    # priced.md goes last: it is what marks a run as priced.
    rundir.write_pair(
        run_dir,
        "the prices",
        ("priced.json", json.dumps(priced, indent=2) + "\n"),
        ("priced.md", "\n".join(lines) + "\n"),
    )


def _lines(path: Path, start: str) -> list[str]:
    """The machine lines of a file that has already been parsed, as they were written."""
    return [line for _, line in formats.read_lines(path) if line.startswith(start)]


def _fragile(run_dir: Path, match: Mapping[str, Any], baseline: Mapping[str, Any]) -> tuple[list[str], int]:
    """The warnings as the worker wrote them, each with what the baseline allows for, and their number."""
    if (held := baseline["reasons_in_the_rates"]) is None:
        raise GolazoError(
            f"{run_dir}: baseline.json does not say which reasons the goal rates hold,"
            f" so an older golazo wrote it; {rundir.NEW_RUN}"
        )
    if not rundir.has_file(run_dir, "wildcard.md"):
        raise GolazoError(f"{run_dir}: wildcard.md is missing")
    path = run_dir / "wildcard.md"
    wildcard = formats.parse_wildcard(path)
    # As in rulings.load: price can run without a clean check.
    if faults := formats.first_line_faults(path.name, wildcard, match["event_id"]):
        raise GolazoError("\n".join(faults))
    if fault := formats.target_fault(run_dir, match, wildcard.against):
        raise GolazoError(fault)
    lines = [formats.REASON_NOTE] if wildcard.fragile else []
    for written, warning in zip(_lines(path, "FRAGILE "), wildcard.fragile, strict=True):
        lines += [written, *_allowed_for(warning, held)]
    return lines, len(wildcard.fragile)


def _allowed_for(warning: formats.Fragile, held: Sequence[str]) -> list[str]:
    ticked = set(warning.reasons)
    # Added here and not by the parser, so that Fragile.reasons stays what the worker ticked.
    if formats.goals_beside_xg(warning.number):
        ticked.add("goals-vs-xg")
    held_start, not_held_start, unchecked_start = formats.REASON_STARTS
    lines = []
    for start, in_baseline in ((held_start, True), (not_held_start, False)):
        if named := [name for code, name in REASONS.items() if code in ticked and (code in held) is in_baseline]:
            lines.append(f"- {start}{', '.join(named)}")
    if warning.other:
        lines.append(f"- {unchecked_start}{warning.other}")
    return lines


def _rates(
    match: Mapping[str, Any],
    heading: str,
    baseline: tuple[float, float],
    adjusted: tuple[float, float],
) -> list[str]:
    return table_lines(
        (heading, "baseline", "adjusted"),
        [
            (f"{venue}: {match[venue]['name']}", fmt(before, 4), fmt(after, 4))
            for venue, before, after in zip(("home", "away"), baseline, adjusted, strict=True)
        ],
    )


def _markets(before: Markets, after: Markets) -> list[str]:
    chances = (
        ("Home win", before.home, after.home),
        ("Draw", before.draw, after.draw),
        ("Away win", before.away, after.away),
        ("Home by 2+", before.home_by_2, after.home_by_2),
        ("Home by 1", before.home_by_1, after.home_by_1),
        ("Away by 1", before.away_by_1, after.away_by_1),
        ("Away by 2+", before.away_by_2, after.away_by_2),
        ("Over 1.5", before.over15, after.over15),
        ("Over 2.5", before.over25, after.over25),
        ("Over 3.5", before.over35, after.over35),
        ("Both teams to score", before.btts, after.btts),
        ("Most likely result fails", before.fails, after.fails),
    )
    scores = (
        ", ".join(f"{score} {percent(chance)}" for score, chance in column.top_scores) for column in (before, after)
    )
    return table_lines(
        ("market, %", "baseline", "adjusted"),
        [
            *((name, percent(baseline), percent(adjusted)) for name, baseline, adjusted in chances),
            ("Likeliest scores", *scores),
        ],
    )


def _unrated(players: Sequence[Mapping[str, Any]], eleven: Sequence[str]) -> list[str]:
    """The players `scorers` leaves out. One who is not among the players has no name here."""
    known = {player["id"]: player for player in players}
    return [
        known[one]["name"] if one in known else f"{fmt(None)} (ESPN id {one})"
        for one in eleven
        if one not in known or known[one]["figure"] is None
    ]


def _scorers(
    match: Mapping[str, Any],
    moment: _Moment,
    unrated: Mapping[str, Sequence[str]],
) -> list[str]:
    wait = "wait for the team sheets"
    if not any(moment.on_pitch.values()):
        return [wait]
    heading, carried, rated = (
        ("chance to score from here, %", ON_PITCH_CARRY, "players on the pitch")
        if moment.live
        else ("chance to score in the match, %", STARTERS_CARRY, "starters")
    )
    lines = [heading]
    for venue, rate in zip(("home", "away"), moment.adjusted_rates, strict=True):
        eleven = moment.on_pitch[venue]
        lines += [f"{venue}: {match[venue]['name']}"]
        if eleven is None:
            lines += [wait]
            continue
        likeliest = scorers(moment.players[venue], eleven, rate, carried)
        lines += [f"{name} {percent(chance)}" for name, chance in likeliest] or [fmt(None)]
        if unrated[venue]:
            lines += [
                f"not rated (no minutes in the window): {', '.join(unrated[venue])};"
                f" the chances above share the goals among the rated {rated} only"
            ]
    return lines


def _corners(match: Mapping[str, Any], corners: Mapping[str, Any]) -> list[str]:
    if not any(side["flag"] for side in corners.values()):
        return []
    return table_lines(
        ("corners per match", "won", "rank, 1 wins the most", "conceded", "rank, 1 concedes the most"),
        [
            (
                f"{venue}: {match[venue]['name']}",
                *(fmt(side[key]) for key in ("won", "rank_won", "conceded", "rank_conceded")),
            )
            for venue, side in corners.items()
        ],
    )


def _branches(branches: Sequence[Branch]) -> list[str]:
    return table_lines(
        ("branch, %", "chance", "then home win", "then draw", "then away win"),
        [(b.name, *map(percent, (b.chance, b.home, b.draw, b.away))) for b in branches],
    )


def _column(m: Markets, rates: tuple[float, float]) -> dict[str, float]:
    return {
        "p_home": m.home,
        "p_draw": m.draw,
        "p_away": m.away,
        "p_over25": m.over25,
        "p_btts": m.btts,
        "rate_home": rates[0],
        "rate_away": rates[1],
    }

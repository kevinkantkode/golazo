"""Prices a run: the baseline moved by the judge's rulings. No other module gives the owner a probability."""

import json
import math
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from golazo import formats, rulings, rundir
from golazo.errors import GolazoError
from golazo.grid import Markets, markets, score_grid
from golazo.remainder import Branch, pre_match_branches
from golazo.sheet import fmt, table_lines

# ponytail: one share of a side's goals for its starters, and the same minutes for each of them;
# the rest is for substitutes and own goals. Upgrade: each player's expected minutes.
STARTERS_CARRY = 0.85
# ponytail: one share for the players on the pitch, whatever the minute. Upgrade: a share that
# grows as the substitutions run out.
ON_PITCH_CARRY = 0.9


def scorers(
    players: Sequence[Mapping], on_pitch: Sequence[str], team_rate: float, carried: float
) -> list[tuple[str, float]]:
    figures = [
        (player["name"], player["figure"])
        for player in players
        if player["id"] in on_pitch and player["figure"] is not None
    ]
    total = sum(figure for _, figure in figures)
    likeliest = sorted(figures, key=lambda item: item[1], reverse=True)[:3]
    return [
        (name, 1 - math.exp(-team_rate * carried * figure / total))
        for name, figure in likeliest
        if figure > 0
    ]


def price_run(run_dir: Path, *, now: datetime) -> None:
    match = rundir.read_match(run_dir)
    if rundir.has_file(run_dir, "priced.md"):
        raise GolazoError(f"{run_dir}: already priced")
    state = match["state"]
    if rundir.is_live(state):
        raise GolazoError(f"{run_dir}: this is a {state} run, and price works only before kickoff")
    baseline = rundir.read_object(
        run_dir,
        "baseline.json",
        ("rates", "rho", "timing", "players", "eleven", "corners", "fit"),
    )
    applied = rulings.load(run_dir, live=False)
    fragile = _fragile(run_dir, match["event_id"])

    rates = (baseline["rates"]["home"], baseline["rates"]["away"])
    adjusted_rates = rulings.adjusted_rates(*rates, applied)
    before = markets(score_grid(*rates, baseline["rho"]))
    after = markets(score_grid(*adjusted_rates, baseline["rho"]))
    branches = pre_match_branches(
        *adjusted_rates, rho=baseline["rho"], timing=baseline["timing"]
    )
    # A team sheet that came out after the run was opened does not change what the run is.
    elevens = baseline["eleven"] if state == "pre-confirmed" else {"home": None, "away": None}
    unrated = {
        venue: _unrated(baseline["players"][venue], eleven or ()) for venue, eleven in elevens.items()
    }
    corners = _corners(match, baseline["corners"])

    priced_at = now.isoformat(timespec="seconds")
    result = " ".join(map(_percent, (after.home, after.draw, after.away)))
    sections = {
        "Rates": table_lines(
            ("goal rate", "baseline", "adjusted"),
            [
                (f"{venue}: {match[venue]['name']}", fmt(rate, 4), fmt(adjusted, 4))
                for venue, rate, adjusted in zip(("home", "away"), rates, adjusted_rates, strict=True)
            ],
        ),
        "Markets": _markets(before, after),
        "Scorers": _scorers(match, baseline["players"], elevens, adjusted_rates, unrated),
        **({"Corners": corners} if corners else {}),
        "Branches": _branches(branches),
        "Rulings": _lines(run_dir / "rulings.md", "RULING ") or ["none"],
        "Fragile": fragile or ["none"],
        "Fit": [
            f"half-life in days: {fmt(baseline['fit']['half_life_days'])}",
            f"goal weight: {fmt(baseline['fit']['goal_weight'])}",
            f"version: {baseline['fit']['version']}",
        ],
    }
    lines = [f"PRICED {match['event_id']} {state} {result}", f"PRICED_AT {priced_at}"]
    for heading, body in sections.items():
        lines += ["", f"## {heading}", "", *body]

    priced = {
        "event_id": match["event_id"],
        "state": state,
        "priced_at_utc": priced_at,
        "minute": None,
        "home_goals": None,
        "away_goals": None,
        "changed": [],
        "baseline": _column(before, rates),
        "adjusted": _column(after, adjusted_rates),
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
        "fragile": len(fragile),
        "fit": baseline["fit"],
    }
    # priced.md goes last: it is what marks a run as priced.
    rundir.write_pair(
        run_dir,
        "the prices",
        ("priced.json", json.dumps(priced, indent=2) + "\n"),
        ("priced.md", "\n".join(lines) + "\n"),
    )


def _percent(chance: float) -> str:
    return fmt(100 * chance, 1)


def _lines(path: Path, start: str) -> list[str]:
    """The machine lines of a file that has already been parsed, as they were written."""
    return [line for _, line in formats.read_lines(path) if line.startswith(start)]


def _fragile(run_dir: Path, event_id: str) -> list[str]:
    if not rundir.has_file(run_dir, "wildcard.md"):
        raise GolazoError(f"{run_dir}: wildcard.md is missing")
    path = run_dir / "wildcard.md"
    wildcard = formats.parse_wildcard(path)
    # As in rulings.load: price can run without a clean check, and the wording is check_run's.
    if wildcard.event_id != event_id:
        raise GolazoError(
            f"wildcard.md:1: event id {wildcard.event_id} is not this match ({event_id})"
        )
    return _lines(path, "FRAGILE ")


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
        ", ".join(f"{score} {_percent(chance)}" for score, chance in column.top_scores)
        for column in (before, after)
    )
    return table_lines(
        ("market, %", "baseline", "adjusted"),
        [
            *((name, _percent(baseline), _percent(adjusted)) for name, baseline, adjusted in chances),
            ("Likeliest scores", *scores),
        ],
    )


def _unrated(players: Sequence[Mapping[str, Any]], eleven: Sequence[str]) -> list[str]:
    """The starters `scorers` leaves out. One who is not among the players has no name here."""
    known = {player["id"]: player for player in players}
    return [
        known[one]["name"] if one in known else f"{fmt(None)} (ESPN id {one})"
        for one in eleven
        if one not in known or known[one]["figure"] is None
    ]


def _scorers(
    match: Mapping[str, Any],
    players: Mapping[str, Sequence[Mapping[str, Any]]],
    elevens: Mapping[str, Sequence[str] | None],
    rates: tuple[float, float],
    unrated: Mapping[str, Sequence[str]],
) -> list[str]:
    wait = "wait for the team sheets"
    if not any(elevens.values()):
        return [wait]
    lines = ["chance to score in the match, %"]
    for venue, rate in zip(("home", "away"), rates, strict=True):
        eleven = elevens[venue]
        lines += [f"{venue}: {match[venue]['name']}"]
        if eleven is None:
            lines += [wait]
            continue
        likeliest = scorers(players[venue], eleven, rate, STARTERS_CARRY)
        lines += [f"{name} {_percent(chance)}" for name, chance in likeliest] or [fmt(None)]
        if unrated[venue]:
            lines += [
                f"not rated (no minutes in the window): {', '.join(unrated[venue])};"
                " the chances above share the goals among the rated starters only"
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
        [(b.name, *map(_percent, (b.chance, b.home, b.draw, b.away))) for b in branches],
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

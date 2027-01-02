import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from golazo.data.espn import Player, Side, Summary


def make_player(name: str, **overrides) -> Player:
    base = Player(
        athlete_id=name.lower().replace(" ", "-"),
        name=name,
        starter=True,
        position="CM",
        on_minute=None,
        off_minute=None,
        shots=0,
        shots_on_target=0,
        goals=0,
        assists=0,
        yellow=False,
        red=False,
    )
    return replace(base, **overrides)


def make_side(team_id: str, name: str, players=(), **overrides) -> Side:
    base = Side(team_id=team_id, name=name, formation="4-3-3", goals=0, players=tuple(players), totals={})
    return replace(base, **overrides)


def eleven(prefix: str) -> tuple[Player, ...]:
    return tuple(make_player(f"{prefix}{n}") for n in range(1, 12))


def make_summary(*, state="pre", **overrides) -> Summary:
    """The feed has no score before kickoff, so then a side given here needs goals=None too."""
    goals = None if state == "pre" else 0
    base = Summary(
        event_id="1",
        league="eng.1",
        kickoff=datetime(2026, 12, 30, 19, 30, tzinfo=UTC),
        venue="Ground",
        state=state,
        status="STATUS_SCHEDULED",
        clock=None,
        home=make_side("10", "Home", eleven("H"), goals=goals),
        away=make_side("20", "Away", eleven("A"), goals=goals),
        events=(),
        plays=(),
        recent={},
    )
    made = replace(base, **overrides)
    assert state != "pre" or made.home.goals is made.away.goals is None, "a score before kickoff"
    return made


# Written out, not taken from the code: these keys carry the bookmakers' prices and the news.
BETTING_KEYS = {"odds", "pickcenter", "news", "article", "videos"}
BOOKMAKER = "Bookmaker 185/100"


def with_betting(node: Any) -> Any:
    """A body of the feed with every betting key in every object of it, at any depth."""
    if isinstance(node, list):
        return [with_betting(one) for one in node]
    if not isinstance(node, dict):
        return node
    planted = {key: [{"details": BOOKMAKER}] for key in BETTING_KEYS}
    return {key: with_betting(value) for key, value in node.items()} | planted


def keys_at_every_depth(node: Any) -> set[str]:
    inner = node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()
    return set(node if isinstance(node, dict) else ()).union(*map(keys_at_every_depth, inner))


BASELINE = {
    "event_id": "401878735",
    "league": "eng.1",
    "state": "pre-confirmed",
    "as_of": "2026-12-27",
    "home": {"id": "384", "name": "Crystal Palace"},
    "away": {"id": "359", "name": "Arsenal"},
    "rates": {"home": 0.95, "away": 1.70},
    "rho": 0.0,
    "timing": [1 / 6] * 6,
    "red": {"own": 0.67, "opp": 1.25},
    "goals_per_sot": 0.3183,
    "players": {
        side: [
            {
                "id": f"{side[0]}{n}",
                "name": f"{side.title()} {n}",
                "listed_position": "F",
                "usual_position": "F",
                "figure": figure,
            }
            for n, figure in enumerate([0.6, 0.3, 0.1] + [0.0] * 8, start=1)
        ]
        for side in ("home", "away")
    },
    "eleven": {side: [f"{side[0]}{n}" for n in range(1, 12)] for side in ("home", "away")},
    "corners": {
        side: {"won": 5.0, "conceded": 5.0, "rank_won": 10, "rank_conceded": 10, "flag": False}
        for side in ("home", "away")
    },
    "probabilities": {"home": 0.2098, "draw": 0.24, "away": 0.5502, "over25": 0.494, "btts": 0.501},
    "most_likely": "away",
    "fit": {"half_life_days": 365, "goal_weight": 0.6, "xg_weight": 0.4, "version": "0.1.0"},
    "reasons_in_the_rates": ["goals-vs-xg", "opponents"],
}
# One missing key and one wrong type, each inside a part of the baseline.
DEEP_DAMAGE = [
    {"corners": {**BASELINE["corners"], "home": {"won": 5.0}}},
    {"players": {**BASELINE["players"], "home": [{**BASELINE["players"]["home"][0], "figure": "0.6"}]}},
]
THIN = "CASE {brief} 401878735\nPROPOSE NONE\n\nThe case is thin.\n\nKILL | the team sheet\n"
CASES = {
    "case-home.md": (
        "CASE home 401878735\n"
        "PROPOSE away_rate -6 lineup | first-choice striker out, 82% of minutes | sheet: Eleven\n"
        "PROPOSE home_rate +5 context | lifted by the derby win | notes-home.md\n\n"
        "Argument.\n\nKILL | the striker starts\n"
    ),
    "case-away.md": THIN.format(brief="away"),
    "case-open.md": THIN.format(brief="open"),
    "case-tight.md": (
        "CASE tight 401878735\n"
        "PROPOSE tempo -5 tactics | both sides' matches run low | sheet: Scoreline profile\n\n"
        "Argument.\n\nKILL | an early goal\n"
    ),
}
NO_CASES = {name: THIN.format(brief=name[5:-3]) for name in CASES}
RULINGS = (
    "RULING accept away_rate -6 lineup | 82% of minutes | case-home.md#1\n"
    "RULING reject home_rate +5 context | no figure behind it | case-home.md#2\n"
    "RULING accept tempo -5 tactics | both sides run low | case-tight.md#1\n"
)
WILDCARD = (
    "WILDCARD 401878735 against away\n"
    "FRAGILE Scoring | goals minus xG -3.87 against, Arsenal's goals against likely to rise"
    " | goals-vs-xg | conceding far fewer than the chances allowed\n"
    "ROUTE\nPalace sit deep, survive, and score from a set piece.\n"
)


# The least a notes file may say under its first line.
NOTHING_FOUND = "".join(
    f"QUIET {topic} | nothing found\n" for topic in ("availability", "selection", "manager", "player-xg")
)


# The least a read may have. under() puts a paragraph beneath one of its headings.
READ = """# Crystal Palace v Arsenal

## Headline

## How it plays out

## The match

### Who is in and who is out

### Where they stand and how they come in

### How each side scores and concedes

### What is around this match

### Style

## Scorers and corners

## The wild card

## What would change this read

## What the numbers do with that
"""
LIVE_READ = READ.replace("## Headline\n", "## State now\n\n## Headline\n")


def under(heading: str, text: str, read: str = READ) -> str:
    assert f" {heading}\n" in read
    return read.replace(f" {heading}\n", f" {heading}\n\n{text}\n")


def write_run(
    root: Path, *, state="pre-confirmed", baseline=None, cases=None, rulings=RULINGS, wildcard=WILDCARD
) -> Path:
    match = {
        "event_id": "401878735",
        "league": "eng.1",
        "home": BASELINE["home"],
        "away": BASELINE["away"],
        "kickoff_utc": "2026-12-27T19:00:00+00:00",
        "venue": "Selhurst Park",
        "state": state,
        "opened_utc": "2026-12-27T17:55:00+00:00",
    }
    (root / "match.json").write_text(json.dumps(match))
    (root / "baseline.json").write_text(json.dumps({**BASELINE, "state": state, **(baseline or {})}))
    for name, text in {**CASES, **(cases or {})}.items():
        (root / name).write_text(text)
    if rulings is not None:
        (root / "rulings.md").write_text(rulings)
    if wildcard is not None:
        (root / "wildcard.md").write_text(wildcard)
    return root

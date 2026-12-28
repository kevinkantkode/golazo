"""Reads a match in play: live.md for the workers, and live.json so that price can tell what changed."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from golazo import rundir
from golazo.data import espn
from golazo.data.espn import Event, Side, Summary
from golazo.errors import GolazoError
from golazo.grid import markets
from golazo.remainder import goals_left, next_goal, remainder
from golazo.sheet import BANDS, fmt, table_lines

ON_TARGET = ("shot-on-target", "goal", "penalty---scored")
# As in the feed's own totals: a shot against the woodwork is not on target, and an own goal is no shot.
SHOTS = (*ON_TARGET, "shot-off-target", "shot-blocked", "shot-hit-woodwork")
SHOWN = ("goal", "yellow-card", "red-card", "substitution")
NO_COMMENTARY = "commentary not available"
UNKNOWN = "unknown"
# In live.md and priced.md alike. The judge names it in the read.
GOALS_LEFT = "goals still expected in the time left"


@dataclass(frozen=True)
class LiveState:
    """sent_off holds minute, team name and player; substitutions minute, team id, player on and player off."""

    minute: int
    home_goals: int
    away_goals: int
    reds: tuple[int, int]
    sent_off: tuple[tuple[int, str, str], ...]
    substitutions: tuple[tuple[int, str, str, str], ...]
    on_pitch: dict[str, tuple[str, ...]]

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def percent(chance: float) -> str:
    return fmt(100 * chance, 1)


def next_goal_line(chances: tuple[float, float, float]) -> str:
    home, away, none = map(percent, chances)
    return f"next goal, %: home {home} none {none} away {away}"


def live_state(s: Summary) -> LiveState:
    if s.state != "in":
        raise GolazoError(f"match is not in play: {s.status}")
    # state_of refuses a suspended match, and one with no clock: half-time is the only state without one.
    state = rundir.state_of(s)
    sides = {"home": s.home, "away": s.away}
    goals: dict[str, int] = {}
    reds = {"home": 0, "away": 0}
    sent_off: list[tuple[int, str, str]] = []
    for venue, side in sides.items():
        if side.goals is None:
            raise GolazoError(f"match is in play but the feed has no score for {side.name}")
        goals[venue] = side.goals
        # Without the line-ups nobody could be seen to be sent off, and the price would assume eleven.
        if not any(p.starter for p in side.players):
            raise GolazoError(f"match is in play but the feed has no line-up for {side.name}")
        for player in side.players:
            if not player.red:
                continue
            if player.off_minute is None:
                raise GolazoError(f"no minute for {player.name}'s red card")
            sent_off.append((player.off_minute, side.name, player.name))
            reds[venue] += 1
    return LiveState(
        minute=45 if state == "half-time" else min(int(state.removeprefix("live-")), 90),
        home_goals=goals["home"],
        away_goals=goals["away"],
        reds=(reds["home"], reds["away"]),
        sent_off=tuple(sorted(sent_off)),
        substitutions=tuple(_substitution(e) for e in s.events if e.kind == "substitution"),
        on_pitch={
            venue: tuple(
                p.athlete_id
                for p in side.players
                if (p.starter or p.on_minute is not None) and p.off_minute is None
            )
            for venue, side in sides.items()
        },
    )


def _substitution(event: Event) -> tuple[int, str, str, str]:
    if event.team_id is None or len(event.players) != 2:
        raise GolazoError(f"unreadable substitution in minute {event.minute}: {event.text}")
    on, off = event.players
    return event.minute, event.team_id, on, off


def band_counts(s: Summary) -> dict[str, list[dict[str, int]]]:
    counts = {
        side.name: [{"shots": 0, "on_target": 0, "corners": 0} for _ in BANDS]
        for side in (s.home, s.away)
    }
    for play in s.plays:
        if play.team is None or play.kind is None:
            continue
        if play.team not in counts:
            raise GolazoError(f"commentary names a team that is not playing: {play.team}")
        row = counts[play.team][espn.band(play.minute)]
        row["shots"] += play.kind.startswith(SHOTS)
        row["on_target"] += play.kind.startswith(ON_TARGET)
        row["corners"] += play.kind == "corner-awarded"
    return counts


def changes(before: Mapping[str, Any], after: LiveState, names: Mapping[str, str]) -> list[str]:
    # Without the minute: the feed can correct it, and that is no second sending-off or substitution.
    were_off = {(team, player) for _, team, player in before["sent_off"]}
    are_off = {(team, player) for _, team, player in after.sent_off}
    were_made = {(team_id, on, off) for _, team_id, on, off in before["substitutions"]}
    are_made = {(team_id, on, off) for _, team_id, on, off in after.substitutions}
    old = (before["home_goals"], before["away_goals"])
    new = (after.home_goals, after.away_goals)
    return [
        *([f"score {old[0]}-{old[1]} to {new[0]}-{new[1]}"] if new != old else []),
        *(
            f"sent off: {team} {player} {minute}'"
            for minute, team, player in after.sent_off
            if (team, player) not in were_off
        ),
        *(
            f"no longer sent off: {team} {player}"
            for _, team, player in before["sent_off"]
            if (team, player) not in are_off
        ),
        *(
            f"substitution: {names[team_id]} {on} for {off} {minute}'"
            for minute, team_id, on, off in after.substitutions
            if (team_id, on, off) not in were_made
        ),
        *(
            f"substitution no longer listed: {names[team_id]} {on} for {off}"
            for _, team_id, on, off in before["substitutions"]
            if (team_id, on, off) not in are_made
        ),
    ]


def here(baseline: Mapping[str, Any], state: LiveState) -> dict[str, Any]:
    """The state as the functions in remainder take it. The rates, rho and the score go beside it."""
    return {
        "minute": state.minute,
        "reds": state.reds,
        "timing": baseline["timing"],
        "red_own": baseline["red"]["own"],
        "red_opp": baseline["red"]["opp"],
    }


def read_state(run_dir: Path) -> dict[str, Any]:
    """live.json, which holds LiveState as JSON has it: lists for tuples."""
    return rundir.read_object(run_dir, "live.json", LiveState.__annotations__)


def final_scores(
    baseline: Mapping[str, Any], minute: int, score: tuple[int, int], reds: tuple[int, int]
) -> dict[tuple[int, int], float]:
    """The chances of the final scores from a state, at the baseline's rates."""
    return remainder(
        baseline["rates"]["home"],
        baseline["rates"]["away"],
        rho=baseline["rho"],
        minute=minute,
        score=score,
        reds=reds,
        timing=baseline["timing"],
        red_own=baseline["red"]["own"],
        red_opp=baseline["red"]["opp"],
    )


def build_live(run_dir: Path) -> None:
    match = rundir.read_match(run_dir)
    if not rundir.is_live(match["state"]):
        raise GolazoError(f"{run_dir}: not a live run")
    # price compares with live.json. A second one would hide what happened after the workers read
    # the first live.md.
    if rundir.has_file(run_dir, "live.md"):
        raise GolazoError(f"{run_dir}: already has a live file; open a new run with golazo open")
    baseline = rundir.read_baseline(run_dir, match["event_id"])
    s = espn.summary(match["league"], match["event_id"], cache=False)
    state = live_state(s)
    score = f"{state.home_goals}-{state.away_goals}"
    sides = {"home": s.home, "away": s.away}
    positions = {
        side.team_id: _positions(side, baseline["players"][venue]) for venue, side in sides.items()
    }
    names = {side.team_id: side.name for side in sides.values()}
    # Commentary without play types cannot be counted, and a count of nothing would read as no shots.
    counted = any(play.kind for play in s.plays)
    sections = {
        "State": [
            f"score: {s.home.name} {score} {s.away.name}",
            f"minute: {state.minute}",
            f"period: {_period(s)}",
            f"clock shown: {_clock(*s.clock) if s.clock else fmt(None)}",
        ],
        "Events": [_event(event, names) for event in s.events if event.kind in SHOWN] or ["none"],
        "Substitutions": [
            f"{minute}' {names[team]}: {on} ({positions[team].get(on, UNKNOWN)})"
            f" for {off} ({positions[team].get(off, UNKNOWN)})"
            for minute, team, on, off in state.substitutions
        ]
        or ["none"],
        "On the pitch": [
            f"{side.name} ({len(state.on_pitch[venue])}): "
            + ", ".join(
                f"{p.name} ({positions[side.team_id][p.name]})"
                for p in side.players
                if p.athlete_id in state.on_pitch[venue]
            )
            for venue, side in sides.items()
        ],
        "Sent off": [f"{minute}' {team}: {player}" for minute, team, player in state.sent_off]
        or ["none"],
        "By period": _by_period(s, state.minute) if counted else [NO_COMMENTARY],
        "Totals": _totals(s),
        "Last 15 minutes": _last_15(s, state.minute),
        "Baseline from here": _from_here(baseline, state),
    }
    lines = [f"LIVE {match['event_id']} {state.minute} {score}"]
    for heading, body in sections.items():
        lines += ["", f"## {heading}", "", *body]
    rundir.write_pair(
        run_dir,
        "the live state",
        ("live.json", json.dumps(state.to_json(), indent=2) + "\n"),
        ("live.md", "\n".join(lines) + "\n"),
    )


def _positions(side: Side, players: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """Where each starter started, and where each substitute usually plays."""
    usual = {one["id"]: one["usual_position"] or one["listed_position"] for one in players}
    return {
        p.name: p.position if p.starter else usual.get(p.athlete_id) or UNKNOWN
        for p in side.players
    }


def _period(s: Summary) -> str:
    if s.at_half_time:
        return "half-time"
    restarted = any(event.kind == "start-2nd-half" for event in s.events)
    return "second half" if restarted else "first half"


def _clock(minute: int, added: int) -> str:
    return f"{minute}'+{added}'" if added else f"{minute}'"


def _event(event: Event, names: Mapping[str, str]) -> str:
    team = names.get(event.team_id or "", fmt(None))
    what = event.text or ", ".join(event.players) or "no player named"
    return f"{_clock(event.minute, event.added)} {team}: {event.kind}: {what}"


def _by_period(s: Summary, minute: int) -> list[str]:
    counts = band_counts(s)
    # The commentary can run a minute ahead of the clock.
    reached = espn.band(max(minute, *(play.minute for play in s.plays)))
    columns = (("shots", "shots"), ("on_target", "on target"), ("corners", "corners"))
    return table_lines(
        ("minutes", *(f"{team} {label}" for team in counts for _, label in columns)),
        [
            (BANDS[n], *(fmt(rows[n][key]) for rows in counts.values() for key, _ in columns))
            for n in range(reached + 1)
        ],
    )


def _totals(s: Summary) -> list[str]:
    wanted = (
        ("possession, %", "possessionPct", 1),
        ("shots", "totalShots", 0),
        ("shots on target", "shotsOnTarget", 0),
        ("corners", "wonCorners", 0),
    )
    return table_lines(
        ("total", s.home.name, s.away.name),
        [
            (label, *(fmt(side.totals.get(key), places) for side in (s.home, s.away)))
            for label, key, places in wanted
        ],
    )


def _last_15(s: Summary, minute: int) -> list[str]:
    if not s.plays:
        return [NO_COMMENTARY]
    # A line with no clock, such as the team sheets, is read as minute 0. It has no place in time.
    recent = [p for p in s.plays if p.minute > max(minute - 15, 0)]
    return [f"{p.minute}' {p.text}" for p in recent] or ["none"]


def _from_here(baseline: Mapping[str, Any], state: LiveState) -> list[str]:
    rates, now = (baseline["rates"]["home"], baseline["rates"]["away"]), here(baseline, state)
    rho, score = baseline["rho"], (state.home_goals, state.away_goals)
    grid = final_scores(baseline, state.minute, score, state.reds)
    left, final = goals_left(grid, score), markets(grid)
    return [
        f"{GOALS_LEFT}: home {fmt(left[0], 4)} away {fmt(left[1], 4)}",
        "final result, %: "
        f"home {percent(final.home)} draw {percent(final.draw)} away {percent(final.away)}",
        f"most likely final result: {final.most_likely}",
        next_goal_line(next_goal(*rates, rho=rho, score=score, **now)),
    ]

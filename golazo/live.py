"""Reads a match in play: live.md for the workers, and live.json so that price can tell what changed."""

import json
import math
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from golazo import rundir
from golazo.data import espn
from golazo.data.espn import TRY_AGAIN, Event, Player, Side, Summary
from golazo.errors import GolazoError, NotSettled
from golazo.grid import markets
from golazo.remainder import goals_left, next_goal, remainder
from golazo.sheet import BANDS, fmt, table_lines
from golazo.shotxg import PENALTY, play_value

ON_TARGET = ("shot-on-target", "goal", "penalty---scored", "penalty---saved")
# As in the feed's own totals: a shot against the woodwork is not on target, and an own goal is no shot.
SHOTS = (*ON_TARGET, "shot-off-target", "shot-blocked", "shot-hit-woodwork",
         "penalty---missed", "penalty---hit-woodwork")
SHOWN = ("goal", "yellow-card", "red-card", "substitution")
NO_COMMENTARY = "commentary not available"
UNKNOWN = "unknown"
# In live.md and priced.md alike. The judge names it in the read.
GOALS_LEFT = "goals still expected in the time left"
ADDED_TIME = "minute 90: added time is not modelled, so the score is taken as final"
FIRST_HALF_ADDED_TIME = "minute 45: first-half added time is not modelled, so the half is priced as over"
# A side has eleven, and one with nobody left cannot play. remainder can price any number up to this one.
MOST_REDS = 10
LATE_COMMENTARY = "counted from the commentary, which can arrive late, so these counts can run below Totals"
SHOT_XG = "shot xG"
SHOT_XG_NOTE = (
    f"{SHOT_XG} is golazo's own figure, from where each shot in the commentary was taken and whether it was"
    f" a header, with a penalty at {PENALTY}. A shot the commentary does not have yet is not in it. It is not"
    " the xG in the sheet's Scoring section, which is the season file's,"
    " and it has run 11 to 17% below that one, by league"
)
# ponytail: two waits of 20 seconds are a guess, because no real feed has shown an unsettled card yet.
# Upgrade: set them from the first one that is seen.
SETTLE_WAITS = (20.0, 20.0)
# The heading in live.md over the lines that match-so-far.md quotes.
SUBSTITUTIONS = "Substitutions"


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


@dataclass
class ShotXG:
    """The shot xG of some shots: the sum over those with a value, and how many have one or have none."""

    value: float = 0.0
    known: int = 0
    unknown: int = 0

    @property
    def shown(self) -> float | None:
        """None when there are shots and none has a value: a zero would read as no chances."""
        return None if self.unknown and not self.known else self.value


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
                raise NotSettled(f"no minute for {player.name}'s red card; {TRY_AGAIN}")
            sent_off.append((player.off_minute, side.name, player.name))
            reds[venue] += 1
        _settled(side, s.events)
    return LiveState(
        minute=45 if state == "half-time" else min(int(state.removeprefix("live-")), 90),
        home_goals=goals["home"],
        away_goals=goals["away"],
        reds=(reds["home"], reds["away"]),
        sent_off=tuple(sorted(sent_off)),
        substitutions=tuple(
            _substitution(e, (s.home.team_id, s.away.team_id)) for e in s.events if e.kind == "substitution"
        ),
        on_pitch={
            venue: tuple(p.athlete_id for p in side.players if _is_on_pitch(p))
            for venue, side in sides.items()
        },
    )


def _is_on_pitch(p: Player) -> bool:
    return (p.starter or p.on_minute is not None) and p.off_minute is None


def _settled(side: Side, events: Sequence[Event]) -> None:
    """Refuse a feed whose events send off a player who is on the pitch in its line-up."""
    # Any other card stands without a sending-off: staff are in no line-up, and a player on the bench or
    # already substituted leaves nobody short. A name that two players share is settled when one is off.
    on_pitch = {p.name for p in side.players if _is_on_pitch(p)} - {p.name for p in side.players if p.red}
    for event in events:
        if event.kind != "red-card" or event.team_id not in (None, side.team_id):
            continue
        for name in on_pitch.intersection(event.players):
            raise NotSettled(
                f"the feed has not settled: it lists a red card for {name}"
                f" and its line-up still has the player on the pitch; {TRY_AGAIN}"
            )


def _substitution(event: Event, team_ids: tuple[str, str]) -> tuple[int, str, str, str]:
    if event.team_id not in team_ids or len(event.players) != 2:
        raise NotSettled(f"unreadable substitution in minute {event.minute}: {event.text}; {TRY_AGAIN}")
    on, off = event.players
    return event.minute, event.team_id, on, off


def _side_plays(s: Summary) -> Iterator[tuple[str, str, espn.Play]]:
    """The plays of either side that have a type, each with its team and its type."""
    names = (s.home.name, s.away.name)
    for play in s.plays:
        if play.team is None or play.kind is None:
            continue
        if play.team not in names:
            raise GolazoError(f"commentary names a team that is not playing: {play.team}")
        yield play.team, play.kind, play


def band_counts(s: Summary) -> dict[str, list[dict[str, int]]]:
    counts = {
        side.name: [{"shots": 0, "on_target": 0, "corners": 0} for _ in BANDS]
        for side in (s.home, s.away)
    }
    for team, kind, play in _side_plays(s):
        row = counts[team][espn.band(play.minute)]
        row["shots"] += kind.startswith(SHOTS)
        row["on_target"] += kind.startswith(ON_TARGET)
        row["corners"] += kind == "corner-awarded"
    return counts


def band_xg(s: Summary) -> dict[str, list[ShotXG]]:
    figures = {side.name: [ShotXG() for _ in BANDS] for side in (s.home, s.away)}
    for team, kind, play in _side_plays(s):
        if not kind.startswith(SHOTS):
            continue
        figure = figures[team][espn.band(play.minute)]
        value = play_value(kind, play.x, play.y, play.text)
        if value is None:
            figure.unknown += 1
        else:
            figure.value += value
            figure.known += 1
    return figures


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


def here(baseline: Mapping[str, Any], minute: int, reds: Sequence[int]) -> dict[str, Any]:
    """The state as the functions in remainder take it. The rates, rho and the score go beside it."""
    return {
        "minute": minute,
        "reds": reds,
        "timing": baseline["timing"],
        "red_own": baseline["red"]["own"],
        "red_opp": baseline["red"]["opp"],
    }


def read_state(run_dir: Path, match: Mapping[str, Any]) -> dict[str, Any]:
    """live.json, which holds LiveState as JSON has it: lists for tuples."""
    team_ids = (match["home"]["id"], match["away"]["id"])
    return rundir.read_checked(run_dir, "live.json", "live", lambda found: _state(found, team_ids))


def _state(found: Mapping[str, Any], team_ids: tuple[str, str]) -> dict[str, Any]:
    def row(value: Any, *types: type) -> list[Any]:
        if len(rundir.typed(value, list)) != len(types):
            raise ValueError(f"expected {len(types)} entries, got {len(value)}")
        return [rundir.typed(one, wanted) for one, wanted in zip(value, types, strict=True)]

    def count(value: Any, key: str, most: float = math.inf) -> int:
        number: int = rundir.typed(value, int)
        if not 0 <= number <= most:
            wanted = "0 or more" if most == math.inf else f"from 0 to {most}"
            raise ValueError(f"'{key}' must be {wanted}, not {number}")
        return number

    def substitution(value: Any, key: str) -> list[Any]:
        made = row(value, int, str, str, str)
        if made[1] not in team_ids:
            raise ValueError(f"'{key}' must be of team {' or '.join(team_ids)}, not {made[1]}")
        return made

    return {
        # live_state never goes past 90, where remainder has no goals left to share out.
        "minute": count(found["minute"], "minute", 90),
        **{key: count(found[key], key) for key in ("home_goals", "away_goals")},
        "reds": [
            count(reds, f"reds[{n}]", MOST_REDS) for n, reds in enumerate(row(found["reds"], int, int))
        ],
        "sent_off": [row(one, int, str, str) for one in rundir.typed(found["sent_off"], list)],
        "substitutions": [
            substitution(one, f"substitutions[{n}]")
            for n, one in enumerate(rundir.typed(found["substitutions"], list))
        ],
        "on_pitch": {
            side: [rundir.typed(one, str) for one in rundir.typed(found["on_pitch"][side], list)]
            for side in ("home", "away")
        },
    }


def substitution_lines(run_dir: Path) -> list[str]:
    """The lines under Substitutions in live.md, as build_live printed them.

    Only they have the positions, which come from the feed's line-up and are in no other file.
    """
    try:
        text = (run_dir / "live.md").read_text("utf-8")
    except FileNotFoundError as exc:
        # A worker's file is being held to it, so the folder is past writing it again.
        raise GolazoError(f"{run_dir}: live.md is missing; {rundir.NEW_RUN}") from exc
    except (OSError, ValueError) as exc:
        raise GolazoError(f"{run_dir}: live.md cannot be read: {exc}; {rundir.NEW_RUN}") from exc
    _, heading, rest = f"\n{text}".partition(f"\n## {SUBSTITUTIONS}\n")
    if not heading:
        raise GolazoError(
            f"{run_dir}: live.md is not as golazo live writes it (no {SUBSTITUTIONS} section);"
            f" {rundir.NEW_RUN}"
        )
    section = rest.partition("\n## ")[0]
    return [line for line in section.splitlines() if line and line != "none"]


def final_scores(
    baseline: Mapping[str, Any], score: tuple[int, int], now: Mapping[str, Any]
) -> dict[tuple[int, int], float]:
    """The chances of the final scores from a state, as `here` gives it, at the baseline's rates."""
    rates = baseline["rates"]
    return remainder(rates["home"], rates["away"], rho=baseline["rho"], score=score, **now)


def added_time_note(s: Summary, state: LiveState) -> list[str]:
    """What the prices leave out in added time, for live.md and priced.md alike."""
    if state.minute == 90:
        return [ADDED_TIME]
    # The state is minute 45 at half-time as well, when the half really is over.
    if state.minute == 45 and s.clock and s.clock[1] and _period(s) == "first half":
        return [FIRST_HALF_ADDED_TIME]
    return []


def read_live(match: Mapping[str, Any]) -> tuple[Summary, LiveState]:
    """The match as the feed has it now. A feed that has not settled is read again after a wait."""

    def read() -> tuple[Summary, LiveState]:
        s = espn.summary(match["league"], match["event_id"], cache=False)
        return s, live_state(s)

    for wait in SETTLE_WAITS:
        try:
            return read()
        except NotSettled:
            time.sleep(wait)
    return read()


def build_live(run_dir: Path) -> None:
    match = rundir.read_match(run_dir)
    if not rundir.is_live(match["state"]):
        raise GolazoError(
            f"{run_dir}: not a live run, it was opened before kickoff;"
            f" {rundir.NEW_RUN} once the match is in play"
        )
    # price compares with live.json. A second one would hide what happened after the workers read
    # the first live.md.
    if rundir.has_file(run_dir, "live.md"):
        raise GolazoError(f"{run_dir}: already has a live file; {rundir.NEW_RUN}")
    baseline = rundir.read_baseline(run_dir, match["event_id"])
    s, state = read_live(match)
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
        SUBSTITUTIONS: [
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
        "Baseline from here": [*_from_here(baseline, state), *added_time_note(s, state)],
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
        p.name: (p.position if p.starter else usual.get(p.athlete_id)) or UNKNOWN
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
    counts, figures = band_counts(s), band_xg(s)
    # The commentary can run a minute ahead of the clock.
    reached = espn.band(max(minute, *(play.minute for play in s.plays)))
    totals = {
        team: ShotXG(sum(b.value for b in bands), sum(b.known for b in bands), sum(b.unknown for b in bands))
        for team, bands in figures.items()
    }
    return [
        *table_lines(
            (
                "minutes",
                *(f"{team} {label}" for team in counts for label in ("shots", "on target", SHOT_XG, "corners")),
            ),
            [
                (
                    BANDS[n],
                    *(
                        fmt(cell)
                        for team, rows in counts.items()
                        for cell in (rows[n]["shots"], rows[n]["on_target"], figures[team][n].shown, rows[n]["corners"])
                    ),
                )
                for n in range(reached + 1)
            ],
        ),
        "",
        LATE_COMMENTARY,
        f"{SHOT_XG} so far: " + ", ".join(f"{team}: {fmt(total.shown)}" for team, total in totals.items()),
        SHOT_XG_NOTE,
        *(
            f"{SHOT_XG} leaves out {total.unknown} {'shot' if total.unknown == 1 else 'shots'} by {team}"
            " that the feed gave no position for"
            for team, total in totals.items()
            if total.unknown
        ),
    ]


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
    rates = (baseline["rates"]["home"], baseline["rates"]["away"])
    now = here(baseline, state.minute, state.reds)
    rho, score = baseline["rho"], (state.home_goals, state.away_goals)
    grid = final_scores(baseline, score, now)
    left, final = goals_left(grid, score), markets(grid)
    return [
        f"{GOALS_LEFT}: home {fmt(left[0], 4)} away {fmt(left[1], 4)}",
        "final result, %: "
        f"home {percent(final.home)} draw {percent(final.draw)} away {percent(final.away)}",
        f"most likely final result: {final.most_likely}",
        next_goal_line(next_goal(*rates, rho=rho, score=score, **now)),
    ]

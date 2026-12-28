import json
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, TypedDict

from golazo.data import espn, espn_team, names
from golazo.data.espn import Summary
from golazo.data.names import Team
from golazo.errors import GolazoError

NOT_PLAYABLE = (
    "STATUS_POSTPONED",
    "STATUS_CANCELED",
    "STATUS_ABANDONED",
    "STATUS_SUSPENDED",
    "STATUS_DELAYED",
)


class MatchTeam(TypedDict):
    id: str
    name: str


class Match(TypedDict):
    """match.json: open_run writes these keys and read_match requires them."""

    event_id: str
    league: str
    home: MatchTeam
    away: MatchTeam
    kickoff_utc: str
    venue: str
    state: str
    opened_utc: str


def slug(name: str) -> str:
    return names.normalise(name).replace(" ", "-")


def state_of(s: Summary) -> str:
    if s.status in NOT_PLAYABLE:
        raise GolazoError(f"match cannot be run: {s.status}")
    if s.state == "post":
        raise GolazoError(f"match is over: {s.status}")
    if s.state == "pre":
        confirmed = all(sum(p.starter for p in side.players) == 11 for side in (s.home, s.away))
        return "pre-confirmed" if confirmed else "pre-expected"
    if s.at_half_time:
        return "half-time"
    if s.clock is None:
        raise GolazoError("match is in play but the feed has no clock")
    return f"live-{s.clock[0]}"


def is_live(state: str) -> bool:
    return state == "half-time" or state.startswith("live-")


def find_fixture(a: Team, b: Team, *, on: date | None, now: datetime) -> tuple[str, str]:
    """The league and event id of the match in play, or else the next one, between two teams."""
    if a.league != b.league:
        raise GolazoError(f"{a.name} and {b.name} are in different leagues")
    pair = {a.espn_id: a.name, b.espn_id: b.name}
    today = now.date()
    days = [on] if on else [today + timedelta(days=shift) for shift in (-1, 0, 1)]
    over = None
    # The days run forwards and a pair meets once a day at most, so the first hit is the earliest.
    for day in days:
        for match in espn.scoreboard(a.league, day):
            if {match.home_id, match.away_id} != pair.keys():
                continue
            if match.state in ("pre", "in"):
                return a.league, match.event_id
            over = over or match
    # The fixtures list would give the return meeting, months away, without a word.
    if over:
        raise GolazoError(
            f"{pair[over.home_id]} v {pair[over.away_id]} on {over.kickoff:%Y-%m-%d}"
            f" is {over.status}; pass --date for a later meeting"
        )
    for fixture in espn_team.team_fixtures(a.espn_id):
        if (
            {fixture.home_id, fixture.away_id} == pair.keys()
            and fixture.league == a.league
            and on in (None, fixture.kickoff.date())
        ):
            return a.league, fixture.event_id
    raise GolazoError(f"no upcoming fixture between {a.name} and {b.name}")


def make_run_dir(
    root: Path,
    league: str,
    kickoff: datetime,
    home_name: str,
    away_name: str,
    state: str,
    now: datetime,
) -> Path:
    match_dir = root / "runs" / league / f"{kickoff:%Y-%m-%d}-{slug(home_name)}-v-{slug(away_name)}"
    name = f"{now:%H%M%S}-{state}"
    for suffix in ("", *(f"-{n}" for n in range(2, 100))):
        run_dir = match_dir / f"{name}{suffix}"
        try:
            run_dir.mkdir(parents=True)
        except FileExistsError:
            continue
        except OSError as exc:
            raise GolazoError(f"{run_dir}: cannot create the run folder: {exc}") from exc
        return run_dir
    raise GolazoError(f"{match_dir / name}: this folder and its copies -2 to -99 all exist")


def open_run(first: str, second: str, *, on: date | None, now: datetime, root: Path) -> Path:
    league, event_id = find_fixture(names.find_team(first), names.find_team(second), on=on, now=now)
    summary = espn.summary(league, event_id)
    state = state_of(summary)
    home, away = summary.home, summary.away
    match: Match = {
        "event_id": event_id,
        "league": league,
        "home": {"id": home.team_id, "name": home.name},
        "away": {"id": away.team_id, "name": away.name},
        "kickoff_utc": summary.kickoff.isoformat(),
        "venue": summary.venue,
        "state": state,
        "opened_utc": now.isoformat(timespec="seconds"),
    }
    run_dir = make_run_dir(root, league, summary.kickoff, home.name, away.name, state, now)
    try:
        (run_dir / "match.json").write_text(json.dumps(match, indent=2) + "\n", "utf-8")
    except OSError as exc:
        shutil.rmtree(run_dir, ignore_errors=True)
        raise GolazoError(f"{run_dir}: cannot write match.json: {exc}") from exc
    return run_dir


def read_match(run_dir: Path) -> dict[str, Any]:
    try:
        match = json.loads((run_dir / "match.json").read_text("utf-8"))
    except FileNotFoundError as exc:
        raise GolazoError(f"{run_dir}: no match.json") from exc
    except (OSError, ValueError) as exc:
        raise GolazoError(f"{run_dir}: cannot read match.json: {exc}") from exc
    if not isinstance(match, dict):
        raise GolazoError(f"{run_dir}: cannot read match.json: not a JSON object")
    for key in Match.__annotations__:
        if key not in match:
            raise GolazoError(f"{run_dir}: match.json has no '{key}'")
    for side in ("home", "away"):
        for key in MatchTeam.__annotations__:
            if not isinstance(match[side], dict) or key not in match[side]:
                raise GolazoError(f"{run_dir}: match.json has no '{side}.{key}'")
    return match

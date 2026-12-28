import json
import math
import shutil
from collections.abc import Iterable, Mapping
from contextlib import suppress
from datetime import date, datetime, timedelta
from pathlib import Path
from types import NoneType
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
        confirmed = s.home.starting_eleven and s.away.starting_eleven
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


def read_object(run_dir: Path, name: str, keys: Iterable[str]) -> dict[str, Any]:
    """The JSON object in one of the run's files, which must have these keys."""
    try:
        found = json.loads((run_dir / name).read_text("utf-8"))
    except FileNotFoundError as exc:
        raise GolazoError(f"{run_dir}: {name} is missing") from exc
    except (OSError, ValueError) as exc:
        raise GolazoError(f"{run_dir}: cannot read {name}: {exc}") from exc
    if not isinstance(found, dict):
        raise GolazoError(f"{run_dir}: cannot read {name}: not a JSON object")
    for key in keys:
        if key not in found:
            raise GolazoError(f"{run_dir}: {name} has no '{key}'")
    return found


def require_keys(
    run_dir: Path, name: str, found: Mapping[str, Any], part: str, keys: Iterable[str]
) -> None:
    """Refuse one of the run's files whose `part` is not an object with these keys."""
    for key in keys:
        if not isinstance(found[part], dict) or key not in found[part]:
            raise GolazoError(f"{run_dir}: {name} has no '{part}.{key}'")


def has_file(run_dir: Path, name: str) -> bool:
    # Not Path.exists: from Python 3.14 it answers False for a file it cannot look up, such as one in
    # a folder it may not enter.
    try:
        (run_dir / name).stat()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise GolazoError(f"{run_dir}: cannot read {name}: {exc}") from exc
    return True


def read_match(run_dir: Path) -> dict[str, Any]:
    try:
        match = read_object(run_dir, "match.json", Match.__annotations__)
    except GolazoError as exc:
        if isinstance(exc.__cause__, FileNotFoundError):
            raise GolazoError(f"{run_dir}: no match.json") from exc
        raise
    for side in ("home", "away"):
        require_keys(run_dir, "match.json", match, side, MatchTeam.__annotations__)
    return match


def _typed(value: Any, *types: type) -> Any:
    # Not isinstance, which takes true for a number.
    if type(value) not in types:
        raise TypeError(f"expected {types[0].__name__}, got {type(value).__name__}")
    return value


def _number(value: Any) -> float:
    if not math.isfinite(_typed(value, float, int)):
        raise ValueError(f"expected a finite number, got {value}")
    return value


# ponytail: the types are checked and not the ranges, so a rate edited by hand to -1 is priced.
# Upgrade: a range for each figure.
def _baseline(found: Mapping[str, Any]) -> dict[str, Any]:
    """What the other commands read from baseline.json, and nothing else of it."""
    sides = ("home", "away")
    timing = [_number(share) for share in _typed(found["timing"], list)]
    if len(timing) != 6:
        raise ValueError(f"expected 6 shares in 'timing', got {len(timing)}")
    return {
        "event_id": _typed(found["event_id"], str),
        "rho": _number(found["rho"]),
        "timing": timing,
        "most_likely": _typed(found["most_likely"], str),
        "rates": {side: _number(found["rates"][side]) for side in sides},
        "red": {whose: _number(found["red"][whose]) for whose in ("own", "opp")},
        "players": {
            side: [
                {
                    "id": _typed(player["id"], str),
                    "name": _typed(player["name"], str),
                    "listed_position": _typed(player["listed_position"], str, NoneType),
                    "usual_position": _typed(player["usual_position"], str, NoneType),
                    "figure": None if player["figure"] is None else _number(player["figure"]),
                }
                for player in _typed(found["players"][side], list)
            ]
            for side in sides
        },
        "eleven": {
            side: None if ids is None else [_typed(one, str) for one in _typed(ids, list)]
            for side in sides
            for ids in [found["eleven"][side]]
        },
        "corners": {
            side: {
                "flag": _typed(corners["flag"], bool),
                **{
                    key: None if corners[key] is None else _number(corners[key])
                    for key in ("won", "conceded", "rank_won", "rank_conceded")
                },
            }
            for side in sides
            for corners in [found["corners"][side]]
        },
        "fit": {
            "half_life_days": _number(found["fit"]["half_life_days"]),
            "goal_weight": _number(found["fit"]["goal_weight"]),
            "version": _typed(found["fit"]["version"], str),
        },
    }


def read_baseline(run_dir: Path, event_id: str) -> dict[str, Any]:
    """What the other commands read from baseline.json, for this match."""
    name = "baseline.json"
    try:
        baseline = _baseline(read_object(run_dir, name, ()))
    except (GolazoError, KeyError, TypeError, ValueError, OverflowError) as exc:
        if isinstance(exc.__cause__, OSError):
            raise GolazoError(f"{exc}; run golazo sheet on this folder") from exc
        reason = f"missing {exc}" if isinstance(exc, KeyError) else exc.__cause__ or exc
        raise GolazoError(
            f"{run_dir}: {name} is not as golazo sheet writes it ({reason});"
            " open a new run with golazo open and run golazo sheet on it"
        ) from exc
    if baseline["event_id"] != event_id:
        raise GolazoError(
            f"{run_dir}: {name} is for match {baseline['event_id']}, not for this one ({event_id});"
            " run golazo sheet on this folder"
        )
    return baseline


def write_pair(run_dir: Path, what: str, first: tuple[str, str], last: tuple[str, str]) -> None:
    """Write two files, each given as its name and its text, so that `last` stands only beside its own `first`."""
    first_path, last_path = run_dir / first[0], run_dir / last[0]
    partial = [path.with_name(f"{path.name}.tmp") for path in (first_path, last_path)]
    unwanted = partial
    try:
        for path, (_, text) in zip(partial, (first, last), strict=True):
            path.write_text(text, "utf-8")
        # Up to here an earlier pair is whole, and a failure keeps it. From here on a failure
        # removes both files, and a kill leaves no `last`. So `last` is the file whose presence
        # tells the other commands that the pair is whole.
        last_path.unlink(missing_ok=True)
        unwanted = [*partial, first_path, last_path]
        partial[0].replace(first_path)
        partial[1].replace(last_path)
    except OSError as exc:
        for path in unwanted:
            with suppress(OSError):
                path.unlink()
        raise GolazoError(f"{run_dir}: cannot write {what}: {exc}") from exc

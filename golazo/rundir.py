import json
import math
import shutil
from collections.abc import Callable, Iterable, Mapping
from contextlib import suppress
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import NoneType
from typing import Any, TypedDict

from golazo.data import espn, espn_team, names
from golazo.data.espn import Summary
from golazo.data.names import Team
from golazo.errors import GolazoError
from golazo.grid import MAX_GOALS
from golazo.model import RHO_BOUND
from golazo.remainder import MOST_RED_OPP, MOST_RED_OWN

NOT_PLAYABLE = (
    "STATUS_POSTPONED",
    "STATUS_CANCELED",
    "STATUS_ABANDONED",
    "STATUS_SUSPENDED",
    "STATUS_DELAYED",
)
CAN_RESTART = ("STATUS_SUSPENDED", "STATUS_DELAYED")
# The files that rest on sheet.md and baseline.json. With any of them there, neither may change.
AFTER_SHEET = (
    "live.md",
    "notes-home.md",
    "notes-away.md",
    "match-so-far.md",
    "case-home.md",
    "case-away.md",
    "case-open.md",
    "case-tight.md",
    "wildcard.md",
    "rulings.md",
    "read.md",
)
NEW_RUN = "open a new run with golazo open"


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
        again = "; it can be opened with golazo open after the restart" if s.status in CAN_RESTART else ""
        raise GolazoError(f"match cannot be run: {s.status}{again}")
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
    advice = (
        f" on {on}; leave out --date for the next one" if on else "; if you know its day, pass it as --date YYYY-MM-DD"
    )
    raise GolazoError(f"no upcoming fixture between {a.name} and {b.name}{advice}")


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
            _drop_if_empty(match_dir)
            raise GolazoError(f"{run_dir}: cannot create the run folder: {exc}") from exc
        return run_dir
    raise GolazoError(f"{match_dir / name}: this folder and its copies -2 to -99 all exist")


def _drop_if_empty(match_dir: Path) -> None:
    # rmdir refuses a folder with anything in it, so the match's other runs are safe.
    with suppress(OSError):
        match_dir.rmdir()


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
        _drop_if_empty(run_dir.parent)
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


def require_keys(run_dir: Path, name: str, found: Mapping[str, Any], part: str, keys: Iterable[str]) -> None:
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


def after_sheet(run_dir: Path) -> str | None:
    """The first file there that rests on the sheet, or None while the sheet can still be written."""
    return next((name for name in AFTER_SHEET if has_file(run_dir, name)), None)


def read_match(run_dir: Path) -> dict[str, Any]:
    try:
        match = read_object(run_dir, "match.json", Match.__annotations__)
    except GolazoError as exc:
        if isinstance(exc.__cause__, FileNotFoundError):
            raise GolazoError(f"{run_dir}: no match.json") from exc
        raise
    for side in ("home", "away"):
        require_keys(run_dir, "match.json", match, side, MatchTeam.__annotations__)
    found = {key: match[key] for key in Match.__annotations__ if key not in ("home", "away")}
    found |= {f"{side}.{key}": match[side][key] for side in ("home", "away") for key in MatchTeam.__annotations__}
    wrong = next(((key, "text") for key, value in found.items() if not isinstance(value, str)), None)
    if wrong is None and not _is_moment(match["kickoff_utc"]):
        wrong = ("kickoff_utc", "a time with its zone")
    if wrong:
        key, wanted = wrong
        raise GolazoError(
            f"{run_dir}: match.json is not as golazo open writes it"
            f" ('{key}' must be {wanted}, not {found[key]!r}); {NEW_RUN}"
        )
    return match


def _is_moment(text: str) -> bool:
    try:
        moment = datetime.fromisoformat(text)
        # The first hours of year 1 and the last of 9999 can have no UTC time, which sheet and price need.
        moment.astimezone(UTC)
    except (ValueError, OverflowError):
        return False
    return moment.tzinfo is not None


def typed(value: Any, *types: type) -> Any:
    # Not isinstance, which takes true for a number.
    if type(value) not in types:
        raise TypeError(f"expected {types[0].__name__}, got {type(value).__name__}")
    return value


def is_chance(value: object) -> bool:
    # A market settled in play is a sum of grid cells. Before Python 3.12 it can round to a hair over one.
    return isinstance(value, (int, float)) and 0 <= round(value, 9) <= 1


def _number(value: Any) -> float:
    number: float = typed(value, float, int)
    if not math.isfinite(number):
        raise ValueError(f"expected a finite number, got {number}")
    return number


def _positive(value: Any, key: str, most: float) -> float:
    if not 0 < (number := _number(value)) <= most:
        raise ValueError(f"'{key}' must be above 0 and at most {most}, not {number}")
    return number


def _figure(value: Any, key: str) -> float:
    if not 0 <= (number := _number(value)) <= MAX_GOALS:
        raise ValueError(f"'{key}' must be from 0 to {MAX_GOALS}, not {number}")
    return number


def _rho(value: Any) -> float:
    if abs(rho := _number(value)) > RHO_BOUND:
        raise ValueError(f"'rho' must be from {-RHO_BOUND} to {RHO_BOUND}, not {rho}")
    return rho


def _timing(value: Any) -> list[float]:
    timing = [_number(share) for share in typed(value, list)]
    if len(timing) != 6:
        raise ValueError(f"expected 6 shares in 'timing', got {len(timing)}")
    for n, share in enumerate(timing):
        if not 0 <= share <= 1:
            raise ValueError(f"'timing[{n}]' must be from 0 to 1, not {share}")
    if not math.isclose(total := sum(timing), 1, abs_tol=1e-6):
        raise ValueError(f"'timing' must add up to 1, not {round(total, 9)}")
    return timing


# ponytail: MAX_GOALS, the most goals that score_grid counts for a side, bounds a rate and a player's
# figure. A rate near it is still priced low, because many of its goals are outside the grid. The largest
# in any fit of the five leagues from 2024/25 to December 2026 is 5.1. Upgrade: a higher MAX_GOALS,
# which lifts the bound too.
# ponytail: the corners and the fit have no range, so one of them edited by hand to -1 is printed.
# Upgrade: a range for each figure.
def _baseline(found: Mapping[str, Any]) -> dict[str, Any]:
    """What the other commands read from baseline.json, and nothing else of it."""
    sides = ("home", "away")
    return {
        "event_id": typed(found["event_id"], str),
        "rho": _rho(found["rho"]),
        "timing": _timing(found["timing"]),
        "most_likely": typed(found["most_likely"], str),
        "rates": {side: _positive(found["rates"][side], f"rates.{side}", MAX_GOALS) for side in sides},
        "red": {
            "own": _positive(found["red"]["own"], "red.own", MOST_RED_OWN),
            "opp": _positive(found["red"]["opp"], "red.opp", MOST_RED_OPP),
        },
        "players": {
            side: [
                {
                    "id": typed(player["id"], str),
                    "name": typed(player["name"], str),
                    "listed_position": typed(player["listed_position"], str, NoneType),
                    "usual_position": typed(player["usual_position"], str, NoneType),
                    "figure": None
                    if player["figure"] is None
                    else _figure(player["figure"], f"players.{side}[{n}].figure"),
                }
                for n, player in enumerate(typed(found["players"][side], list))
            ]
            for side in sides
        },
        "eleven": {
            side: None if ids is None else [typed(one, str) for one in typed(ids, list)]
            for side in sides
            for ids in [found["eleven"][side]]
        },
        "corners": {
            side: {
                "flag": typed(corners["flag"], bool),
                **{
                    key: None if corners[key] is None else _number(corners[key])
                    for key in ("won", "conceded", "rank_won", "rank_conceded")
                },
            }
            for side in sides
            for corners in [found["corners"][side]]
        },
        # None for a folder from before the reasons were saved.
        "reasons_in_the_rates": [typed(one, str) for one in typed(found["reasons_in_the_rates"], list)]
        if "reasons_in_the_rates" in found
        else None,
        "fit": {
            "half_life_days": _number(found["fit"]["half_life_days"]),
            "goal_weight": _number(found["fit"]["goal_weight"]),
            # A folder from before xG was used has no key, and 0 is what its fit did.
            "xg_weight": _number(found["fit"].get("xg_weight", 0.0)),
            "version": typed(found["fit"]["version"], str),
        },
    }


def _write_again(run_dir: Path, command: str) -> str:
    # Once a file rests on the sheet, sheet refuses the folder, and a new live.json would not be the
    # state that the workers read.
    return NEW_RUN if after_sheet(run_dir) else f"run golazo {command} on this folder"


def read_checked(
    run_dir: Path, name: str, command: str, check: Callable[[Mapping[str, Any]], dict[str, Any]]
) -> dict[str, Any]:
    """What `check` takes from one of the run's files, which `command` wrote."""
    try:
        return check(read_object(run_dir, name, ()))
    except (GolazoError, KeyError, TypeError, ValueError, OverflowError) as exc:
        if isinstance(exc.__cause__, OSError):
            raise GolazoError(f"{exc}; {_write_again(run_dir, command)}") from exc
        reason = f"missing {exc}" if isinstance(exc, KeyError) else exc.__cause__ or exc
        raise GolazoError(f"{run_dir}: {name} is not as golazo {command} writes it ({reason}); {NEW_RUN}") from exc


def read_baseline(run_dir: Path, event_id: str) -> dict[str, Any]:
    """What the other commands read from baseline.json, for this match."""
    name = "baseline.json"
    baseline = read_checked(run_dir, name, "sheet", _baseline)
    if baseline["event_id"] != event_id:
        raise GolazoError(
            f"{run_dir}: {name} is for match {baseline['event_id']}, not for this one ({event_id});"
            f" {_write_again(run_dir, 'sheet')}"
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

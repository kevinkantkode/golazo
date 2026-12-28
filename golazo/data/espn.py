import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from golazo.data import http
from golazo.errors import GolazoError

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
FULL_TIME = "STATUS_FULL_TIME"


@dataclass(frozen=True)
class Goal:
    """An own goal's team_id is the side credited with it, as in the feed."""

    minute: int
    team_id: str
    scorer: str
    penalty: bool
    own_goal: bool


@dataclass(frozen=True)
class BoardMatch:
    event_id: str
    kickoff: datetime
    state: str
    status: str
    home_id: str
    away_id: str
    home_goals: int | None
    away_goals: int | None
    goals: tuple[Goal, ...]
    reds: tuple[tuple[int, str, str], ...]
    home_shots: int | None
    away_shots: int | None
    home_sot: int | None
    away_sot: int | None
    home_corners: int | None
    away_corners: int | None


def parse_clock(text: str | None) -> tuple[int, int] | None:
    found = re.fullmatch(r"(\d+)'(?:\+(\d+)')?", text or "")
    return (int(found[1]), int(found[2] or 0)) if found else None


def band(minute: int) -> int:
    return min(max((minute - 1) // 15, 0), 5)


def scoreboard(league: str, day: date, *, cache: bool = False) -> list[BoardMatch]:
    url = f"{BASE}/{league}/scoreboard?dates={day:%Y%m%d}"
    board = http.get_json(url, cache=cache)
    try:
        return [_board_match(event) for event in board["events"]]
    except (KeyError, TypeError, ValueError) as exc:
        if cache:
            http.forget(url)
        reason = f"missing {exc}" if isinstance(exc, KeyError) else exc
        raise GolazoError(f"ESPN scoreboard {league} {day}: {reason}") from exc


def _board_match(event: dict[str, Any]) -> BoardMatch:
    competition = _first(event, "competitions")
    state, status = event["status"]["type"]["state"], event["status"]["type"]["name"]
    sides = {side["homeAway"]: side for side in competition["competitors"]}
    home, away = sides["home"], sides["away"]
    # Before kick-off the feed shows a score of "0", which is not a result.
    started = state != "pre"
    details = competition["details"] if started else []

    def score(side: dict[str, Any]) -> int | None:
        return int(side["score"]) if started else None

    def total(side: dict[str, Any], name: str) -> int | None:
        totals = {entry["name"]: entry["displayValue"] for entry in side.get("statistics", [])}
        if not started or (name not in totals and status != FULL_TIME):
            return None
        return int(totals[name])

    return BoardMatch(
        event_id=event["id"],
        kickoff=datetime.fromisoformat(event["date"]).astimezone(UTC),
        state=state,
        status=status,
        home_id=home["team"]["id"],
        away_id=away["team"]["id"],
        home_goals=score(home),
        away_goals=score(away),
        goals=tuple(
            Goal(_minute(d), d["team"]["id"], _player(d), d["penaltyKick"], d["ownGoal"])
            for d in details
            if d["scoringPlay"]
        ),
        # A red card with no player is not a player sent off (probably staff): the season file
        # does not count the one in event 706463, fra.1 2024-09-22.
        reds=tuple(
            (_minute(d), d["team"]["id"], _player(d))
            for d in details
            if d["redCard"] and d.get("athletesInvolved")
        ),
        home_shots=total(home, "totalShots"),
        away_shots=total(away, "totalShots"),
        home_sot=total(home, "shotsOnTarget"),
        away_sot=total(away, "shotsOnTarget"),
        home_corners=total(home, "wonCorners"),
        away_corners=total(away, "wonCorners"),
    )


def _first(node: dict[str, Any], key: str) -> dict[str, Any]:
    """The first entry of a list; an empty list counts as a missing key."""
    if not node[key]:
        raise KeyError(key)
    entry: dict[str, Any] = node[key][0]
    return entry


def _minute(detail: dict[str, Any]) -> int:
    text = detail["clock"]["displayValue"]
    clock = parse_clock(text)
    if clock is None:
        raise ValueError(f"unreadable clock '{text}'")
    return clock[0]


def _player(detail: dict[str, Any]) -> str:
    name: str = _first(detail, "athletesInvolved")["displayName"]
    return name

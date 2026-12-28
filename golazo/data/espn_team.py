from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from golazo.data.espn import BASE, FULL_TIME, display_name, first, read


@dataclass(frozen=True)
class ResultRef:
    event_id: str
    date: date
    home_id: str
    away_id: str
    home_goals: int
    away_goals: int


@dataclass(frozen=True)
class Fixture:
    event_id: str
    kickoff: datetime
    status: str
    league: str
    competition: str
    home_id: str
    away_id: str
    home_name: str
    away_name: str


@dataclass(frozen=True)
class SquadPlayer:
    """position is None when the feed gives none."""

    athlete_id: str
    name: str
    position: str | None
    appearances: int
    goals: int
    assists: int
    shots: int
    shots_on_target: int


@dataclass(frozen=True)
class TableRow:
    team_id: str
    name: str
    rank: int
    played: int
    points: int
    goals_for: int
    goals_against: int
    zone: str | None


def team_results(league: str, team_id: str) -> list[ResultRef]:
    """The team's finished league matches this season, newest first."""
    url = f"{BASE}/{league}/teams/{team_id}/schedule"
    results = read(
        f"ESPN results {league} {team_id}",
        url,
        # A postponed or abandoned match is not a result, as in history.top_up.
        lambda d: [
            _result(event)
            for event in d["events"]
            if _status(event) == FULL_TIME
        ],
    )
    return sorted(results, key=lambda result: result.date, reverse=True)


def team_fixtures(team_id: str) -> list[Fixture]:
    """The team's upcoming matches in every competition, soonest first."""
    url = f"{BASE}/all/teams/{team_id}/schedule?fixture=true"
    fixtures = read(f"ESPN fixtures {team_id}", url, lambda d: [_fixture(e) for e in d["events"]])
    return sorted(fixtures, key=lambda fixture: fixture.kickoff)


def roster(league: str, team_id: str) -> list[SquadPlayer]:
    url = f"{BASE}/{league}/teams/{team_id}/roster"
    return read(
        f"ESPN roster {league} {team_id}", url, lambda d: [_squad_player(a) for a in d["athletes"]]
    )


def standings(league: str) -> list[TableRow]:
    """The league table in rank order."""
    # Not under BASE: this one is /apis/v2, not /apis/site/v2.
    url = f"https://site.api.espn.com/apis/v2/sports/soccer/{league}/standings"
    table = read(
        f"ESPN standings {league}",
        url,
        lambda d: [_table_row(e) for e in first(d, "children")["standings"]["entries"]],
    )
    return sorted(table, key=lambda row: row.rank)


def _kickoff(event: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(event["date"]).astimezone(UTC)


def _status(event: dict[str, Any]) -> str:
    status: str = first(event, "competitions")["status"]["type"]["name"]
    return status


def _sides(event: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    sides = {side["homeAway"]: side for side in first(event, "competitions")["competitors"]}
    return sides["home"], sides["away"]


def _result(event: dict[str, Any]) -> ResultRef:
    home, away = _sides(event)
    return ResultRef(
        event_id=event["id"],
        date=_kickoff(event).date(),
        home_id=home["team"]["id"],
        away_id=away["team"]["id"],
        home_goals=int(home["score"]["value"]),
        away_goals=int(away["score"]["value"]),
    )


def _fixture(event: dict[str, Any]) -> Fixture:
    home, away = _sides(event)
    return Fixture(
        event_id=event["id"],
        kickoff=_kickoff(event),
        status=_status(event),
        league=event["league"]["slug"],
        competition=event["league"]["abbreviation"],
        home_id=home["team"]["id"],
        away_id=away["team"]["id"],
        home_name=display_name(home["team"]),
        away_name=display_name(away["team"]),
    )


def _squad_player(athlete: dict[str, Any]) -> SquadPlayer:
    # Only a player who has not played has no statistics, so only then is a count a zero.
    played = athlete.get("statistics")
    categories = played["splits"]["categories"] if played is not None else []
    stats = {stat["name"]: stat["value"] for category in categories for stat in category["stats"]}

    def count(name: str) -> int:
        return int(stats[name]) if played is not None else 0

    return SquadPlayer(
        athlete_id=athlete["id"],
        name=display_name(athlete),
        # As for a match: the feed can leave a player's position out.
        position=(athlete.get("position") or {}).get("abbreviation"),
        appearances=count("appearances"),
        goals=count("totalGoals"),
        assists=count("goalAssists"),
        shots=count("totalShots"),
        shots_on_target=count("shotsOnTarget"),
    )


def _table_row(entry: dict[str, Any]) -> TableRow:
    stats = {stat["name"]: stat["displayValue"] for stat in entry["stats"]}
    return TableRow(
        team_id=entry["team"]["id"],
        name=display_name(entry["team"]),
        rank=int(stats["rank"]),
        played=int(stats["gamesPlayed"]),
        points=int(stats["points"]),
        goals_for=int(stats["pointsFor"]),
        goals_against=int(stats["pointsAgainst"]),
        zone=(entry.get("note") or {}).get("description"),
    )

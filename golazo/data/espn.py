import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, TypeVar

from golazo.data import http
from golazo.errors import GolazoError, NotSettled

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
FULL_TIME = "STATUS_FULL_TIME"
BETTING_KEYS = ("odds", "pickcenter", "news", "article", "videos")
# What reading a body of the wrong shape raises.
UNREADABLE = (AttributeError, KeyError, TypeError, ValueError)
# For a gap that the feed can fill by itself within minutes.
TRY_AGAIN = "run the command again in a minute"

T = TypeVar("T")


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


@dataclass(frozen=True)
class Player:
    """red means sent off while on the pitch, at off_minute: the side is a man short.

    A card shown on the bench, or after being substituted, does not set it.
    position is where he started, SUB for a substitute, and None when the feed gives none.
    """

    athlete_id: str
    name: str
    starter: bool
    position: str | None
    on_minute: int | None
    off_minute: int | None
    shots: int
    shots_on_target: int
    goals: int
    assists: int
    yellow: bool
    red: bool

    @property
    def minutes(self) -> int:
        """Minutes played in a finished match. In play it is too high: nothing here has the clock."""
        end = 90 if self.off_minute is None else min(self.off_minute, 90)
        if self.starter:
            return end
        return 0 if self.on_minute is None else max(end - self.on_minute, 0)


@dataclass(frozen=True)
class Side:
    team_id: str
    name: str
    formation: str | None
    goals: int | None
    players: tuple[Player, ...]
    totals: dict[str, float]

    @property
    def starting_eleven(self) -> tuple[Player, ...] | None:
        """The starters, or None: a squad without eleven of them is not a team sheet yet."""
        starters = tuple(player for player in self.players if player.starter)
        return starters if len(starters) == 11 else None


@dataclass(frozen=True)
class Event:
    """An own goal's team_id is the side credited with it, as in the feed."""

    minute: int
    added: int
    kind: str
    team_id: str | None
    players: tuple[str, ...]
    text: str


@dataclass(frozen=True)
class Play:
    minute: int
    added: int
    kind: str | None
    team: str | None
    text: str
    # Where on the pitch, each from 0 to 100. Both are None without a usable position.
    x: float | None = None
    y: float | None = None


@dataclass(frozen=True)
class RecentGame:
    date: date
    competition: str
    opponent_id: str
    home: bool
    goals_for: int
    goals_against: int
    opponent_name: str


@dataclass(frozen=True)
class Summary:
    event_id: str
    league: str
    kickoff: datetime
    venue: str
    state: str
    status: str
    clock: tuple[int, int] | None
    home: Side
    away: Side
    events: tuple[Event, ...]
    plays: tuple[Play, ...]
    recent: dict[str, tuple[RecentGame, ...]]

    @property
    def at_half_time(self) -> bool:
        whistles = [e.kind for e in self.events if e.kind in ("halftime", "start-2nd-half")]
        return self.state == "in" and whistles[-1:] == ["halftime"]


def parse_clock(text: str | None) -> tuple[int, int] | None:
    found = re.fullmatch(r"(\d+)'(?:\+(\d+)')?", text or "")
    return (int(found[1]), int(found[2] or 0)) if found else None


def band(minute: int) -> int:
    return min(max((minute - 1) // 15, 0), 5)


def scoreboard(league: str, day: date, *, cache: bool = False) -> list[BoardMatch]:
    url = f"{BASE}/{league}/scoreboard?dates={day:%Y%m%d}"
    return read(
        f"ESPN scoreboard {league} {day}",
        url,
        lambda board: [_board_match(event) for event in board["events"]],
        cache=cache,
    )


def summary(league: str, event_id: str, *, cache: bool = False) -> Summary:
    url = f"{BASE}/{league}/summary?event={event_id}"
    return read(f"ESPN summary {event_id}", url, lambda raw: _summary(clean(raw)), cache=cache)


def result_odds(league: str, event_id: str) -> tuple[float, float, float] | None:
    """One bookmaker's decimal odds for home, draw and away, or None without three usable prices.

    The one reader of a betting key, for golazo gap alone: no worker may see what it returns.
    """
    return read(f"ESPN odds {event_id}", f"{BASE}/{league}/summary?event={event_id}", _result_odds)


def read(source: str, url: str, parse: Callable[[Any], T], *, cache: bool = False) -> T:
    """Fetch and parse one body. One of the wrong shape is an error naming its source, and is not kept."""
    try:
        body = http.get_json(url, cache=cache)
    except http.Refused as exc:
        raise GolazoError(f"{source}: {exc}") from exc
    try:
        return parse(body)
    except (*UNREADABLE, NotSettled) as exc:
        if cache:
            http.forget(url)
        reason = f"missing {exc}" if isinstance(exc, KeyError) else exc
        # Kept apart from a body of the wrong shape, so that a live command can read it again.
        kind = NotSettled if isinstance(exc, NotSettled) else GolazoError
        raise kind(f"{source}: {reason}") from exc


def _board_match(event: dict[str, Any]) -> BoardMatch:
    competition = first(event, "competitions")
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
            (_minute(d), d["team"]["id"], _player(d)) for d in details if d["redCard"] and d.get("athletesInvolved")
        ),
        home_shots=total(home, "totalShots"),
        away_shots=total(away, "totalShots"),
        home_sot=total(home, "shotsOnTarget"),
        away_sot=total(away, "shotsOnTarget"),
        home_corners=total(home, "wonCorners"),
        away_corners=total(away, "wonCorners"),
    )


def first(node: dict[str, Any], key: str) -> dict[str, Any]:
    """The first entry of a list; an empty list counts as a missing key."""
    if not node[key]:
        raise KeyError(key)
    entry: dict[str, Any] = node[key][0]
    return entry


def display_name(node: dict[str, Any]) -> str:
    """The name of a team or a player. The feed can send one with outer or doubled spaces."""
    return " ".join(node["displayName"].split())


def _clock(detail: dict[str, Any]) -> tuple[int, int]:
    text = detail["clock"]["displayValue"]
    clock = parse_clock(text)
    if clock is None:
        raise ValueError(f"unreadable clock '{text}'")
    return clock


def _minute(detail: dict[str, Any]) -> int:
    return _clock(detail)[0]


def _player(detail: dict[str, Any]) -> str:
    return display_name(first(detail, "athletesInvolved"))


def clean(raw: Any) -> Any:
    """Without the betting keys at any depth: the header repeats the odds."""
    if isinstance(raw, dict):
        return {key: clean(value) for key, value in raw.items() if key not in BETTING_KEYS}
    return [clean(value) for value in raw] if isinstance(raw, list) else raw


def _result_odds(raw: dict[str, Any]) -> tuple[float, float, float] | None:
    # A body that is no match summary must not pass for a match without odds.
    if "header" not in raw:
        raise KeyError("header")
    for offer in raw.get("pickcenter") or []:
        home, draw, away = (_decimal(offer.get(key)) for key in ("homeTeamOdds", "drawOdds", "awayTeamOdds"))
        if home is not None and draw is not None and away is not None:
            return home, draw, away
    return None


def _decimal(side: Any) -> float | None:
    """The decimal form of a side's American price: 150 wins 150 on 100, and -150 wins 100 on 150."""
    price = side.get("moneyLine") if isinstance(side, dict) else None
    # A bool is an int to Python, and no price.
    if isinstance(price, bool) or not isinstance(price, int | float) or not math.isfinite(price) or abs(price) < 100:
        return None
    return 1 + (price / 100 if price > 0 else 100 / -price)


def _summary(d: dict[str, Any]) -> Summary:
    header = d["header"]
    competition = first(header, "competitions")
    status = competition["status"]
    state = status["type"]["state"]
    plays = tuple(_play(line) for line in d.get("commentary") or [])
    clock = parse_clock(status.get("displayClock"))
    if clock is None and state == "in":
        clock = next(((p.minute, p.added) for p in reversed(plays) if p.minute), None)
    return Summary(
        event_id=header["id"],
        league=header["league"]["slug"],
        kickoff=datetime.fromisoformat(competition["date"]).astimezone(UTC),
        venue=d["gameInfo"]["venue"]["fullName"],
        state=state,
        status=status["type"]["name"],
        clock=clock,
        home=_side(d, competition, "home", state),
        away=_side(d, competition, "away", state),
        events=tuple(
            _event(event, at)
            for event in d.get("keyEvents") or []
            if (at := parse_clock(event["clock"]["displayValue"]))
        ),
        plays=plays,
        recent={
            entry["team"]["id"]: tuple(_recent_game(game, entry["team"]["id"]) for game in entry.get("events") or [])
            for entry in d.get("lastFiveGames") or []
        },
    )


def _side(d: dict[str, Any], competition: dict[str, Any], which: str, state: str) -> Side:
    def entry(entries: list[dict[str, Any]]) -> dict[str, Any]:
        return {one["homeAway"]: one for one in entries}[which]

    side = entry(competition["competitors"])
    sheet = entry(d["rosters"]) if d.get("rosters") else {}
    started = state != "pre"
    # Before kick-off the feed's team statistics are season figures.
    totals = entry(d["boxscore"]["teams"]).get("statistics") or [] if started else []
    return Side(
        team_id=side["team"]["id"],
        name=display_name(side["team"]),
        formation=sheet.get("formation"),
        goals=int(side["score"]) if started else None,
        players=tuple(_squad_player(p, started) for p in sheet.get("roster") or []),
        totals={total["name"]: float(total["displayValue"]) for total in totals},
    )


def _squad_player(p: dict[str, Any], started: bool) -> Player:
    stats = {stat["name"]: stat["value"] for stat in p.get("stats") or []}

    def count(name: str) -> int:
        # Nobody has done anything before kick-off, so only then is a missing count a zero.
        return int(stats[name] if started else stats.get(name, 0))

    plays = p.get("plays") or []
    if count("redCards") and not any(play["redCard"] for play in plays):
        raise NotSettled(f"no minute for {display_name(p['athlete'])}'s red card; {TRY_AGAIN}")
    moves = [play for play in plays if play["substitution"] or play["redCard"]]
    on_minute = off_minute = None
    on_pitch, red = p["starter"], False
    # On the same clock the substitution came first: nobody is substituted after being sent off.
    for play in sorted(moves, key=lambda play: (_clock(play), play["redCard"])):
        if on_pitch:
            off_minute, red = _minute(play), play["redCard"]
            break
        # A red card shown to a player on the bench takes nobody off the pitch.
        if play["substitution"]:
            on_minute, on_pitch = _minute(play), True
    return Player(
        athlete_id=p["athlete"]["id"],
        name=display_name(p["athlete"]),
        starter=p["starter"],
        # Event 401874772, ita.1, has nine substitutes without one.
        position=(p.get("position") or {}).get("abbreviation"),
        on_minute=on_minute,
        off_minute=off_minute,
        shots=count("totalShots"),
        shots_on_target=count("shotsOnTarget"),
        goals=count("totalGoals"),
        assists=count("goalAssists"),
        # The feed's count leaves out the first yellow of a player sent off for a second.
        yellow=count("yellowCards") > 0 or any(play.get("yellowCard") for play in plays),
        red=red,
    )


def _event(event: dict[str, Any], at: tuple[int, int]) -> Event:
    slug = event["type"]["type"]
    if slug.startswith(("goal", "penalty---scored", "own-goal")):
        kind = "goal"
    elif slug in ("substitution", "yellow-card", "red-card", "halftime", "start-2nd-half"):
        kind = slug
    else:
        kind = "other"
    return Event(
        minute=at[0],
        added=at[1],
        kind=kind,
        team_id=(event.get("team") or {}).get("id"),
        # A card for a member of staff may name nobody.
        players=tuple(display_name(who["athlete"]) for who in event.get("participants") or [] if who.get("athlete")),
        text=event.get("text") or "",
    )


def _play(line: dict[str, Any]) -> Play:
    minute, added = parse_clock(line["time"]["displayValue"]) or (0, 0)
    play = line.get("play")
    team = (play.get("team") or {}) if play else {}
    x, y = _position(play or {})
    return Play(
        minute=minute,
        added=added,
        kind=play["type"]["type"] if play else None,
        team=display_name(team) if team.get("displayName") else None,
        text=line["text"],
        x=x,
        y=y,
    )


def _position(play: dict[str, Any]) -> tuple[float | None, float | None]:
    given = (play.get("fieldPositionX"), play.get("fieldPositionY"))
    # A bool is an int to Python, and no position.
    usable = [v for v in given if isinstance(v, int | float) and not isinstance(v, bool) and 0 <= v <= 100]
    # Until 2025/26 both ran from 0 to 1, and 0, 0 stood for no position. Nobody shoots from there on today's
    # scale, and a feed that went back would give every shot a value near zero.
    if len(usable) == 2 and max(usable) > 1:
        return usable[0], usable[1]
    return None, None


def _recent_game(game: dict[str, Any], team_id: str) -> RecentGame:
    home = game["homeTeamId"] == team_id
    ours, theirs = ("home", "away") if home else ("away", "home")
    return RecentGame(
        date=datetime.fromisoformat(game["gameDate"]).astimezone(UTC).date(),
        competition=game["leagueName"],
        opponent_id=game[f"{theirs}TeamId"],
        home=home,
        goals_for=int(game[f"{ours}TeamScore"]),
        goals_against=int(game[f"{theirs}TeamScore"]),
        opponent_name=display_name(game["opponent"]),
    )

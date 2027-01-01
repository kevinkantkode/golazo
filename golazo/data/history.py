import csv
import io
import math
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import TypeVar

from golazo.data import espn, http, names
from golazo.errors import GolazoError

T = TypeVar("T")

REQUIRED = {"Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"}
# The files start in 1993/94.
FIRST_SEASON = 1993
# Before 2019/20 they do not have the average odds that _result_odds and _over_odds read.
FIRST_ODDS_SEASON = 2019


@dataclass(frozen=True)
class MatchRow:
    league: str
    date: date
    home: str
    away: str
    home_goals: int
    away_goals: int
    ht_home: int | None
    ht_away: int | None
    home_shots: int | None
    away_shots: int | None
    home_sot: int | None
    away_sot: int | None
    home_corners: int | None
    away_corners: int | None
    home_reds: int | None
    away_reds: int | None
    home_xg: float | None
    away_xg: float | None


@dataclass(frozen=True)
class Odds:
    """earlier names the markets, "result" and "over2.5", whose closing prices the file does not have:
    theirs are the prices collected before the close."""

    result: tuple[float, float, float] | None
    over25: tuple[float, float] | None
    earlier: frozenset[str] = frozenset()


class _BadLine(GolazoError):
    """Only the load functions know the URL, so they add it to this one."""


def season_code(season: int) -> str:
    # The code keeps two digits, so 26 would pass for 2026.
    if not FIRST_SEASON <= season <= 2099:
        raise GolazoError(f"season must be the four-digit year it starts in, not {season}")
    return f"{season % 100:02}{(season + 1) % 100:02}"


def season_name(season: int) -> str:
    return f"{season}/{(season + 1) % 100:02}"


def current_season(today: date) -> int:
    return today.year if today.month >= 7 else today.year - 1


def parse_season(league: str, text: str, *, strict: bool) -> list[MatchRow]:
    def match_row(row: dict[str, str]) -> MatchRow:
        return MatchRow(
            league=league,
            date=_date(row["Date"]),
            home=_team(league, row["HomeTeam"], strict=strict),
            away=_team(league, row["AwayTeam"], strict=strict),
            home_goals=int(row["FTHG"]),
            away_goals=int(row["FTAG"]),
            ht_home=_int(row, "HTHG"),
            ht_away=_int(row, "HTAG"),
            home_shots=_int(row, "HS"),
            away_shots=_int(row, "AS"),
            home_sot=_int(row, "HST"),
            away_sot=_int(row, "AST"),
            home_corners=_int(row, "HC"),
            away_corners=_int(row, "AC"),
            home_reds=_int(row, "HR"),
            away_reds=_int(row, "AR"),
            home_xg=_xg(row, "HxG"),
            away_xg=_xg(row, "AxG"),
        )

    return _parse(league, text, match_row)


def parse_odds(league: str, text: str) -> dict[tuple[date, str, str], Odds]:
    def match_odds(row: dict[str, str]) -> tuple[tuple[date, str, str], Odds]:
        home, away = (_team(league, row[side], strict=False) for side in ("HomeTeam", "AwayTeam"))
        result, result_earlier = _result_odds(row)
        over25, over25_earlier = _over_odds(row)
        before_close = {"result": result_earlier, "over2.5": over25_earlier}
        earlier = frozenset(market for market, found in before_close.items() if found)
        return (_date(row["Date"]), home, away), Odds(result, over25, earlier)

    return dict(_parse(league, text, match_odds))


def load_season(league: str, season: int, *, current: bool) -> list[MatchRow]:
    return _load(league, season, lambda text: parse_season(league, text, strict=current), current=current)


def load_odds(league: str, season: int, *, current: bool) -> dict[tuple[date, str, str], Odds]:
    return _load(league, season, lambda text: parse_odds(league, text), current=current)


def board_is_final(day: date, today: date) -> bool:
    """Whether what the feed says of a day's matches can be kept: its scoreboard, a match's summary.

    Yesterday's can still change: a late match, a corrected total.
    """
    return day < today - timedelta(days=1)


def top_up(league: str, rows: list[MatchRow], today: date) -> list[MatchRow]:
    # The last row's own date is read again: a file can stop part-way through a match day.
    day = rows[-1].date if rows else date(current_season(today), 8, 1)
    added: list[MatchRow] = []
    while day <= today:
        for match in espn.scoreboard(league, day, cache=board_is_final(day, today)):
            if match.status == espn.FULL_TIME:
                row = _board_row(league, match)
                if not any(same_match(known, row.home, row.away, row.date) for known in (*rows, *added)):
                    added.append(row)
        day += timedelta(days=1)
    return rows + sorted(added, key=lambda row: row.date)


def devig(odds: Sequence[float]) -> tuple[float, ...]:
    inverses = [1 / price for price in odds]
    total = sum(inverses)
    return tuple(inverse / total for inverse in inverses)


def same_match(row: MatchRow, home: str, away: str, day: date) -> bool:
    # The file and the feed can date a match a day apart.
    return (row.home, row.away) == (home, away) and abs(row.date - day) <= timedelta(days=1)


def _board_row(league: str, match: espn.BoardMatch) -> MatchRow:
    if match.home_goals is None or match.away_goals is None:
        raise GolazoError(f"{league}: finished match {match.event_id} has no score")
    scored = Counter(goal.team_id for goal in match.goals)
    by_half_time = Counter(goal.team_id for goal in match.goals if goal.minute <= 45)
    reds = Counter(team_id for _, team_id, _ in match.reds)
    # A goal missing from the list could belong to either half, so half-time is then unknown.
    all_listed = (scored[match.home_id], scored[match.away_id]) == (match.home_goals, match.away_goals)
    return MatchRow(
        league=league,
        date=match.kickoff.date(),
        home=match.home_id,
        away=match.away_id,
        home_goals=match.home_goals,
        away_goals=match.away_goals,
        ht_home=by_half_time[match.home_id] if all_listed else None,
        ht_away=by_half_time[match.away_id] if all_listed else None,
        home_shots=match.home_shots,
        away_shots=match.away_shots,
        home_sot=match.home_sot,
        away_sot=match.away_sot,
        home_corners=match.home_corners,
        away_corners=match.away_corners,
        home_reds=reds[match.home_id],
        away_reds=reds[match.away_id],
        home_xg=None,
        away_xg=None,
    )


def _load(league: str, season: int, parse: Callable[[str], T], *, current: bool) -> T:
    url = f"https://www.football-data.co.uk/mmz4281/{season_code(season)}/{names.LEAGUES[league]}.csv"
    # A finished season's file no longer changes; the current one gains rows every week.
    try:
        text = http.get_text(url, cache=not current)
    except http.Refused as exc:
        name = season_name(season)
        if exc.status != 404:
            raise GolazoError(f"{league}: season file {name}: {exc}") from exc
        absent = f"{league}: football-data has no file for the season {name}"
        if current:
            raise GolazoError(
                f"{absent} yet ({url}: HTTP 404); this works again once football-data publishes it"
            ) from exc
        raise GolazoError(f"{absent} ({url}: HTTP 404)") from exc
    if not _is_season_file(_reader(text)):
        http.forget(url)
        raise GolazoError(f"{league}: {url} is not a season file")
    try:
        return parse(text)
    except _BadLine as exc:
        advice = (
            ""
            if current
            else (
                "; the copy kept in the cache is at fault: once the source is corrected,"
                f" delete {http.cache_path(url)} and run again"
            )
        )
        raise GolazoError(f"{exc} ({url}){advice}") from exc


# In quotes, because Python 3.11 cannot subscript DictReader when it runs the line.
def _reader(text: str) -> "csv.DictReader[str]":
    # newline=None turns every kind of line ending into \n; the csv module refuses a bare \r.
    return csv.DictReader(io.StringIO(text, newline=None))


def _is_season_file(reader: "csv.DictReader[str]") -> bool:
    try:
        return set(reader.fieldnames or ()) >= REQUIRED
    except csv.Error:
        return False


def _parse(league: str, text: str, convert: Callable[[dict[str, str]], T]) -> list[T]:
    """Convert every row that has a score."""
    reader = _reader(text)
    if not _is_season_file(reader):
        raise GolazoError(f"{league}: not a season file")
    try:
        return [convert(row) for row in reader if row["FTHG"] and row["FTAG"]]
    except (ValueError, csv.Error) as exc:
        # DictReader's own line_num is one row behind when the csv module refuses a row.
        line = reader.reader.line_num
        raise _BadLine(f"{league}: season file line {line}: {exc}") from exc


def _date(text: str) -> date:
    year = "%Y" if len(text.rpartition("/")[2]) == 4 else "%y"
    return datetime.strptime(text, f"%d/%m/{year}").date()


def _team(league: str, name: str, *, strict: bool) -> str:
    team = names.by_csv_name(league, name)
    if team:
        return team.espn_id
    if strict:
        raise GolazoError(
            f"{league}: season file team '{name}' has no mapping; in the golazo repository run"
            f" python scripts/build_names.py {league}, and compare the names file with git before keeping it"
        )
    return f"csv:{name}"


def _int(row: dict[str, str], column: str) -> int | None:
    cell = row.get(column)
    return int(cell) if cell else None


def _float(row: dict[str, str], column: str) -> float | None:
    cell = row.get(column)
    return float(cell) if cell else None


def _xg(row: dict[str, str], column: str) -> float | None:
    # float() takes "nan" and "inf", and one of them stops the fit at any xG weight.
    xg = _float(row, column)
    return xg if xg is not None and math.isfinite(xg) and xg >= 0 else None


def _price(row: dict[str, str], column: str) -> float | None:
    # Decimal odds include the stake, so 1.0 or less is a mistake in the file (one row has 0.42).
    price = _float(row, column)
    return price if price is not None and price > 1.0 else None


def _result_odds(row: dict[str, str]) -> tuple[tuple[float, float, float] | None, bool]:
    """The prices, and whether they are the earlier ones."""
    # Closing prices first. A set is never mixed: its margin only means something as a whole.
    for earlier, columns in ((False, ("AvgCH", "AvgCD", "AvgCA")), (True, ("AvgH", "AvgD", "AvgA"))):
        home, draw, away = (_price(row, column) for column in columns)
        if home is not None and draw is not None and away is not None:
            return (home, draw, away), earlier
    return None, False


def _over_odds(row: dict[str, str]) -> tuple[tuple[float, float] | None, bool]:
    for earlier, columns in ((False, ("AvgC>2.5", "AvgC<2.5")), (True, ("Avg>2.5", "Avg<2.5"))):
        over, under = (_price(row, column) for column in columns)
        if over is not None and under is not None:
            return (over, under), earlier
    return None, False

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import accumulate, takewhile
from typing import TypeVar

from golazo.data import espn
from golazo.data.espn import BoardMatch, Goal, RecentGame
from golazo.data.espn_team import Fixture, TableRow
from golazo.data.history import MatchRow
from golazo.errors import GolazoError

T = TypeVar("T")

# The feed's zone labels, as seen in all five leagues on 2026-12-28. Each gap is to the edge of
# what a place secures: a relegation play-off place can still go down, so it counts as relegation,
# and "Champions League qualifying" (France) can still miss out, so it does not count.
CHAMPIONS_LEAGUE = ("Champions League",)
RELEGATION = ("Relegation", "Relegated", "Relegation playoff")
# Before a team has this many league matches its rank for corners says little, so it has no flag.
MIN_CORNER_MATCHES = 6
# The shortest run worth naming.
MIN_RUN = 3


@dataclass(frozen=True)
class Split:
    """Averages per match, except the two goals_minus_xg figures, which are totals.

    The xg and goals_minus_xg figures cover only the xg_played matches that have both sides' xG:
    a row topped up from a scoreboard has none. So goals_for less xg_for can disagree with
    goals_minus_xg_for. without_xg holds the other matches, oldest first.
    """

    played: int
    goals_for: float | None
    goals_against: float | None
    shots_for: float | None
    shots_against: float | None
    sot_for: float | None
    sot_against: float | None
    xg_for: float | None
    xg_against: float | None
    goals_minus_xg_for: float | None
    goals_minus_xg_against: float | None
    xg_played: int = 0
    without_xg: tuple[MatchRow, ...] = ()


@dataclass(frozen=True)
class Profile:
    """Shares of the matches played, and the average total goals."""

    played: int
    over25: float | None
    btts: float | None
    clean_sheets: float | None
    failed_to_score: float | None
    draws: float | None
    nil_nil: float | None
    avg_total: float | None


@dataclass(frozen=True)
class Timing:
    """Goals in each espn.band, and the share of them in the last band."""

    goals_for: tuple[int, ...]
    goals_against: tuple[int, ...]
    late_for: float | None
    late_against: float | None


@dataclass(frozen=True)
class Record:
    wins: int
    draws: int
    losses: int


@dataclass(frozen=True)
class GameState:
    """The penalties are goals: a miss is not in BoardMatch."""

    scored_first: Record
    conceded_first: Record
    ht_leading: Record
    ht_level: Record
    ht_trailing: Record
    leads_not_won: int
    penalties_for: int
    penalties_against: int


@dataclass(frozen=True)
class Corners:
    """flag is None, neither yes nor no, before MIN_CORNER_MATCHES matches with corner figures."""

    won: float | None
    conceded: float | None
    rank_won: int | None
    rank_conceded: int | None
    flag: bool | None


@dataclass(frozen=True)
class TableView:
    """A gap is the team's points minus the other row's, so it is negative when behind.

    gap_cl and gap_drop are to the nearest team across the zone's line: the zone's edge for a team
    outside it, and the first team outside for a team in it, which is what in_cl and in_drop say.
    """

    rank: int
    played: int
    points: int
    goal_difference: int
    games_left: int
    gap_first: int
    gap_cl: int | None
    gap_drop: int | None
    in_cl: bool = False
    in_drop: bool = False


@dataclass(frozen=True)
class ScheduleView:
    """to_play holds the fixtures dated before the match. The rest days count them as played."""

    to_play: tuple[Fixture, ...]
    days_since: int | None
    matches_last_14: int
    next: tuple[Fixture, ...]
    days_until_next: int | None


@dataclass(frozen=True)
class _Game:
    """A season row from one team's side: each pair is its own figure, then the opponent's."""

    row: MatchRow
    goals: tuple[int, int]
    half_time: tuple[int | None, int | None]
    shots: tuple[int | None, int | None]
    sot: tuple[int | None, int | None]
    corners: tuple[int | None, int | None]
    xg: tuple[float | None, float | None]


def scoring(
    rows: Sequence[MatchRow], team: str, *, venue: str | None = None, last: int | None = None
) -> Split:
    games = _games(rows, team, venue)
    if last is not None:
        games = games[-last:]
    with_xg = [g for g in games if None not in g.xg]
    return Split(
        played=len(games),
        goals_for=mean(g.goals[0] for g in games),
        goals_against=mean(g.goals[1] for g in games),
        shots_for=mean(g.shots[0] for g in games),
        shots_against=mean(g.shots[1] for g in games),
        sot_for=mean(g.sot[0] for g in games),
        sot_against=mean(g.sot[1] for g in games),
        xg_for=mean(g.xg[0] for g in with_xg),
        xg_against=mean(g.xg[1] for g in with_xg),
        goals_minus_xg_for=_goals_minus_xg((g.goals[0], g.xg[0]) for g in with_xg),
        goals_minus_xg_against=_goals_minus_xg((g.goals[1], g.xg[1]) for g in with_xg),
        xg_played=len(with_xg),
        without_xg=tuple(g.row for g in games if None in g.xg),
    )


def season_goals(rows: Sequence[MatchRow], team: str) -> int:
    return sum(g.goals[0] for g in _games(rows, team))


def own_goals_for(boards: Sequence[BoardMatch], team: str, team_goals: int) -> int | None:
    """None unless the boards list all of team_goals: one that is missing could be an own goal."""
    ours = [g for match in _finished(boards, team) for g in match.goals if g.team_id == team]
    return sum(g.own_goal for g in ours) if len(ours) == team_goals else None


def current_runs(
    rows: Sequence[MatchRow], team: str, *, venue: str | None = None
) -> tuple[tuple[str, int], ...]:
    """Every run of MIN_RUN or more matches that the latest match is part of, with its length."""
    # ponytail: rows hold one season, so a run that began in the last one is cut at the first match.
    # Upgrade: pass both seasons' rows and say in the sheet's label that a run can cross them.
    latest_first = [g.goals for g in reversed(_games(rows, team, venue))]

    def run(holds: Callable[[int, int], bool]) -> int:
        return len(list(takewhile(lambda goals: holds(*goals), latest_first)))

    wins = run(lambda ours, theirs: ours > theirs)
    draws = run(lambda ours, theirs: ours == theirs)
    defeats = run(lambda ours, theirs: ours < theirs)
    unbeaten = run(lambda ours, theirs: ours >= theirs)
    winless = run(lambda ours, theirs: ours <= theirs)
    found = (
        ("wins", wins),
        ("draws", draws),
        ("defeats", defeats),
        # The same matches under a second name say nothing new.
        ("unbeaten", unbeaten if unbeaten != wins else 0),
        ("winless", winless if winless not in (defeats, draws) else 0),
        ("scored in", run(lambda ours, _: ours > 0)),
        ("without scoring", run(lambda ours, _: ours == 0)),
        ("clean sheets", run(lambda _, theirs: theirs == 0)),
        ("conceded in", run(lambda _, theirs: theirs > 0)),
    )
    return tuple((name, length) for name, length in found if length >= MIN_RUN)


def profile(rows: Sequence[MatchRow], team: str, *, venue: str | None = None) -> Profile:
    scores = [g.goals for g in _games(rows, team, venue)]
    return Profile(
        played=len(scores),
        over25=mean(ours + theirs > 2 for ours, theirs in scores),
        btts=mean(ours > 0 and theirs > 0 for ours, theirs in scores),
        clean_sheets=mean(theirs == 0 for _, theirs in scores),
        failed_to_score=mean(ours == 0 for ours, _ in scores),
        draws=mean(ours == theirs for ours, theirs in scores),
        nil_nil=mean(ours == theirs == 0 for ours, theirs in scores),
        avg_total=mean(ours + theirs for ours, theirs in scores),
    )


def timing(boards: Sequence[BoardMatch], team: str) -> Timing:
    goals = [goal for match in _finished(boards, team) for goal in match.goals]
    ours = _by_band(goal for goal in goals if goal.team_id == team)
    theirs = _by_band(goal for goal in goals if goal.team_id != team)
    return Timing(ours, theirs, _late_share(ours), _late_share(theirs))


def game_state(boards: Sequence[BoardMatch], rows: Sequence[MatchRow], team: str) -> GameState:
    matches = _finished(boards, team)
    scored_first: list[int] = []
    conceded_first: list[int] = []
    leads_not_won = 0
    for match in matches:
        in_order = sorted(match.goals, key=lambda goal: goal.minute)
        steps = [1 if goal.team_id == team else -1 for goal in in_order]
        final = _own_first(match.home_id == team, match.home_goals, match.away_goals)
        # A goal missing from the list could have been the first, or have ended a lead.
        if not steps or (steps.count(1), steps.count(-1)) != final:
            continue
        margins = list(accumulate(steps))
        (scored_first if steps[0] == 1 else conceded_first).append(margins[-1])
        leads_not_won += max(margins) > 0 and margins[-1] <= 0

    # The margin at half-time, then at full time.
    halves = [
        (g.half_time[0] - g.half_time[1], g.goals[0] - g.goals[1])
        for g in _games(rows, team)
        if g.half_time[0] is not None and g.half_time[1] is not None
    ]
    penalties = [goal.team_id for match in matches for goal in match.goals if goal.penalty]
    return GameState(
        scored_first=_record(scored_first),
        conceded_first=_record(conceded_first),
        ht_leading=_record([end for half, end in halves if half > 0]),
        ht_level=_record([end for half, end in halves if half == 0]),
        ht_trailing=_record([end for half, end in halves if half < 0]),
        leads_not_won=leads_not_won,
        penalties_for=penalties.count(team),
        penalties_against=len(penalties) - penalties.count(team),
    )


def corners(rows: Sequence[MatchRow], team: str) -> Corners:
    # ponytail: corners are a flag for an outlier, not a model, so no probability is priced from them.
    # Upgrade: a count model, if the owner comes to rely on corners.
    teams = {side for row in rows for side in (row.home, row.away)}
    pairs = {side: [g.corners for g in _games(rows, side)] for side in teams | {team}}
    won = {side: mean(ours for ours, _ in counts) for side, counts in pairs.items()}
    conceded = {side: mean(theirs for _, theirs in counts) for side, counts in pairs.items()}
    ranks = _rank(won, team), _rank(conceded, team)
    counted = sum(ours is not None for ours, _ in pairs[team])
    # ponytail: teams level with each other all take the highest of their places, so four level at the
    # bottom of 20 all rank 17th and none is flagged. Upgrade: rank from the bottom as well.
    flag = any(rank is not None and (rank <= 3 or rank >= len(teams) - 2) for rank in ranks)
    return Corners(
        won=won[team],
        conceded=conceded[team],
        rank_won=ranks[0],
        rank_conceded=ranks[1],
        flag=flag if counted >= MIN_CORNER_MATCHES else None,
    )


def table_view(table: Sequence[TableRow], team: str) -> TableView:
    ranked = sorted(table, key=lambda row: row.rank)
    own = next((row for row in ranked if row.team_id == team), None)
    if own is None:
        raise GolazoError(f"team {team} is not in the league table")
    in_cl, in_drop = own.zone in CHAMPIONS_LEAGUE, own.zone in RELEGATION
    # The teams on the other side of each line, from which the nearest one is taken.
    across_cl = [row for row in ranked if (row.zone in CHAMPIONS_LEAGUE) != in_cl]
    across_drop = [row for row in ranked if (row.zone in RELEGATION) != in_drop]
    return TableView(
        rank=own.rank,
        played=own.played,
        points=own.points,
        goal_difference=own.goals_for - own.goals_against,
        games_left=2 * (len(table) - 1) - own.played,
        gap_first=own.points - ranked[0].points,
        gap_cl=own.points - across_cl[0 if in_cl else -1].points if across_cl else None,
        gap_drop=own.points - across_drop[-1 if in_drop else 0].points if across_drop else None,
        in_cl=in_cl,
        in_drop=in_drop,
    )


def schedule(
    recent: Sequence[RecentGame], fixtures: Sequence[Fixture], kickoff: datetime
) -> ScheduleView:
    day = kickoff.astimezone(UTC).date()
    played = [game.date for game in recent if game.date < day]
    in_order = sorted(fixtures, key=lambda f: f.kickoff)
    # A match just played can still be on the fixtures list. A side plays once a day at most.
    to_play = [f for f in in_order if f.kickoff.date() < day and f.kickoff.date() not in played]
    after = [f for f in in_order if f.kickoff > kickoff]
    before = [*played, *(f.kickoff.date() for f in to_play)]
    return ScheduleView(
        to_play=tuple(to_play),
        days_since=(day - max(before)).days if before else None,
        matches_last_14=sum(date >= day - timedelta(days=14) for date in before),
        next=tuple(after[:2]),
        days_until_next=(after[0].kickoff.date() - day).days if after else None,
    )


def _own_first(at_home: bool, home: T, away: T) -> tuple[T, T]:
    return (home, away) if at_home else (away, home)


def _games(rows: Sequence[MatchRow], team: str, venue: str | None = None) -> list[_Game]:
    """The team's matches, oldest first."""
    games = []
    for row in sorted(rows, key=lambda row: row.date):
        sides = {"home": row.home, "away": row.away}
        if team not in (sides.values() if venue is None else (sides[venue],)):
            continue
        at_home = row.home == team
        games.append(
            _Game(
                row=row,
                goals=_own_first(at_home, row.home_goals, row.away_goals),
                half_time=_own_first(at_home, row.ht_home, row.ht_away),
                shots=_own_first(at_home, row.home_shots, row.away_shots),
                sot=_own_first(at_home, row.home_sot, row.away_sot),
                corners=_own_first(at_home, row.home_corners, row.away_corners),
                xg=_own_first(at_home, row.home_xg, row.away_xg),
            )
        )
    return games


def _finished(boards: Sequence[BoardMatch], team: str) -> list[BoardMatch]:
    # A scoreboard also lists abandoned matches and matches in play, with their goals so far.
    return [
        match
        for match in boards
        if match.status == espn.FULL_TIME and team in (match.home_id, match.away_id)
    ]


def mean(values: Iterable[float | None]) -> float | None:
    """Over the values that are known. None when there are none."""
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def _goals_minus_xg(pairs: Iterable[tuple[int, float | None]]) -> float | None:
    differences = [goals - xg for goals, xg in pairs if xg is not None]
    return sum(differences) if differences else None


def _by_band(goals: Iterable[Goal]) -> tuple[int, ...]:
    bands = [espn.band(goal.minute) for goal in goals]
    return tuple(bands.count(number) for number in range(6))


def _late_share(by_band: tuple[int, ...]) -> float | None:
    return by_band[-1] / sum(by_band) if any(by_band) else None


def _record(margins: Sequence[int]) -> Record:
    return Record(
        wins=sum(margin > 0 for margin in margins),
        draws=sum(margin == 0 for margin in margins),
        losses=sum(margin < 0 for margin in margins),
    )


def _rank(figures: dict[str, float | None], team: str) -> int | None:
    own = figures[team]
    if own is None:
        return None
    return 1 + sum(figure > own for figure in figures.values() if figure is not None)

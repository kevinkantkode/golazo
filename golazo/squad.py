from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from golazo.data.espn import Player, Side, Summary
from golazo.data.espn_team import ResultRef, SquadPlayer
from golazo.errors import GolazoError
from golazo.teamstats import _mean

# The feed's team totals behind each style figure. Several are added together.
STYLE = {
    "possession": ("possessionPct",),
    "passes": ("totalPasses",),
    "crosses": ("totalCrosses",),
    "long_balls": ("totalLongBalls",),
    "tackles_interceptions": ("totalTackles", "interceptions"),
    "clearances": ("totalClearance",),
    "fouls": ("foulsCommitted",),
}
# ponytail: a fixed pull toward zero worth six full matches, the same for every position, so a
# single goal is over-read for a player with very few minutes. Against a regular with 900 minutes,
# one goal from one shot on target in 10 minutes ranks below two goals from five shots on target,
# but above one goal from four. Upgrade: shrink toward the player's season rate or a positional
# average, once a source for season minutes exists.
SHRINK_MINUTES = 540


@dataclass(frozen=True)
class PlayerLine:
    """The listed position, the season counts and the two shares of the squad's total come from the
    roster, and are None for a player who is not on it. The rest covers the minutes window.
    roster_behind is True when a window count is over the season's, which holds the window.

    figure is a scoring weight, not a rate: it is shrunk by minutes, which limits what one goal in
    a short appearance is worth but does not cancel it (see SHRINK_MINUTES). The per-90 figures
    are not shrunk.
    """

    athlete_id: str
    name: str
    listed_position: str | None
    usual_position: str | None
    starts: int
    minutes_share: float
    goals90: float
    assists90: float
    shots90: float
    sot90: float
    season_goals: int | None
    season_assists: int | None
    season_shots: int | None
    season_sot: int | None
    goal_share: float | None
    sot_share: float | None
    figure: float
    roster_behind: bool


@dataclass(frozen=True)
class Eleven:
    """Players are athlete ids. missing and new pair each with his share of the window's minutes."""

    usual: tuple[str, ...]
    usual_formation: str | None
    confirmed: tuple[str, ...] | None
    formation: str | None
    bench: tuple[str, ...]
    missing: tuple[tuple[str, float], ...]
    new: tuple[tuple[str, float], ...]
    reliable: bool


@dataclass(frozen=True)
class StartingEleven:
    """The team's starters in one match, in the feed's order."""

    date: date
    league: str
    opponent_id: str
    home: bool
    formation: str | None
    starters: tuple[Player, ...]


def minutes_window(results: Sequence[ResultRef], size: int = 10) -> list[ResultRef]:
    """The latest matches of a newest-first list."""
    return list(results[:size])


def scorer_figure(goals90: float, sot90: float, goals_per_sot: float) -> float:
    # ponytail: goals and shots on target, not xG, so it rewards volume over chance quality.
    # Upgrade: a source of player xG.
    return 0.5 * goals90 + 0.5 * goals_per_sot * sot90


def player_lines(
    window: Sequence[Summary], team: str, roster: Sequence[SquadPlayer], goals_per_sot: float
) -> list[PlayerLine]:
    """One line per player with minutes in the window, which holds finished matches, newest first."""
    line_ups = _line_ups(window, team)
    appearances: dict[str, list[Player]] = {}
    for players in line_ups:
        for player in players:
            appearances.setdefault(player.athlete_id, []).append(player)
    listed = {entry.athlete_id: entry for entry in roster}
    squad_goals = sum(entry.goals for entry in roster)
    squad_sot = sum(entry.shots_on_target for entry in roster)

    lines = []
    for athlete_id, games in appearances.items():
        minutes = sum(game.minutes for game in games)
        if minutes == 0:
            continue
        goals = sum(game.goals for game in games)
        assists = sum(game.assists for game in games)
        shots = sum(game.shots for game in games)
        sot = sum(game.shots_on_target for game in games)
        goals90, sot90 = 90 * goals / minutes, 90 * sot / minutes
        entry = listed.get(athlete_id)
        # Every count that the match feed and the roster both carry. Both cover this season's league
        # matches only, so the window can have more only when the roster is behind.
        behind = entry is not None and (
            goals > entry.goals
            or assists > entry.assists
            or shots > entry.shots
            or sot > entry.shots_on_target
        )
        lines.append(
            PlayerLine(
                athlete_id=athlete_id,
                name=games[0].name,
                listed_position=entry.position if entry else None,
                usual_position=_most_frequent(game.position for game in games if game.starter),
                starts=sum(game.starter for game in games),
                minutes_share=minutes / (90 * len(line_ups)),
                goals90=goals90,
                assists90=90 * assists / minutes,
                shots90=90 * shots / minutes,
                sot90=sot90,
                season_goals=entry.goals if entry else None,
                season_assists=entry.assists if entry else None,
                season_shots=entry.shots if entry else None,
                season_sot=entry.shots_on_target if entry else None,
                goal_share=entry.goals / squad_goals if entry and squad_goals else None,
                sot_share=entry.shots_on_target / squad_sot if entry and squad_sot else None,
                figure=scorer_figure(goals90, sot90, goals_per_sot)
                * minutes
                / (minutes + SHRINK_MINUTES),
                roster_behind=behind,
            )
        )
    return lines


def eleven(
    window: Sequence[Summary], team: str, current: Summary, lines: Sequence[PlayerLine]
) -> Eleven:
    """lines are that window's player_lines. With none, as in an empty window, missing and new are ()."""
    ranked = sorted(lines, key=lambda line: (-line.starts, -line.minutes_share, line.name))
    usual = tuple(line.athlete_id for line in ranked[:11])
    share = {line.athlete_id: line.minutes_share for line in lines}
    side = _side(current, team)
    confirmed = tuple(p.athlete_id for p in side.players if p.starter) if side.players else None
    missing: tuple[tuple[str, float], ...] = ()
    new: tuple[tuple[str, float], ...] = ()
    # With no line-up in the window nobody has a share of minutes: it is unknown, not under half.
    if confirmed is not None and lines:
        missing = tuple((one, share[one]) for one in usual if one not in confirmed)
        new = tuple((one, share.get(one, 0.0)) for one in confirmed if share.get(one, 0.0) < 0.5)
    return Eleven(
        usual=usual,
        usual_formation=_most_frequent(_side(summary, team).formation for summary in window),
        confirmed=confirmed,
        formation=side.formation if side.players else None,
        bench=tuple(p.athlete_id for p in side.players if not p.starter),
        missing=missing,
        new=new,
        reliable=len(_line_ups(window, team)) >= 3,
    )


def last_elevens(window: Sequence[Summary], team: str) -> list[StartingEleven]:
    """The latest two in the window, newest first. A squad without eleven starters is not one."""
    # ponytail: league matches only, as the window is, so the eleven of a cup match in between is not
    # seen. Upgrade: fetch the summaries of the team's matches in the other competitions too.
    found = []
    for summary in window:
        side = _side(summary, team)
        starters = tuple(player for player in side.players if player.starter)
        if len(starters) == 11:
            home = side is summary.home
            found.append(
                StartingEleven(
                    date=summary.kickoff.date(),
                    league=summary.league,
                    opponent_id=(summary.away if home else summary.home).team_id,
                    home=home,
                    formation=side.formation,
                    starters=starters,
                )
            )
    return found[:2]


def style(window: Sequence[Summary], team: str) -> dict[str, float | None]:
    """Means over the matches that have the figure. None when there are none."""
    totals = [_side(summary, team).totals for summary in window]
    return {
        figure: _mean(sum(t[key] for key in keys) for t in totals if all(key in t for key in keys))
        for figure, keys in STYLE.items()
    }


def _line_ups(window: Sequence[Summary], team: str) -> list[tuple[Player, ...]]:
    """One per match that has a line-up for the team: any other says nothing about who played."""
    return [side.players for summary in window if (side := _side(summary, team)).players]


def _side(summary: Summary, team: str) -> Side:
    for side in (summary.home, summary.away):
        if side.team_id == team:
            return side
    raise GolazoError(f"team {team} did not play in match {summary.event_id}")


def _most_frequent(values: Iterable[str | None]) -> str | None:
    """The first of them on a tie, which over a window is the most recent."""
    counts = Counter(value for value in values if value is not None)
    return max(counts, key=counts.__getitem__, default=None)

import json
from collections.abc import Collection, Iterable, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path
from statistics import fmean

from golazo import __version__, model, rundir, squad, teamstats
from golazo.data import espn, espn_team, history, names
from golazo.data.espn import BoardMatch, RecentGame, Side, Summary
from golazo.data.espn_team import Fixture, ResultRef, SquadPlayer, TableRow
from golazo.data.history import MatchRow
from golazo.errors import GolazoError
from golazo.grid import Markets, markets, score_grid
from golazo.remainder import RED_OPP, RED_OWN
from golazo.squad import Eleven, PlayerLine, StartingEleven
from golazo.teamstats import MIN_CORNER_MATCHES, Corners, Record

SECTIONS = (
    "Scoring",
    "Timing",
    "Game state",
    "Scoreline profile",
    "Style",
    "Players",
    "Eleven",
    "Schedule",
    "Table",
    "Corners",
)
BANDS = ("0-15", "16-30", "31-45+", "46-60", "61-75", "76-90+")
# ponytail: one typical spread of goals over the bands for every league, used until the boards hold
# MIN_TIMING_GOALS goals. Upgrade: each league's own spread, from its last full season.
FALLBACK_TIMING = (0.13, 0.15, 0.17, 0.16, 0.17, 0.22)
MIN_TIMING_GOALS = 100
# The standings and the roster cannot be cut off at the kickoff date, as the other figures are.
PUBLISHED = "as published when this sheet was written; may include matches from kickoff day on"
# What a warning's reason can be, with its printed words. The fit has shots on target and not shots, so `shots` is
# never in the rates. A gap between goals and shots on target is on the sheet's list and belongs under `other`.
REASONS = {
    "goals-vs-xg": "goals far from xG",
    "opponents": "the strength of the opponents",
    "small-sample": "a small sample",
    "line-up": "who plays",
    "penalties": "penalties",
    "red-card": "a sending-off in an earlier match",
    "recent-change": "a recent change",
    "shots": "shots",
}


@dataclass(frozen=True)
class _Team:
    """One side of the match: what was fetched for it, up to the day before kickoff, and its players.

    side and recent come from the current summary. fixtures leaves out what is called off.
    """

    league: str
    team_id: str
    name: str
    venue: str
    side: Side
    recent: tuple[RecentGame, ...]
    results: list[ResultRef]
    window: list[Summary]
    roster: list[SquadPlayer]
    fixtures: list[Fixture]
    lines: list[PlayerLine]
    eleven: Eleven


def fmt(value: float | int | None, places: int = 2) -> str:
    if value is None:
        return "N/A"
    return str(value) if isinstance(value, int) else f"{value:z.{places}f}"


def build_sheet(run_dir: Path, *, today: date) -> None:
    match = rundir.read_match(run_dir)
    if rundir.has_file(run_dir, "priced.md"):
        raise GolazoError(f"{run_dir}: already priced, and the prices rest on its sheet; {rundir.NEW_RUN}")
    if name := rundir.after_sheet(run_dir):
        raise GolazoError(f"{run_dir}: already has {name}, which rests on its sheet; {rundir.NEW_RUN}")
    league = match["league"]
    kickoff = datetime.fromisoformat(match["kickoff_utc"])
    day = kickoff.astimezone(UTC).date()
    settings, prior = model.load_settings()

    clubs = frozenset(team.espn_id for team in names.teams(league))
    season = history.current_season(today)
    before = history.load_season(league, season - 1, current=False)
    topped_up = history.top_up(league, history.load_season(league, season, current=True), today)
    rows = [row for row in topped_up if row.date < day]
    fitted = [*before, *rows]
    promoted = clubs - {team for row in before for team in (row.home, row.away)}
    strengths = model.fit(league, fitted, day, settings, promoted=promoted, prior=prior)
    rates = strengths.rates(match["home"]["id"], match["away"]["id"])
    priced = markets(score_grid(*rates, strengths.rho))

    fetched = espn.summary(league, match["event_id"])
    current = replace(fetched, home=_team_sheet(fetched.home), away=_team_sheet(fetched.away))
    teams = [
        _fetch_team(match["home"], "home", current.home, current, day, today, strengths.goals_per_sot),
        _fetch_team(match["away"], "away", current.away, current, day, today, strengths.goals_per_sot),
    ]
    boards = _boards(league, {result.date for team in teams for result in team.results}, today)
    table = espn_team.standings(league)

    lines = [
        f"SHEET {match['event_id']} {today} {match['home']['name']} {match['away']['name']}",
        "",
        "## Match",
        "",
        f"competition: {league}",
        f"kickoff: {kickoff.astimezone(UTC):%Y-%m-%d %H:%M} UTC",
        f"venue: {match['venue']}",
        f"state: {match['state']}",
        *(f"{team.name} minutes window: {fmt(len(team.window))}" for team in teams),
        "",
        "## Baseline",
        "",
        *_baseline(teams, clubs, strengths, before, rows, rates, priced),
    ]
    for team in teams:
        lines += ["", f"## {team.name}"]
        sections = _sections(team, rows, boards, table, kickoff)
        for heading, body in zip(SECTIONS, sections, strict=True):
            lines += ["", f"### {heading}", "", *body]

    baseline = {
        "event_id": match["event_id"],
        "league": league,
        "state": match["state"],
        "as_of": today.isoformat(),
        "home": {"id": teams[0].team_id, "name": teams[0].name},
        "away": {"id": teams[1].team_id, "name": teams[1].name},
        "rates": {"home": rates[0], "away": rates[1]},
        "rho": strengths.rho,
        "timing": _timing_weights(boards),
        "red": {"own": RED_OWN, "opp": RED_OPP},
        "goals_per_sot": strengths.goals_per_sot,
        "players": {team.venue: _players_json(team) for team in teams},
        "eleven": {team.venue: team.eleven.confirmed for team in teams},
        "corners": {team.venue: _corners_json(teamstats.corners(rows, team.team_id)) for team in teams},
        "probabilities": {
            "home": priced.home,
            "draw": priced.draw,
            "away": priced.away,
            "over25": priced.over25,
            "btts": priced.btts,
        },
        "most_likely": priced.most_likely,
        "reasons_in_the_rates": reasons_in_the_rates(strengths, fitted),
        "fit": {
            "half_life_days": settings.half_life_days,
            "goal_weight": settings.goal_weight,
            "xg_weight": settings.xg_weight,
            "version": __version__,
        },
    }
    rundir.write_pair(
        run_dir,
        "the sheet",
        ("sheet.md", "\n".join(lines) + "\n"),
        ("baseline.json", json.dumps(baseline, indent=2) + "\n"),
    )


def _team_sheet(side: Side) -> Side:
    # Read as a team sheet, a squad that is not one yet would report the usual starters as missing.
    return side if side.starting_eleven else replace(side, players=())


def _fetch_team(
    team: rundir.MatchTeam,
    venue: str,
    side: Side,
    current: Summary,
    day: date,
    today: date,
    goals_per_sot: float,
) -> _Team:
    team_id, league = team["id"], current.league
    results = [r for r in espn_team.team_results(league, team_id) if r.date < day]
    window = [
        espn.summary(league, result.event_id, cache=history.board_is_final(result.date, today))
        for result in squad.minutes_window(results)
    ]
    roster = espn_team.roster(league, team_id)
    lines = squad.player_lines(window, team_id, roster, goals_per_sot)
    return _Team(
        league=league,
        team_id=team_id,
        name=team["name"],
        venue=venue,
        side=side,
        recent=current.recent.get(team_id, ()),
        results=results,
        window=window,
        roster=roster,
        fixtures=[f for f in espn_team.team_fixtures(team_id) if f.status not in rundir.NOT_PLAYABLE],
        lines=sorted(lines, key=lambda line: line.minutes_share, reverse=True),
        eleven=squad.eleven(window, team_id, current, lines),
    )


def _boards(league: str, days: Iterable[date], today: date) -> list[BoardMatch]:
    """Every finished match on those days' scoreboards, once each."""
    found = {
        match.event_id: match
        for day in sorted(days)
        for match in espn.scoreboard(league, day, cache=history.board_is_final(day, today))
        if match.status == espn.FULL_TIME
    }
    return list(found.values())


def _timing_weights(boards: Sequence[BoardMatch]) -> list[float]:
    bands = [espn.band(goal.minute) for match in boards for goal in match.goals]
    if len(bands) < MIN_TIMING_GOALS:
        return list(FALLBACK_TIMING)
    return [bands.count(number) / len(bands) for number in range(len(BANDS))]


def _players_json(team: _Team) -> list[dict[str, str | float | None]]:
    with_line = {line.athlete_id for line in team.lines}
    return [
        {
            "id": line.athlete_id,
            "name": line.name,
            "listed_position": line.listed_position,
            "usual_position": line.usual_position,
            "figure": line.figure,
        }
        for line in team.lines
    ] + [
        {
            "id": player.athlete_id,
            "name": player.name,
            "listed_position": player.position,
            "usual_position": None,
            "figure": None,
        }
        for player in team.roster
        if player.athlete_id not in with_line
    ]


def _corners_json(corners: Corners) -> dict[str, float | None]:
    # The price prints the corners of a flagged team, so too few matches to say is a no there.
    return asdict(replace(corners, flag=bool(corners.flag)))


def _baseline(
    teams: Sequence[_Team],
    clubs: Collection[str],
    strengths: model.Fit,
    before: Sequence[MatchRow],
    rows: Sequence[MatchRow],
    rates: tuple[float, float],
    priced: Markets,
) -> list[str]:
    settings = strengths.settings
    fitted = [*before, *rows]
    # Each season on its own, or a season file that lost its xG would hide behind the other's matches.
    this, last = (sum(map(model.has_xg, season)) for season in (rows, before))
    xg = (
        f"xG has {fmt(settings.xg_weight)} of the weight in the {fmt(this + last)} of {fmt(len(fitted))} matches"
        f" that have it: {fmt(this)} of {fmt(len(rows))} this season, {fmt(last)} of {fmt(len(before))} last season"
        if settings.xg_weight
        else "xG is not used"
    )
    return [
        f"fitted on goals ({fmt(settings.goal_weight)}) and shots on target"
        f" ({fmt(1 - settings.goal_weight)}), half-life {settings.half_life_days:g} days; {xg}",
        f"league average goals: home {fmt(fmean(r.home_goals for r in fitted))},"
        f" away {fmt(fmean(r.away_goals for r in fitted))}"
        f" (the {fmt(len(fitted))} matches in the fit, this season and last)",
        f"home advantage: {fmt(strengths.home_advantage)} (multiplies the home side's goal rate)",
        *(f"goal rate of {team.name}: {fmt(rate)}" for team, rate in zip(teams, rates, strict=True)),
        "",
        *table_lines(
            ("team", "attack (higher scores more)", "defence (higher concedes more)"),
            (
                *(
                    (
                        team.name,
                        fmt(strengths.attack[team.team_id]),
                        fmt(strengths.defence[team.team_id]),
                    )
                    for team in teams
                ),
                # Defence is on a goals scale, not around 1, so it cannot be read without its mean.
                (
                    f"mean of the league's {fmt(len(clubs))} clubs",
                    fmt(fmean(strengths.attack[club] for club in clubs)),
                    fmt(fmean(strengths.defence[club] for club in clubs)),
                ),
            ),
        ),
        "",
        *table_lines(
            (f"{teams[0].name} win", "draw", f"{teams[1].name} win", "over 2.5", "both teams score"),
            [[fmt(p, 3) for p in (priced.home, priced.draw, priced.away, priced.over25, priced.btts)]],
        ),
        "",
        *_in_the_rates(strengths, fitted),
    ]


def _measures(settings: model.FitSettings, fitted: Sequence[MatchRow]) -> list[str]:
    """What this fit was made from."""
    measures = ["goals"]
    if settings.goal_weight < 1 and any(r.home_sot is not None or r.away_sot is not None for r in fitted):
        measures.append("shots on target")
    if settings.xg_weight > 0 and any(map(model.has_xg, fitted)):
        measures.append("xG")
    return measures


def reasons_in_the_rates(strengths: model.Fit, fitted: Sequence[MatchRow]) -> list[str]:
    """The codes of REASONS that the goal rates already allow for, as the sheet's list has them."""
    held = {"opponents"}
    if "xG" in _measures(strengths.settings, fitted):
        held.add("goals-vs-xg")
    return [reason for reason in REASONS if reason in held]


def _in_the_rates(strengths: model.Fit, fitted: Sequence[MatchRow]) -> list[str]:
    """What the goal rates already contain, so that nothing is argued into them a second time."""
    *others, last = _measures(strengths.settings, fitted)
    named = f"{', '.join(others)} and {last}" if others else last
    gap = "any gap between them or between one of them and" if others else "any gap between them and"
    factor = strengths.home_advantage
    # ponytail: the two figures for one venue hold for a side with as many matches at home as away. The ceiling
    # is a side early in the season with most of its matches at one venue. Upgrade: use its own matches at each.
    home, away = 2 * factor / (1 + factor), 2 / (1 + factor)
    return [
        "already in the goal rates, so no reason to move them:",
        f"- {named} over the season: how high or low they are, the totals and shares in Scoreline profile, such as"
        f" over 2.5, and {gap} the goal rates above. A gap counts for a side, for both sides together, for a split or"
        " for a scorer, in the last six and at this venue too."
        " Still open: the last six against the season, and a side's own level at this venue, totals and shares included,"
        " beyond what the last entry gives",
        "- how strong the opponents were",
        f"- playing at home or away, by the same factor for every side: {fmt(factor)} home against away."
        f" So, with as many matches at home as away, a side scores about {fmt(home)} times its season figure at home"
        f" and {fmt(away)} times away, and concedes the other way round."
        " Still open: a side whose own figures differ from that",
    ]


def _sections(
    team: _Team,
    rows: Sequence[MatchRow],
    boards: Sequence[BoardMatch],
    table: Sequence[TableRow],
    kickoff: datetime,
) -> tuple[list[str], ...]:
    """The bodies, in SECTIONS order."""
    own_boards = [match for match in boards if team.team_id in (match.home_id, match.away_id)]
    state = teamstats.game_state(own_boards, rows, team.team_id)
    coverage = f"matches on scoreboards: {fmt(len(own_boards))} of {fmt(len(team.results))}"

    halves = (state.ht_leading, state.ht_level, state.ht_trailing)
    half_time_known = any(record != Record(0, 0, 0) for record in halves)

    # With no board these counts are unknown, not zero.
    def counted(count: int) -> str:
        return fmt(count if own_boards else None)

    return (
        [
            *_scoring(team, rows),
            "",
            coverage,
            f"penalties scored: {counted(state.penalties_for)}",
            f"penalties conceded: {counted(state.penalties_against)}",
        ],
        _timing(own_boards, team.team_id, coverage),
        [
            coverage,
            "",
            *table_lines(
                ("situation", "won", "drawn", "lost"),
                (
                    _record("scored first", state.scored_first if own_boards else None),
                    _record("conceded first", state.conceded_first if own_boards else None),
                    _record("leading at half-time", state.ht_leading if half_time_known else None),
                    _record("level at half-time", state.ht_level if half_time_known else None),
                    _record("trailing at half-time", state.ht_trailing if half_time_known else None),
                ),
            ),
            "",
            f"matches led and not won: {counted(state.leads_not_won)}",
            f"sent off: {_sent_off(team, own_boards)}",
            f"opponent sent off: {_sent_off(team, own_boards, opponents=True)}",
            "both sent off lines: this season's league matches, from the scoreboards counted above",
            "the feed does not say whether a carded player was on the pitch, so a card shown on the bench"
            " or after a substitution is in them too",
        ],
        _profile(team, rows),
        [
            "average per match over the minutes window",
            "",
            *table_lines(
                ("figure", "average"),
                (
                    (figure.replace("tackles_", "tackles plus ").replace("_", " "), fmt(value))
                    for figure, value in squad.style(team.window, team.team_id).items()
                ),
            ),
        ],
        _players(team, rows, own_boards),
        _eleven(team),
        _schedule(team, rows, table, kickoff),
        _standing(table, team.team_id),
        _corners(rows, team.team_id),
    )


def _scoring(team: _Team, rows: Sequence[MatchRow]) -> list[str]:
    splits = (
        teamstats.scoring(rows, team.team_id),
        teamstats.scoring(rows, team.team_id, last=6),
        teamstats.scoring(rows, team.team_id, venue=team.venue),
    )
    figures = (
        ("goals for", [s.goals_for for s in splits]),
        ("goals against", [s.goals_against for s in splits]),
        ("shots for", [s.shots_for for s in splits]),
        ("shots against", [s.shots_against for s in splits]),
        ("shots on target for", [s.sot_for for s in splits]),
        ("shots on target against", [s.sot_against for s in splits]),
        ("xG for", [s.xg_for for s in splits]),
        ("xG against", [s.xg_against for s in splits]),
        ("goals minus xG for, total", [s.goals_minus_xg_for for s in splits]),
        ("goals minus xG against, total", [s.goals_minus_xg_against for s in splits]),
    )
    # The season holds every match of the other two splits.
    missing = [
        f"no xG for: {row.date} v {names.by_espn_id(row.league, opponent).name}"
        for row in splits[0].without_xg
        for opponent in (row.home, row.away)
        if opponent != team.team_id
    ]
    return [
        *table_lines(
            ("per match", "season", "last six", f"{team.venue} only"),
            (
                ("matches", *(f"played {fmt(s.played)}" for s in splits)),
                ("matches behind the xG rows", *(f"matches with xG {fmt(s.xg_played)}" for s in splits)),
                *((label, *map(fmt, values)) for label, values in figures),
            ),
        ),
        *(["", *missing] if missing else []),
    ]


def _timing(own_boards: Sequence[BoardMatch], team_id: str, coverage: str) -> list[str]:
    timing = teamstats.timing(own_boards, team_id)
    sides = (
        ("for", timing.goals_for, timing.late_for),
        ("against", timing.goals_against, timing.late_against),
    )
    return [
        coverage,
        "",
        *table_lines(
            ("goals", *BANDS, "share after minute 75"),
            (
                (label, *(fmt(count if own_boards else None) for count in counts), fmt(late))
                for label, counts, late in sides
            ),
        ),
    ]


def _record(situation: str, record: Record | None) -> tuple[str, ...]:
    counts = (record.wins, record.draws, record.losses) if record else (None, None, None)
    return (situation, *map(fmt, counts))


def _sent_off(team: _Team, own_boards: Sequence[BoardMatch], *, opponents: bool = False) -> str:
    # With no board it is unknown, not none.
    if not own_boards:
        return fmt(None)
    named = []
    for match in sorted(own_boards, key=lambda match: match.kickoff, reverse=True):
        opponent = match.away_id if match.home_id == team.team_id else match.home_id
        about = f"{match.kickoff:%Y-%m-%d} v {names.by_espn_id(team.league, opponent).name}"
        named += [
            f"{about}, {minute}'" if opponents else f"{about}, {player} {minute}'"
            for minute, team_id, player in sorted(match.reds)
            if team_id == (opponent if opponents else team.team_id)
        ]
    return "; ".join(named) or "none"


def _profile(team: _Team, rows: Sequence[MatchRow]) -> list[str]:
    profiles = (
        teamstats.profile(rows, team.team_id),
        teamstats.profile(rows, team.team_id, venue=team.venue),
    )
    figures = (
        ("over 2.5", [p.over25 for p in profiles]),
        ("both teams scored", [p.btts for p in profiles]),
        ("clean sheet", [p.clean_sheets for p in profiles]),
        ("failed to score", [p.failed_to_score for p in profiles]),
        ("drawn", [p.draws for p in profiles]),
        ("0-0", [p.nil_nil for p in profiles]),
        ("average total goals", [p.avg_total for p in profiles]),
    )
    return table_lines(
        ("share of matches", "season", f"{team.venue} only"),
        (
            ("matches", *(f"played {fmt(p.played)}" for p in profiles)),
            *((label, *map(fmt, values)) for label, values in figures),
        ),
    )


def _roster_goals(team: _Team, rows: Sequence[MatchRow], own_boards: Sequence[BoardMatch]) -> list[str]:
    """One line when the roster's goals and the own goals do not add up to the team's."""
    on_roster = sum(player.goals for player in team.roster)
    team_goals = teamstats.season_goals(rows, team.team_id)
    own_goals = teamstats.own_goals_for(own_boards, team.team_id, team_goals)
    short = team_goals - on_roster - (own_goals or 0)
    # An empty roster has no goals to compare: they are unknown, not zero.
    if not team.roster or short == 0:
        return []
    line = f"roster goals {fmt(on_roster)}, own goals for {fmt(own_goals)}, team league goals {fmt(team_goals)}"
    # With the own goals unknown, the difference could be all theirs.
    if own_goals is None:
        return [line]
    return [f"{line}: roster {fmt(abs(short))} {'short' if short > 0 else 'over'}"]


def _absent(team: _Team, coverage: str) -> list[str]:
    """One line naming the roster players who have played this season and not in the window."""
    # With no line-up in the window it is unknown who played in it.
    if not team.lines:
        return []
    in_window = {line.athlete_id for line in team.lines}
    # The feed's appearances include the substitute ones, so they are the total as they stand.
    found = sorted(
        (p for p in team.roster if p.appearances > 0 and p.athlete_id not in in_window),
        key=lambda p: (-p.appearances, p.name),
    )
    named = (
        f"{p.name} ({fmt(p.appearances)} {'appearance' if p.appearances == 1 else 'appearances'},"
        f" {fmt(p.goals)} {'goal' if p.goals == 1 else 'goals'})"
        for p in found
    )
    return [f"on the roster with no minutes in the window{coverage}: {', '.join(named)}"] if found else []


def _players(team: _Team, rows: Sequence[MatchRow], own_boards: Sequence[BoardMatch]) -> list[str]:
    behind = [line.name for line in team.lines if line.roster_behind]
    below = _roster_goals(team, rows, own_boards)
    if behind:
        below.append(f"season figures behind the window for: {', '.join(behind)}")
    size, known = len(team.window), len(squad.line_ups(team.window, team.team_id))
    coverage, did_not_play, elsewhere = "", "in the window", ""
    if 0 < known < size:
        coverage = f" ({fmt(known)} of its {fmt(size)} matches have a line-up)"
        did_not_play = "in the matches of the window that have a line-up"
        elsewhere = " they may have played in one that has none;"
    below += _absent(team, coverage)
    return [
        "starts, minutes share and the per-90 figures: over the minutes window",
        f"season columns and squad shares: from the feed's roster, {PUBLISHED};"
        " they can be a match behind or ahead of the window columns",
        "squad shares: of the goals scored, and of the shots put on target, by the players on the"
        " roster; own goals are not counted",
        "under the table, when they do not add up: the roster's goals and the own goals scored for the"
        " team, against the team's league goals; short is a roster that has not caught up with the latest"
        " match, or a scorer who is no longer on the roster, and the tool cannot tell which; over can be a"
        " match the sheet's league rows leave out; own goals for N/A means that the scoreboards did not"
        " list every goal, so the own goals are unknown and no verdict is given",
        "the players named under the table as on the roster with no minutes in the window have season"
        f" figures and no row because they did not play {did_not_play}, which does not mean that they are"
        f" unavailable;{elsewhere} coming on in added time counts as no minutes",
        "",
        *table_lines(
            (
                "player",
                "listed",
                "usual",
                "starts",
                "minutes share",
                "goals/90",
                "assists/90",
                "shots/90",
                "on target/90",
                "season goals",
                "season assists",
                "season shots",
                "season on target",
                "share of squad goals",
                "share of squad on target",
            ),
            (
                (
                    line.name,
                    line.listed_position or "N/A",
                    line.usual_position or "N/A",
                    *map(
                        fmt,
                        (
                            line.starts,
                            line.minutes_share,
                            line.goals90,
                            line.assists90,
                            line.shots90,
                            line.sot90,
                            line.season_goals,
                            line.season_assists,
                            line.season_shots,
                            line.season_sot,
                            line.goal_share,
                            line.sot_share,
                        ),
                    ),
                )
                for line in team.lines
            ),
        ),
        *(["", *below] if below else []),
    ]


def _eleven(team: _Team) -> list[str]:
    found = team.eleven
    known = {line.athlete_id: line.name for line in team.lines}
    known |= {player.athlete_id: player.name for player in team.side.players}

    def listed(ids: Iterable[str]) -> str:
        return ", ".join(known[one] for one in ids) or "N/A"

    def shares(pairs: Iterable[tuple[str, float]]) -> str:
        # With a team sheet and no line-up to set it against, who is missing is unknown, not nobody.
        if found.confirmed is not None and not team.lines:
            return "not available (no line-up in the window)"
        return ", ".join(f"{known[one]} {fmt(share)}" for one, share in pairs) or "none"

    lines = [f"usual eleven: {listed(found.usual)}", f"usual formation: {found.usual_formation or 'N/A'}"]
    if not found.reliable:
        lines.append("usual eleven unreliable: fewer than three matches with a line-up in the window")
    if found.confirmed is None:
        lines.append("confirmed eleven: team sheet not published")
    else:
        lines += [
            f"confirmed eleven: {listed(found.confirmed)}",
            f"confirmed formation: {found.formation or 'N/A'}",
            f"bench: {listed(found.bench)}",
        ]
    return [
        *lines,
        "",
        "after each name: the player's share of the team's minutes in the window",
        f"MISSING {shares(found.missing)}",
        f"NEW {shares(found.new)}",
        "",
        *_last_elevens(squad.last_elevens(team.window, team.team_id)),
    ]


def _last_elevens(elevens: Sequence[StartingEleven]) -> list[str]:
    if not elevens:
        return ["last eleven: not available"]
    lines = []
    for label, one in zip(("last eleven", "eleven before that"), elevens, strict=False):
        opponent = names.by_espn_id(one.league, one.opponent_id).name
        about = [f"{one.date} v {opponent}", "home" if one.home else "away"]
        if one.formation:
            about.append(one.formation)
        lines.append(f"{label} ({', '.join(about)}): {', '.join(p.name for p in one.starters)}")
    if len(elevens) == 2:
        last, before = ({player.athlete_id for player in one.starters} for one in elevens)
        lines.append(f"changes between them: {fmt(len(last - before))}")
    return lines


def _runs(rows: Sequence[MatchRow], team_id: str, venue: str | None = None) -> str:
    runs = teamstats.current_runs(rows, team_id, venue=venue)
    return ", ".join(f"{name} {fmt(length)}" for name, length in runs) or "none of three or more"


def _schedule(team: _Team, rows: Sequence[MatchRow], table: Sequence[TableRow], kickoff: datetime) -> list[str]:
    view = teamstats.schedule(team.recent, team.fixtures, kickoff)
    day = kickoff.astimezone(UTC).date()
    before = sorted((g for g in team.recent if g.date < day), key=lambda g: g.date, reverse=True)
    # The lookup's name comes first, so that a club has one spelling. It holds the five leagues only:
    # any other cup or European opponent has the feed's name.
    clubs = {club.espn_id: club.name for league in names.LEAGUES for club in names.teams(league)}
    ranks = {row.team_id: row.rank for row in table}

    def upcoming(heading: str, fixtures: Sequence[Fixture]) -> list[str]:
        listed = []
        for f in fixtures:
            at_home = f.home_id == team.team_id
            opponent, name = (f.away_id, f.away_name) if at_home else (f.home_id, f.home_name)
            listed.append(
                (
                    f"{f.kickoff:%Y-%m-%d}",
                    f.competition,
                    "home" if at_home else "away",
                    clubs.get(opponent, name),
                    fmt(ranks.get(opponent)),
                )
            )
        return table_lines((heading, "competition", "venue", "opponent", "league rank"), listed)

    # The rest days are those at kickoff, so a match that is still to come before it counts in them.
    to_play: list[str] = []
    with_them = and_them = ""
    if view.to_play:
        to_play = [*upcoming("still to be played before this match", view.to_play), ""]
        with_them = " (with the matches still to be played before this one)"
        and_them = f" and the {fmt(len(view.to_play))} still to be played before this one"
    return [
        f"league rank: the opponent's place in this league's table, {PUBLISHED};"
        " N/A for a club that is not in this league",
        "",
        *table_lines(
            ("last matches", "competition", "venue", "opponent", "result", "league rank"),
            (
                (
                    f"{game.date}",
                    game.competition,
                    "home" if game.home else "away",
                    clubs.get(game.opponent_id, game.opponent_name),
                    f"{fmt(game.goals_for)}-{fmt(game.goals_against)}",
                    fmt(ranks.get(game.opponent_id)),
                )
                for game in before
            ),
        ),
        "",
        f"league runs, this season: {_runs(rows, team.team_id)}",
        f"league runs {'at home' if team.venue == 'home' else 'away'}, this season:"
        f" {_runs(rows, team.team_id, team.venue)}",
        "",
        *to_play,
        f"days since the last match: {fmt(view.days_since)}{with_them}",
        # The feed stops at a handful of games, so a full list may hide an earlier one.
        f"matches in the last 14 days: {fmt(view.matches_last_14 if before else None)}"
        f" (of the {fmt(len(before))} the feed lists{and_them})",
        "",
        *upcoming("next matches", view.next),
        "",
        f"days until the next match: {fmt(view.days_until_next)}",
    ]


def _standing(table: Sequence[TableRow], team_id: str) -> list[str]:
    view = teamstats.table_view(table, team_id)
    if view.gap_cl is None:
        champions_league = f"Champions League places: {fmt(None)}"
    elif view.in_cl:
        champions_league = (
            f"in the Champions League places; {_points(view.gap_cl)} ahead of the first team outside them"
        )
    else:
        champions_league = f"{_points(-view.gap_cl)} behind the last Champions League place"
    if view.gap_drop is None:
        relegation = f"relegation zone: {fmt(None)}"
    elif view.in_drop:
        relegation = f"in the relegation zone; {_points(-view.gap_drop)} from safety"
    else:
        relegation = f"{_points(view.gap_drop)} above the relegation zone"
    return [
        PUBLISHED,
        "",
        f"rank: {fmt(view.rank)}",
        f"played: {fmt(view.played)}",
        f"points: {fmt(view.points)}",
        f"goal difference: {fmt(view.goal_difference)}",
        f"games left: {fmt(view.games_left)}",
        "",
        f"gap to first place (this team's points minus the leader's): {fmt(view.gap_first)}",
        champions_league,
        relegation,
    ]


def _points(count: int) -> str:
    return f"{fmt(count)} point{'' if count == 1 else 's'}"


def _corners(rows: Sequence[MatchRow], team_id: str) -> list[str]:
    corners = teamstats.corners(rows, team_id)
    flag = "yes" if corners.flag else "no"
    if corners.flag is None:
        flag = f"N/A (fewer than {fmt(MIN_CORNER_MATCHES)} league matches with corner figures)"
    return [
        *table_lines(
            ("corners", "per match", "league rank, 1 is the most"),
            (
                ("won", fmt(corners.won), fmt(corners.rank_won)),
                ("conceded", fmt(corners.conceded), fmt(corners.rank_conceded)),
            ),
        ),
        "",
        f"flag: {flag}",
    ]


def table_lines(head: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    return [f"| {' | '.join(cells)} |" for cells in (head, ["---"] * len(head), *rows)]

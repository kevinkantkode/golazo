from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from golazo import teamstats
from golazo.data import espn, espn_team, history
from golazo.data.espn import Goal, RecentGame
from golazo.data.espn_team import TableRow
from golazo.errors import GolazoError
from golazo.teamstats import Profile, Record, Split, TableView
from tests.conftest import FIXTURES

ROWS = history.parse_season("eng.1", (FIXTURES / "E0_2627.csv").read_text("utf-8-sig"), strict=True)
ARSENAL, PALACE, CHELSEA, FOREST, UNITED = "359", "384", "363", "393", "360"
FULHAM, SPURS, IPSWICH = "370", "367", "373"


@pytest.fixture
def boards(web):
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    return espn.scoreboard("eng.1", date(2026, 12, 27))


def test_scoring_season():
    s = teamstats.scoring(ROWS, ARSENAL)
    assert s.played == 16
    assert (s.goals_for, s.goals_against) == (1.75, 0.875)
    assert (s.shots_for, s.shots_against) == (13.4375, 12.3125)
    assert (s.sot_for, s.sot_against) == (5.0625, 3.1875)
    assert (s.xg_for, s.xg_against) == pytest.approx((28.27 / 16, 17.87 / 16))
    assert (s.goals_minus_xg_for, s.goals_minus_xg_against) == pytest.approx((-0.27, -3.87))


def test_scoring_by_venue_and_recent():
    assert teamstats.scoring(ROWS, ARSENAL, venue="away").goals_for == 1.125
    home = teamstats.scoring(ROWS, PALACE, venue="home")
    assert (home.played, home.goals_for, home.goals_against) == (7, pytest.approx(11 / 7), pytest.approx(17 / 7))
    last = teamstats.scoring(ROWS, ARSENAL, last=6)
    assert (last.played, last.goals_for, last.goals_against) == (6, pytest.approx(13 / 6), 1.5)
    assert (last.sot_for, last.sot_against) == (5.5, pytest.approx(25 / 6))
    assert last.xg_for == pytest.approx(12.13 / 6)


def test_no_matches_gives_none_not_zero():
    assert teamstats.scoring([], ARSENAL) == Split(0, *([None] * 10))
    assert teamstats.profile([], ARSENAL) == Profile(0, *([None] * 7))
    assert teamstats.corners([], ARSENAL) == teamstats.Corners(None, None, None, None, None)


def test_xg_is_none_when_no_row_has_it():
    bare = [replace(r, home_xg=None, away_xg=None) for r in ROWS]
    s = teamstats.scoring(bare, ARSENAL)
    assert s.xg_for is None and s.goals_minus_xg_for is None and s.goals_for == 1.75


def test_profile():
    assert teamstats.profile(ROWS, ARSENAL) == Profile(16, 0.5, 0.5, 0.4375, 0.0625, 0.25, 0.0, 2.625)
    assert teamstats.profile(ROWS, PALACE) == Profile(16, 0.75, 0.6875, 0.0625, 0.3125, 0.1875, 0.0625, 3.75)
    assert teamstats.profile(ROWS, PALACE, venue="home").avg_total == 4.0
    assert teamstats.profile(ROWS, ARSENAL, venue="away").avg_total == 2.0


def results(*scores):
    """One row per score, a day apart, oldest first: the venue, Arsenal's goals, the opponent's."""
    return [
        replace(
            ROWS[0],
            date=date(2026, 9, day),
            home=ARSENAL if venue == "home" else PALACE,
            away=PALACE if venue == "home" else ARSENAL,
            home_goals=ours if venue == "home" else theirs,
            away_goals=theirs if venue == "home" else ours,
        )
        for day, (venue, ours, theirs) in enumerate(scores, start=1)
    ]


@pytest.mark.parametrize(
    "scores, expected",
    [
        ([(2, 0), (1, 1), (0, 1), (0, 0)], (("winless", 3),)),
        (
            [(1, 0), (0, 1), (1, 1), (1, 1), (1, 1)],
            (("draws", 3), ("unbeaten", 3), ("winless", 4), ("scored in", 3), ("conceded in", 4)),
        ),
        ([(0, 1), (2, 1), (1, 0), (3, 1)], (("wins", 3), ("scored in", 3))),
        ([(1, 1), (2, 1), (1, 0), (3, 1)], (("wins", 3), ("unbeaten", 4), ("scored in", 4))),
        ([(1, 0), (0, 1), (0, 2), (0, 3)], (("defeats", 3), ("without scoring", 3), ("conceded in", 3))),
        (
            [(0, 1), (1, 0), (0, 0), (0, 0), (0, 0)],
            (("draws", 3), ("unbeaten", 4), ("without scoring", 3), ("clean sheets", 4)),
        ),
        ([(1, 0), (2, 0), (3, 0)], (("wins", 3), ("scored in", 3), ("clean sheets", 3))),
        ([(1, 0), (0, 1), (2, 2)], ()),
        ([(1, 0), (1, 0)], ()),
        ([], ()),
    ],
    ids=[
        "winless mixes draws and defeats",
        "a longer winless run than draws",
        "wins hide unbeaten",
        "unbeaten longer than wins",
        "defeats hide winless",
        "draws hide winless",
        "back to the first match",
        "none of three",
        "two matches",
        "no matches",
    ],
)
def test_current_runs(scores, expected):
    rows = results(*(("home", *score) for score in scores))
    assert teamstats.current_runs(rows, ARSENAL) == expected
    assert teamstats.current_runs(rows[::-1], ARSENAL) == expected


def test_current_runs_at_one_venue():
    rows = results(("away", 0, 1), ("home", 2, 0), ("away", 0, 1), ("home", 1, 0), ("away", 1, 2), ("home", 3, 0))
    assert teamstats.current_runs(rows, ARSENAL) == (("scored in", 3),)
    assert teamstats.current_runs(rows, ARSENAL, venue="home") == (
        ("wins", 3),
        ("scored in", 3),
        ("clean sheets", 3),
    )
    assert teamstats.current_runs(rows, ARSENAL, venue="away") == (("defeats", 3), ("conceded in", 3))


def test_season_goals():
    # 28 is 16 matches at 1.75, and 9 is eight away matches at 1.125, as in test_scoring.
    assert teamstats.season_goals(ROWS, ARSENAL) == 28
    assert teamstats.season_goals([row for row in ROWS if row.away == ARSENAL], ARSENAL) == 9
    assert teamstats.season_goals([], ARSENAL) == 0


def test_own_goals_for(boards):
    def match(*goals):
        return replace(boards[2], goals=tuple(Goal(10, team, "A", False, own) for team, own in goals))

    two = [match((ARSENAL, True), (PALACE, True), (ARSENAL, False)), match((ARSENAL, True))]
    assert teamstats.own_goals_for(two, ARSENAL, 3) == 2
    assert teamstats.own_goals_for(two, PALACE, 1) == 1
    assert teamstats.own_goals_for([], ARSENAL, 0) == 0
    # One of the four is not listed, and could be an own goal.
    assert teamstats.own_goals_for(two, ARSENAL, 4) is None


def test_timing(boards):
    chelsea = teamstats.timing(boards, CHELSEA)
    assert chelsea.goals_for == (1, 0, 0, 1, 1, 0) and chelsea.goals_against == (0, 0, 0, 0, 0, 1)
    assert (chelsea.late_for, chelsea.late_against) == (0.0, 1.0)
    palace = teamstats.timing(boards, PALACE)
    assert palace.goals_for == (0, 0, 0, 0, 0, 1) and palace.goals_against == (0, 0, 0, 0, 1, 0)
    assert teamstats.timing(boards, UNITED).goals_for == (0, 0, 0, 2, 0, 0)
    assert teamstats.timing(boards, FOREST).late_for is None


def test_an_own_goal_counts_for_the_side_credited(boards):
    match = replace(
        boards[2], goals=(Goal(71, ARSENAL, "A Defender", False, True), Goal(80, PALACE, "Axel Disasi", False, False))
    )
    assert teamstats.timing([match], ARSENAL).goals_for == (0, 0, 0, 0, 1, 0)
    assert teamstats.timing([match], PALACE).goals_for == (0, 0, 0, 0, 0, 1)


def test_game_state_from_boards(boards):
    assert teamstats.game_state(boards, [], CHELSEA).scored_first == Record(1, 0, 0)
    palace = teamstats.game_state(boards, [], PALACE)
    assert palace.conceded_first == Record(0, 1, 0) and palace.leads_not_won == 0
    arsenal = teamstats.game_state(boards, [], ARSENAL)
    assert arsenal.scored_first == Record(0, 1, 0) and arsenal.leads_not_won == 1
    assert (arsenal.penalties_for, arsenal.penalties_against) == (0, 0)


def test_penalties_are_counted(boards):
    match = replace(
        boards[2], goals=(Goal(71, ARSENAL, "Kai Havertz", True, False), Goal(80, PALACE, "Axel Disasi", False, False))
    )
    assert teamstats.game_state([match], [], ARSENAL).penalties_for == 1
    assert teamstats.game_state([match], [], PALACE).penalties_against == 1


def test_half_time_records():
    arsenal = teamstats.game_state([], ROWS, ARSENAL)
    assert (arsenal.ht_leading, arsenal.ht_level, arsenal.ht_trailing) == (
        Record(4, 2, 0),
        Record(7, 1, 0),
        Record(0, 1, 1),
    )
    palace = teamstats.game_state([], ROWS, PALACE)
    assert (palace.ht_leading, palace.ht_level, palace.ht_trailing) == (
        Record(2, 2, 0),
        Record(0, 1, 3),
        Record(1, 0, 7),
    )


def test_corners():
    palace = teamstats.corners(ROWS, PALACE)
    assert (palace.won, palace.conceded, palace.rank_won, palace.rank_conceded, palace.flag) == (
        2.9375,
        7.5,
        20,
        1,
        True,
    )
    arsenal = teamstats.corners(ROWS, ARSENAL)
    assert (arsenal.won, arsenal.conceded, arsenal.rank_won, arsenal.rank_conceded, arsenal.flag) == (
        5.0,
        4.3125,
        10,
        15,
        False,
    )


def test_table(web):
    web.add("soccer/eng.1/standings", "standings.json")
    table = espn_team.standings("eng.1")
    # First, over Aston Villa in 5th (28) and Fulham in 18th (13).
    assert teamstats.table_view(table, ARSENAL) == TableView(1, 17, 38, 14, 21, 0, 10, 25, in_cl=True)
    # In the zone, under Manchester United in 17th (14) and Liverpool in 4th (30).
    assert teamstats.table_view(table, FULHAM) == TableView(18, 17, 13, -12, 21, -25, -17, -1, in_drop=True)
    assert teamstats.table_view(table, PALACE) == TableView(19, 17, 13, -16, 21, -25, -17, -1, in_drop=True)
    spurs = teamstats.table_view(table, SPURS)
    assert (spurs.rank, spurs.points, spurs.gap_cl, spurs.gap_drop) == (11, 23, -7, 10)
    assert (spurs.in_cl, spurs.in_drop) == (False, False)
    no_zones = [replace(row, zone=None) for row in table]
    for team in (ARSENAL, FULHAM):
        view = teamstats.table_view(no_zones, team)
        assert (view.gap_cl, view.gap_drop, view.in_cl, view.in_drop) == (None, None, False, False)


def test_schedule(web):
    web.add("eng.1/summary?event=401878735", "summary_post.json")
    web.add("all/teams/359/schedule", "team_fixtures.json")
    recent = espn.summary("eng.1", "401878735").recent[ARSENAL]
    fixtures = espn_team.team_fixtures(ARSENAL)
    view = teamstats.schedule(recent, fixtures, datetime(2026, 12, 27, 19, 0, tzinfo=UTC))
    assert view.to_play == ()
    assert (view.days_since, view.matches_last_14, view.days_until_next) == (7, 2, 3)
    assert [f.event_id for f in view.next] == ["401879191", "401879185"]
    later = teamstats.schedule(recent, fixtures, datetime(2026, 12, 30, 19, 30, tzinfo=UTC))
    assert [f.event_id for f in later.next] == ["401879185", "401879177"]
    assert later.days_until_next == 3


def test_a_fixture_before_the_match_counts_for_the_rest_days(web):
    # Opened on 28 December for the match on 5 January, with two others to play first.
    web.add("all/teams/359/schedule", "team_fixtures.json")
    fixtures = espn_team.team_fixtures(ARSENAL)
    recent = [RecentGame(date(2026, 12, 26), "English Premier League", UNITED, True, 1, 0, "Manchester United")]
    kickoff = datetime(2027, 1, 5, 19, 30, tzinfo=UTC)
    view = teamstats.schedule(recent, fixtures, kickoff)
    assert [f.event_id for f in view.to_play] == ["401879191", "401879185"]
    assert (view.days_since, view.matches_last_14, view.days_until_next) == (3, 3, 3)
    assert [f.kickoff.date() for f in view.next] == [date(2027, 1, 8), date(2027, 1, 16)]
    # Once played, a match can be on both lists.
    played = [*recent, RecentGame(date(2027, 1, 2), "English Premier League", "373", True, 1, 0, "Ipswich Town")]
    view = teamstats.schedule(played, fixtures[1:], kickoff)
    assert (view.to_play, view.days_since, view.matches_last_14) == ((), 3, 2)


def test_schedule_with_nothing_known():
    view = teamstats.schedule([], [], datetime(2026, 12, 27, 19, 0, tzinfo=UTC))
    assert (view.to_play, view.days_since, view.matches_last_14, view.next, view.days_until_next) == (
        (),
        None,
        0,
        (),
        None,
    )


def test_no_matches_at_the_venue_gives_none_not_zero():
    away_only = [row for row in ROWS if row.away == ARSENAL]
    assert teamstats.scoring(away_only, ARSENAL, venue="home") == Split(0, *([None] * 10))
    assert teamstats.profile(away_only, ARSENAL, venue="home") == Profile(0, *([None] * 7))


def test_last_goes_by_date_not_by_row_order():
    assert teamstats.scoring(ROWS[::-1], ARSENAL, last=6) == teamstats.scoring(ROWS, ARSENAL, last=6)


def test_goals_minus_xg_leaves_out_goals_from_rows_without_xg():
    home, away = (next(r for r in ROWS if side(r) == ARSENAL) for side in (lambda r: r.home, lambda r: r.away))
    rows = [
        replace(home, home_goals=2, away_goals=1, home_xg=1.5, away_xg=0.25),
        # One side's xG alone is not used: the five xG values must cover the same matches.
        replace(away, home_goals=4, away_goals=3, home_xg=None, away_xg=2.0),
    ]
    s = teamstats.scoring(rows, ARSENAL)
    assert (s.played, s.xg_played) == (2, 1)
    assert (s.goals_for, s.xg_for, s.goals_minus_xg_for) == (2.5, 1.5, 0.5)
    assert (s.goals_against, s.xg_against, s.goals_minus_xg_against) == (2.5, 0.25, 0.75)
    assert s.without_xg == (rows[1],)
    assert teamstats.scoring(rows, ARSENAL, venue="home").without_xg == ()


@pytest.mark.parametrize("status", ["STATUS_ABANDONED", "STATUS_SECOND_HALF"])
def test_an_unfinished_match_is_not_counted(boards, status):
    match = replace(boards[2], status=status)
    assert teamstats.timing([match], ARSENAL) == teamstats.timing([], ARSENAL)
    assert teamstats.game_state([match], [], ARSENAL) == teamstats.game_state([], [], ARSENAL)


def test_goals_are_read_in_time_order(boards):
    match = replace(boards[2], goals=boards[2].goals[::-1])
    assert teamstats.game_state([match], [], ARSENAL).scored_first == Record(0, 1, 0)


def test_a_match_with_a_goal_missing_from_the_list_has_no_known_first_goal(boards):
    match = replace(boards[2], goals=boards[2].goals[1:])
    state = teamstats.game_state([match], [], PALACE)
    assert (state.scored_first, state.leads_not_won) == (Record(0, 0, 0), 0)


def test_a_row_without_half_time_scores_has_no_half_time_record():
    state = teamstats.game_state([], [replace(row, ht_home=None, ht_away=None) for row in ROWS], ARSENAL)
    assert state.ht_leading == state.ht_level == state.ht_trailing == Record(0, 0, 0)


def test_teams_level_on_corners_share_a_rank():
    # Eight teams: 9, 6, 6, 6, 5, 4, 4, 1 won.
    counts = [(9, 6), (6, 6), (5, 4), (4, 1)]
    rows = [
        replace(ROWS[0], home=f"h{i}", away=f"a{i}", home_corners=home, away_corners=away)
        for i, (home, away) in enumerate(counts)
    ]
    assert [teamstats.corners(rows, team).rank_won for team in ("h0", "a0", "h1", "a1", "h2", "h3", "a3")] == [
        1,
        2,
        2,
        2,
        5,
        6,
        8,
    ]
    unknown = [*rows, replace(ROWS[0], home="h4", away="a4", home_corners=None, away_corners=None)]
    assert teamstats.corners(unknown, "h4") == teamstats.Corners(None, None, None, None, None)
    assert teamstats.corners(unknown, "a3").rank_won == 8


def test_a_team_missing_from_the_table_is_an_error():
    with pytest.raises(GolazoError, match="team 359 is not in the league table"):
        teamstats.table_view([], ARSENAL)


def test_each_gap_is_to_the_nearest_team_across_the_line(web):
    web.add("soccer/eng.1/standings", "standings.json")
    # The relegation places are level in the fixture, which would hide the wrong choice.
    points = {FULHAM: 12, PALACE: 11, IPSWICH: 9}
    table = [replace(row, points=points.get(row.team_id, row.points)) for row in espn_team.standings("eng.1")]
    # From above the zone the gap is to 18th, and from any place inside it to 17th, on 14.
    assert teamstats.table_view(table, UNITED).gap_drop == 2
    assert [teamstats.table_view(table, team).gap_drop for team in points] == [-2, -3, -5]


def zoned(*places):
    return [TableRow(str(rank), f"Team {rank}", rank, 17, points, 0, 0, zone) for rank, points, zone in places]


# Rank, points and label from the live tables of 2026-12-28, cut to the rows around each boundary.
SPAIN = zoned(
    (1, 51, "Champions League"),
    (5, 29, "Champions League"),
    (6, 27, "Europa League"),
    (7, 27, "Conference League qualifying"),
    (10, 21, "Europa League"),
    (17, 14, None),
    (18, 13, "Relegation"),
    (19, 12, "Relegation"),
    (20, 5, "Relegation"),
)
GERMANY = zoned(
    (1, 31, "Champions League"),
    (4, 29, "Champions League"),
    (5, 25, "Europa League"),
    (15, 13, None),
    (16, 13, "Relegation playoff"),
    (17, 7, "Relegation"),
    (18, 6, "Relegation"),
)
ITALY = zoned(
    (1, 42, "Champions League"),
    (4, 33, "Champions League"),
    (6, 27, "Europa League"),
    (17, 12, None),
    (18, 12, "Relegated"),
    (19, 11, "Relegated"),
    (20, 11, "Relegated"),
)
FRANCE = zoned(
    (1, 35, "Champions League"),
    (3, 24, "Champions League"),
    (4, 23, "Champions League qualifying"),
    (5, 23, "Europa League"),
    (15, 13, None),
    (16, 13, "Relegation playoff"),
    (17, 11, "Relegation"),
    (18, 8, "Relegation"),
)


@pytest.mark.parametrize(
    "table, gap_cl, gap_drop",
    [(SPAIN, 24, 38), (GERMANY, 6, 18), (ITALY, 15, 30), (FRANCE, 12, 22)],
    ids=["esp.1", "ger.1", "ita.1", "fra.1"],
)
def test_the_leaders_gaps_with_each_leagues_labels(table, gap_cl, gap_drop):
    view = teamstats.table_view(table, "1")
    assert (view.gap_cl, view.gap_drop, view.in_cl, view.in_drop) == (gap_cl, gap_drop, True, False)


def test_an_unknown_zone_label_gives_none():
    table = [replace(row, zone=f"New name for {row.zone}") for row in GERMANY]
    view = teamstats.table_view(table, "1")
    assert (view.gap_cl, view.gap_drop) == (None, None)


def test_no_corners_flag_before_six_matches():
    # Palace win the fewest corners after five matches and after six.
    palace = [r for r in ROWS if PALACE in (r.home, r.away)]
    others = [r for r in ROWS if PALACE not in (r.home, r.away)]
    early, enough = (teamstats.corners([*others, *palace[:n]], PALACE) for n in (5, 6))
    assert early.rank_won == enough.rank_won == 20
    assert (early.flag, enough.flag) == (None, True)
    unknown = [replace(r, home_corners=None, away_corners=None) for r in palace[5:]]
    assert teamstats.corners([*others, *palace[:5], *unknown], PALACE).flag is None


def test_the_flag_is_for_the_first_three_and_the_last_three_places():
    # Five pairs, each met six times. Team n wins 11 - n corners a match, so it ranks nth of ten for
    # corners won, and its opponent's rank is the one for corners conceded.
    pairs = [(3, 5), (6, 8), (4, 7), (1, 2), (9, 10)]
    rows = [
        replace(ROWS[0], home=str(home), away=str(away), home_corners=11 - home, away_corners=11 - away)
        for home, away in pairs
        for _ in range(6)
    ]
    found = {n: teamstats.corners(rows, str(n)) for n in range(1, 11)}
    assert [(found[n].rank_won, found[n].rank_conceded) for n in (3, 5, 8, 6, 4, 7)] == [
        (3, 5),
        (5, 3),
        (8, 6),
        (6, 8),
        (4, 7),
        (7, 4),
    ]
    assert [n for n in found if not found[n].flag] == [4, 7]


@pytest.mark.parametrize("teams, left", [(18, 17), (20, 21)])
def test_the_games_left_go_by_the_size_of_the_league(teams, left):
    table = zoned(*((rank, 60 - rank, None) for rank in range(1, teams + 1)))
    # Everyone has played 17.
    assert teamstats.table_view(table, "9").games_left == left

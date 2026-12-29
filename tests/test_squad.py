from datetime import UTC, date, datetime

import pytest

from golazo import squad
from golazo.data import espn, espn_team
from golazo.errors import GolazoError
from tests.factory import eleven as starters
from tests.factory import make_player, make_side, make_summary

ARSENAL, GPS = "359", 0.3183


@pytest.fixture
def post(web):
    web.add("eng.1/summary?event=401878735", "summary_post.json")
    return espn.summary("eng.1", "401878735")


@pytest.fixture
def roster(web):
    web.add("eng.1/teams/359/roster", "roster.json")
    return espn_team.roster("eng.1", "359")


@pytest.fixture
def lines(post, roster):
    return {line.name: line for line in squad.player_lines([post], ARSENAL, roster, GPS)}


def test_minutes_window(web):
    web.add("eng.1/teams/359/schedule", "team_results.json")
    results = espn_team.team_results("eng.1", "359")
    window = squad.minutes_window(results)
    assert len(window) == 10 and window[0].event_id == "401878735" and window[-1].event_id == "401878768"
    assert len(squad.minutes_window(results[:2])) == 2


def test_scorer_figure():
    assert squad.scorer_figure(1.0, 2.0, 0.3) == pytest.approx(0.5 * 1.0 + 0.5 * 0.3 * 2.0)
    assert squad.scorer_figure(0.0, 0.0, 0.3) == 0.0


def test_a_starter_line(lines):
    havertz = lines["Kai Havertz"]
    assert (havertz.starts, havertz.listed_position, havertz.usual_position) == (1, "F", "F")
    assert havertz.minutes_share == pytest.approx(86 / 90)
    assert (havertz.goals90, havertz.sot90, havertz.shots90) == pytest.approx((90 / 86, 270 / 86, 270 / 86))
    assert havertz.assists90 == 0.0
    assert (havertz.season_goals, havertz.season_assists, havertz.season_shots, havertz.season_sot) == (6, 1, 22, 11)
    assert (havertz.goal_share, havertz.sot_share) == pytest.approx((6 / 28, 11 / 81))
    assert havertz.figure == pytest.approx((0.5 * 90 / 86 + 0.5 * GPS * 270 / 86) * 86 / (86 + 540))


def test_a_roster_behind_the_window_is_seen_in_any_count():
    # The audited run, with the roster a match behind: only Havertz's goals hide it, 5 against 6.
    counts = {
        "Kai Havertz": ((5, 1, 11, 7), (6, 1, 22, 11)),
        "Martin Ødegaard": ((3, 2, 15, 6), (5, 1, 24, 10)),
        "Declan Rice": ((0, 2, 10, 4), (0, 6, 14, 3)),
        "Ben White": ((0, 3, 1, 1), (0, 5, 1, 0)),
        "Max Dowman": ((0, 0, 2, 1), (0, 0, 0, 0)),
        "Scorer": ((2, 0, 2, 2), (1, 0, 2, 2)),
        "Shooter": ((0, 0, 3, 0), (0, 0, 2, 0)),
        "Level": ((1, 1, 1, 1), (1, 1, 1, 1)),
    }
    names = ("goals", "assists", "shots", "shots_on_target")
    players = [make_player(name, **dict(zip(names, window, strict=True))) for name, (window, _) in counts.items()]
    roster = [
        espn_team.SquadPlayer(player.athlete_id, player.name, "F", 1, *counts[player.name][1]) for player in players
    ]
    unlisted = make_player("Unlisted", goals=3)
    found = squad.player_lines([home_match(*players, unlisted)], "10", roster, GPS)
    assert [line.name for line in found if line.roster_behind] == [
        "Martin Ødegaard",
        "Declan Rice",
        "Ben White",
        "Max Dowman",
        "Scorer",
        "Shooter",
    ]


def test_positions_and_shares(lines):
    white = lines["Ben White"]
    assert (white.listed_position, white.usual_position) == ("D", "RB")
    assert white.minutes_share == pytest.approx(56 / 90)
    timber = lines["Jurriën Timber"]
    assert (timber.starts, timber.usual_position) == (0, None)
    assert timber.minutes_share == pytest.approx(34 / 90)


def test_only_players_with_minutes_have_a_line(lines):
    assert len(lines) == 16
    assert "Kepa Arrizabalaga" not in lines


def test_share_is_over_the_whole_window(post, roster):
    two = {line.name: line for line in squad.player_lines([post, post], ARSENAL, roster, GPS)}
    assert two["Ben White"].minutes_share == pytest.approx(112 / 180)
    assert two["Ben White"].starts == 2


def test_five_starts_in_ten_matches_is_half_the_minutes():
    signing, regular = make_player("Signing"), starters("H")
    after = [home_match(signing, *regular[1:]) for _ in range(5)]
    before = [home_match(*regular) for _ in range(5)]
    share = {line.name: line.minutes_share for line in squad.player_lines(after + before, "10", [], GPS)}
    assert share["Signing"] == pytest.approx(0.5) and share["H2"] == pytest.approx(1.0)


def test_a_player_missing_from_the_roster_keeps_a_line(post):
    bare = {line.name: line for line in squad.player_lines([post], ARSENAL, [], GPS)}
    havertz = bare["Kai Havertz"]
    assert havertz.listed_position is None and havertz.season_goals is None and havertz.goal_share is None
    assert (havertz.season_assists, havertz.season_shots, havertz.season_sot) == (None, None, None)


def test_eleven_from_a_real_match(post, roster):
    all_lines = squad.player_lines([post], ARSENAL, roster, GPS)
    found = squad.eleven([post], ARSENAL, post, all_lines)
    on = {p.athlete_id for p in post.away.players if p.starter}
    assert set(found.usual) == on and set(found.confirmed) == on
    assert (found.usual_formation, found.formation) == ("4-3-3", "4-3-3")
    assert len(found.bench) == 9 and found.missing == () and found.new == ()
    assert found.reliable is False


def test_missing_and_new():
    regular = starters("H")
    past = [home_match(*regular) for _ in range(3)]
    changed = regular[1:] + (make_player("Fresh"),)
    now = before_kickoff(*changed, make_player("Sub", starter=False, position="SUB"))
    all_lines = squad.player_lines(past, "10", [], GPS)
    found = squad.eleven(past, "10", now, all_lines)
    assert found.missing == (("h1", 1.0),)
    assert found.new == (("fresh", 0.0),)
    assert found.bench == ("sub",) and found.reliable is True


def test_before_the_team_sheet():
    regular = starters("H")
    past = [home_match(*regular) for _ in range(3)]
    now = before_kickoff()
    found = squad.eleven(past, "10", now, squad.player_lines(past, "10", [], GPS))
    assert found.confirmed is None and found.formation is None
    assert found.missing == () and found.new == () and len(found.usual) == 11


def test_style(post):
    assert squad.style([post], ARSENAL) == {
        "possession": 66.5,
        "passes": 567.0,
        "crosses": 26.0,
        "long_balls": 41.0,
        "tackles_interceptions": 17.0,
        "clearances": 24.0,
        "fouls": 13.0,
    }
    assert set(squad.style([], ARSENAL).values()) == {None}


def home_match(*players, **overrides):
    """A finished match, as every match of the window is."""
    return make_summary(state="post", status="STATUS_FULL_TIME", home=make_side("10", "Home", players, **overrides))


def before_kickoff(*players):
    return make_summary(home=make_side("10", "Home", players, goals=None))


def test_players_are_matched_by_id_not_name():
    newest = home_match(make_player("Silva", athlete_id="1", goals=1), make_player("Silva", athlete_id="2"))
    older = home_match(make_player("B. Silva", athlete_id="1"))
    found = squad.player_lines([newest, older], "10", [], GPS)
    assert [(p.athlete_id, p.name, p.minutes_share, p.goals90) for p in found] == [
        ("1", "Silva", 1.0, 0.5),
        ("2", "Silva", 0.5, 0.0),
    ]


def test_a_roster_with_no_goals_has_no_shares():
    unscored = espn_team.SquadPlayer("h1", "H1", "F", 1, 0, 0, 0, 0)
    (line,) = squad.player_lines([home_match(make_player("H1"))], "10", [unscored], GPS)
    assert (line.listed_position, line.goal_share, line.sot_share) == ("F", None, None)


def test_a_goal_in_ten_minutes_weighs_less_than_one_in_a_full_match():
    late = make_player("Late", starter=False, position="SUB", on_minute=80, goals=1, shots_on_target=1)
    regular = make_player("Regular", off_minute=86, goals=1, shots_on_target=3)
    late, regular = squad.player_lines([home_match(late, regular)], "10", [], GPS)
    assert late.goals90 == 9.0 and late.figure < regular.figure


def test_one_goal_in_ten_minutes_against_ten_full_matches():
    late = make_player("Late", starter=False, position="SUB", on_minute=80, goals=1, shots_on_target=1)
    two = make_player("Two", goals=2, shots_on_target=5)
    one = make_player("One", goals=1, shots_on_target=4)
    rest = [home_match(make_player("Two"), make_player("One")) for _ in range(9)]
    lines = squad.player_lines([home_match(late, two, one), *rest], "10", [], GPS)
    figure = {line.name: line.figure for line in lines}
    assert figure["Late"] < figure["Two"]
    # The known ceiling of SHRINK_MINUTES, not a wish: the substitute is still over-read.
    assert figure["Late"] > figure["One"]


def test_a_match_without_a_line_up_is_not_in_the_share():
    played = [home_match(make_player("Regular")) for _ in range(9)]
    (line,) = squad.player_lines([*played, home_match()], "10", [], GPS)
    assert line.minutes_share == 1.0


def test_a_window_without_line_ups_has_no_lines_and_nobody_new():
    window = [home_match()] * 3
    assert squad.player_lines(window, "10", [], GPS) == []
    assert squad.eleven(window, "10", make_summary(), []).new == ()


def test_reliable_counts_only_matches_with_a_line_up():
    known, unknown = home_match(*starters("H")), home_match()
    assert squad.eleven([known, unknown, unknown], "10", known, []).reliable is False
    assert squad.eleven([known, known, known, unknown], "10", known, []).reliable is True


def test_the_usual_eleven_breaks_ties_by_minutes_then_name():
    regular = starters("H")
    first = home_match(*regular, formation="4-4-2")
    second = home_match(*regular[:9], make_player("Late", off_minute=80), make_player("Early", off_minute=60))
    third = home_match(*regular[:9], make_player("H10", off_minute=60), make_player("H11", off_minute=50))
    window = [first, second]
    found = squad.eleven(window, "10", first, squad.player_lines(window, "10", [], GPS))
    assert found.usual[9:] == ("h10", "h11")
    window = [third, second]
    found = squad.eleven(window, "10", first, squad.player_lines(window, "10", [], GPS))
    assert found.usual[9:] == ("late", "early")
    assert (found.usual_formation, found.formation) == ("4-3-3", "4-4-2")


def test_usual_position_and_formation_are_the_most_frequent_then_the_newest():
    def usual(*starts):
        window = [home_match(make_player("H1", position=p), formation=f) for p, f in starts]
        lines = squad.player_lines(window, "10", [], GPS)
        return lines[0].usual_position, squad.eleven(window, "10", window[0], lines).usual_formation

    assert usual(("RB", "4-4-2"), ("CD", "4-3-3"), ("CD", "4-3-3")) == ("CD", "4-3-3")
    assert usual(("RB", "4-4-2"), ("CD", "4-3-3")) == ("RB", "4-4-2")
    # The feed can give no position. It is unknown, and does not outvote the matches that have one.
    assert usual((None, "4-3-3"), (None, "4-3-3"), ("CD", "4-3-3")) == ("CD", "4-3-3")
    assert usual((None, "4-3-3")) == (None, "4-3-3")


def test_half_the_minutes_is_not_new():
    regular, signing = starters("H"), make_player("Signing")
    now = home_match(signing, *regular[1:])
    window = [now, home_match(*regular)]
    found = squad.eleven(window, "10", now, squad.player_lines(window, "10", [], GPS))
    assert found.new == ()


def test_before_the_first_match_nobody_is_missing_or_new():
    assert squad.player_lines([], "10", [], GPS) == []
    found = squad.eleven([], "10", make_summary(), [])
    assert found.usual == () and found.usual_formation is None and found.reliable is False
    assert len(found.confirmed) == 11 and found.missing == () and found.new == ()


def test_style_averages_the_matches_that_have_the_figure():
    window = [
        home_match(totals={"possessionPct": 40.0, "totalTackles": 10.0, "interceptions": 4.0}),
        home_match(totals={"possessionPct": 60.0, "totalTackles": 12.0}),
        home_match(),
    ]
    found = squad.style(window, "10")
    assert (found["possession"], found["tackles_interceptions"], found["passes"]) == (50.0, 14.0, None)


def test_a_match_the_team_did_not_play_is_an_error():
    with pytest.raises(GolazoError, match="team 359 did not play in match 1"):
        squad.style([make_summary()], ARSENAL)


def test_the_last_two_elevens_are_the_newest_with_a_line_up():
    kickoff = datetime(2026, 12, 20, 16, 30, tzinfo=UTC)
    bench = make_player("Sub", starter=False)
    away = make_summary(
        state="post",
        status="STATUS_FULL_TIME",
        kickoff=kickoff,
        home=make_side("20", "Other", starters("A")),
        away=make_side("10", "Home", (*starters("H"), bench), formation=None),
    )
    window = [
        home_match(),
        home_match(*starters("N"), bench),
        home_match(make_player("H1")),
        away,
        home_match(*starters("X")),
    ]
    last, before = squad.last_elevens(window, "10")
    assert (last.date, last.league, last.opponent_id, last.home, last.formation) == (
        date(2026, 12, 30),
        "eng.1",
        "20",
        True,
        "4-3-3",
    )
    assert last.starters == starters("N")
    assert (before.date, before.opponent_id, before.home, before.formation) == (date(2026, 12, 20), "20", False, None)
    assert before.starters == starters("H")


def test_a_window_with_fewer_than_two_line_ups_has_fewer_last_elevens():
    assert len(squad.last_elevens([home_match(), home_match(*starters("H"))], "10")) == 1
    assert squad.last_elevens([home_match()], "10") == [] == squad.last_elevens([], "10")

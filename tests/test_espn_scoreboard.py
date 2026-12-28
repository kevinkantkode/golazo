import json
from datetime import UTC, date, datetime

import pytest

from golazo.data import espn
from golazo.data.espn import Goal
from golazo.errors import GolazoError
from tests.conftest import FIXTURES


@pytest.mark.parametrize(
    "text, expected",
    [("71'", (71, 0)), ("45'+2'", (45, 2)), ("90'+6'", (90, 6)), ("", None), (None, None)],
)
def test_parse_clock(text, expected):
    assert espn.parse_clock(text) == expected


@pytest.mark.parametrize(
    "minute, expected",
    [(0, 0), (1, 0), (15, 0), (16, 1), (45, 2), (46, 3), (60, 3), (61, 4), (76, 5), (90, 5), (97, 5)],
)
def test_band(minute, expected):
    assert espn.band(minute) == expected


def test_finished_board(web):
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    board = espn.scoreboard("eng.1", date(2026, 12, 27))
    assert [m.event_id for m in board] == ["401878736", "401879195", "401878735"]
    match = board[2]
    assert match.kickoff == datetime(2026, 12, 27, 19, 0, tzinfo=UTC)
    assert (match.state, match.status) == ("post", "STATUS_FULL_TIME")
    assert (match.home_id, match.away_id, match.home_goals, match.away_goals) == ("384", "359", 1, 1)
    assert match.goals == (
        Goal(71, "359", "Kai Havertz", False, False),
        Goal(80, "384", "Axel Disasi", False, False),
    )
    assert match.reds == ()
    assert (match.home_shots, match.away_shots) == (6, 9)
    assert (match.home_sot, match.away_sot) == (1, 7)
    assert (match.home_corners, match.away_corners) == (1, 9)


def test_scheduled_board_has_no_score(web):
    web.add("eng.1/scoreboard?dates=20261230", "scoreboard_pre.json")
    match = espn.scoreboard("eng.1", date(2026, 12, 30))[2]
    assert (match.event_id, match.state) == ("401879191", "pre")
    assert (match.home_id, match.away_id) == ("370", "359")
    assert match.home_goals is None and match.home_sot is None and match.goals == ()


def test_an_own_goal_is_credited_to_the_side_it_counts_for(web):
    web.add("eng.1/scoreboard?dates=20261212", "scoreboard_owngoal.json")
    match = espn.scoreboard("eng.1", date(2026, 12, 12))[0]
    assert (match.home_id, match.away_id, match.home_goals, match.away_goals) == ("373", "361", 0, 3)
    assert match.goals[2] == Goal(9, "361", "Dara O'Shea", False, True)
    assert [goal.team_id for goal in match.goals] == ["361"] * 3


def test_a_match_in_play_may_have_no_totals_yet(web):
    board = json.loads((FIXTURES / "scoreboard_pre.json").read_text())
    board["events"][2]["status"]["type"].update(state="in", name="STATUS_FIRST_HALF")
    web.add("eng.1/scoreboard?dates=20261230", json.dumps(board).encode())
    match = espn.scoreboard("eng.1", date(2026, 12, 30))[2]
    assert (match.state, match.home_goals, match.away_goals) == ("in", 0, 0)
    assert match.home_shots is None and match.home_sot is None and match.home_corners is None


def test_a_finished_match_without_a_total_is_an_error(web):
    board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    board["events"][0]["competitions"][0]["competitors"][0]["statistics"] = []
    web.add("eng.1/scoreboard?dates=20261227", json.dumps(board).encode())
    with pytest.raises(GolazoError, match="totalShots"):
        espn.scoreboard("eng.1", date(2026, 12, 27))


def test_an_empty_day(web):
    web.add("eng.1/scoreboard?dates=20261225", b'{"events": []}')
    assert espn.scoreboard("eng.1", date(2026, 12, 25)) == []


def test_a_sending_off(web):
    board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    board["events"][2]["competitions"][0]["details"][0]["redCard"] = True
    web.add("eng.1/scoreboard?dates=20261227", json.dumps(board).encode())
    match = espn.scoreboard("eng.1", date(2026, 12, 27))[2]
    assert match.reds == ((9, "384", "Chris Richards"),)


def test_a_red_card_with_no_player_is_not_a_sending_off(web):
    board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    first, second = board["events"][2]["competitions"][0]["details"][:2]
    first["redCard"] = second["redCard"] = True
    del first["athletesInvolved"]
    web.add("eng.1/scoreboard?dates=20261227", json.dumps(board).encode())
    match = espn.scoreboard("eng.1", date(2026, 12, 27))[2]
    assert match.reds == ((48, "384", "Darío Osorio"),)


@pytest.mark.parametrize(
    "body, reason",
    [
        (b'{"code": 500}', "missing 'events'"),
        (b'{"events": [{"competitions": []}]}', "missing 'competitions'"),
        (b"[]", "list indices"),
    ],
)
def test_a_bad_board_is_an_error_and_is_not_kept(web, body, reason):
    web.add("eng.1/scoreboard?dates=20261227", body)
    for _ in range(2):
        with pytest.raises(GolazoError, match=f"ESPN scoreboard eng.1 2026-12-27: {reason}"):
            espn.scoreboard("eng.1", date(2026, 12, 27), cache=True)
    assert len(web.calls) == 2


def test_a_goal_with_no_readable_minute_is_an_error(web):
    board = json.loads((FIXTURES / "scoreboard_owngoal.json").read_text())
    board["events"][0]["competitions"][0]["details"][0]["clock"]["displayValue"] = ""
    web.add("eng.1/scoreboard?dates=20261212", json.dumps(board).encode())
    with pytest.raises(GolazoError, match="unreadable clock ''"):
        espn.scoreboard("eng.1", date(2026, 12, 12))

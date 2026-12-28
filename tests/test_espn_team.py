import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import pytest

from golazo.data import espn_team
from golazo.data.espn_team import ResultRef, SquadPlayer, TableRow
from golazo.errors import GolazoError
from tests.conftest import FIXTURES


def test_results(web):
    web.add("eng.1/teams/359/schedule", "team_results.json")
    results = espn_team.team_results("eng.1", "359")
    assert len(results) == 17
    assert results[0] == ResultRef("401878735", date(2026, 12, 27), "384", "359", 1, 1)
    assert results[9].event_id == "401878768"
    assert results[-1] == ResultRef("401879301", date(2026, 8, 21), "359", "388", 3, 0)


def test_results_leave_out_a_match_that_was_not_finished(web):
    body = json.loads((FIXTURES / "team_results.json").read_text())
    match = body["events"][0]["competitions"][0]
    match["status"]["type"]["name"] = "STATUS_POSTPONED"
    for side in match["competitors"]:
        del side["score"]
    web.add("eng.1/teams/359/schedule", json.dumps(body).encode())
    results = espn_team.team_results("eng.1", "359")
    assert len(results) == 16
    assert results[0].event_id == "401879204"


def test_fixtures(web):
    web.add("all/teams/359/schedule", "team_fixtures.json")
    fixtures = espn_team.team_fixtures("359")
    assert len(fixtures) == 24
    first = fixtures[0]
    assert (first.event_id, first.league, first.competition) == ("401879191", "eng.1", "Premier League")
    assert first.kickoff == datetime(2026, 12, 30, 19, 30, tzinfo=UTC)
    assert first.status == "STATUS_SCHEDULED"
    assert (first.home_id, first.away_id, first.home_name, first.away_name) == ("370", "359", "Fulham", "Arsenal")
    assert fixtures[3].competition == "English FA Cup"


def test_the_order_does_not_depend_on_the_feed(web):
    for part, name, key in (
        ("eng.1/teams/359/schedule", "team_results.json", None),
        ("all/teams/359/schedule", "team_fixtures.json", None),
        ("soccer/eng.1/standings", "standings.json", "children"),
    ):
        body = json.loads((FIXTURES / name).read_text())
        (body[key][0]["standings"]["entries"] if key else body["events"]).reverse()
        web.add(part, json.dumps(body).encode())
    assert espn_team.team_results("eng.1", "359")[0].event_id == "401878735"
    assert espn_team.team_fixtures("359")[0].event_id == "401879191"
    assert [row.rank for row in espn_team.standings("eng.1")] == list(range(1, 21))


def test_roster(web):
    web.add("eng.1/teams/359/roster", "roster.json")
    squad = {p.name: p for p in espn_team.roster("eng.1", "359")}
    assert len(squad) == 33
    assert squad["Ben White"] == SquadPlayer("241077", "Ben White", "D", 10, 0, 0, 5, 1, 0)
    assert squad["Kai Havertz"] == SquadPlayer("231182", "Kai Havertz", "F", 16, 2, 6, 1, 22, 11)
    assert sum(p.goals for p in squad.values()) == 28
    assert sum(p.appearances == 0 for p in squad.values()) >= 9


def test_standings(web):
    web.add("soccer/eng.1/standings", "standings.json")
    table = espn_team.standings("eng.1")
    assert len(table) == 20
    assert table[0] == TableRow("359", "Arsenal", 1, 17, 38, 29, 15, "Champions League")
    assert table[4].zone == "Europa League"
    assert table[5].zone is None
    assert table[18] == TableRow("384", "Crystal Palace", 19, 17, 13, 23, 39, "Relegation")


@pytest.mark.parametrize(
    "read, body, message",
    [
        (lambda: espn_team.team_results("eng.1", "359"), {}, "ESPN results eng.1 359: missing 'events'"),
        (lambda: espn_team.team_fixtures("359"), {"events": [{}]}, "ESPN fixtures 359: missing 'competitions'"),
        (
            # Statistics that are there but lack a name are not a player who has not played.
            lambda: espn_team.roster("eng.1", "359"),
            {
                "athletes": [
                    {
                        "id": "1",
                        "displayName": "A",
                        "position": {"abbreviation": "D"},
                        "statistics": {"splits": {"categories": []}},
                    }
                ]
            },
            "ESPN roster eng.1 359: missing 'appearances'",
        ),
        (lambda: espn_team.standings("eng.1"), {"children": []}, "ESPN standings eng.1: missing 'children'"),
    ],
)
def test_a_missing_key_names_the_endpoint(
    web, read: Callable[[], object], body: dict[str, Any], message: str
):
    web.add("soccer/", json.dumps(body).encode())
    with pytest.raises(GolazoError, match=message):
        read()

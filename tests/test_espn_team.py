import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from golazo.data import espn, espn_team
from golazo.data.espn_team import ResultRef, SquadPlayer, TableRow
from golazo.errors import GolazoError
from tests.conftest import FIXTURES
from tests.factory import BOOKMAKER, with_betting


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
    assert squad["Ben White"] == SquadPlayer("241077", "Ben White", "D", 10, 0, 5, 1, 0)
    assert squad["Kai Havertz"] == SquadPlayer("231182", "Kai Havertz", "F", 16, 6, 1, 22, 11)
    assert sum(p.goals for p in squad.values()) == 28
    assert sum(p.appearances == 0 for p in squad.values()) >= 9


def test_a_player_the_roster_gives_no_position_has_an_unknown_one(web):
    web.add("eng.1/teams/359/roster", "roster.json")
    plain = {p.name: p for p in espn_team.roster("eng.1", "359")}
    body = json.loads((FIXTURES / "roster.json").read_text())
    raw = {athlete["displayName"]: athlete for athlete in body["athletes"]}
    del raw["Ben White"]["position"]
    raw["Kai Havertz"]["position"] = None
    raw["David Raya"]["position"] = {}
    web.add("eng.1/teams/359/roster", json.dumps(body).encode())
    squad = {p.name: p for p in espn_team.roster("eng.1", "359")}
    unknown = {name: replace(plain[name], position=None) for name in ("Ben White", "Kai Havertz", "David Raya")}
    assert squad == plain | unknown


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


@pytest.mark.parametrize("status", [403, 404])
def test_a_refused_request_says_what_was_asked_for(monkeypatch, status):
    reply = SimpleNamespace(status_code=status, content=b"")
    monkeypatch.setattr("golazo.data.http.requests.get", lambda *args, **kwargs: reply)
    with pytest.raises(GolazoError, match=f"^ESPN roster eng.1 359: https://.*/roster: HTTP {status}; "):
        espn_team.roster("eng.1", "359")


def padded(node: Any) -> Any:
    """The body with every displayName padded and its inner spaces doubled."""
    if isinstance(node, list):
        return [padded(one) for one in node]
    if not isinstance(node, dict):
        return node
    return {
        key: f" {value.replace(' ', '  ')} " if key == "displayName" else padded(value)
        for key, value in node.items()
    }


FEEDS = pytest.mark.parametrize(
    "read, part, name",
    [
        (lambda: espn_team.team_results("eng.1", "359"), "eng.1/teams/359/schedule", "team_results.json"),
        (lambda: espn_team.team_fixtures("359"), "all/teams/359/schedule", "team_fixtures.json"),
        (lambda: espn_team.roster("eng.1", "359"), "eng.1/teams/359/roster", "roster.json"),
        (lambda: espn_team.standings("eng.1"), "soccer/eng.1/standings", "standings.json"),
        (lambda: espn.scoreboard("eng.1", date(2026, 12, 27)), "scoreboard", "scoreboard_post.json"),
        (lambda: espn.summary("eng.1", "1"), "summary", "summary_post.json"),
        (lambda: espn.summary("eng.1", "1"), "summary", "summary_live.json"),
    ],
    ids=["results", "fixtures", "roster", "standings", "scoreboard", "finished", "live"],
)


@FEEDS
def test_names_are_stripped_of_the_feeds_spaces(web, read: Callable[[], object], part: str, name: str):
    web.add(part, name)
    plain = read()
    web.add(part, json.dumps(padded(json.loads((FIXTURES / name).read_text()))).encode())
    assert read() == plain


@FEEDS
def test_nothing_is_read_from_a_betting_key(web, read: Callable[[], object], part: str, name: str):
    web.add(part, name)
    plain = read()
    # A scoreboard and the team feeds are not stripped: what is read from them has to be named.
    planted = json.dumps(with_betting(json.loads((FIXTURES / name).read_text())))
    assert all(f'"{key}"' in planted for key in ("odds", "pickcenter", "news", "article", "videos"))
    web.add(part, planted.encode())
    assert read() == plain
    assert BOOKMAKER not in repr(plain)

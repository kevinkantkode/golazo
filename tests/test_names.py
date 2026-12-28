import csv
import io
import json

import pytest

from golazo.data import names
from golazo.data.names import Team
from golazo.errors import GolazoError
from tests.conftest import FIXTURES

MADRID = [
    Team("esp.1", "1068", "Atlético Madrid", "Ath Madrid", ("atleti",)),
    Team("esp.1", "86", "Real Madrid", "Real Madrid", ()),
]


def test_exact_name_any_case():
    assert names.find_team("ARSENAL").espn_id == "359"


def test_season_file_name():
    assert names.find_team("Man United").name == "Manchester United"


def test_punctuation_is_ignored():
    assert names.find_team("nottm forest").espn_id == "393"


def test_unique_part_of_a_name():
    assert names.find_team("palace").espn_id == "384"


def test_alias():
    assert names.find_team("spurs").espn_id == "367"


def test_accents_are_ignored():
    assert names.match("atletico madrid", MADRID).espn_id == "1068"
    assert names.match("ATLETI", MADRID).espn_id == "1068"


def test_several_matches_lists_them():
    with pytest.raises(GolazoError) as err:
        names.find_team("united")
    for name in ("Manchester United", "Newcastle United", "Leeds United"):
        assert name in str(err.value)


def test_an_exact_match_beats_a_partial_one():
    pool = [Team("x", "1", "Real", "Real", ()), Team("x", "2", "Real Madrid", "Real Madrid", ())]
    assert names.match("real", pool).espn_id == "1"


def test_no_match():
    with pytest.raises(GolazoError, match="no team matches 'zzz'"):
        names.find_team("zzz")


COVERS = "golazo covers this season's clubs in eng.1, esp.1, ger.1, ita.1, fra.1"


def test_no_match_gives_the_nearest_names():
    with pytest.raises(GolazoError) as err:
        names.find_team("Wolves")
    assert str(err.value) == f"no team matches 'Wolves'; nearest names: Alavés, Lens; {COVERS}"
    with pytest.raises(GolazoError, match="nearest names: Liverpool;"):
        names.find_team("Livrepool")


def test_no_match_with_no_name_near_it():
    with pytest.raises(GolazoError) as err:
        names.find_team("zzz")
    assert str(err.value) == f"no team matches 'zzz'; {COVERS}"


def test_the_nearest_names_are_from_the_pool_once_each():
    pool = [Team("x", "1", "Real Madrid", "R Madrid", ("real madri",)), Team("x", "2", "Lens", "Lens", ())]
    with pytest.raises(GolazoError, match="nearest names: Real Madrid;"):
        names.match("Reel Madrid", pool)


@pytest.mark.parametrize(
    "query, name",
    [
        ("FC Barcelona", "Barcelona"),
        ("Hamburger SV", "Hamburg SV"),
        ("1. FC Köln", "FC Cologne"),
        ("Brighton and Hove Albion", "Brighton & Hove Albion"),
        ("notts forest", "Nottingham Forest"),
        ("man u", "Manchester United"),
        ("st germain", "Paris Saint-Germain"),
    ],
)
def test_the_names_an_owner_types(query, name):
    assert names.find_team(query).name == name


def test_by_espn_id_and_csv_name():
    assert names.by_espn_id("eng.1", "384").csv_name == "Crystal Palace"
    assert names.by_csv_name("eng.1", "Nott'm Forest").espn_id == "393"
    assert names.by_csv_name("eng.1", "Burnley") is None
    with pytest.raises(GolazoError, match="999"):
        names.by_espn_id("eng.1", "999")


def test_england_covers_the_season_file_and_the_table():
    rows = csv.DictReader(io.StringIO((FIXTURES / "E0_2627.csv").read_text("utf-8-sig")))
    in_file = {row["HomeTeam"] for row in rows}
    table = json.loads((FIXTURES / "standings.json").read_text())
    in_table = {e["team"]["id"] for e in table["children"][0]["standings"]["entries"]}
    assert {t.csv_name for t in names.teams("eng.1")} == in_file
    assert {t.espn_id for t in names.teams("eng.1")} == in_table


@pytest.mark.parametrize(
    "league, size", [("eng.1", 20), ("esp.1", 20), ("ger.1", 18), ("ita.1", 20), ("fra.1", 18)]
)
def test_every_league_file_is_complete(league, size):
    pool = names.teams(league)
    assert len(pool) == size
    assert len({t.espn_id for t in pool}) == size
    assert len({t.csv_name for t in pool}) == size
    assert all(t.csv_name and t.name and t.league == league for t in pool)


def test_every_spelling_leads_to_its_own_team():
    for league in names.LEAGUES:
        for team in names.teams(league):
            for spelling in (team.name, team.csv_name, *team.aliases):
                assert names.find_team(spelling) == team


@pytest.mark.parametrize("query", ["", " ", "?"])
def test_a_query_with_no_letters_matches_nothing(query):
    with pytest.raises(GolazoError, match="no team matches"):
        names.find_team(query)


def test_an_unknown_league():
    with pytest.raises(GolazoError, match="unknown league 'por.1'"):
        names.teams("por.1")

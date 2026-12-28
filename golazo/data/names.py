import json
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from importlib import resources

from golazo.errors import GolazoError

LEAGUES: dict[str, str] = {
    "eng.1": "E0",
    "esp.1": "SP1",
    "ger.1": "D1",
    "ita.1": "I1",
    "fra.1": "F1",
}


@dataclass(frozen=True)
class Team:
    league: str
    espn_id: str
    name: str
    csv_name: str
    aliases: tuple[str, ...]


def normalise(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text).lower()
    kept = "".join(c for c in decomposed if c.isalnum() or c.isspace())
    return " ".join(kept.split())


@cache
def teams(league: str) -> tuple[Team, ...]:
    if league not in LEAGUES:
        raise GolazoError(f"unknown league '{league}'; use one of {', '.join(LEAGUES)}")
    text = (resources.files("golazo") / "names" / f"{league}.json").read_text("utf-8")
    return tuple(
        Team(league, row["espn_id"], row["name"], row["csv_name"], tuple(row["aliases"]))
        for row in json.loads(text)
    )


def match(query: str, pool: Sequence[Team]) -> Team:
    wanted = normalise(query)
    hits = [t for t in pool if wanted in map(normalise, (t.name, t.csv_name, *t.aliases))]
    # An empty string is part of every name, so it must not reach the partial search.
    if not hits and wanted:
        hits = [t for t in pool if wanted in normalise(t.name)]
    if not hits:
        raise GolazoError(f"no team matches '{query}'")
    if len(hits) > 1:
        raise GolazoError(f"'{query}' matches several teams: {', '.join(t.name for t in hits)}")
    return hits[0]


def find_team(query: str) -> Team:
    return match(query, [team for league in LEAGUES for team in teams(league)])


def by_espn_id(league: str, espn_id: str) -> Team:
    for team in teams(league):
        if team.espn_id == espn_id:
            return team
    raise GolazoError(f"{league}: no team has ESPN id {espn_id}")


def by_csv_name(league: str, csv_name: str) -> Team | None:
    return next((team for team in teams(league) if team.csv_name == csv_name), None)

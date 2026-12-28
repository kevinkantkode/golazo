"""Draft golazo/names/<league>.json from the ESPN table and the current season file.

Usage: python scripts/build_names.py LEAGUE

Overwrites the file, hand-written aliases included: compare with git before keeping the result.
"""

import csv
import io
import json
import sys
from datetime import date
from pathlib import Path

from golazo.data import http
from golazo.data.names import LEAGUES, normalise
from golazo.errors import GolazoError

NAMES = Path(__file__).parent.parent / "golazo" / "names"


def espn_teams(league: str) -> dict[str, str]:
    table = http.get_json(f"https://site.api.espn.com/apis/v2/sports/soccer/{league}/standings")
    entries = table["children"][0]["standings"]["entries"]
    return {entry["team"]["id"]: entry["team"]["displayName"] for entry in entries}


def csv_names(league: str) -> set[str]:
    today = date.today()
    start = today.year if today.month >= 7 else today.year - 1
    season = f"{start % 100:02}{(start + 1) % 100:02}"
    url = f"https://www.football-data.co.uk/mmz4281/{season}/{LEAGUES[league]}.csv"
    rows = csv.DictReader(io.StringIO(http.get_text(url)))
    return {row[side] for row in rows for side in ("HomeTeam", "AwayTeam") if row[side]}


def pair(espn: dict[str, str], in_file: set[str]) -> dict[str, str]:
    """ESPN id to season-file name, for the pairs where neither side has a second candidate."""
    paired: dict[str, str] = {}
    for equal_only in (True, False):
        found = [
            (espn_id, csv_name)
            for espn_id, name in espn.items()
            for csv_name in in_file
            if espn_id not in paired
            and csv_name not in paired.values()
            and _alike(normalise(name), normalise(csv_name), equal_only)
        ]
        ids = [espn_id for espn_id, _ in found]
        files = [csv_name for _, csv_name in found]
        paired |= {i: c for i, c in found if ids.count(i) == 1 and files.count(c) == 1}
    return paired


def _alike(a: str, b: str, equal_only: bool) -> bool:
    return a == b if equal_only else a in b or b in a


def main(league: str) -> None:
    espn, in_file = espn_teams(league), csv_names(league)
    paired = pair(espn, in_file)
    lines = [
        json.dumps(
            {"espn_id": i, "name": name, "csv_name": paired.get(i), "aliases": []},
            ensure_ascii=False,
        )
        for i, name in sorted(espn.items(), key=lambda item: normalise(item[1]))
    ]
    (NAMES / f"{league}.json").write_text("[\n  " + ",\n  ".join(lines) + "\n]\n", "utf-8")
    print(f"{league}: {len(espn)} ESPN teams, {len(in_file)} in the season file, {len(paired)} paired")
    print("unpaired, ESPN:", sorted(name for i, name in espn.items() if i not in paired))
    print("unpaired, season file:", sorted(in_file - set(paired.values())))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in LEAGUES:
        sys.exit(f"usage: python scripts/build_names.py {{{','.join(LEAGUES)}}}")
    try:
        main(sys.argv[1])
    except GolazoError as exc:
        sys.exit(str(exc))

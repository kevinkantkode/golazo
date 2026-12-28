"""List the matches in play, or save the summary of one as a test fixture.

Usage: python scripts/capture_live.py
       python scripts/capture_live.py LEAGUE EVENT_ID NAME

The second form writes tests/fixtures/<NAME>.json: only the parts espn.summary reads, without the
betting keys.
"""

import json
import sys
from pathlib import Path
from typing import Any

from golazo.data import espn, http
from golazo.errors import GolazoError

FIXTURES = Path(__file__).parent.parent / "tests" / "fixtures"
LEAGUES = (
    "eng.1", "esp.1", "ger.1", "ita.1", "fra.1", "eng.2", "ned.1", "por.1", "tur.1",
    "bel.1", "sco.1", "ksa.1", "aus.1", "mex.1", "usa.1", "bra.1", "arg.1",
)  # fmt: skip
KEPT = (
    "header", "gameInfo", "boxscore", "rosters", "keyEvents", "commentary", "lastFiveGames",
)  # fmt: skip


def list_in_play() -> None:
    for league in LEAGUES:
        for event in http.get_json(f"{espn.BASE}/{league}/scoreboard")["events"]:
            status = event["status"]
            if status["type"]["state"] == "in":
                print(league, event["id"], status["type"]["name"], json.dumps(status))


def trimmed(raw: dict[str, Any]) -> dict[str, Any]:
    kept = {key: value for key, value in espn._clean(raw).items() if key in KEPT}
    # Links, pictures and the wording of each statistic are most of a line-up's size.
    for side in kept.get("rosters") or []:
        for player in side.get("roster", []):
            player.pop("media", None)
            player["athlete"] = {key: player["athlete"][key] for key in ("id", "displayName")}
            player["stats"] = [
                {key: stat[key] for key in ("name", "value", "displayValue")}
                for stat in player.get("stats", [])
            ]
    return kept


def save(league: str, event_id: str, name: str) -> None:
    raw = http.get_json(f"{espn.BASE}/{league}/summary?event={event_id}")
    path = FIXTURES / f"{name}.json"
    path.write_text(json.dumps(trimmed(raw), ensure_ascii=False) + "\n", "utf-8")
    print(path)


if __name__ == "__main__":
    try:
        if len(sys.argv) == 1:
            list_in_play()
        elif len(sys.argv) == 4:
            save(*sys.argv[1:])
        else:
            sys.exit("usage: python scripts/capture_live.py [LEAGUE EVENT_ID NAME]")
    except GolazoError as exc:
        sys.exit(str(exc))

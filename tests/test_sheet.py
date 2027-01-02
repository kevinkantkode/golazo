import json
import re
from collections import Counter
from dataclasses import fields
from datetime import UTC, date, datetime
from inspect import signature
from pathlib import Path
from statistics import fmean

import pytest

from golazo import cli, model, sheet
from golazo.data import espn, history, http, names
from golazo.data.espn import BoardMatch, Goal
from golazo.errors import GolazoError
from golazo.grid import markets, score_grid
from golazo.model import Fit, FitSettings
from tests.conftest import FIXTURES
from tests.factory import BETTING_KEYS, BOOKMAKER, with_betting

KEYS = {
    "event_id",
    "reasons_in_the_rates",
    "league",
    "state",
    "as_of",
    "home",
    "away",
    "rates",
    "rho",
    "timing",
    "red",
    "goals_per_sot",
    "players",
    "eleven",
    "corners",
    "probabilities",
    "most_likely",
    "fit",
}
MATCH = {
    "event_id": "401878735",
    "league": "eng.1",
    "home": {"id": "384", "name": "Crystal Palace"},
    "away": {"id": "359", "name": "Arsenal"},
    "kickoff_utc": "2026-12-27T19:00:00+00:00",
    "venue": "Selhurst Park",
    "state": "pre-confirmed",
    "opened_utc": "2026-12-27T17:55:00+00:00",
}


@pytest.fixture
def run(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    web.add("mmz4281/2526/E0.csv", "E0_2526_head.csv")
    web.add("eng.1/scoreboard?dates=", b'{"events": []}')
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    web.add("eng.1/summary?event=", "summary_post.json")
    web.add("eng.1/teams/359/schedule", "team_results.json")
    web.add("eng.1/teams/384/schedule", "team_results.json")
    web.add("all/teams/", "team_fixtures.json")
    web.add("eng.1/teams/359/roster", "roster.json")
    web.add("eng.1/teams/384/roster", "roster.json")
    web.add("soccer/eng.1/standings", "standings.json")
    (tmp_path / "match.json").write_text(json.dumps(MATCH))
    sheet.build_sheet(tmp_path, today=date(2026, 12, 27))
    return tmp_path


def test_fmt():
    assert sheet.fmt(None) == "N/A"
    assert sheet.fmt(0.0) == "0.00"
    assert sheet.fmt(1.7669) == "1.77"
    assert sheet.fmt(0.4375, 4) == "0.4375"
    assert sheet.fmt(16) == "16"


def test_first_line_and_headings(run):
    lines = (run / "sheet.md").read_text().splitlines()
    assert lines[0] == "SHEET 401878735 2026-12-27 Crystal Palace Arsenal"
    headings = [line for line in lines if line.startswith("#")]
    per_team = [f"### {name}" for name in sheet.SECTIONS]
    assert headings == ["## Match", "## Baseline", "## Crystal Palace", *per_team, "## Arsenal", *per_team]


def cells(text: str, team: str, heading: str) -> dict[str, dict[str, str]]:
    """A section's table, as each row's figures under the names of their columns."""
    head, _, *rows = (
        line.strip("| ").split(" | ") for line in section(text, team, heading).splitlines() if line.startswith("| ")
    )
    return {name: dict(zip(head[1:], figures, strict=True)) for name, *figures in rows}


def test_each_label_has_its_own_figure(run, web):
    """Every figure was worked out from the saved responses, apart from the code."""
    board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    [match] = [event["competitions"][0] for event in board["events"] if event["id"] == "401878735"]
    # Palace 1-1 Arsenal, with Arsenal's goal from the spot.
    [goal] = [d for d in match["details"] if d["scoringPlay"] and d["team"]["id"] == "359"]
    goal["penaltyKick"] = True
    web.add("eng.1/scoreboard?dates=20261220", json.dumps(board).encode())
    http.forget(next(url for url in web.calls if url.endswith("dates=20261220")))
    sheet.build_sheet(run, today=DAY)
    text = (run / "sheet.md").read_text()
    lines = text.splitlines()
    assert "Crystal Palace minutes window: 10" in lines and "Arsenal minutes window: 10" in lines

    scoring = cells(text, "Arsenal", "Scoring")
    assert {label: row["season"] for label, row in scoring.items()} == {
        "matches": "played 16",
        "matches behind the xG rows": "matches with xG 16",
        "goals for": "1.75",
        "goals against": "0.88",
        "shots for": "13.44",
        "shots against": "12.31",
        "shots on target for": "5.06",
        "shots on target against": "3.19",
        "xG for": "1.77",
        "xG against": "1.12",
        "goals minus xG for, total": "-0.27",
        "goals minus xG against, total": "-3.87",
    }
    assert scoring["shots for"] == {"season": "13.44", "last six": "12.83", "away only": "11.00"}
    assert scoring["shots against"] == {"season": "12.31", "last six": "14.50", "away only": "13.12"}
    for team, scored, conceded in (("Arsenal", 1, 0), ("Crystal Palace", 0, 1)):
        penalties = [line for line in section(text, team, "Scoring").splitlines() if line.startswith("penalties")]
        assert penalties == [f"penalties scored: {scored}", f"penalties conceded: {conceded}"]

    state = cells(text, "Arsenal", "Game state")
    assert {label: tuple(row.values()) for label, row in state.items()} == {
        "scored first": ("0", "1", "0"),
        "conceded first": ("0", "0", "0"),
        "leading at half-time": ("4", "2", "0"),
        "level at half-time": ("7", "1", "0"),
        "trailing at half-time": ("0", "1", "1"),
    }
    assert list(state["scored first"]) == ["won", "drawn", "lost"]

    profile = cells(text, "Arsenal", "Scoreline profile")
    assert {label: tuple(row.values()) for label, row in profile.items()} == {
        "matches": ("played 16", "played 8"),
        "over 2.5": ("0.50", "0.25"),
        "both teams scored": ("0.50", "0.38"),
        "clean sheet": ("0.44", "0.50"),
        "failed to score": ("0.06", "0.12"),
        "drawn": ("0.25", "0.38"),
        "0-0": ("0.00", "0.00"),
        "average total goals": ("2.62", "2.00"),
    }

    # The window is one saved match ten times over: Havertz scored from 3 shots in 86 minutes, Ødegaard
    # made the goal, and Dowman had 2 shots, 1 on target, in 57.
    players = cells(text, "Arsenal", "Players")
    window = ("starts", "minutes share", "goals/90", "assists/90", "shots/90", "on target/90")
    assert {
        name: tuple(players[name][key] for key in window) for name in ("Kai Havertz", "Martin Ødegaard", "Max Dowman")
    } == {
        "Kai Havertz": ("10", "0.96", "1.05", "0.00", "3.14", "3.14"),
        "Martin Ødegaard": ("10", "1.00", "0.00", "1.00", "0.00", "0.00"),
        "Max Dowman": ("10", "0.63", "0.00", "0.00", "3.16", "1.58"),
    }
    season = ("season goals", "season assists", "season shots", "season on target")
    assert tuple(players["Kai Havertz"][key] for key in season) == ("6", "1", "22", "11")
    assert players["Kai Havertz"]["share of squad goals"] == "0.21"
    assert players["Kai Havertz"]["share of squad on target"] == "0.14"

    assert section(text, "Arsenal", "Table").splitlines()[3:8] == [
        "rank: 1",
        "played: 17",
        "points: 38",
        "goal difference: 14",
        "games left: 21",
    ]
    assert cells(text, "Arsenal", "Corners") == {
        "won": {"per match": "5.00", "league rank, 1 is the most": "10"},
        "conceded": {"per match": "4.31", "league rank, 1 is the most": "15"},
    }


def test_baseline_json(run):
    baseline = json.loads((run / "baseline.json").read_text())
    assert set(baseline) == KEYS
    assert baseline["event_id"] == "401878735" and baseline["state"] == "pre-confirmed"
    assert baseline["rates"]["home"] > 0 and baseline["rates"]["away"] > 0
    assert baseline["timing"] == list(sheet.FALLBACK_TIMING)
    assert baseline["red"] == {"own": 0.67, "opp": 1.25}
    assert len(baseline["eleven"]["home"]) == 11 and len(baseline["eleven"]["away"]) == 11
    assert baseline["corners"]["home"]["flag"] is True and baseline["corners"]["away"]["flag"] is False
    probs = baseline["probabilities"]
    assert probs["home"] + probs["draw"] + probs["away"] == pytest.approx(1.0)
    assert baseline["most_likely"] == max(("home", "draw", "away"), key=probs.get)
    assert all(
        set(p) == {"id", "name", "listed_position", "usual_position", "figure"} for p in baseline["players"]["away"]
    )


def test_a_roster_player_without_minutes_keeps_his_position(run):
    away = json.loads((run / "baseline.json").read_text())["players"]["away"]
    (kepa,) = [p for p in away if p["name"] == "Kepa Arrizabalaga"]
    assert (kepa["listed_position"], kepa["usual_position"], kepa["figure"]) == ("G", None, None)
    assert len({p["id"] for p in away}) == len(away)


def test_the_match_being_priced_is_not_in_the_fit(run):
    baseline = json.loads((run / "baseline.json").read_text())
    assert baseline["as_of"] == "2026-12-27"
    text = (run / "sheet.md").read_text()
    assert "played 16" in text.split("## Arsenal")[1]


def test_no_betting_data_reaches_the_folder(run, web, monkeypatch):
    # A day whose board has a match of theirs.
    web.add("eng.1/scoreboard?dates=20261220", "scoreboard_post.json")
    written = []
    for number in range(2):
        # A folder of its own, or the second sheet would be made from the bodies kept for the first.
        monkeypatch.setenv("GOLAZO_CACHE", str(run / "cache" / str(number)))
        sheet.build_sheet(run, today=DAY)
        written.append((run / "sheet.md").read_text() + (run / "baseline.json").read_text())
        for part, body in list(web.routes.items()):
            if body.startswith(b"{"):
                web.add(part, json.dumps(with_betting(json.loads(body))).encode())
    plain, planted = written
    assert "matches on scoreboards: 1 of 16" in plain
    assert planted == plain and BOOKMAKER not in planted
    assert not [key for key in BETTING_KEYS if key in planted.lower()]


def test_finished_matches_are_cached(run, web):
    summaries = [url for url in web.calls if "summary?event=" in url]
    assert len(summaries) == len(set(summaries))


def test_command_needs_a_run_folder(tmp_path, capsys):
    assert cli.main(["sheet", str(tmp_path / "nowhere")]) == 1
    assert "match.json" in capsys.readouterr().err


DAY = date(2026, 12, 27)
UPCOMING = {
    "event_id": "401879191",
    "league": "eng.1",
    "home": {"id": "370", "name": "Fulham"},
    "away": {"id": "359", "name": "Arsenal"},
    "kickoff_utc": "2026-12-30T19:30:00+00:00",
    "venue": "Craven Cottage",
    "state": "pre-expected",
    "opened_utc": "2026-12-28T12:00:00+00:00",
}


def fulham_before_its_first_match(web, tmp_path):
    """The saved routes, then Fulham v Arsenal before the team sheets, with no Fulham results."""
    rows = (FIXTURES / "E0_2627.csv").read_text("utf-8-sig").splitlines(keepends=True)
    web.add("mmz4281/2627/E0.csv", "".join(r for r in rows if "Fulham" not in r).encode())
    web.add("mmz4281/2526/E0.csv", "E0_2526_head.csv")
    web.add("eng.1/scoreboard?dates=", b'{"events": []}')
    web.add("eng.1/summary?event=", "summary_post.json")
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    web.add("eng.1/teams/359/schedule", "team_results.json")
    web.add("eng.1/teams/370/schedule", b'{"events": []}')
    web.add("all/teams/359/", "team_fixtures.json")
    web.add("all/teams/370/", b'{"events": []}')
    web.add("eng.1/teams/359/roster", "roster.json")
    web.add("eng.1/teams/370/roster", "roster.json")
    web.add("soccer/eng.1/standings", "standings.json")
    (tmp_path / "match.json").write_text(json.dumps(UPCOMING))


def section(text: str, team: str, heading: str) -> str:
    return text.split(f"## {team}\n")[1].split(f"### {heading}\n")[1].split("\n#")[0]


def outputs(run_dir):
    return sorted(path.name for path in run_dir.iterdir() if path.name != "cache")


def test_the_requests_of_one_run(run, web):
    results = json.loads((FIXTURES / "team_results.json").read_text())["events"]
    before = sorted((r["date"][:10].replace("-", ""), r["id"]) for r in results if r["date"][:10] < "2026-12-27")
    parts = Counter(re.sub(r"^https://[^/]+/(apis/site/v2/sports/|apis/v2/sports/)?", "", u) for u in web.calls)
    boards = {url: n for url, n in parts.items() if "scoreboard" in url}
    topped_up = {f"202612{day}" for day in range(21, 28)}
    assert boards == {
        # A board is only asked for again when it was too recent to keep.
        f"soccer/eng.1/scoreboard?dates={day}": 1
        for day in topped_up | {day for day, _ in before}
    }
    others = {url: n for url, n in parts.items() if "scoreboard" not in url}
    assert others == dict.fromkeys(
        [
            "mmz4281/2627/E0.csv",
            "mmz4281/2526/E0.csv",
            "soccer/eng.1/standings",
            "soccer/eng.1/summary?event=401878735",
            *(f"soccer/eng.1/summary?event={event_id}" for _, event_id in before[-10:]),
            *(f"soccer/eng.1/teams/{team}/{page}" for team in (384, 359) for page in ("schedule", "roster")),
            *(f"soccer/all/teams/{team}/schedule?fixture=true" for team in (384, 359)),
        ],
        1,
    )


def test_a_second_run_asks_again_only_for_what_can_change(run, web):
    web.calls.clear()
    sheet.build_sheet(run, today=DAY)
    boards = [url[-8:] for url in web.calls if "scoreboard" in url]
    assert boards == ["20261226", "20261227"]
    assert [url[-9:] for url in web.calls if "summary?event=" in url] == ["401878735"]
    assert [url for url in web.calls if ".csv" in url and "2627" not in url] == []


def test_the_fit_uses_both_seasons_the_promoted_teams_and_the_saved_settings(run, monkeypatch):
    settings, prior = FitSettings(100.0, 0.5), (0.7, 1.4)
    monkeypatch.setattr(model, "load_settings", lambda: (settings, prior))
    sheet.build_sheet(run, today=DAY)
    before = history.parse_season("eng.1", (FIXTURES / "E0_2526_head.csv").read_text("utf-8-sig"), strict=False)
    rows = history.parse_season("eng.1", (FIXTURES / "E0_2627.csv").read_text("utf-8-sig"), strict=True)
    promoted = {t.espn_id for t in names.teams("eng.1")} - {side for r in before for side in (r.home, r.away)}
    assert "388" in promoted
    fit = model.fit("eng.1", before + rows, DAY, settings, promoted=frozenset(promoted), prior=prior)
    baseline = json.loads((run / "baseline.json").read_text())
    assert (baseline["rates"]["home"], baseline["rates"]["away"]) == pytest.approx(fit.rates("384", "359"))
    assert baseline["rho"] == fit.rho and baseline["goals_per_sot"] == pytest.approx(fit.goals_per_sot)
    assert baseline["fit"] == {"half_life_days": 100.0, "goal_weight": 0.5, "xg_weight": 0.0, "version": "0.1.0"}
    # Defence is on a goals scale, not around 1, so a figure means nothing without the league's mean.
    attack, defence = (
        fmean(strengths[team.espn_id] for team in names.teams("eng.1")) for strengths in (fit.attack, fit.defence)
    )
    lines = (run / "sheet.md").read_text().split("## Crystal Palace")[0].splitlines()
    assert f"| mean of the league's 20 clubs | {attack:.2f} | {defence:.2f} |" in lines
    assert f"home advantage: {fit.home_advantage:.2f} (multiplies the home side's goal rate)" in lines


def test_the_match_being_priced_is_left_out_when_its_result_is_known(run, web):
    known = json.loads((run / "baseline.json").read_text())
    web.add("eng.1/scoreboard?dates=20261227", b'{"events": []}')
    sheet.build_sheet(run, today=DAY)
    assert json.loads((run / "baseline.json").read_text()) == known


def test_a_team_with_no_matches_yet(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    text = (tmp_path / "sheet.md").read_text()
    assert "Fulham minutes window: 0" in text and "Arsenal minutes window: 10" in text
    scoring = section(text, "Fulham", "Scoring")
    assert "played 0" in scoring and "0.00" not in scoring and "penalties scored: N/A" in scoring
    for heading in ("Scoreline profile", "Style", "Corners"):
        body = section(text, "Fulham", heading)
        assert "N/A" in body and "0.00" not in body
    records = [line for line in section(text, "Fulham", "Game state").splitlines() if "| " in line][2:]
    assert len(records) == 5 and all(line.endswith("| N/A | N/A | N/A |") for line in records)
    eleven = section(text, "Fulham", "Eleven")
    assert "usual eleven unreliable: fewer than three matches with a line-up in the window" in eleven
    assert "unreliable" not in section(text, "Arsenal", "Eleven")
    baseline = json.loads((tmp_path / "baseline.json").read_text())
    assert baseline["corners"]["home"] == {
        "won": None,
        "conceded": None,
        "rank_won": None,
        "rank_conceded": None,
        "flag": False,
    }
    assert {p["figure"] for p in baseline["players"]["home"]} == {None}


def test_before_the_team_sheet(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    text = (tmp_path / "sheet.md").read_text()
    for team in ("Fulham", "Arsenal"):
        lines = section(text, team, "Eleven").splitlines()
        assert "confirmed eleven: team sheet not published" in lines
        assert "MISSING none" in lines and "NEW none" in lines
    assert json.loads((tmp_path / "baseline.json").read_text())["eleven"] == {"home": None, "away": None}
    # This summary, unlike the finished one, was saved with its betting and news keys.
    for name in ("sheet.md", "baseline.json"):
        written = (tmp_path / name).read_text().lower()
        assert not [key for key in BETTING_KEYS if key in written]


def test_a_squad_without_eleven_starters_is_not_a_team_sheet(run, web):
    summary = json.loads((FIXTURES / "summary_post.json").read_text())
    for player in summary["rosters"][1]["roster"][:11]:
        player["starter"] = False
    web.add("eng.1/summary?event=401878735", json.dumps(summary).encode())
    sheet.build_sheet(run, today=DAY)
    text = (run / "sheet.md").read_text()
    assert "team sheet not published" in section(text, "Arsenal", "Eleven")
    assert "MISSING none" in section(text, "Arsenal", "Eleven")
    eleven = json.loads((run / "baseline.json").read_text())["eleven"]
    assert eleven["away"] is None and len(eleven["home"]) == 11


def test_the_third_column_is_the_teams_own_venue(run):
    text = (run / "sheet.md").read_text()
    assert "| goals for | 1.75 | 2.17 | 1.12 |" in section(text, "Arsenal", "Scoring")
    assert "| over 2.5 | 0.50 | 0.25 |" in section(text, "Arsenal", "Scoreline profile")
    assert "| goals for | 1.38 | 2.00 | 1.57 |" in section(text, "Crystal Palace", "Scoring")
    assert "| over 2.5 | 0.75 | 0.86 |" in section(text, "Crystal Palace", "Scoreline profile")


def test_figures_that_are_not_cut_off_at_kickoff_say_so(run):
    text = (run / "sheet.md").read_text()
    published = "as published when this sheet was written; may include matches from kickoff day on"
    assert published in section(text, "Arsenal", "Table")
    players = section(text, "Arsenal", "Players").splitlines()
    assert "starts, minutes share and the per-90 figures: over the minutes window" in players
    assert (
        f"season columns and squad shares: from the feed's roster, {published};"
        " they can be a match behind or ahead of the window columns"
    ) in players


def test_the_goal_share_is_of_the_squads_goals(run):
    players = section((run / "sheet.md").read_text(), "Arsenal", "Players")
    assert "| share of squad goals | share of squad on target |" in players
    assert "share of team" not in players
    assert (
        "squad shares: of the goals scored, and of the shots put on target, by the players on the roster;"
        " own goals are not counted"
    ) in players.splitlines()


def test_a_roster_behind_the_window_is_named(run, web):
    lag = "season figures behind the window for: "
    # The ten matches of the window are one saved match, so the saved roster is behind.
    players = section((run / "sheet.md").read_text(), "Arsenal", "Players").splitlines()
    assert players[-4].startswith("| ") and players[-3] == ""
    assert players[-2].startswith(lag) and "Kai Havertz" in players[-2]
    # Nobody at Palace is on the saved roster, which is Arsenal's: nothing to compare.
    assert lag not in section((run / "sheet.md").read_text(), "Crystal Palace", "Players")

    def rebuilt(assists):
        roster = json.loads((FIXTURES / "roster.json").read_text())
        for player in roster["athletes"]:
            splits = (player.get("statistics") or {}).get("splits") or {}
            for group in splits.get("categories", []):
                for stat in group["stats"]:
                    if stat["name"] in ("totalGoals", "goalAssists", "totalShots", "shotsOnTarget"):
                        late = stat["name"] == "goalAssists" and player["displayName"] == "Martin Ødegaard"
                        stat["value"] = assists if late else 99.0
        web.add("eng.1/teams/359/roster", json.dumps(roster).encode())
        sheet.build_sheet(run, today=DAY)
        return section((run / "sheet.md").read_text(), "Arsenal", "Players").splitlines()

    assert not any(line.startswith(lag) for line in rebuilt(99.0))
    assert rebuilt(0.0)[-2] == f"{lag}Martin Ødegaard"


def roster_with(goals: int) -> bytes:
    """The saved roster, with that many goals, all of them Havertz's."""
    roster = json.loads((FIXTURES / "roster.json").read_text())
    for player in roster["athletes"]:
        splits = (player.get("statistics") or {}).get("splits") or {}
        for stat in (stat for group in splits.get("categories", []) for stat in group["stats"]):
            if stat["name"] == "totalGoals":
                stat["value"] = goals if player["displayName"] == "Kai Havertz" else 0
    return json.dumps(roster).encode()


def roster_goals_lines(run_dir) -> list[str]:
    players = section((run_dir / "sheet.md").read_text(), "Arsenal", "Players").splitlines()
    return [line for line in players if line.startswith("roster goals")]


@pytest.mark.parametrize(
    "own_goals, on_the_roster, expected",
    [
        ([False], 1, []),
        ([True], 0, []),
        ([False, True], 1, []),
        ([False], 0, ["roster goals 0, own goals for 0, team league goals 1: roster 1 short"]),
        ([False], 2, ["roster goals 2, own goals for 0, team league goals 1: roster 1 over"]),
        ([True], 1, ["roster goals 1, own goals for 1, team league goals 1: roster 1 over"]),
        ([False, True], 0, ["roster goals 0, own goals for 1, team league goals 2: roster 1 short"]),
    ],
    ids=[
        "equal",
        "equal after an own goal",
        "equal after one of two",
        "short",
        "over",
        "over by the own goal",
        "an own goal and one short",
    ],
)
def test_the_roster_goals_and_own_goals_are_set_against_the_teams(web, tmp_path, own_goals, on_the_roster, expected):
    """Arsenal's season is one match, at Palace, with these goals for it: own goals or Havertz's."""
    fulham_before_its_first_match(web, tmp_path)
    rows = (FIXTURES / "E0_2627.csv").read_text("utf-8-sig").splitlines(keepends=True)
    web.add("mmz4281/2627/E0.csv", "".join(r for r in rows if "Fulham" not in r and "Arsenal" not in r).encode())
    results = json.loads((FIXTURES / "team_results.json").read_text())
    results["events"] = [event for event in results["events"] if event["id"] == "401878735"]
    web.add("eng.1/teams/359/schedule", json.dumps(results).encode())
    board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    (match,) = [event["competitions"][0] for event in board["events"] if event["id"] == "401878735"]
    (goal,) = [d for d in match["details"] if d["scoringPlay"] and d["team"]["id"] == "359"]
    others = [d for d in match["details"] if d is not goal]
    match["details"] = [*({**goal, "ownGoal": own} for own in own_goals), *others]
    (arsenal,) = [side for side in match["competitors"] if side["team"]["id"] == "359"]
    arsenal["score"] = str(len(own_goals))
    web.add("eng.1/scoreboard?dates=20261227", json.dumps(board).encode())
    web.add("eng.1/teams/359/roster", roster_with(on_the_roster))
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    assert roster_goals_lines(tmp_path) == expected


def test_the_roster_goals_line_is_under_the_table_and_explained_above_it(run, web):
    web.add("eng.1/teams/359/roster", roster_with(27))
    sheet.build_sheet(run, today=DAY)
    lines = section((run / "sheet.md").read_text(), "Arsenal", "Players").splitlines()
    assert lines[-5].startswith("| ") and lines[-4] == "" and lines[-3].startswith("roster goals 27, ")
    assert lines[-2].startswith("season figures behind the window for: ")
    assert lines[-1].startswith("on the roster with no minutes in the window: ")
    assert (
        "under the table, when they do not add up: the roster's goals and the own goals scored for the"
        " team, against the team's league goals; short is a roster that has not caught up with the latest"
        " match, or a scorer who is no longer on the roster, and the tool cannot tell which; over can be a"
        " match the sheet's league rows leave out; own goals for N/A means that the scoreboards did not"
        " list every goal, so the own goals are unknown and no verdict is given"
    ) in lines


ABSENT = "on the roster with no minutes in the window: "


def absent_lines(run_dir, team: str) -> list[str]:
    players = section((run_dir / "sheet.md").read_text(), team, "Players").splitlines()
    return [line for line in players if line.startswith(ABSENT)]


def test_players_who_have_played_this_season_but_not_in_the_window_are_named(run):
    # Meslier, on no appearances, and the players with no statistics at all are left out.
    assert absent_lines(run, "Arsenal") == [
        f"{ABSENT}Bruno Guimarães (14 appearances, 3 goals), Ezri Konsa (13 appearances, 1 goal),"
        " Myles Lewis-Skelly (12 appearances, 0 goals), Martín Zubimendi (8 appearances, 0 goals),"
        " Bukayo Saka (7 appearances, 3 goals), Cristhian Mosquera (2 appearances, 0 goals),"
        " Kepa Arrizabalaga (1 appearance, 0 goals)"
    ]
    assert (
        "the players named under the table as on the roster with no minutes in the window have season"
        " figures and no row because they did not play in the window, which does not mean that they are"
        " unavailable; coming on in added time counts as no minutes"
    ) in section((run / "sheet.md").read_text(), "Arsenal", "Players").splitlines()


@pytest.mark.parametrize(
    "appearances, expected",
    [
        ({}, []),
        ({"Bukayo Saka": 7}, [f"{ABSENT}Bukayo Saka (7 appearances, 3 goals)"]),
        (
            {"Bukayo Saka": 7, "Ezri Konsa": 9},
            [f"{ABSENT}Ezri Konsa (9 appearances, 1 goal), Bukayo Saka (7 appearances, 3 goals)"],
        ),
        (
            {"Ezri Konsa": 7, "Bukayo Saka": 7},
            [f"{ABSENT}Bukayo Saka (7 appearances, 3 goals), Ezri Konsa (7 appearances, 1 goal)"],
        ),
    ],
    ids=["none", "one", "most appearances first", "then by name"],
)
def test_the_absent_players_order(run, web, appearances, expected):
    played = {p.athlete_id for p in espn.summary("eng.1", "401878735").away.players if p.minutes}
    roster = json.loads((FIXTURES / "roster.json").read_text())
    for player in roster["athletes"]:
        if player["id"] not in played and player.get("statistics"):
            for group in player["statistics"]["splits"]["categories"]:
                for stat in group["stats"]:
                    if stat["name"] == "appearances":
                        stat["value"] = appearances.get(player["displayName"], 0)
    web.add("eng.1/teams/359/roster", json.dumps(roster).encode())
    sheet.build_sheet(run, today=DAY)
    assert absent_lines(run, "Arsenal") == expected


def test_nobody_is_absent_from_a_window_without_line_ups(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    assert absent_lines(tmp_path, "Fulham") == []


def test_an_empty_roster_has_no_goals_to_compare(run, web):
    web.add("eng.1/teams/359/roster", b'{"athletes": []}')
    sheet.build_sheet(run, today=DAY)
    assert "roster goals 0" not in (run / "sheet.md").read_text()


def test_own_goals_are_unknown_when_a_goal_is_on_no_scoreboard(web, tmp_path):
    # The boards hold one of Arsenal's 29 goals: any of the others could be an own goal.
    fulham_before_its_first_match(web, tmp_path)
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    assert roster_goals_lines(tmp_path) == ["roster goals 28, own goals for N/A, team league goals 29"]


def test_the_schedule_has_the_current_league_runs(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    text = (tmp_path / "sheet.md").read_text()
    lines = section(text, "Arsenal", "Schedule").splitlines()
    at = lines.index("league runs, this season: unbeaten 11, scored in 11, conceded in 6")
    assert lines[at + 1] == ("league runs away, this season: draws 3, unbeaten 5, scored in 5, conceded in 3")
    assert lines[at - 2].startswith("| 2026-") and lines[at - 1] == lines[at + 2] == ""
    assert lines[at + 3].startswith("days since the last match")
    fulham = section(text, "Fulham", "Schedule").splitlines()
    assert "league runs, this season: none of three or more" in fulham
    assert "league runs at home, this season: none of three or more" in fulham

    # Palace 1-1 Arsenal, which the season file does not have yet, comes from the scoreboard.
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    lines = section((tmp_path / "sheet.md").read_text(), "Arsenal", "Schedule").splitlines()
    assert "league runs, this season: unbeaten 12, scored in 12, conceded in 7" in lines
    assert "league runs away, this season: draws 4, unbeaten 6, scored in 6, conceded in 4" in lines


ARSENAL_ELEVEN = (
    "David Raya, Gabriel Magalhães, William Saliba, Riccardo Calafiori, Ben White, Declan Rice,"
    " Mikel Merino, Martin Ødegaard, Kai Havertz, Christos Tzolis, Max Dowman"
)


def test_the_last_two_elevens(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    earlier = json.loads((FIXTURES / "summary_post.json").read_text())
    earlier["header"]["competitions"][0]["date"] = "2026-12-20T16:30Z"
    (arsenal,) = [side for side in earlier["rosters"] if side["homeAway"] == "away"]
    del arsenal["formation"]
    # Four others in the places of Raya, Gabriel, Saliba and Calafiori.
    for number, player in enumerate(arsenal["roster"][:4], start=1):
        assert player["starter"]
        player["athlete"] = {"id": f"other{number}", "displayName": f"Other {number}"}
    # The same player under another name is not a change.
    (white,) = [p for p in arsenal["roster"] if p["athlete"]["displayName"] == "Ben White"]
    white["athlete"]["displayName"] = "Benjamin White"
    results = json.loads((FIXTURES / "team_results.json").read_text())["events"]
    second = sorted(results, key=lambda event: event["date"])[-2]
    web.add(f"eng.1/summary?event={second['id']}", json.dumps(earlier).encode())
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    text = (tmp_path / "sheet.md").read_text()
    lines = section(text, "Arsenal", "Eleven").splitlines()
    _, rest = ARSENAL_ELEVEN.replace("Ben White", "Benjamin White").split("Riccardo Calafiori, ")
    assert lines[-5:] == [
        "NEW none",
        "",
        f"last eleven (2026-12-27 v Crystal Palace, away, 4-3-3): {ARSENAL_ELEVEN}",
        f"eleven before that (2026-12-20 v Crystal Palace, away): Other 1, Other 2, Other 3, Other 4, {rest}",
        "changes between them: 4",
    ]
    assert section(text, "Fulham", "Eleven").splitlines()[-2:] == ["", "last eleven: not available"]


def test_one_match_has_only_a_last_eleven(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    results = json.loads((FIXTURES / "team_results.json").read_text())
    results["events"] = [max(results["events"], key=lambda event: event["date"])]
    web.add("eng.1/teams/359/schedule", json.dumps(results).encode())
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    lines = section((tmp_path / "sheet.md").read_text(), "Arsenal", "Eleven").splitlines()
    assert lines[-2:] == ["", f"last eleven (2026-12-27 v Crystal Palace, away, 4-3-3): {ARSENAL_ELEVEN}"]


def test_the_table_says_which_side_of_each_line_a_team_is_on(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    text = (tmp_path / "sheet.md").read_text()
    assert section(text, "Fulham", "Table").splitlines()[-3:] == [
        "gap to first place (this team's points minus the leader's): -25",
        "17 points behind the last Champions League place",
        "in the relegation zone; 1 point from safety",
    ]
    assert section(text, "Arsenal", "Table").splitlines()[-3:] == [
        "gap to first place (this team's points minus the leader's): 0",
        "in the Champions League places; 10 points ahead of the first team outside them",
        "25 points above the relegation zone",
    ]


def test_a_zone_that_no_row_has_is_not_available(run, web):
    standings = (FIXTURES / "standings.json").read_text()
    web.add(
        "soccer/eng.1/standings", standings.replace("Champions League", "New").replace("Relegation", "New").encode()
    )
    sheet.build_sheet(run, today=DAY)
    table = section((run / "sheet.md").read_text(), "Arsenal", "Table").splitlines()
    assert "Champions League places: N/A" in table and "relegation zone: N/A" in table


def test_the_matches_without_xg_are_named(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    # The season file stops before this board, so Palace 1-1 Arsenal comes from it, with no xG.
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    text = (tmp_path / "sheet.md").read_text()
    scoring = section(text, "Arsenal", "Scoring")
    assert "| played 17 | played 6 | played 9 |" in scoring
    assert "| matches with xG 16 | matches with xG 5 | matches with xG 8 |" in scoring
    lines = scoring.splitlines()
    named = lines.index("no xG for: 2026-12-27 v Crystal Palace")
    assert lines[named - 2].startswith("| goals minus xG against") and lines[named - 1] == lines[named + 1] == ""
    assert "no xG for" not in section(text, "Fulham", "Scoring")


def test_missing_and_new_name_the_player_and_his_share(run, web):
    summary = json.loads((FIXTURES / "summary_post.json").read_text())
    for player in summary["rosters"][1]["roster"]:
        if player["athlete"]["displayName"] in ("Ben White", "Jurriën Timber"):
            player["starter"] = not player["starter"]
    web.add("eng.1/summary?event=401878735", json.dumps(summary).encode())
    sheet.build_sheet(run, today=DAY)
    lines = section((run / "sheet.md").read_text(), "Arsenal", "Eleven").splitlines()
    assert "MISSING Ben White 0.62" in lines and "NEW Jurriën Timber 0.38" in lines


def test_board_figures_come_from_the_teams_own_matches(run, web):
    # Three matches, of which one is Palace 1-1 Arsenal: Havertz 71', Disasi 80'.
    web.add("eng.1/scoreboard?dates=20261220", "scoreboard_post.json")
    # The first run kept the empty board for that day.
    http.forget(next(url for url in web.calls if url.endswith("dates=20261220")))
    sheet.build_sheet(run, today=DAY)
    text = (run / "sheet.md").read_text()
    timing = section(text, "Arsenal", "Timing")
    assert "matches on scoreboards: 1 of 16" in timing
    assert "| for | 0 | 0 | 0 | 0 | 1 | 0 | 0.00 |" in timing
    assert "| against | 0 | 0 | 0 | 0 | 0 | 1 | 1.00 |" in timing
    state = section(text, "Arsenal", "Game state")
    assert "| scored first | 0 | 1 | 0 |" in state and "matches led and not won: 1" in state
    assert "penalties scored: 0" in section(text, "Arsenal", "Scoring")


def test_every_cell_is_filled(run):
    text = (run / "sheet.md").read_text()
    assert not re.search(r"\| *\||None|\bnan\b", text)


def test_the_schedule_names_competitions_and_opponents(run):
    schedule = section((run / "sheet.md").read_text(), "Arsenal", "Schedule")
    assert "| 2026-12-20 | English Premier League | home | Manchester United | 3-2 |" in schedule
    assert "UEFA Champions League" in schedule
    assert "| 2026-12-30 | Premier League | away | Fulham |" in schedule
    assert "days since the last match: 7" in schedule and "days until the next match: 3" in schedule


def test_each_opponent_has_its_league_rank(run):
    lines = section((run / "sheet.md").read_text(), "Arsenal", "Schedule").splitlines()
    assert "| last matches | competition | venue | opponent | result | league rank |" in lines
    assert "| next matches | competition | venue | opponent | league rank |" in lines
    assert "| 2026-12-20 | English Premier League | home | Manchester United | 3-2 | 17 |" in lines
    assert "| 2026-12-30 | Premier League | away | Fulham | 18 |" in lines
    # Real Madrid is in another league's table.
    [abroad] = [line for line in lines if "Real Madrid" in line]
    assert abroad.endswith(" | N/A |")
    assert (
        "league rank: the opponent's place in this league's table, as published when this sheet was written;"
        " may include matches from kickoff day on; N/A for a club that is not in this league"
    ) in lines


def test_matches_still_to_be_played_before_this_one_are_listed_and_counted(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    (tmp_path / "match.json").write_text(json.dumps(UPCOMING | {"kickoff_utc": "2027-01-05T19:30:00+00:00"}))
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    lines = section((tmp_path / "sheet.md").read_text(), "Arsenal", "Schedule").splitlines()
    at = lines.index("| still to be played before this match | competition | venue | opponent | league rank |")
    assert lines[at + 2 : at + 5] == [
        "| 2026-12-30 | Premier League | away | Fulham | 18 |",
        "| 2027-01-02 | Premier League | home | Ipswich Town | 20 |",
        "",
    ]
    assert lines[at + 5 : at + 7] == [
        "days since the last match: 3 (with the matches still to be played before this one)",
        "matches in the last 14 days: 3 (of the 5 the feed lists and the 2 still to be played before this one)",
    ]
    fulham = section((tmp_path / "sheet.md").read_text(), "Fulham", "Schedule")
    assert "still to be played" not in fulham


def test_a_postponed_fixture_is_neither_played_nor_next(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    (tmp_path / "match.json").write_text(json.dumps(UPCOMING | {"kickoff_utc": "2027-01-05T19:30:00+00:00"}))
    listed = json.loads((FIXTURES / "team_fixtures.json").read_text())
    for event in listed["events"]:
        if event["date"][:10] in ("2027-01-02", "2027-01-08"):
            event["competitions"][0]["status"]["type"]["name"] = "STATUS_POSTPONED"
    web.add("all/teams/359/", json.dumps(listed).encode())
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    schedule = section((tmp_path / "sheet.md").read_text(), "Arsenal", "Schedule")
    assert "Ipswich Town" not in schedule and "Bradford City" not in schedule
    assert "days since the last match: 6 " in schedule and "days until the next match: 11" in schedule


def test_the_players_sent_off_are_named(run, web):
    for team in ("Arsenal", "Crystal Palace"):
        # The boards of the first run hold no match of either.
        lines = section((run / "sheet.md").read_text(), team, "Game state").splitlines()
        assert "sent off: N/A" in lines and "opponent sent off: N/A" in lines
    body = json.loads((FIXTURES / "scoreboard_post.json").read_text())
    [match] = [event["competitions"][0] for event in body["events"] if event["id"] == "401878735"]
    white, calafiori, _ = (d for d in match["details"] if d["yellowCard"] and d["team"]["id"] == "359")
    for card, minute in ((white, "90'+2'"), (calafiori, "55'")):
        card.update(yellowCard=False, redCard=True, clock={"displayValue": minute})
    web.add("eng.1/scoreboard?dates=20261220", json.dumps(body).encode())
    http.forget(next(url for url in web.calls if url.endswith("dates=20261220")))
    sheet.build_sheet(run, today=DAY)
    text = (run / "sheet.md").read_text()
    coverage = [
        "both sent off lines: this season's league matches, from the scoreboards counted above",
        "the feed does not say whether a carded player was on the pitch, so a card shown on the bench or"
        " after a substitution is in them too",
    ]
    assert section(text, "Arsenal", "Game state").splitlines()[-5:] == [
        "matches led and not won: 1",
        "sent off: 2026-12-27 v Crystal Palace, Riccardo Calafiori 55'; 2026-12-27 v Crystal Palace, Ben White 90'",
        "opponent sent off: none",
        *coverage,
    ]
    assert section(text, "Crystal Palace", "Game state").splitlines()[-4:] == [
        "sent off: none",
        "opponent sent off: 2026-12-27 v Arsenal, 55'; 2026-12-27 v Arsenal, 90'",
        *coverage,
    ]


# The entry of the sheet's list that covers each reason, or None for one that is never in the rates.
# A new reason needs a row here.
COVERED_BY = {
    "goals-vs-xg": "and xG over the season",
    "opponents": "- how strong the opponents were",
    "small-sample": None,
    "line-up": None,
    "penalties": None,
    "red-card": None,
    "recent-change": None,
    "shots": None,
}


def saved_reasons(run_dir) -> list[str]:
    return json.loads((run_dir / "baseline.json").read_text())["reasons_in_the_rates"]


def reasons_on_the_list(run_dir) -> list[str]:
    printed = "\n".join(what_the_rates_hold(run_dir))
    return [reason for reason, entry in COVERED_BY.items() if entry and entry in printed]


def test_every_reason_has_a_row_and_its_words():
    assert list(sheet.REASONS) == list(COVERED_BY)
    assert list(sheet.REASONS.values()) == [
        "goals far from xG",
        "the strength of the opponents",
        "a small sample",
        "who plays",
        "penalties",
        "a sending-off in an earlier match",
        "a recent change",
        "shots",
    ]


def test_the_baseline_says_what_the_fit_uses(run, monkeypatch):
    lines = section_of_the_baseline(run)
    assert (
        "fitted on goals (0.60) and shots on target (0.40), half-life 240 days;"
        " xG has 0.40 of the weight in the 160 of 200 matches that have it: 160 of 160 this season, 0 of 40 last season"
    ) in lines
    monkeypatch.setattr(model, "load_settings", lambda: (FitSettings(97.5, 0.25), (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    lines = section_of_the_baseline(run)
    assert "fitted on goals (0.25) and shots on target (0.75), half-life 97.5 days; xG is not used" in lines


def test_the_baseline_says_how_many_matches_had_xg(run, monkeypatch):
    monkeypatch.setattr(model, "load_settings", lambda: (FitSettings(240, 0.6, 0.4), (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    assert (
        "fitted on goals (0.60) and shots on target (0.40), half-life 240 days;"
        " xG has 0.40 of the weight in the 160 of 200 matches that have it: 160 of 160 this season, 0 of 40 last season"
    ) in section_of_the_baseline(run)
    assert json.loads((run / "baseline.json").read_text())["fit"]["xg_weight"] == 0.4


def test_the_baseline_shows_when_no_match_has_xg(run, web, monkeypatch):
    web.add("mmz4281/2627/E0.csv", (FIXTURES / "E0_2627.csv").read_bytes().replace(b"HxG", b"Gone"))
    monkeypatch.setattr(model, "load_settings", lambda: (FitSettings(240, 0.6, 0.4), (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    assert any(
        line.endswith(
            "; xG has 0.40 of the weight in the 0 of 200 matches that have it: 0 of 160 this season, 0 of 40 last season"
        )
        for line in section_of_the_baseline(run)
    )


def test_the_baseline_shows_which_season_has_the_xg(run, web, monkeypatch):
    web.add("mmz4281/2627/E0.csv", (FIXTURES / "E0_2627.csv").read_bytes().replace(b"HxG", b"Gone"))
    head, *games = (FIXTURES / "E0_2526_head.csv").read_bytes().splitlines()
    web.add("mmz4281/2526/E0.csv", b"\n".join([head + b",HxG,AxG", *(game + b",1.2,0.8" for game in games)]))
    # A finished season's file is in the cache from the first sheet.
    http.forget(next(url for url in web.calls if url.endswith("2526/E0.csv")))
    monkeypatch.setattr(model, "load_settings", lambda: (FitSettings(240, 0.6, 0.4), (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    assert any(
        line.endswith(
            "; xG has 0.40 of the weight in the 40 of 200 matches that have it:"
            " 0 of 160 this season, 40 of 40 last season"
        )
        for line in section_of_the_baseline(run)
    )
    assert saved_reasons(run) == reasons_on_the_list(run) == ["goals-vs-xg", "opponents"]


def section_of_the_baseline(run_dir) -> list[str]:
    return (run_dir / "sheet.md").read_text().split("## Baseline\n")[1].split("\n## ")[0].splitlines()


def what_the_rates_hold(run_dir) -> list[str]:
    lines = section_of_the_baseline(run_dir)
    start = lines.index("already in the goal rates, so no reason to move them:")
    assert lines[start - 1] == ""
    return lines[start + 1 :]


def first_entry(measures, gap="any gap between them or between one of them and"):
    return (
        f"- {measures} over the season: how high or low they are, the totals and shares in Scoreline profile, such as"
        f" over 2.5, and {gap} the goal rates above. A gap counts for a side, for both sides together, for a split or"
        " for a scorer, in the last six and at this venue too."
        " Still open: the last six against the season, and a side's own level at this venue, totals and shares included,"
        " beyond what the last entry gives"
    )


def test_the_baseline_ends_with_what_the_rates_hold(run):
    (factor,) = re.findall(r"^home advantage: (\S+) ", "\n".join(section_of_the_baseline(run)), re.M)
    assert what_the_rates_hold(run) == [
        first_entry("goals, shots on target and xG"),
        "- how strong the opponents were",
        f"- playing at home or away, by the same factor for every side: {factor} home against away."
        " So, with as many matches at home as away, a side scores about 1.10 times its season figure at home and"
        " 0.90 times away, and concedes the other way round. Still open: a side whose own figures differ from that",
    ]
    assert saved_reasons(run) == reasons_on_the_list(run) == ["goals-vs-xg", "opponents"]


@pytest.mark.parametrize(
    ("settings", "gone", "entry"),
    [
        (FitSettings(240, 0.6, 0.0), (), first_entry("goals and shots on target")),
        (FitSettings(240, 0.6, 0.4), (b"HxG",), first_entry("goals and shots on target")),
        (FitSettings(240, 0.6, 0.4), (b"HST", b"AST"), first_entry("goals and xG")),
        (FitSettings(240, 1.0, 0.4), (), first_entry("goals and xG")),
        (FitSettings(240, 1.0, 0.0), (), first_entry("goals", "any gap between them and")),
    ],
)
def test_the_list_names_only_what_the_fit_had(run, web, monkeypatch, settings, gone, entry):
    for url, name in (("mmz4281/2627/E0.csv", "E0_2627.csv"), ("mmz4281/2526/E0.csv", "E0_2526_head.csv")):
        body = (FIXTURES / name).read_bytes()
        for column in gone:
            body = body.replace(column, b"Gone" + column[:1])
        web.add(url, body)
    # A finished season's file is in the cache from the first sheet.
    http.forget(next(url for url in web.calls if url.endswith("2526/E0.csv")))
    monkeypatch.setattr(model, "load_settings", lambda: (settings, (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    assert what_the_rates_hold(run)[0] == entry
    assert saved_reasons(run) == reasons_on_the_list(run)
    assert ("goals-vs-xg" in saved_reasons(run)) == ("xG" in entry)


# Every part of the fit is on the sheet's list, or is left out of it for a reason. Something new in the fit
# needs a row here, and an entry in `_in_the_rates` unless no worker could argue from it. Without the entry
# a fact can move a price twice.
HELD = {
    "FitSettings.goal_weight": "- goals, shots on target",
    "FitSettings.xg_weight": "and xG over the season",
    "Fit.attack": "- how strong the opponents were",
    "Fit.defence": "- how strong the opponents were",
    "Fit.home_advantage": "- playing at home or away",
    "fit.rows": "over the season",
}
LEFT_OUT = {
    "FitSettings.half_life_days": "no worker has argued from it, and the section's first line gives it",
    "Fit.league": "names the fit",
    "Fit.as_of": "names the fit",
    "Fit.settings": "its fields have their own rows",
    "Fit.rho": "moves the chances of four low scores, the same for every match of the league, and no rate",
    "Fit.goals_per_sot": "a scale for shots on target, which are on the list",
    "fit.league": "names the fit",
    "fit.as_of": "names the fit",
    "fit.settings": "its fields have their own rows",
    "fit.promoted": "a start for sides with few matches, and no worker has argued from it",
    "fit.prior": "a start for sides with few matches, and no worker has argued from it",
}


def test_everything_in_the_fit_is_on_the_list_or_left_out_for_a_reason(run):
    parts = {f"{part.__name__}.{field.name}" for part in (FitSettings, Fit) for field in fields(part)}
    parts |= {f"fit.{name}" for name in signature(model.fit).parameters}
    assert parts == HELD.keys() | LEFT_OUT.keys() and not HELD.keys() & LEFT_OUT.keys()
    printed = "\n".join(what_the_rates_hold(run))
    for part, entry in HELD.items():
        assert entry in printed, part


def test_the_figures_for_one_venue_are_made_from_the_factor_before_it_is_rounded():
    fit = Fit("eng.1", DAY, FitSettings(240, 0.6, 0.4), {}, {}, 1.0149, 0.0, 0.3)
    # Made from 1.01, the factor as printed, both figures would read 1.00.
    last = sheet._in_the_rates(fit, [])[-1]
    for part in ("1.01 home against away", "about 1.01 times", "0.99 times away"):
        assert part in last


def test_the_rates_and_the_probabilities_are_the_fit_and_nothing_else(run, monkeypatch):
    fits, fit = [], model.fit

    def kept(*args, **kwargs):
        fits.append(fit(*args, **kwargs))
        return fits[-1]

    monkeypatch.setattr(model, "fit", kept)
    sheet.build_sheet(run, today=DAY)
    (found,) = fits
    home, away = MATCH["home"]["id"], MATCH["away"]["id"]
    rates = (
        found.attack[home] * found.defence[away] * found.home_advantage,
        found.attack[away] * found.defence[home],
    )
    baseline = json.loads((run / "baseline.json").read_text())
    # What is put in between is not on the sheet's list of what the rates hold.
    assert (baseline["rates"]["home"], baseline["rates"]["away"]) == rates
    grid = markets(score_grid(*rates, found.rho))
    assert baseline["probabilities"] == {
        "home": grid.home,
        "draw": grid.draw,
        "away": grid.away,
        "over25": grid.over25,
        "btts": grid.btts,
    }


def test_a_priced_run_keeps_its_sheet(run, web, capsys):
    (run / "priced.md").write_text("PRICED\n")
    written = {path: path.read_bytes() for path in run.iterdir() if path.is_file()}
    web.calls.clear()
    assert cli.main(["sheet", str(run)]) == 1
    assert capsys.readouterr().err == (
        f"{run}: already priced, and the prices rest on its sheet; open a new run with golazo open\n"
    )
    assert {path: path.read_bytes() for path in run.iterdir() if path.is_file()} == written
    assert web.calls == []


@pytest.mark.parametrize(
    "name", ["live.md", "notes-away.md", "match-so-far.md", "case-open.md", "wildcard.md", "rulings.md"]
)
def test_a_run_whose_workers_have_started_keeps_its_sheet(run, web, capsys, name):
    (run / name).write_text("")
    written = {path: path.read_bytes() for path in run.iterdir() if path.is_file()}
    web.calls.clear()
    assert cli.main(["sheet", str(run)]) == 1
    assert capsys.readouterr().err == (
        f"{run}: already has {name}, which rests on its sheet; open a new run with golazo open\n"
    )
    assert {path: path.read_bytes() for path in run.iterdir() if path.is_file()} == written
    assert web.calls == []


def test_a_sheet_can_be_written_again_until_then(run):
    # live.json without live.md is what golazo live leaves when it is cut off, and it can be run again.
    (run / "live.json").write_text("{}")
    for _ in range(2):
        sheet.build_sheet(run, today=DAY)


def test_the_summary_of_a_match_that_ended_last_night_is_not_kept(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    for _ in range(2):
        sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    asked = Counter(url.split("event=")[1] for url in web.calls if "summary?event=" in url)
    # 401878735 was played on the 27th, 401879191 is the match itself.
    assert [event_id for event_id, count in asked.items() if count == 2] == ["401879191", "401878735"]


def test_opponents_have_the_lookups_name_or_else_the_feeds(run, web):
    summary = (FIXTURES / "summary_post.json").read_text()
    web.add("eng.1/summary?event=401878735", summary.replace("Manchester United", "Man Utd").encode())
    fixtures = (FIXTURES / "team_fixtures.json").read_text()
    web.add("all/teams/", fixtures.replace('"Fulham"', '"Fulham FC"').encode())
    sheet.build_sheet(run, today=DAY)
    schedule = section((run / "sheet.md").read_text(), "Crystal Palace", "Schedule")
    assert "| UEFA Europa League | away | Jagiellonia Bialystok | 2-2 |" in schedule
    assert "| English Premier League | home | Manchester United | 2-1 |" in schedule
    assert "| 2026-12-30 | Premier League | away | Fulham |" in schedule


def board(event_id: str, minutes: list[int], status: str = "STATUS_FULL_TIME") -> BoardMatch:
    return BoardMatch(
        event_id=event_id,
        kickoff=datetime(2026, 9, 1, tzinfo=UTC),
        state="post",
        status=status,
        home_id="1",
        away_id="2",
        home_goals=len(minutes),
        away_goals=0,
        goals=tuple(Goal(minute, "1", "A", False, False) for minute in minutes),
        reds=(),
        home_shots=None,
        away_shots=None,
        home_sot=None,
        away_sot=None,
        home_corners=None,
        away_corners=None,
    )


def test_timing_weights_need_a_hundred_goals_from_finished_matches(monkeypatch):
    boards = {date(2026, 9, 1): [board("1", [10] * 25 + [80] * 74), board("2", [20] * 9, "STATUS_ABANDONED")]}
    monkeypatch.setattr(espn, "scoreboard", lambda league, day, cache: boards[day])

    def weights():
        return sheet._timing_weights(sheet._boards("eng.1", boards, DAY))

    assert weights() == list(sheet.FALLBACK_TIMING)
    # The same match on a second board adds nothing.
    boards[date(2026, 9, 2)] = boards[date(2026, 9, 1)]
    assert weights() == list(sheet.FALLBACK_TIMING)
    boards[date(2026, 9, 3)] = [board("3", [50])]
    assert weights() == [0.25, 0.0, 0.0, 0.01, 0.0, 0.74]


def test_a_board_is_cached_from_the_day_before_yesterday_back(monkeypatch):
    cached = {}
    monkeypatch.setattr(espn, "scoreboard", lambda league, day, cache: cached.update({day.isoformat(): cache}) or [])
    sheet._boards("eng.1", [date(2026, 12, 25), date(2026, 12, 26), DAY], DAY)
    assert cached == {"2026-12-25": True, "2026-12-26": False, "2026-12-27": False}


def test_a_failed_fetch_writes_nothing(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    web.add("soccer/eng.1/standings", b"{}")
    with pytest.raises(GolazoError, match="ESPN standings eng.1: missing 'children'"):
        sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    assert outputs(tmp_path) == ["match.json"]


@pytest.fixture
def second_rename_fails(monkeypatch):
    """Makes the rename of baseline.json, the last step, raise what it is given."""

    def fail(error: BaseException) -> None:
        rename = Path.replace

        def replace(path, target):
            if path.name == "baseline.json.tmp":
                raise error
            return rename(path, target)

        monkeypatch.setattr(Path, "replace", replace)

    return fail


def test_a_failed_rename_leaves_neither_file(run, second_rename_fails):
    second_rename_fails(OSError("disk"))
    with pytest.raises(GolazoError, match="cannot write the sheet: disk"):
        sheet.build_sheet(run, today=DAY)
    assert outputs(run) == ["match.json"]


def test_a_failure_before_the_renames_keeps_the_earlier_pair(run):
    earlier = {name: (run / name).read_bytes() for name in ("sheet.md", "baseline.json")}
    # A folder in the way of the second partial file: the first one is already written.
    (run / "baseline.json.tmp").mkdir()
    with pytest.raises(GolazoError, match="cannot write the sheet"):
        sheet.build_sheet(run, today=DAY)
    assert outputs(run) == ["baseline.json", "baseline.json.tmp", "match.json", "sheet.md"]
    assert {name: (run / name).read_bytes() for name in earlier} == earlier


def test_a_kill_between_the_renames_leaves_no_earlier_baseline(run, second_rename_fails):
    second_rename_fails(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        sheet.build_sheet(run, today=DAY)
    assert (run / "sheet.md").exists() and not (run / "baseline.json").exists()


def test_the_command_prints_the_sheets_path(run, capsys, monkeypatch):
    built = []
    monkeypatch.setattr(sheet, "build_sheet", lambda run_dir, *, today: built.append((run_dir, today)))
    assert cli.main(["sheet", str(run)]) == 0
    assert built == [(run, datetime.now(UTC).date())]
    assert capsys.readouterr().out == f"{run / 'sheet.md'}\n"


def test_too_few_matches_for_a_corners_flag_say_so(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    text = (tmp_path / "sheet.md").read_text()
    assert section(text, "Fulham", "Corners").splitlines()[-1] == (
        "flag: N/A (fewer than 6 league matches with corner figures)"
    )
    assert section(text, "Arsenal", "Corners").splitlines()[-1] == "flag: no"
    # The price reads a yes or a no.
    assert json.loads((tmp_path / "baseline.json").read_text())["corners"]["home"]["flag"] is False


def test_a_team_sheet_without_a_window_to_compare_it_with(run, web):
    web.add("eng.1/teams/384/schedule", b'{"events": []}')
    sheet.build_sheet(run, today=DAY)
    text = (run / "sheet.md").read_text()
    palace = section(text, "Crystal Palace", "Eleven").splitlines()
    assert any(line.startswith("confirmed eleven: ") and "not published" not in line for line in palace)
    assert "MISSING not available (no line-up in the window)" in palace
    assert "NEW not available (no line-up in the window)" in palace
    assert "MISSING none" in section(text, "Arsenal", "Eleven").splitlines()


def test_window_matches_without_a_line_up_are_counted(web, tmp_path):
    fulham_before_its_first_match(web, tmp_path)
    results = json.loads((FIXTURES / "team_results.json").read_text())["events"]
    second, third = sorted(results, key=lambda event: event["date"])[-3:-1]
    bare = json.loads((FIXTURES / "summary_post.json").read_text())
    del bare["rosters"]
    for event in (second, third):
        web.add(f"eng.1/summary?event={event['id']}", json.dumps(bare).encode())
    sheet.build_sheet(tmp_path, today=date(2026, 12, 28))
    players = section((tmp_path / "sheet.md").read_text(), "Arsenal", "Players").splitlines()
    assert players[-1].startswith(
        "on the roster with no minutes in the window (8 of its 10 matches have a line-up): Bruno Guimarães ("
    )
    assert (
        "the players named under the table as on the roster with no minutes in the window have season"
        " figures and no row because they did not play in the matches of the window that have a line-up,"
        " which does not mean that they are unavailable; they may have played in one that has none;"
        " coming on in added time counts as no minutes"
    ) in players

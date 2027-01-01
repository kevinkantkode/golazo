"""Whole runs, from open to score, on the saved responses.

price and live read the baseline.json that sheet wrote, not the one in tests/factory.py, so a key that
one of them renames fails here.
"""

import json
import re
from datetime import UTC, date, datetime

import pytest

from golazo import cli, live, record, rundir, sheet
from tests.conftest import FIXTURES
from tests.factory import LIVE_READ, NO_CASES, NOTHING_FOUND, READ

EVENT = "401878735"
DAY = date(2026, 12, 27)
RESULTS = ("p_home", "p_draw", "p_away")


@pytest.fixture
def feed(web):
    """Crystal Palace v Arsenal, with the state of the match set by the test."""
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    web.add("mmz4281/2526/E0.csv", "E0_2526_head.csv")
    web.add("eng.1/scoreboard?dates=", b'{"events": []}')
    web.add("eng.1/summary?event=", "summary_post.json")
    web.add("all/teams/", "team_fixtures.json")
    web.add("soccer/eng.1/standings", "standings.json")
    for team in ("359", "384"):
        web.add(f"eng.1/teams/{team}/schedule", "team_results.json")
        web.add(f"eng.1/teams/{team}/roster", "roster.json")

    def at(state: str, status: str, clock: str = "0'") -> None:
        board = json.loads((FIXTURES / "scoreboard_post.json").read_text())
        [event] = [event for event in board["events"] if event["id"] == EVENT]
        event["status"]["type"].update(state=state, name=status)
        web.add("eng.1/scoreboard?dates=20261227", json.dumps(board).encode())
        summary = json.loads((FIXTURES / "summary_post.json").read_text())
        now = summary["header"]["competitions"][0]["status"]
        now["type"].update(state=state, name=status)
        now["displayClock"] = clock
        web.add(f"eng.1/summary?event={EVENT}", json.dumps(summary).encode())

    return at


def write(run, files):
    for name, text in files.items():
        (run / name).write_text(text)


def command(name, run):
    assert cli.main([name, str(run)]) == 0


def loaded(run, name):
    return json.loads((run / name).read_text())


def table(text, heading):
    """The rows of a table in priced.md, without its head."""
    body = text.split(f"## {heading}\n")[1].split("\n## ")[0]
    lines = [line for line in body.splitlines() if line.startswith("| ")]
    return {cells[0]: cells[1:] for line in lines[2:] for cells in [line.strip("| ").split(" | ")]}


def branches_recombine(text, names):
    rows = [list(map(float, table(text, "Branches")[name])) for name in names]
    headline = [float(table(text, "Markets")[name][1]) for name in ("Home win", "Draw", "Away win")]
    # Every figure is rounded to one decimal.
    return [sum(row[0] * row[n] / 100 for row in rows) for n in (1, 2, 3)] == pytest.approx(headline, abs=0.2)


def test_a_run_before_kickoff(feed, tmp_path, capsys):
    feed("pre", "STATUS_SCHEDULED")
    opened = datetime(2026, 12, 27, 17, 40, tzinfo=UTC)
    run = rundir.open_run("palace", "arsenal", on=None, now=opened, root=tmp_path)
    assert run.name == "174000-pre-confirmed"
    sheet.build_sheet(run, today=DAY)
    baseline = loaded(run, "baseline.json")
    write(
        run,
        {
            **NO_CASES,
            "notes-home.md": f"NOTES Crystal Palace {EVENT}\n{NOTHING_FOUND}",
            "notes-away.md": (
                f"NOTES Arsenal {EVENT}\nFACT availability reported | A out, knee | b, c | 2026-12-26\n{NOTHING_FOUND}"
            ),
            "case-home.md": f"CASE home {EVENT}\nPROPOSE home_rate +4 context | a | sheet: Schedule\n\nx\n\nKILL | y\n",
            "wildcard.md": f"WILDCARD {EVENT} against {baseline['most_likely']}\nROUTE\nA set piece.\n",
        },
    )
    command("check", run)
    write(run, {"rulings.md": "RULING accept home_rate +4 context | a | case-home.md#1\n"})
    command("price", run)

    priced, text = loaded(run, "priced.json"), (run / "priced.md").read_text()
    before, after = priced["baseline"], priced["adjusted"]
    assert before == pytest.approx(
        {
            **{f"p_{name}": chance for name, chance in baseline["probabilities"].items()},
            "rate_home": baseline["rates"]["home"],
            "rate_away": baseline["rates"]["away"],
        }
    )
    assert after["rate_home"] == pytest.approx(1.04 * before["rate_home"])
    assert after["rate_away"] == before["rate_away"] and after["p_home"] > before["p_home"]
    assert priced["most_likely"] == baseline["most_likely"] and priced["fit"] == baseline["fit"]
    assert branches_recombine(text, ("home scores first", "away scores first", "no goals"))
    # The sheet flags Palace's corners, and the match sheet has both elevens.
    assert len(table(text, "Corners")) == 2
    scorers = text.split("## Scorers\n")[1].split("\n## ")[0]
    assert re.search(r"^Axel Disasi \d+\.\d$", scorers, re.M) and re.search(r"^Kai Havertz \d+\.\d$", scorers, re.M)

    write(run, {"read.md": READ})
    command("check", run)
    command("record", run)
    recorded = loaded(run, "record.json")
    assert (recorded["baseline"], recorded["adjusted"], recorded["changed"]) == (before, after, False)
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert report.startswith("SCORE runs=1 scored=0 pending=1\n")
    assert "eng.1 2026-12-27 Crystal Palace v Arsenal pre-confirmed 1\n" in report

    kept = {path.name: path.read_bytes() for path in run.iterdir()}
    capsys.readouterr()
    command("gap", run)
    assert capsys.readouterr().out == "GAP N/A: ESPN has no usable odds for this match\n"
    assert {path.name: path.read_bytes() for path in run.iterdir()} == kept


def test_players_the_feed_gives_no_position(feed, web, tmp_path):
    feed("in", "STATUS_SECOND_HALF", "85'")
    # Every substitute, as in event 401874772, ita.1, and one starter.
    for part in ("eng.1/summary?event=", f"eng.1/summary?event={EVENT}"):
        summary = json.loads(web.routes[part])
        for player in (player for side in summary["rosters"] for player in side["roster"]):
            if not player["starter"] or player["athlete"]["displayName"] == "Ben White":
                del player["position"]
        web.add(part, json.dumps(summary).encode())
    roster = json.loads((FIXTURES / "roster.json").read_text())
    [substitute] = [player for player in roster["athletes"] if player["displayName"] == "Viktor Gyökeres"]
    del substitute["position"]
    web.add("eng.1/teams/359/roster", json.dumps(roster).encode())
    opened = datetime(2026, 12, 27, 20, 40, tzinfo=UTC)
    run = rundir.open_run("palace", "arsenal", on=None, now=opened, root=tmp_path)
    sheet.build_sheet(run, today=DAY)
    text = (run / "sheet.md").read_text()
    # What the roster lists, then where he usually starts.
    assert "| Jurriën Timber | D | N/A | 0 |" in text and "| Ben White | D | N/A | 10 |" in text
    assert "| Kai Havertz | F | F | 10 |" in text and "| Viktor Gyökeres | N/A | N/A | 0 |" in text
    [arsenal] = re.findall(r"^usual eleven: (.*Kai Havertz.*)$", text.split("\n## Arsenal\n")[1], re.MULTILINE)
    assert "Ben White" in arsenal
    command("live", run)
    shown = (run / "live.md").read_text()
    assert "56' Arsenal: Jurriën Timber (D) for Ben White (unknown)\n" in shown
    [home, away] = shown.split("## On the pitch\n\n")[1].split("\n\n")[0].splitlines()
    assert "Jurriën Timber (D)" in away and "Martin Ødegaard (RM)" in away and "Ben White" not in away
    assert "Viktor Gyökeres (unknown)" in away
    # The saved roster is Arsenal's, so nothing says where Palace's substitutes play.
    assert home.count("(unknown)") == 4
    assert not re.search(r"\bNone\b", text + shown)


def test_a_live_run(feed, tmp_path):
    feed("in", "STATUS_SECOND_HALF", "85'")
    opened = datetime(2026, 12, 27, 20, 40, tzinfo=UTC)
    run = rundir.open_run("palace", "arsenal", on=None, now=opened, root=tmp_path)
    assert run.name == "204000-live-85"
    sheet.build_sheet(run, today=DAY)
    command("live", run)
    shown = (run / "live.md").read_text()
    assert shown.startswith(f"LIVE {EVENT} 85 1-1\n")
    # The position of a substitute comes from the sheet's players.
    assert "Jurriën Timber (D) for Ben White (RB)" in shown
    [likeliest] = re.findall(r"^most likely final result: (\w+)$", shown, re.MULTILINE)
    made = live.substitution_lines(run)
    assert len(made) == 9 and made[0] == "56' Arsenal: Jurriën Timber (D) for Ben White (RB)"
    assert made[-1] == "90' Crystal Palace: Evann Guessand (unknown) for Yéremy Pino (CF-L)"
    changes = "".join(f"CHANGE {line} | forced | c\n" for line in made)
    write(
        run,
        {
            **NO_CASES,
            "match-so-far.md": f"SOFAR {EVENT} 85 1-1\n{changes}\nChances.\n",
            "case-home.md": f"CASE home {EVENT}\nPROPOSE home_rate +10 in-play | nine shots | live.md\n\nx\n\nKILL | y\n",
            "wildcard.md": f"WILDCARD {EVENT} against {likeliest}\nROUTE\nA set piece.\n",
        },
    )
    command("check", run)
    write(run, {"rulings.md": "RULING accept home_rate +10 in-play | nine shots | case-home.md#1\n"})
    command("price", run)

    priced, text = loaded(run, "priced.json"), (run / "priced.md").read_text()
    before, after = priced["baseline"], priced["adjusted"]
    assert (priced["minute"], priced["home_goals"], priced["away_goals"], priced["changed"]) == (85, 1, 1, [])
    assert text.splitlines()[1].endswith(" minute 85 score 1-1")
    assert sum(before[key] for key in RESULTS) == pytest.approx(1) == sum(after[key] for key in RESULTS)
    assert after["p_home"] > before["p_home"]
    # What the workers read in live.md is the baseline column of what is priced.
    left = f"home {before['rate_home']:.4f} away {before['rate_away']:.4f}"
    assert f"goals still expected in the time left: {left}\n" in shown
    result = " ".join(f"{name[2:]} {100 * before[name]:.1f}" for name in RESULTS)
    assert f"final result, %: {result}\n" in shown

    write(run, {"read.md": LIVE_READ})
    command("check", run)
    command("record", run)
    recorded = loaded(run, "record.json")
    assert (recorded["minute"], recorded["baseline"], recorded["adjusted"]) == (85, before, after)
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert "eng.1 2026-12-27 Crystal Palace v Arsenal live-85 1\n" in report

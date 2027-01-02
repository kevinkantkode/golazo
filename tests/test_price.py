import json
import math
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from golazo import cli, formats, live, price, record
from golazo.data.espn import Event
from golazo.errors import GolazoError
from golazo.grid import markets, score_grid
from tests.conftest import FIXTURES
from tests.factory import (
    BASELINE,
    BETTING_KEYS,
    BOOKMAKER,
    DEEP_DAMAGE,
    NO_CASES,
    WILDCARD,
    make_player,
    make_side,
    make_summary,
    with_betting,
    write_run,
)
from tests.test_remainder import UNEVEN, conditioned, result

NOW = datetime(2026, 12, 27, 18, 5, tzinfo=UTC)
HEADINGS = ["## Rates", "## Markets", "## Scorers", "## Branches", "## Rulings", "## Fragile", "## Fit"]
JSON_KEYS = {
    "event_id",
    "state",
    "priced_at_utc",
    "minute",
    "home_goals",
    "away_goals",
    "changed",
    "baseline",
    "adjusted",
    "most_likely",
    "unrated",
    "rulings",
    "fragile",
    "fit",
}


def priced(run):
    return (run / "priced.md").read_text(), json.loads((run / "priced.json").read_text())


def section(text, heading):
    return text.split(f"## {heading}\n")[1].split("\n## ")[0].strip()


def test_scorers():
    players = BASELINE["players"]["away"]
    ids = BASELINE["eleven"]["away"]
    assert price.scorers(players, ids, 1.5181, 0.85) == [
        ("Away 1", pytest.approx(0.539, abs=1e-3)),
        ("Away 2", pytest.approx(0.321, abs=1e-3)),
        ("Away 3", pytest.approx(0.121, abs=1e-3)),
    ]
    assert price.scorers(players, ids[3:], 1.5181, 0.85) == []
    assert price.scorers(players, ids[1:], 1.5181, 0.85)[0][0] == "Away 2"


def test_only_the_likeliest_three_are_named():
    players = [{"id": str(n), "name": f"P{n}", "figure": n / 10} for n in range(1, 6)]
    found = price.scorers(players, [player["id"] for player in players], 1.5, 0.85)
    assert [name for name, _ in found] == ["P5", "P4", "P3"]


def test_a_player_without_a_figure_is_not_a_scorer():
    players, ids = BASELINE["players"]["away"], BASELINE["eleven"]["away"]
    unknown = {"id": "a12", "name": "Away 12", "listed_position": "F", "usual_position": None, "figure": None}
    assert price.scorers([*players, unknown], [*ids, "a12"], 1.5181, 0.85) == price.scorers(players, ids, 1.5181, 0.85)
    assert price.scorers([unknown], ["a12"], 1.5181, 0.85) == []


def test_the_worked_example(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert text.splitlines()[0] == "PRICED 401878735 pre-confirmed 22.4 25.9 51.7"
    assert text.splitlines()[1] == "PRICED_AT 2026-12-27T18:05:00+00:00"
    assert section(text, "Rates").splitlines() == [
        "| goal rate | baseline | adjusted |",
        "| --- | --- | --- |",
        "| home: Crystal Palace | 0.9500 | 0.9025 |",
        "| away: Arsenal | 1.7000 | 1.5181 |",
    ]
    assert [line for line in text.splitlines() if line.startswith("## ")] == HEADINGS
    assert set(data) == JSON_KEYS
    assert data["priced_at_utc"] == "2026-12-27T18:05:00+00:00"
    assert (data["minute"], data["home_goals"], data["away_goals"], data["changed"]) == (None, None, None, [])
    assert data["baseline"] == pytest.approx(
        dict(
            p_home=0.2098, p_draw=0.2400, p_away=0.5502, p_over25=0.4940, p_btts=0.5013, rate_home=0.95, rate_away=1.70
        ),
        abs=6e-4,
    )
    assert data["adjusted"] == pytest.approx(
        dict(
            p_home=0.2241,
            p_draw=0.2593,
            p_away=0.5167,
            p_over25=0.4357,
            p_btts=0.4642,
            rate_home=0.9025,
            rate_away=1.5181,
        ),
        abs=6e-4,
    )
    assert data["most_likely"] == "away" and data["fragile"] == 1
    assert [r["verdict"] for r in data["rulings"]] == ["accept", "reject", "accept"]
    assert data["rulings"][0] == {
        "verdict": "accept",
        "target": "away_rate",
        "size": -6.0,
        "kind": "lineup",
        "reason": "82% of minutes",
        "case": "case-home.md#1",
    }
    assert data["fit"] == BASELINE["fit"]
    assert "goal weight: 0.60\nxG weight: 0.40\n" in section(priced(run)[0], "Fit")


def test_a_run_from_before_xg_was_used_is_priced_with_a_weight_of_zero(tmp_path):
    old = {key: value for key, value in BASELINE["fit"].items() if key != "xg_weight"}
    run = write_run(tmp_path, baseline={"fit": old})
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert "xG weight: 0.00" in section(text, "Fit").splitlines()
    assert data["fit"] == old | {"xg_weight": 0.0}


def test_the_markets_table_and_sections(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    text, _ = priced(run)
    # Worked out apart from the code: two Poisson counts, 0.95 and 1.70, then 0.9025 and 1.5181.
    assert section(text, "Markets").splitlines() == [
        "| market, % | baseline | adjusted |",
        "| --- | --- | --- |",
        "| Home win | 21.0 | 22.4 |",
        "| Draw | 24.0 | 25.9 |",
        "| Away win | 55.0 | 51.7 |",
        "| Home by 2+ | 7.2 | 7.5 |",
        "| Home by 1 | 13.8 | 14.9 |",
        "| Away by 1 | 24.7 | 25.1 |",
        "| Away by 2+ | 30.3 | 26.6 |",
        "| Over 1.5 | 74.2 | 69.6 |",
        "| Over 2.5 | 49.4 | 43.6 |",
        "| Over 3.5 | 27.5 | 22.6 |",
        "| Both teams to score | 50.1 | 46.4 |",
        "| Most likely result fails | 45.0 | 48.3 |",
        "| Likeliest scores | 0-1 12.0, 1-1 11.4, 0-2 10.2, 1-2 9.7, 0-0 7.1"
        " | 0-1 13.5, 1-1 12.2, 0-2 10.2, 1-2 9.2, 0-0 8.9 |",
    ]
    scorers = text.split("## Scorers")[1].split("## Branches")[0]
    assert "Away 1 53.9" in scorers and "Home 1 36.9" in scorers
    branches = text.split("## Branches")[1].split("## Rulings")[0]
    assert "home scores first" in branches and "0-0 at 60" in branches
    assert "RULING reject home_rate +5 context" in text.split("## Rulings")[1]
    assert "FRAGILE Scoring" in text.split("## Fragile")[1]


def test_the_low_score_parameter_is_used(tmp_path):
    run = write_run(tmp_path, baseline={"rho": -0.1}, cases=NO_CASES, rulings="")
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert data["adjusted"]["p_draw"] == pytest.approx(0.2628, abs=1e-4)
    # No case proposed anything, which must not look like a lost section.
    assert [line for line in text.splitlines() if line.startswith("## ")] == HEADINGS
    assert text.split("## Rulings")[1].split("## Fragile")[0].strip() == "none"


def test_the_branches_agree_with_the_headline(tmp_path):
    run = write_run(tmp_path, baseline={"rho": -0.14})
    price.price_run(run, now=NOW)
    text, _ = priced(run)
    rows = {
        cells[0]: list(map(float, cells[1:]))
        for line in text.splitlines()
        if line.startswith(("| Home win", "| Draw", "| Away win", "| home scores", "| away scores", "| no goals"))
        for cells in [[c.strip() for c in line.strip("|").split("|")]]
    }
    first = [rows[name] for name in ("home scores first", "away scores first", "no goals")]
    whole = [sum(row[0] * row[column] / 100 for row in first) for column in (1, 2, 3)]
    # The table is rounded to one decimal.
    assert whole == pytest.approx([rows[name][1] for name in ("Home win", "Draw", "Away win")], abs=0.2)


def test_before_the_team_sheet_there_are_no_scorers(tmp_path):
    run = write_run(tmp_path, state="pre-expected", baseline={"eleven": {"home": None, "away": None}})
    price.price_run(run, now=NOW)
    scorers = priced(run)[0].split("## Scorers")[1].split("## Branches")[0]
    assert "wait for the team sheets" in scorers and "%" not in scorers and "Away 1" not in scorers


def test_corners_only_when_flagged(tmp_path):
    flagged = {
        **BASELINE["corners"],
        "home": {"won": 2.94, "conceded": 7.5, "rank_won": 20, "rank_conceded": 1, "flag": True},
    }
    run = write_run(tmp_path, baseline={"corners": flagged})
    price.price_run(run, now=NOW)
    corners = section(priced(run)[0], "Corners")
    assert "2.94" in corners and "7.50" in corners and "%" not in corners


def test_a_run_is_priced_once(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    with pytest.raises(GolazoError, match="already priced; open a new run with golazo open$"):
        price.price_run(run, now=NOW)


def test_a_failed_attempt_writes_nothing_and_can_be_repeated(tmp_path, capsys):
    run = write_run(tmp_path, rulings="RULING accept away_rate -6 lineup | a | case-home.md#1\n")
    assert cli.main(["price", str(run)]) == 1
    assert "no ruling for case-home.md#2" in capsys.readouterr().err
    assert not (run / "priced.md").exists() and not (run / "priced.json").exists()
    write_run(tmp_path)
    assert cli.main(["price", str(run)]) == 0
    assert (run / "priced.md").exists()


def test_a_missing_wild_card_is_an_error(tmp_path):
    run = write_run(tmp_path, wildcard=None)
    with pytest.raises(GolazoError, match="wildcard.md"):
        price.price_run(run, now=NOW)


def test_a_missing_baseline_is_an_error(tmp_path):
    run = write_run(tmp_path)
    (run / "baseline.json").unlink()
    with pytest.raises(GolazoError, match="baseline.json is missing"):
        price.price_run(run, now=NOW)


@pytest.mark.parametrize("state", ["pre-confirmed", "live-90"])
def test_no_betting_data_reaches_the_folder(tmp_path, web, state):
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    raw["header"]["competitions"][0]["status"]["type"].update(state="in", name="STATUS_IN_PROGRESS")
    written = []
    for body in (lambda raw: raw, with_betting):
        web.add("eng.1/summary?event=401878735", json.dumps(body(raw)).encode())
        run = tmp_path / str(len(written))
        run.mkdir()
        write_run(
            run,
            state=state,
            cases=NO_CASES,
            rulings="",
            wildcard=WILDCARD.replace("against away", "against draw") if state == "live-90" else WILDCARD,
        )
        if state == "live-90":
            live.build_live(run)
        for name in ("match.json", "baseline.json", "live.json"):
            if (run / name).exists():
                (run / name).write_text(json.dumps(body(json.loads((run / name).read_text()))))
        price.price_run(run, now=NOW)
        written.append((run / "priced.md").read_text() + (run / "priced.json").read_text())
    plain, planted = written
    assert planted == plain and BOOKMAKER not in planted
    assert not [key for key in BETTING_KEYS if key in planted.lower()]


def test_a_wild_card_from_another_match_is_an_error(tmp_path):
    run = write_run(tmp_path, wildcard="WILDCARD 7 against away\nROUTE\nA set piece.\n")
    with pytest.raises(GolazoError, match=r"wildcard.md:1: event id 7 is not this match \(401878735\)"):
        price.price_run(run, now=NOW)


def test_no_fragile_lines(tmp_path):
    run = write_run(tmp_path, wildcard="WILDCARD 401878735 against away\nROUTE\nA set piece.\n")
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert text.split("## Fragile")[1].split("## Fit")[0].strip() == "none" and data["fragile"] == 0


def warned(tmp_path, *warnings, **changes):
    """The Fragile section of priced.md, and what priced.json counts."""
    lines = "".join(f"FRAGILE Scoring | {warning}\n" for warning in warnings)
    run = write_run(tmp_path, wildcard=f"WILDCARD 401878735 against away\n{lines}ROUTE\nA set piece.\n", **changes)
    price.price_run(run, now=NOW)
    text, data = priced(run)
    return section(text, "Fragile").splitlines(), data["fragile"]


GAP = "Arsenal 0.88 goals against from 1.12 xG against, Arsenal's goals against likely to rise"


def test_each_warning_has_what_the_baseline_allows_for_under_it(tmp_path):
    first, second = f"{GAP} | small-sample | nine matches", "a, likely to fall | penalties, other: set pieces | b"
    assert warned(tmp_path, first, second) == (
        [
            formats.REASON_NOTE,
            f"FRAGILE Scoring | {first}",
            "- in the baseline: goals far from xG",
            "- not in the baseline: a small sample",
            f"FRAGILE Scoring | {second}",
            "- not in the baseline: penalties",
            "- not checked: set pieces",
        ],
        2,
    )


def test_reasons_of_one_kind_share_a_line(tmp_path):
    lines, _ = warned(tmp_path, "a, likely to fall | penalties, opponents, small-sample, goals-vs-xg | b")
    assert lines[2:] == [
        "- in the baseline: goals far from xG, the strength of the opponents",
        "- not in the baseline: a small sample, penalties",
    ]


def test_goals_against_xg_is_not_in_a_baseline_without_xg(tmp_path):
    lines, _ = warned(tmp_path, f"{GAP} | goals-vs-xg | b", baseline={"reasons_in_the_rates": ["opponents"]})
    assert lines[2:] == ["- not in the baseline: goals far from xG"]


def test_a_baseline_without_the_saved_reasons_is_not_priced(tmp_path):
    run = write_run(tmp_path)
    (run / "baseline.json").write_text(
        json.dumps({key: value for key, value in BASELINE.items() if key != "reasons_in_the_rates"})
    )
    with pytest.raises(GolazoError, match="baseline.json does not say which reasons .*; open a new run"):
        price.price_run(run, now=NOW)
    assert not list(run.glob("priced.*"))


def test_a_baseline_without_a_key_is_an_error(tmp_path):
    run = write_run(tmp_path)
    (run / "baseline.json").write_text(json.dumps({key: BASELINE[key] for key in BASELINE if key != "rho"}))
    with pytest.raises(GolazoError, match="baseline.json is not as golazo sheet writes it .missing 'rho'"):
        price.price_run(run, now=NOW)


def test_a_baseline_of_another_match_is_not_priced(tmp_path):
    run = write_run(tmp_path, baseline={"event_id": "7"})
    with pytest.raises(GolazoError, match="match 7.*; open a new run with golazo open"):
        price.price_run(run, now=NOW)
    assert not list(run.glob("priced.*"))


@pytest.mark.parametrize("state", ["pre-confirmed", "half-time"])
@pytest.mark.parametrize("damage", DEEP_DAMAGE)
def test_a_baseline_damaged_at_depth_is_refused(tmp_path, monkeypatch, damage, state):
    with pytest.raises(GolazoError, match="baseline.json is not as golazo sheet writes it .*; open a new run"):
        if state == "half-time":
            live_run(tmp_path, monkeypatch, at((45, 1)), baseline=damage)
        else:
            price.price_run(write_run(tmp_path, baseline=damage), now=NOW)
    assert not list(tmp_path.glob("priced.*"))


def test_a_wild_card_against_another_result_is_refused(tmp_path):
    run = write_run(tmp_path, wildcard="WILDCARD 401878735 against draw\nROUTE\nA set piece.\n")
    with pytest.raises(GolazoError) as err:
        price.price_run(run, now=NOW)
    assert str(err.value) == (
        "wildcard.md:1: against draw, expected against away, the most likely result in the sheet's baseline"
    )
    assert not list(run.glob("priced.*"))


def test_what_is_unknown_is_never_a_number(tmp_path):
    corners = {
        "home": {**BASELINE["corners"]["home"], "flag": True},
        "away": {"won": None, "conceded": None, "rank_won": None, "rank_conceded": None, "flag": False},
    }
    nobody = [{**player, "figure": None} for player in BASELINE["players"]["home"]]
    run = write_run(
        tmp_path,
        baseline={
            "corners": corners,
            "players": {**BASELINE["players"], "home": nobody},
            "eleven": {**BASELINE["eleven"], "away": None},
        },
    )
    price.price_run(run, now=NOW)
    text, _ = priced(run)
    assert "| away: Arsenal | N/A | N/A | N/A | N/A |" in text
    assert "home: Crystal Palace\nN/A\nnot rated (no minutes in the window): Home 1, " in text
    assert "away: Arsenal\nwait for the team sheets\n" in text


@pytest.mark.parametrize("error", [OSError("disk"), KeyboardInterrupt()])
def test_an_attempt_that_stops_while_writing_can_be_repeated(tmp_path, monkeypatch, error):
    run = write_run(tmp_path)
    rename = Path.replace

    def replace(path, target):
        if path.name == "priced.md.tmp":
            raise error
        return rename(path, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", replace)
        with pytest.raises((GolazoError, KeyboardInterrupt)):
            price.price_run(run, now=NOW)
    # A kill can leave priced.json, never priced.md, and priced.md is what marks a run as priced.
    assert not (run / "priced.md").exists()
    assert (run / "priced.json").exists() == isinstance(error, KeyboardInterrupt)
    price.price_run(run, now=NOW)
    assert not list(run.glob("*.tmp"))


def test_the_command_prints_the_path(tmp_path, capsys):
    run = write_run(tmp_path)
    assert cli.main(["price", str(run)]) == 0
    assert capsys.readouterr().out == f"{run / 'priced.md'}\n"


UNRATED = "; the chances above share the goals among the rated starters only"


def test_starters_without_a_figure_are_named(tmp_path):
    # Away 2 has had no minutes, and a99 is in the eleven but in neither the window nor the roster.
    away = [{**player, "figure": None} if player["id"] == "a2" else player for player in BASELINE["players"]["away"]]
    ids = ["a99" if one == "a11" else one for one in BASELINE["eleven"]["away"]]
    run = write_run(
        tmp_path,
        baseline={"players": {**BASELINE["players"], "away": away}, "eleven": {**BASELINE["eleven"], "away": ids}},
    )
    price.price_run(run, now=NOW)
    text, data = priced(run)
    home, away_lines = text.split("## Scorers")[1].split("## Branches")[0].split("away: Arsenal")
    assert "not rated" not in home
    assert away_lines.strip().splitlines()[-1] == (
        f"not rated (no minutes in the window): Away 2, N/A (ESPN id a99){UNRATED}"
    )
    assert data["unrated"] == {"home": [], "away": ["Away 2", "N/A (ESPN id a99)"]}


def test_when_every_starter_is_rated_none_is_named(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert "not rated" not in text and data["unrated"] == {"home": [], "away": []}


def test_a_folder_name_that_is_too_long_is_an_error(tmp_path, capsys):
    assert cli.main(["price", str(tmp_path / ("x" * 300))]) == 1
    assert "cannot read match.json" in capsys.readouterr().err


HT55 = [0.15, 0.15, 0.15, 0.55 / 3, 0.55 / 3, 0.55 / 3]
ADJUSTED = {"rates": {"home": 0.9025, "away": 1.5181}, "timing": HT55}
WHISTLE = Event(45, 1, "halftime", None, (), "")


def side(team_id, name, prefix, goals=0, **first):
    players = tuple(make_player(f"{prefix}{n}", athlete_id=f"{prefix}{n}") for n in range(1, 12))
    if first:
        players = (replace(players[0], **first), *players[1:])
    return make_side(team_id, name, players, goals=goals)


def at(clock, events=(WHISTLE,), home=None, away=None):
    return make_summary(
        event_id="401878735",
        state="in",
        status="STATUS_IN_PROGRESS",
        clock=clock,
        events=events,
        home=home or side("384", "Crystal Palace", "h"),
        away=away or side("359", "Arsenal", "a"),
    )


INTERVAL = {
    "minute": 45,
    "home_goals": 0,
    "away_goals": 0,
    "reds": [0, 0],
    "sent_off": [],
    "substitutions": [],
    "on_pitch": {"home": [f"h{n}" for n in range(1, 12)], "away": [f"a{n}" for n in range(1, 12)]},
}


def live_run(tmp_path, monkeypatch, fetched, baseline=ADJUSTED, cases=NO_CASES, rulings="", against="away", **earlier):
    """The run was opened at half-time, at 0-0, where `against` has to be the likeliest result."""
    run = write_run(
        tmp_path,
        state="half-time",
        baseline=baseline,
        cases=cases,
        rulings=rulings,
        wildcard=WILDCARD.replace("against away", f"against {against}"),
    )
    (run / "live.json").write_text(json.dumps(INTERVAL | earlier))

    def summary(league, event_id, cache=False):
        assert cache is False, "the state of a match in play must not come from the cache"
        return fetched

    monkeypatch.setattr("golazo.live.espn.summary", summary)
    price.price_run(run, now=NOW)
    return priced(run)


def test_a_feed_that_settles_during_the_wait_is_priced(tmp_path, monkeypatch):
    """A card that lands while the workers run must not cost the run at its last step."""
    settled = at((45, 0))
    feed = [replace(settled, events=(WHISTLE, Event(44, 0, "red-card", "384", ("h1",), ""))), settled]
    run = write_run(tmp_path, state="half-time", baseline=ADJUSTED, cases=NO_CASES, rulings="")
    (run / "live.json").write_text(json.dumps(INTERVAL))
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: feed.pop(0))
    price.price_run(run, now=NOW)
    assert not feed and priced(run)[0].startswith("PRICED 401878735 half-time")


def test_half_time_pricing(tmp_path, monkeypatch):
    text, data = live_run(tmp_path, monkeypatch, at((45, 1)))
    first = text.splitlines()[0]
    assert first.startswith("PRICED 401878735 half-time 20.4 ") and first.endswith(" 41.0")
    assert text.splitlines()[1] == "PRICED_AT 2026-12-27T18:05:00+00:00 minute 45 score 0-0"
    assert data["most_likely"] == "away"
    assert (data["minute"], data["home_goals"], data["away_goals"], data["changed"]) == (45, 0, 0, [])
    assert data["adjusted"] == pytest.approx(
        dict(
            p_home=0.2043,
            p_draw=0.3855,
            p_away=0.4103,
            p_over25=0.1502,
            p_btts=0.2215,
            rate_home=0.4964,
            rate_away=0.8350,
        ),
        abs=6e-4,
    )
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert headings == [
        "## Rates",
        "## Markets",
        "## Next goal",
        "## Scorers",
        "## Branches",
        "## Rulings",
        "## Fragile",
        "## Fit",
    ]
    goal = text.split("## Next goal")[1].split("## Scorers")[0]
    assert "27.4" in goal and "46.2" in goal and "26.4" in goal
    assert "home scores next" in text and "no goal in the next 15 minutes" in text
    scorers = text.split("## Scorers")[1].split("## Branches")[0]
    assert "Away 1 36.3" in scorers and "Home 1 23.5" in scorers


def test_a_goal_during_the_run_is_flagged_and_priced(tmp_path, monkeypatch):
    fetched = at(
        (52, 0),
        events=(WHISTLE, Event(45, 0, "start-2nd-half", None, (), "")),
        away=side("359", "Arsenal", "a", goals=1),
    )
    text, data = live_run(tmp_path, monkeypatch, fetched)
    assert data["changed"] == ["score 0-0 to 0-1"]
    assert (data["minute"], data["away_goals"]) == (52, 1)
    assert (data["adjusted"]["p_home"], data["adjusted"]["p_draw"], data["adjusted"]["p_away"]) == pytest.approx(
        (0.036, 0.157, 0.806), abs=1e-3
    )
    lines = text.splitlines()
    assert lines[0].startswith("PRICED 401878735 half-time ")
    assert lines[1].endswith(" minute 52 score 0-1")
    assert lines[2] == "CHANGED score 0-0 to 0-1"


def test_a_sending_off_changes_the_rates(tmp_path, monkeypatch):
    fetched = at((45, 1), away=side("359", "Arsenal", "a", red=True, off_minute=44))
    text, data = live_run(tmp_path, monkeypatch, fetched)
    assert data["changed"] == ["sent off: Arsenal a1 44'"]
    assert (data["adjusted"]["p_home"], data["adjusted"]["p_draw"], data["adjusted"]["p_away"]) == pytest.approx(
        (0.308, 0.424, 0.269), abs=1e-3
    )


def test_a_sending_off_that_is_taken_back(tmp_path, monkeypatch):
    earlier = dict(
        reds=[0, 1],
        sent_off=[[44, "Arsenal", "a1"]],
        on_pitch={"home": [f"h{n}" for n in range(1, 12)], "away": [f"a{n}" for n in range(2, 12)]},
    )
    text, data = live_run(tmp_path, monkeypatch, at((45, 1)), against="draw", **earlier)
    assert text.splitlines()[2] == "CHANGED no longer sent off: Arsenal a1"
    assert data["changed"] == ["no longer sent off: Arsenal a1"]
    # Eleven against eleven, as in test_half_time_pricing.
    assert (data["adjusted"]["p_home"], data["adjusted"]["p_draw"], data["adjusted"]["p_away"]) == pytest.approx(
        (0.2043, 0.3855, 0.4103), abs=6e-4
    )


def test_an_in_play_ruling_moves_only_the_adjusted_column(tmp_path, monkeypatch):
    case = (
        "CASE home 401878735\nPROPOSE home_rate +10 in-play | nine shots to two since the restart | live.md\n"
        "PROPOSE away_rate -4 in-play | the winger went off for a full-back | match-so-far.md\n\n"
        "Argument.\n\nKILL | the pressure fades\n"
    )
    ruling = (
        "RULING accept home_rate +10 in-play | nine shots to two | case-home.md#1\n"
        "RULING reject away_rate -4 in-play | a forced change | case-home.md#2\n"
    )
    fetched = at(
        (60, 0),
        events=(WHISTLE, Event(45, 0, "start-2nd-half", None, (), "")),
        home=side("384", "Crystal Palace", "h", goals=1),
    )
    text, data = live_run(tmp_path, monkeypatch, fetched, cases={**NO_CASES, "case-home.md": case}, rulings=ruling)
    # Worked out apart from the code: Poisson goals over the last two bands, added to 1-0.
    expected = {
        "baseline": (0.6670, 0.2509, 0.0821, 0.3309, 0.5566),
        "adjusted": (0.6752, 0.2449, 0.0799, 0.3640, 0.5566),
    }
    for column, figures in expected.items():
        found = [data[column][key] for key in ("p_home", "p_draw", "p_away", "rate_home", "rate_away")]
        assert found == pytest.approx(figures, abs=1e-4)
    lines = text.splitlines()
    assert lines[0] == "PRICED 401878735 half-time 67.5 24.5 8.0"
    # Two rates for each side, and the headings say which is which.
    assert section(text, "Rates").splitlines() == [
        "| goals still expected in the time left | baseline | adjusted |",
        "| --- | --- | --- |",
        "| home: Crystal Palace | 0.3309 | 0.3640 |",
        "| away: Arsenal | 0.5566 | 0.5566 |",
        "",
        "| full-match goal rate, sendings-off not counted | baseline | adjusted |",
        "| --- | --- | --- |",
        f"| home: Crystal Palace | 0.9025 | {0.9025 * 1.1:.4f} |",
        "| away: Arsenal | 1.5181 | 1.5181 |",
    ]
    assert "| Home win | 66.7 | 67.5 |" in lines
    assert "next goal, %: home 23.8 none 39.8 away 36.4" in lines
    assert "| no goal in the next 15 minutes | 63.1 | 79.3 | 18.0 | 2.7 |" in lines


@pytest.mark.parametrize("goals", [0, 1])
def test_a_level_match_in_play_is_the_pre_match_grid_given_the_state(tmp_path, monkeypatch, goals):
    fetched = at(
        (60, 0),
        events=(WHISTLE, Event(45, 0, "start-2nd-half", None, (), "")),
        home=side("384", "Crystal Palace", "h", goals=goals),
        away=side("359", "Arsenal", "a", goals=goals),
    )
    text, data = live_run(tmp_path, monkeypatch, fetched, {**ADJUSTED, "rho": -0.14, "timing": UNEVEN}, against="draw")
    final = conditioned((0.9025, 1.5181), -0.14, 60, (goals, goals))
    for column in ("baseline", "adjusted"):
        found = [data[column][key] for key in ("p_home", "p_draw", "p_away")]
        assert found == pytest.approx(result(final), abs=1e-5)
    # Of the goals to come, any is as likely as another to be the next.
    home, away = (
        sum(p * (score[n] - goals) / (sum(score) - 2 * goals) for score, p in final.items() if sum(score) > 2 * goals)
        for n in (0, 1)
    )
    none = final[goals, goals]
    assert (
        section(text, "Next goal") == f"next goal, %: home {100 * home:.1f} none {100 * none:.1f} away {100 * away:.1f}"
    )
    assert f"| home scores next | {100 * home:.1f} |" in text and f"| away scores next | {100 * away:.1f} |" in text


@pytest.mark.parametrize("score", [(0, 0), (1, 0), (1, 1)])
def test_the_goals_still_expected_are_those_of_the_grid(tmp_path, monkeypatch, score):
    case = (
        "CASE home 401878735\nPROPOSE home_rate +10 in-play | nine shots to two | live.md\n\n"
        "Argument.\n\nKILL | the pressure fades\n"
    )
    fetched = at(
        (75, 0),
        events=(WHISTLE, Event(45, 0, "start-2nd-half", None, (), "")),
        home=side("384", "Crystal Palace", "h", goals=score[0]),
        away=side("359", "Arsenal", "a", goals=score[1]),
    )
    text, data = live_run(
        tmp_path,
        monkeypatch,
        fetched,
        {**ADJUSTED, "rho": -0.14, "timing": UNEVEN},
        against="draw",
        cases={**NO_CASES, "case-home.md": case},
        rulings="RULING accept home_rate +10 in-play | nine shots | case-home.md#1\n",
    )
    grids = {
        column: conditioned((home_rate, 1.5181), -0.14, 75, score)
        for column, home_rate in (("baseline", 0.9025), ("adjusted", 0.9025 * 1.1))
    }
    expected = {
        column: [sum(p * (end[n] - score[n]) for end, p in final.items()) for n in (0, 1)]
        for column, final in grids.items()
    }
    printed = {column: [data[column][key] for key in ("rate_home", "rate_away")] for column in grids}
    for column in grids:
        assert printed[column] == pytest.approx(expected[column], abs=1e-5)
    table = section(text, "Rates").split("\n\n")[0].splitlines()
    assert table[0] == f"| {live.GOALS_LEFT} | baseline | adjusted |"
    assert [line.split(" | ")[1:] for line in table[2:]] == [
        [f"{printed['baseline'][n]:.4f}", f"{printed['adjusted'][n]:.4f} |"] for n in (0, 1)
    ]
    # The next goal is read from the grid that gives those goals.
    assert f" none {100 * grids['adjusted'][score]:.1f} " in section(text, "Next goal")
    # Home 1 has 0.6 of his side's figures.
    chance = 1 - math.exp(-expected["adjusted"][0] * price.ON_PITCH_CARRY * 0.6)
    assert f"Home 1 {100 * chance:.1f}\n" in section(text, "Scorers")
    (tmp_path / "read.md").write_text("The read.\n")
    record.record_run(tmp_path)
    recorded = json.loads((tmp_path / "record.json").read_text())
    assert (recorded["baseline"], recorded["adjusted"]) == (data["baseline"], data["adjusted"])


@pytest.mark.parametrize(
    "goals, red, against", [(0, {}, "draw"), (1, {}, "home"), (0, {"red": True, "off_minute": 44}, "draw")]
)
def test_live_md_and_priced_md_expect_the_same_goals(tmp_path, monkeypatch, goals, red, against):
    fetched = at(
        (75, 0),
        events=(WHISTLE, Event(45, 0, "start-2nd-half", None, (), "")),
        home=side("384", "Crystal Palace", "h", goals=goals),
        away=side("359", "Arsenal", "a", **red),
    )
    run = write_run(
        tmp_path,
        state="live-75",
        baseline={"rho": -0.14, "timing": UNEVEN},
        wildcard=WILDCARD.replace("against away", f"against {against}"),
    )
    monkeypatch.setattr("golazo.data.espn.summary", lambda league, event_id, cache=False: fetched)
    live.build_live(run)
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert data["changed"] == []
    home, away = (line.split(" | ")[1] for line in section(text, "Rates").splitlines()[2:4])
    read = section((run / "live.md").read_text(), "Baseline from here").splitlines()
    assert read[0] == f"goals still expected in the time left: home {home} away {away}"


@pytest.mark.parametrize("minute, noted", [(89, False), (90, True)])
def test_at_minute_90_the_rates_say_that_added_time_is_not_modelled(tmp_path, monkeypatch, minute, noted):
    fetched = at((minute, 0), events=(WHISTLE, Event(45, 0, "start-2nd-half", None, (), "")))
    text, _ = live_run(tmp_path, monkeypatch, fetched)
    note = "minute 90: added time is not modelled, so the score is taken as final"
    assert (section(text, "Rates").splitlines()[-1] == note) is noted


def test_full_time_during_the_run_is_refused(tmp_path, monkeypatch):
    over = make_summary(event_id="401878735", state="post", status="STATUS_FULL_TIME")
    with pytest.raises(GolazoError, match="match is not in play: STATUS_FULL_TIME"):
        live_run(tmp_path, monkeypatch, over)
    assert not (tmp_path / "priced.md").exists()


def test_live_pricing_needs_live_json(tmp_path):
    run = write_run(tmp_path, state="half-time", cases=NO_CASES, rulings="")
    with pytest.raises(GolazoError, match="live.json"):
        price.price_run(run, now=NOW)


def test_a_substitute_without_a_figure_is_named(tmp_path, monkeypatch):
    # a1, the top scorer, has gone off for a player the baseline does not know.
    away = side("359", "Arsenal", "a", off_minute=44)
    away = replace(away, players=(*away.players, make_player("New Boy", starter=False, position="SUB", on_minute=44)))
    change = Event(44, 0, "substitution", "359", ("New Boy", "a1"), "")
    text, data = live_run(tmp_path, monkeypatch, at((45, 1), events=(change, WHISTLE), away=away))
    away_lines = text.split("## Scorers")[1].split("## Branches")[0].split("away: Arsenal")[1]
    assert "Away 1 " not in away_lines
    assert away_lines.strip().splitlines()[-1] == (
        "not rated (no minutes in the window): New Boy;"
        " the chances above share the goals among the rated players on the pitch only"
    )
    assert data["unrated"] == {"home": [], "away": ["New Boy"]}
    assert data["changed"] == ["substitution: Arsenal New Boy for a1 44'"]


def test_the_red_card_factors_come_from_the_baseline(tmp_path, monkeypatch):
    fetched = at((45, 1), away=side("359", "Arsenal", "a", red=True, off_minute=44))
    _, data = live_run(tmp_path, monkeypatch, fetched, {**ADJUSTED, "red": {"own": 0.5, "opp": 1.0}})
    assert (data["adjusted"]["rate_home"], data["adjusted"]["rate_away"]) == pytest.approx((0.4964, 0.4175), abs=1e-4)


@pytest.mark.parametrize("late", [False, True])
def test_prices_from_before_kickoff_made_after_it_say_so(tmp_path, late):
    # The match kicks off at 19:00.
    price.price_run(write_run(tmp_path), now=datetime(2026, 12, 27, 19, int(late), tzinfo=UTC))
    text, _ = priced(tmp_path)
    assert (
        text.splitlines()[1:4]
        == [
            f"PRICED_AT 2026-12-27T19:0{int(late)}:00+00:00",
            *(
                ["PRICED_LATE the kickoff time, 2026-12-27 19:00 UTC, has passed: these are prices from before kickoff"]
                if late
                else []
            ),
            "",
            "## Rates",
        ][:3]
    )


def test_a_live_run_is_never_priced_late(tmp_path, monkeypatch):
    monkeypatch.setattr("tests.test_price.NOW", datetime(2026, 12, 27, 20, 0, tzinfo=UTC))
    text, _ = live_run(tmp_path, monkeypatch, at((45, 1)))
    assert "PRICED_LATE" not in text


@pytest.mark.parametrize(
    "clock, events, noted", [((45, 2), (), True), ((45, 2), (WHISTLE,), False), ((45, 0), (), False)]
)
def test_first_half_added_time_is_noted_as_in_live_md(tmp_path, monkeypatch, clock, events, noted):
    text, _ = live_run(tmp_path, monkeypatch, at(clock, events=events))
    note = "minute 45: first-half added time is not modelled, so the half is priced as over"
    assert (section(text, "Rates").splitlines()[-1] == note) is noted


def test_a_damaged_live_json_is_not_priced(tmp_path, monkeypatch):
    with pytest.raises(GolazoError, match="live.json is not as golazo live writes it .*; open a new run"):
        live_run(tmp_path, monkeypatch, at((45, 1)), reds=None)
    assert not list(tmp_path.glob("priced.*"))


# The second has the away side at 80% and the third the home side at 65%, where a correction for favourites
# would show.
@pytest.mark.parametrize(("home", "away"), [(0.95, 1.70), (0.60, 2.60), (2.10, 0.90)])
def test_with_nothing_applied_the_prices_are_the_grid_at_the_baseline_rates(tmp_path, home, away):
    rates = {"rates": {"home": home, "away": away}}
    run = write_run(tmp_path, baseline=rates, cases=NO_CASES, rulings="# no proposals\n")
    price.price_run(run, now=NOW)
    _, data = priced(run)
    grid = markets(score_grid(home, away, BASELINE["rho"]))
    column = {
        "p_home": grid.home,
        "p_draw": grid.draw,
        "p_away": grid.away,
        "p_over25": grid.over25,
        "p_btts": grid.btts,
        "rate_home": home,
        "rate_away": away,
    }
    # What is put in between is not on the sheet's list of what the rates hold.
    assert data["baseline"] == column and data["adjusted"] == column

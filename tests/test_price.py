import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from golazo import cli, price
from golazo.errors import GolazoError
from tests.factory import BASELINE, NO_CASES, write_run

NOW = datetime(2026, 12, 27, 18, 5, tzinfo=UTC)
HEADINGS = ["## Rates", "## Markets", "## Scorers", "## Branches", "## Rulings", "## Fragile", "## Fit"]
JSON_KEYS = {"event_id", "state", "priced_at_utc", "minute", "home_goals", "away_goals", "changed",
             "baseline", "adjusted", "most_likely", "unrated", "rulings", "fragile", "fit"}


def priced(run):
    return (run / "priced.md").read_text(), json.loads((run / "priced.json").read_text())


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
    assert [line for line in text.splitlines() if line.startswith("## ")] == HEADINGS
    assert set(data) == JSON_KEYS
    assert data["priced_at_utc"] == "2026-12-27T18:05:00+00:00"
    assert (data["minute"], data["home_goals"], data["away_goals"], data["changed"]) == (None, None, None, [])
    assert data["baseline"] == pytest.approx(dict(p_home=0.2098, p_draw=0.2400, p_away=0.5502, p_over25=0.4940,
                                                  p_btts=0.5013, rate_home=0.95, rate_away=1.70), abs=6e-4)
    assert data["adjusted"] == pytest.approx(dict(p_home=0.2241, p_draw=0.2593, p_away=0.5167, p_over25=0.4357,
                                                  p_btts=0.4642, rate_home=0.9025, rate_away=1.5181), abs=6e-4)
    assert data["most_likely"] == "away" and data["fragile"] == 1
    assert [r["verdict"] for r in data["rulings"]] == ["accept", "reject", "accept"]
    assert data["rulings"][0] == {"verdict": "accept", "target": "away_rate", "size": -6.0, "kind": "lineup",
                                  "reason": "82% of minutes", "case": "case-home.md#1"}
    assert data["fit"] == BASELINE["fit"]


def test_the_markets_table_and_sections(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    text, _ = priced(run)
    rows = {cells[0]: cells[1:] for line in text.splitlines() if line.startswith("| ")
            for cells in [[c.strip() for c in line.strip("|").split("|")]]}
    assert rows["Away win"] == ["55.0", "51.7"]
    assert rows["Over 2.5"] == ["49.4", "43.6"]
    assert rows["Most likely result fails"] == ["45.0", "48.3"]
    assert rows["Likeliest scores"][1].startswith("0-1")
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
    rows = {cells[0]: list(map(float, cells[1:])) for line in text.splitlines()
            if line.startswith(("| Home win", "| Draw", "| Away win", "| home scores", "| away scores", "| no goals"))
            for cells in [[c.strip() for c in line.strip("|").split("|")]]}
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
    flagged = {**BASELINE["corners"], "home": {"won": 2.94, "conceded": 7.5, "rank_won": 20, "rank_conceded": 1, "flag": True}}
    run = write_run(tmp_path, baseline={"corners": flagged})
    price.price_run(run, now=NOW)
    section = priced(run)[0].split("## Corners")[1].split("## Branches")[0]
    assert "2.94" in section and "7.50" in section and "%" not in section


def test_a_run_is_priced_once(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    with pytest.raises(GolazoError, match="already priced"):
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


def test_no_betting_data_reaches_the_folder(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    assert "odds" not in (run / "priced.md").read_text().lower()


@pytest.mark.parametrize("state", ["half-time", "live-52"])
def test_a_live_run_is_refused(tmp_path, state):
    run = write_run(tmp_path, state=state)
    with pytest.raises(GolazoError, match=f"this is a {state} run"):
        price.price_run(run, now=NOW)
    assert not (run / "priced.md").exists() and not (run / "priced.json").exists()


def test_a_wild_card_from_another_match_is_an_error(tmp_path):
    run = write_run(tmp_path, wildcard="WILDCARD 7 against away\nROUTE\nA set piece.\n")
    with pytest.raises(GolazoError, match=r"wildcard.md:1: event id 7 is not this match \(401878735\)"):
        price.price_run(run, now=NOW)


def test_no_fragile_lines(tmp_path):
    run = write_run(tmp_path, wildcard="WILDCARD 401878735 against away\nROUTE\nA set piece.\n")
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert text.split("## Fragile")[1].split("## Fit")[0].strip() == "none" and data["fragile"] == 0


def test_a_baseline_without_a_key_is_an_error(tmp_path):
    run = write_run(tmp_path)
    (run / "baseline.json").write_text(json.dumps({key: BASELINE[key] for key in BASELINE if key != "rho"}))
    with pytest.raises(GolazoError, match="baseline.json has no 'rho'"):
        price.price_run(run, now=NOW)


def test_what_is_unknown_is_never_a_number(tmp_path):
    corners = {"home": {**BASELINE["corners"]["home"], "flag": True},
               "away": {"won": None, "conceded": None, "rank_won": None, "rank_conceded": None, "flag": False}}
    nobody = [{**player, "figure": None} for player in BASELINE["players"]["home"]]
    run = write_run(tmp_path, baseline={
        "corners": corners, "players": {**BASELINE["players"], "home": nobody},
        "eleven": {**BASELINE["eleven"], "away": None}})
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
    run = write_run(tmp_path, baseline={"players": {**BASELINE["players"], "away": away},
                                        "eleven": {**BASELINE["eleven"], "away": ids}})
    price.price_run(run, now=NOW)
    text, data = priced(run)
    home, away_lines = text.split("## Scorers")[1].split("## Branches")[0].split("away: Arsenal")
    assert "not rated" not in home
    assert away_lines.strip().splitlines()[-1] == (
        f"not rated (no minutes in the window): Away 2, N/A (ESPN id a99){UNRATED}")
    assert data["unrated"] == {"home": [], "away": ["Away 2", "N/A (ESPN id a99)"]}


def test_when_every_starter_is_rated_none_is_named(tmp_path):
    run = write_run(tmp_path)
    price.price_run(run, now=NOW)
    text, data = priced(run)
    assert "not rated" not in text and data["unrated"] == {"home": [], "away": []}


def test_a_folder_name_that_is_too_long_is_an_error(tmp_path, capsys):
    assert cli.main(["price", str(tmp_path / ("x" * 300))]) == 1
    assert "cannot read match.json" in capsys.readouterr().err

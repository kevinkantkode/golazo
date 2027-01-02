import json
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from golazo import cli, rundir
from golazo.data import espn, names
from golazo.data.espn import Event
from golazo.errors import GolazoError
from tests.conftest import FIXTURES
from tests.factory import BASELINE, eleven, make_side, make_summary, write_run

EMPTY = b'{"events": []}'
ARSENAL, FULHAM = names.find_team("arsenal"), names.find_team("fulham")
PALACE = names.find_team("palace")
NEW_RUN = "open a new run with golazo open"


def test_slug():
    assert rundir.slug("Brighton & Hove Albion") == "brighton-hove-albion"
    assert rundir.slug("Atlético Madrid") == "atletico-madrid"


def test_state_before_kickoff():
    assert rundir.state_of(make_summary()) == "pre-confirmed"
    ten = make_side("20", "Away", eleven("A")[:10], goals=None)
    assert rundir.state_of(make_summary(away=ten)) == "pre-expected"
    assert (
        rundir.state_of(
            make_summary(home=make_side("10", "Home", goals=None), away=make_side("20", "Away", goals=None))
        )
        == "pre-expected"
    )


def test_state_in_play():
    live = make_summary(state="in", status="STATUS_IN_PROGRESS", clock=(63, 0))
    assert rundir.state_of(live) == "live-63"
    assert rundir.state_of(replace(live, clock=(45, 2))) == "live-45"
    whistle = Event(45, 1, "halftime", None, (), "")
    assert rundir.state_of(replace(live, events=(whistle,))) == "half-time"
    restart = Event(45, 0, "start-2nd-half", None, (), "")
    assert rundir.state_of(replace(live, clock=(52, 0), events=(whistle, restart))) == "live-52"


@pytest.mark.parametrize("fixture, state", [("summary_live.json", "live-48"), ("summary_halftime.json", "half-time")])
def test_state_of_a_real_match_in_play(web, fixture, state):
    web.add("aus.w.1/summary?event=401913213", fixture)
    assert rundir.state_of(espn.summary("aus.w.1", "401913213")) == state


def test_state_refuses_a_match_that_cannot_be_run():
    with pytest.raises(GolazoError, match="STATUS_FULL_TIME"):
        rundir.state_of(make_summary(state="post", status="STATUS_FULL_TIME"))
    for status in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_ABANDONED"):
        for state in ("pre", "in", "post"):
            with pytest.raises(GolazoError, match=f"^match cannot be run: {status}$"):
                rundir.state_of(make_summary(state=state, status=status, clock=(20, 0)))
    for status in ("STATUS_DELAYED", "STATUS_SUSPENDED"):
        with pytest.raises(GolazoError) as err:
            rundir.state_of(make_summary(state="in", status=status, clock=(20, 0)))
        assert str(err.value) == (f"match cannot be run: {status}; it can be opened with golazo open after the restart")
    with pytest.raises(GolazoError, match="clock"):
        rundir.state_of(make_summary(state="in", status="STATUS_IN_PROGRESS", clock=None))


def test_is_live():
    assert rundir.is_live("half-time") and rundir.is_live("live-63")
    assert not rundir.is_live("pre-expected") and not rundir.is_live("pre-confirmed")


def test_run_dir_name_and_suffix(tmp_path):
    kickoff = datetime(2026, 12, 30, 19, 30, tzinfo=UTC)
    now = datetime(2026, 12, 30, 14, 30, 5, tzinfo=UTC)
    args = (tmp_path, "eng.1", kickoff, "Fulham", "Arsenal", "pre-expected", now)
    first = rundir.make_run_dir(*args)
    assert first == tmp_path / "runs" / "eng.1" / "2026-12-30-fulham-v-arsenal" / "143005-pre-expected"
    assert first.is_dir()
    assert rundir.make_run_dir(*args).name == "143005-pre-expected-2"
    assert rundir.make_run_dir(*args).name == "143005-pre-expected-3"


def test_a_match_today_is_found_on_the_scoreboard(web):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("eng.1/scoreboard?dates=20261230", "scoreboard_pre.json")
    now = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    assert rundir.find_fixture(ARSENAL, FULHAM, on=None, now=now) == ("eng.1", "401879191")
    assert rundir.find_fixture(FULHAM, ARSENAL, on=None, now=now) == ("eng.1", "401879191")
    assert not any("schedule" in url for url in web.calls)


def test_a_later_match_is_found_on_the_fixtures_list(web):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    web.add("all/teams/359/schedule", "team_fixtures.json")
    now = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
    assert rundir.find_fixture(ARSENAL, FULHAM, on=None, now=now) == ("eng.1", "401879191")


def test_no_fixture(web):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/359/schedule", b'{"events": []}')
    wanted = "^no upcoming fixture between Arsenal and Fulham; if you know its day, pass it as --date YYYY-MM-DD$"
    with pytest.raises(GolazoError, match=wanted):
        rundir.find_fixture(ARSENAL, FULHAM, on=None, now=datetime(2026, 12, 28, 12, 0, tzinfo=UTC))


def test_a_date_with_no_match_between_them(web):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/359/schedule", "team_fixtures.json")
    wanted = "^no upcoming fixture between Arsenal and Fulham on 2026-12-31; leave out --date for the next one$"
    with pytest.raises(GolazoError, match=wanted):
        rundir.find_fixture(ARSENAL, FULHAM, on=date(2026, 12, 31), now=datetime(2026, 12, 28, 12, 0, tzinfo=UTC))
    found = rundir.find_fixture(ARSENAL, FULHAM, on=date(2026, 12, 30), now=datetime(2026, 12, 28, 12, 0, tzinfo=UTC))
    assert found == ("eng.1", "401879191")


def test_a_cup_tie_between_them_is_not_a_league_fixture(web):
    listed = json.loads((FIXTURES / "team_fixtures.json").read_text())
    listed["events"][0]["league"]["slug"] = "eng.fa"
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/359/schedule", json.dumps(listed).encode())
    found = rundir.find_fixture(ARSENAL, FULHAM, on=None, now=datetime(2026, 12, 28, 12, 0, tzinfo=UTC))
    assert found == ("eng.1", "401878705")


def test_a_match_in_play_is_found_on_the_scoreboard(web):
    board = json.loads((FIXTURES / "scoreboard_pre.json").read_text())
    board["events"][2]["status"]["type"].update(state="in", name="STATUS_FIRST_HALF")
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("eng.1/scoreboard?dates=20261230", json.dumps(board).encode())
    now = datetime(2026, 12, 30, 20, 0, tzinfo=UTC)
    assert rundir.find_fixture(ARSENAL, FULHAM, on=None, now=now) == ("eng.1", "401879191")


def test_teams_from_two_leagues_are_refused():
    other = replace(FULHAM, league="esp.1")
    with pytest.raises(GolazoError, match="different leagues"):
        rundir.find_fixture(ARSENAL, other, on=None, now=datetime(2026, 12, 28, tzinfo=UTC))


def test_open_run_writes_match_json(web, tmp_path):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/359/schedule", "team_fixtures.json")
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    now = datetime(2026, 12, 28, 2, 39, 7, tzinfo=UTC)
    run = rundir.open_run("arsenal", "fulham", on=None, now=now, root=tmp_path)
    assert run == tmp_path / "runs" / "eng.1" / "2026-12-30-fulham-v-arsenal" / "023907-pre-expected"
    match = json.loads((run / "match.json").read_text())
    assert match == rundir.read_match(run)
    assert match["event_id"] == "401879191" and match["league"] == "eng.1"
    assert match["home"] == {"id": "370", "name": "Fulham"}
    assert match["away"] == {"id": "359", "name": "Arsenal"}
    assert match["kickoff_utc"] == "2026-12-30T19:30:00+00:00"
    assert match["venue"] == "Craven Cottage" and match["state"] == "pre-expected"
    assert match["opened_utc"] == "2026-12-28T02:39:07+00:00"


def test_a_finished_match_creates_no_folder(web, tmp_path):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/359/schedule", "team_fixtures.json")
    web.add("eng.1/summary?event=401879191", "summary_post.json")
    with pytest.raises(GolazoError):
        rundir.open_run("arsenal", "fulham", on=None, now=datetime(2026, 12, 28, tzinfo=UTC), root=tmp_path)
    assert not (tmp_path / "runs").exists()


def test_a_folder_without_match_json(tmp_path):
    with pytest.raises(GolazoError, match="no match.json"):
        rundir.read_match(tmp_path)


def test_command_reports_an_unknown_team(capsys):
    assert cli.main(["open", "zzz", "arsenal"]) == 1
    assert "no team matches 'zzz'" in capsys.readouterr().err


@pytest.mark.parametrize("body", [b"", b'{"event_id": "4018', b"[]", b"\xff"])
def test_an_unreadable_match_json(tmp_path, body):
    (tmp_path / "match.json").write_bytes(body)
    with pytest.raises(GolazoError, match="cannot read match.json"):
        rundir.read_match(tmp_path)


def test_a_run_folder_that_cannot_be_looked_up(tmp_path):
    (tmp_path / "file").write_text("")
    for run in (tmp_path / ("x" * 300), tmp_path / "file"):
        with pytest.raises(GolazoError, match="cannot read match.json"):
            rundir.read_match(run)
    with pytest.raises(GolazoError, match="cannot read priced.md"):
        rundir.has_file(tmp_path / ("x" * 300), "priced.md")


def test_a_failed_write_leaves_no_run_folder(web, tmp_path, monkeypatch):
    def disk_full(path, *args):
        path.touch()
        raise OSError("No space left on device")

    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/359/schedule", "team_fixtures.json")
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    monkeypatch.setattr(Path, "write_text", disk_full)
    with pytest.raises(GolazoError, match="No space left"):
        rundir.open_run("arsenal", "fulham", on=None, now=datetime(2026, 12, 28, tzinfo=UTC), root=tmp_path)
    assert list(tmp_path.glob("runs/*/*")) == []


def test_a_folder_that_cannot_be_made_leaves_no_match_folder(tmp_path, monkeypatch):
    make = Path.mkdir

    def refuse(path, *args, **kwargs):
        if path.name.endswith("pre-expected"):
            path.parent.mkdir(parents=True, exist_ok=True)
            raise OSError("No space left on device")
        make(path, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", refuse)
    kickoff = datetime(2026, 12, 30, 19, 30, tzinfo=UTC)
    args = (tmp_path, "eng.1", kickoff, "Fulham", "Arsenal", "pre-expected", kickoff)
    with pytest.raises(GolazoError, match="cannot create the run folder"):
        rundir.make_run_dir(*args)
    assert list(tmp_path.glob("runs/*/*")) == []
    # A match folder with another run in it stays.
    earlier = tmp_path / "runs" / "eng.1" / "2026-12-30-fulham-v-arsenal" / "060000-pre"
    earlier.mkdir(parents=True)
    with pytest.raises(GolazoError):
        rundir.make_run_dir(*args)
    assert earlier.is_dir()


def test_command_prints_the_folder(web, tmp_path, monkeypatch, capsys):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/", "team_fixtures.json")
    web.add("eng.1/summary?event=401878705", "summary_pre.json")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["open", "arsenal", "fulham", "--date", "2027-02-20"]) == 0
    shown = capsys.readouterr()
    run = Path(shown.out.removesuffix("\n"))
    assert run.is_absolute() and rundir.read_match(run)["event_id"] == "401878705"
    # The names were typed the other way round, and the path is still the only line on stdout.
    assert shown.err == "note: Fulham are at home, so this run is Fulham v Arsenal\n"
    assert cli.main(["open", "fulham", "arsenal", "--date", "2027-02-20"]) == 0
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("typed", ["30/12/2026", "20261230", "2026-W53-3", "2026-12-32"])
def test_command_refuses_a_malformed_date(capsys, typed):
    with pytest.raises(SystemExit) as stop:
        cli.main(["open", "arsenal", "fulham", "--date", typed])
    assert stop.value.code == 2
    assert f"argument --date: must be a date as YYYY-MM-DD, not {typed!r}\n" in capsys.readouterr().err


@pytest.mark.parametrize("on", [None, date(2026, 12, 30)])
def test_a_postponed_match_does_not_open_the_return_fixture(web, on):
    board = json.loads((FIXTURES / "scoreboard_pre.json").read_text())
    board["events"][2]["status"]["type"].update(state="post", name="STATUS_POSTPONED")
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("eng.1/scoreboard?dates=20261230", json.dumps(board).encode())
    web.add("all/teams/359/schedule", "team_fixtures.json")
    now = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    wanted = "^Fulham v Arsenal on 2026-12-30 is STATUS_POSTPONED; pass --date for a later meeting$"
    with pytest.raises(GolazoError, match=wanted):
        rundir.find_fixture(ARSENAL, FULHAM, on=on, now=now)
    later = rundir.find_fixture(ARSENAL, FULHAM, on=date(2027, 2, 20), now=now)
    assert later == ("eng.1", "401878705")


@pytest.mark.parametrize("on", [None, date(2026, 12, 27)])
def test_a_finished_match_does_not_open_the_return_fixture(web, on):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("eng.1/scoreboard?dates=20261227", "scoreboard_post.json")
    web.add("all/teams/359/schedule", "team_fixtures.json")
    now = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
    wanted = "^Crystal Palace v Arsenal on 2026-12-27 is STATUS_FULL_TIME; pass --date"
    with pytest.raises(GolazoError, match=wanted):
        rundir.find_fixture(ARSENAL, PALACE, on=on, now=now)
    later = rundir.find_fixture(ARSENAL, PALACE, on=date(2027, 3, 3), now=now)
    assert later == ("eng.1", "401878696")


def test_a_match_to_come_is_preferred_to_one_called_off_the_day_before(web):
    called_off = json.loads((FIXTURES / "scoreboard_pre.json").read_text())
    called_off["events"][2]["status"]["type"].update(state="post", name="STATUS_POSTPONED")
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("eng.1/scoreboard?dates=20261229", json.dumps(called_off).encode())
    web.add("eng.1/scoreboard?dates=20261230", "scoreboard_pre.json")
    now = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    assert rundir.find_fixture(ARSENAL, FULHAM, on=None, now=now) == ("eng.1", "401879191")


def test_every_key_open_run_writes_is_required(web, tmp_path):
    web.add("eng.1/scoreboard?dates=", EMPTY)
    web.add("all/teams/359/schedule", "team_fixtures.json")
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    now = datetime(2026, 12, 28, tzinfo=UTC)
    run = rundir.open_run("arsenal", "fulham", on=None, now=now, root=tmp_path)
    written = json.loads((run / "match.json").read_text())
    for key in written:
        rest = {name: value for name, value in written.items() if name != key}
        (run / "match.json").write_text(json.dumps(rest))
        with pytest.raises(GolazoError) as stop:
            rundir.read_match(run)
        assert str(stop.value) == f"{run}: match.json has no '{key}'"
    for side, key in (("home", "id"), ("home", "name"), ("away", "id"), ("away", "name")):
        rest = {name: value for name, value in written[side].items() if name != key}
        (run / "match.json").write_text(json.dumps({**written, side: rest}))
        with pytest.raises(GolazoError, match=f"match.json has no '{side}.{key}'"):
            rundir.read_match(run)


@pytest.mark.parametrize(
    "part, key",
    [
        ("rates", "away"),
        ("red", "own"),
        ("players", "home"),
        ("eleven", "away"),
        ("corners", "home"),
        ("fit", "half_life_days"),
    ],
)
def test_a_baseline_without_an_inner_key_is_refused(tmp_path, part, key):
    inner = {name: value for name, value in BASELINE[part].items() if name != key}
    run = write_run(tmp_path, baseline={part: inner})
    with pytest.raises(GolazoError) as err:
        rundir.read_baseline(run, "401878735")
    assert str(err.value) == f"{run}: baseline.json is not as golazo sheet writes it (missing '{key}'); {NEW_RUN}"


SIDES = ("home", "away")
CORNERS, PLAYER = BASELINE["corners"]["home"], BASELINE["players"]["home"][0]


@pytest.mark.parametrize(
    "damage",
    [
        {"rates": {"home": "0.95", "away": 1.7}},
        {"rates": [0.95, 1.7]},
        {"rho": None},
        {"rho": True},
        {"rho": float("nan")},
        {"rho": 10**400},
        {"timing": [1 / 6] * 5},
        {"timing": ["a"] * 6},
        {"timing": 1},
        {"most_likely": 1},
        {"red": {"own": None, "opp": 1.25}},
        {"players": dict.fromkeys(SIDES, {"id": "h1"})},
        {"players": dict.fromkeys(SIDES, ["h1"])},
        {"players": dict.fromkeys(SIDES, [{**PLAYER, "id": 1}])},
        {"players": dict.fromkeys(SIDES, [{**PLAYER, "figure": "0.6"}])},
        {"players": dict.fromkeys(SIDES, [{**PLAYER, "usual_position": 4}])},
        {"players": dict.fromkeys(SIDES, [{key: PLAYER[key] for key in PLAYER if key != "figure"}])},
        {"eleven": dict.fromkeys(SIDES, "h1")},
        {"eleven": dict.fromkeys(SIDES, [["h1"]])},
        {"corners": dict.fromkeys(SIDES, None)},
        {"corners": dict.fromkeys(SIDES, {**CORNERS, "flag": "no"})},
        {"corners": dict.fromkeys(SIDES, {**CORNERS, "won": "5"})},
        {"corners": dict.fromkeys(SIDES, {key: CORNERS[key] for key in CORNERS if key != "flag"})},
        {"fit": {**BASELINE["fit"], "half_life_days": "365"}},
        {"fit": {**BASELINE["fit"], "version": None}},
        {"fit": {**BASELINE["fit"], "xg_weight": "0.4"}},
        {"reasons_in_the_rates": "opponents"},
        {"reasons_in_the_rates": [1]},
        {"reasons_in_the_rates": None},
    ],
)
def test_a_baseline_with_a_wrong_value_at_any_depth_is_refused(tmp_path, damage):
    run = write_run(tmp_path, baseline=damage)
    with pytest.raises(GolazoError) as err:
        rundir.read_baseline(run, "401878735")
    assert str(err.value).startswith(f"{run}: baseline.json is not as golazo sheet writes it (")
    assert str(err.value).endswith(f"; {NEW_RUN}")


@pytest.mark.parametrize("text", ["", "{", "[]", "null"])
def test_a_baseline_that_is_not_an_object_is_refused(tmp_path, text):
    run = write_run(tmp_path)
    (run / "baseline.json").write_text(text)
    with pytest.raises(GolazoError) as err:
        rundir.read_baseline(run, "401878735")
    assert str(err.value).startswith(f"{run}: baseline.json is not as golazo sheet writes it (")
    assert str(err.value).endswith(f"; {NEW_RUN}")


def test_what_the_sheet_does_not_know_is_no_fault_of_the_baseline(tmp_path):
    unknown = {**dict.fromkeys(CORNERS), "flag": False}
    nobody = {**PLAYER, "listed_position": None, "usual_position": None, "figure": None}
    parts = {
        "corners": dict.fromkeys(SIDES, unknown),
        "players": dict.fromkeys(SIDES, [nobody]),
        "eleven": dict.fromkeys(SIDES),
    }
    read = rundir.read_baseline(write_run(tmp_path, baseline=parts), "401878735")
    assert {name: read[name] for name in parts} == parts


def test_a_baseline_from_before_xg_was_used_reads_as_a_weight_of_zero(tmp_path):
    old = {key: value for key, value in BASELINE["fit"].items() if key != "xg_weight"}
    run = write_run(tmp_path, baseline={"fit": old})
    assert rundir.read_baseline(run, "401878735")["fit"] == old | {"xg_weight": 0.0}


def test_a_baseline_from_before_the_reasons_were_saved_reads_as_none(tmp_path):
    run = write_run(tmp_path)
    assert rundir.read_baseline(run, "401878735")["reasons_in_the_rates"] == BASELINE["reasons_in_the_rates"]
    old = {key: value for key, value in BASELINE.items() if key != "reasons_in_the_rates"}
    (run / "baseline.json").write_text(json.dumps(old))
    assert rundir.read_baseline(run, "401878735")["reasons_in_the_rates"] is None


def test_a_missing_baseline_needs_only_the_sheet(tmp_path):
    run = write_run(tmp_path)
    (run / "baseline.json").unlink()
    with pytest.raises(GolazoError) as err:
        rundir.read_baseline(run, "401878735")
    assert str(err.value) == f"{run}: baseline.json is missing; open a new run with golazo open"
    # golazo sheet refuses a folder with a file that rests on the sheet, so it is the answer only here.
    for path in run.iterdir():
        if path.name != "match.json":
            path.unlink()
    with pytest.raises(GolazoError) as err:
        rundir.read_baseline(run, "401878735")
    assert str(err.value) == f"{run}: baseline.json is missing; run golazo sheet on this folder"


def test_a_baseline_of_another_match_is_refused(tmp_path):
    run = write_run(tmp_path, baseline={"event_id": "7"})
    with pytest.raises(GolazoError) as err:
        rundir.read_baseline(run, "401878735")
    assert str(err.value) == (
        f"{run}: baseline.json is for match 7, not for this one (401878735); open a new run with golazo open"
    )


@pytest.mark.parametrize(
    "damage, named",
    [
        ({"rates": {"home": -1, "away": 1.7}}, "'rates.home' must be above 0 and at most 10, not -1"),
        ({"rates": {"home": 0.95, "away": 0}}, "'rates.away' must be above 0 and at most 10, not 0"),
        ({"rates": {"home": 0.95, "away": 10.01}}, "'rates.away' must be above 0 and at most 10, not 10.01"),
        ({"rho": 0.21}, "'rho' must be from -0.2 to 0.2, not 0.21"),
        ({"rho": -1}, "'rho' must be from -0.2 to 0.2, not -1"),
        ({"timing": [-1, 1, 1, 0, 0, 0]}, "'timing[0]' must be from 0 to 1, not -1"),
        ({"timing": [0, 0, 0, 0, 0, 1.01]}, "'timing[5]' must be from 0 to 1, not 1.01"),
        ({"timing": [0.2] * 6}, "'timing' must add up to 1, not 1.2"),
        ({"timing": [0.0] * 6}, "'timing' must add up to 1, not 0.0"),
        ({"red": {"own": 0, "opp": 1.25}}, "'red.own' must be above 0 and at most 1, not 0"),
        ({"red": {"own": 1.01, "opp": 1.25}}, "'red.own' must be above 0 and at most 1, not 1.01"),
        ({"red": {"own": 0.67, "opp": -1.25}}, "'red.opp' must be above 0 and at most 1.4, not -1.25"),
        ({"red": {"own": 0.67, "opp": 1.41}}, "'red.opp' must be above 0 and at most 1.4, not 1.41"),
        (
            {"players": dict.fromkeys(SIDES, [PLAYER, {**PLAYER, "figure": -1}])},
            "'players.home[1].figure' must be from 0 to 10, not -1",
        ),
        (
            {"players": {"home": [PLAYER], "away": [{**PLAYER, "figure": 1e308}]}},
            "'players.away[0].figure' must be from 0 to 10, not 1e+308",
        ),
    ],
)
def test_a_figure_out_of_range_is_refused(tmp_path, damage, named):
    run = write_run(tmp_path, baseline=damage)
    with pytest.raises(GolazoError) as err:
        rundir.read_baseline(run, "401878735")
    assert str(err.value) == f"{run}: baseline.json is not as golazo sheet writes it ({named}); {NEW_RUN}"


def test_a_figure_at_the_edge_of_its_range_is_read(tmp_path):
    # Shares of goals as the sheet writes them, which floating point can leave a little off 1. These are off
    # on every Python: 3.12 made sum() more exact.
    counts = [21, 17, 16, 20, 28, 5]
    shares = [count / sum(counts) for count in counts]
    assert sum(shares) != 1
    for timing in ([1, 0, 0, 0, 0, 0], shares):
        assert rundir.read_baseline(write_run(tmp_path, baseline={"timing": timing}), "401878735")["timing"] == timing
    for rho in (-0.2, 0.2):
        assert rundir.read_baseline(write_run(tmp_path, baseline={"rho": rho}), "401878735")["rho"] == rho
    edges = {
        "rates": {"home": 10, "away": 10},
        "red": {"own": 1, "opp": 1.4},
        "players": dict.fromkeys(SIDES, [{**PLAYER, "figure": figure} for figure in (0, 10)]),
    }
    read = rundir.read_baseline(write_run(tmp_path, baseline=edges), "401878735")
    assert {name: read[name] for name in edges} == edges


@pytest.mark.parametrize(
    "damage, named",
    [
        ({"kickoff_utc": "soon"}, "'kickoff_utc' must be a time with its zone, not 'soon'"),
        (
            {"kickoff_utc": "2026-12-27T19:00:00"},
            "'kickoff_utc' must be a time with its zone, not '2026-12-27T19:00:00'",
        ),
        (
            {"kickoff_utc": "0001-01-01T00:00:00+14:00"},
            "'kickoff_utc' must be a time with its zone, not '0001-01-01T00:00:00+14:00'",
        ),
        ({"kickoff_utc": None}, "'kickoff_utc' must be text, not None"),
        ({"state": 7}, "'state' must be text, not 7"),
        ({"event_id": 401878735}, "'event_id' must be text, not 401878735"),
        ({"venue": ["Selhurst Park"]}, "'venue' must be text, not ['Selhurst Park']"),
        ({"home": {"id": 384, "name": "Crystal Palace"}}, "'home.id' must be text, not 384"),
        ({"away": {"id": "359", "name": None}}, "'away.name' must be text, not None"),
    ],
)
@pytest.mark.parametrize("command", ["sheet", "live", "check", "price"])
def test_a_match_json_with_a_wrong_type_is_refused(tmp_path, capsys, damage, named, command):
    run = write_run(tmp_path, state="half-time")
    match = json.loads((run / "match.json").read_text())
    (run / "match.json").write_text(json.dumps(match | damage))
    assert cli.main([command, str(run)]) == 1
    assert capsys.readouterr().err == (
        f"{run}: match.json is not as golazo open writes it ({named}); open a new run with golazo open\n"
    )

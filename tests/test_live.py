import json
from dataclasses import replace

import pytest

from golazo import cli, live
from golazo.data import espn
from golazo.data.espn import Event, Play
from golazo.errors import GolazoError
from golazo.formats import NET_CAPS
from tests.conftest import FIXTURES
from tests.factory import (
    BASELINE,
    BETTING_KEYS,
    BOOKMAKER,
    DEEP_DAMAGE,
    eleven,
    make_player,
    make_side,
    make_summary,
    with_betting,
    write_run,
)
from tests.test_remainder import UNEVEN, conditioned, result


@pytest.fixture
def in_play(web):
    web.add("eng.1/summary?event=401878735", "summary_post.json")
    post = espn.summary("eng.1", "401878735")
    return replace(post, state="in", status="STATUS_IN_PROGRESS", clock=(90, 0))


def test_live_state(in_play):
    state = live.live_state(in_play)
    assert (state.minute, state.home_goals, state.away_goals, state.reds, state.sent_off) == (90, 1, 1, (0, 0), ())
    assert len(state.substitutions) == 9
    assert state.substitutions[0] == (56, "359", "Jurriën Timber", "Ben White")
    assert len(state.on_pitch["home"]) == 11 and len(state.on_pitch["away"]) == 11
    assert "282716" in state.on_pitch["away"] and "241077" not in state.on_pitch["away"]


def test_half_time_is_minute_45():
    whistle = Event(45, 2, "halftime", None, (), "")
    state = live.live_state(make_summary(state="in", clock=(45, 2), events=(whistle,)))
    assert state.minute == 45


def test_added_time_never_passes_90():
    assert live.live_state(make_summary(state="in", clock=(90, 6))).minute == 90
    # The feed can also count on past 90.
    assert live.live_state(make_summary(state="in", clock=(94, 0))).minute == 90


def test_a_sending_off():
    off = make_player("H1", red=True, off_minute=30)
    home = make_side("10", "Home", (off, *[make_player(f"H{n}") for n in range(2, 12)]))
    state = live.live_state(make_summary(state="in", clock=(40, 0), home=home))
    assert state.reds == (1, 0) and state.sent_off == ((30, "Home", "H1"),)
    assert len(state.on_pitch["home"]) == 10


def test_band_counts(in_play):
    counts = live.band_counts(in_play)
    arsenal, palace = counts["Arsenal"], counts["Crystal Palace"]
    assert arsenal[0] == {"shots": 0, "on_target": 0, "corners": 0}
    assert arsenal[1] == {"shots": 2, "on_target": 1, "corners": 1}
    assert arsenal[2] == {"shots": 3, "on_target": 3, "corners": 3}
    assert arsenal[4] == {"shots": 3, "on_target": 2, "corners": 0}
    assert arsenal[5] == {"shots": 1, "on_target": 1, "corners": 5}
    assert palace[0] == {"shots": 1, "on_target": 0, "corners": 0}
    assert palace[3] == {"shots": 1, "on_target": 0, "corners": 1}
    assert palace[5] == {"shots": 1, "on_target": 1, "corners": 0}
    assert sum(b["shots"] for b in arsenal) == 9 and sum(b["on_target"] for b in arsenal) == 7
    assert sum(b["corners"] for b in arsenal) == 9 and sum(b["shots"] for b in palace) == 6


def test_a_scored_penalty_is_a_shot_on_target_and_an_own_goal_is_not():
    plays = (
        Play(9, 0, "penalty---scored", "Home", ""),
        Play(12, 0, "own-goal", "Home", ""),
        Play(14, 0, "shot-hit-woodwork", "Home", ""),
    )
    counts = live.band_counts(make_summary(state="in", clock=(30, 0), plays=plays))
    assert counts["Home"][0] == {"shots": 2, "on_target": 1, "corners": 0}


def test_a_penalty_that_is_not_scored_is_a_shot():
    plays = (
        Play(9, 0, "penalty---saved", "Home", ""),
        Play(12, 0, "penalty---missed", "Home", ""),
        Play(14, 0, "penalty---hit-woodwork", "Home", ""),
    )
    s = make_summary(state="in", clock=(30, 0), plays=plays)
    assert live.band_counts(s)["Home"][0] == {"shots": 3, "on_target": 1, "corners": 0}
    assert live.band_xg(s)["Home"][0] == live.ShotXG(value=pytest.approx(3 * 0.78), known=3, unknown=0)


def test_shot_xg_of_a_real_match(tmp_path, in_play, monkeypatch):
    by_side = live.band_xg(in_play)
    palace = [0.0615, 0.1075, 0.1120, 0.0528, 0.0572, 0.0726]
    arsenal = [0.0000, 0.0675, 0.2822, 0.0000, 0.3686, 0.0903]
    assert [b.shown for b in by_side["Crystal Palace"]] == pytest.approx(palace, abs=0.0005)
    assert [b.shown for b in by_side["Arsenal"]] == pytest.approx(arsenal, abs=0.0005)
    assert all(b.unknown == 0 for bands in by_side.values() for b in bands)
    text, _ = built(tmp_path, monkeypatch, in_play)
    lines = section(text, "By period").splitlines()
    assert lines[0] == (
        "| minutes | Crystal Palace shots | Crystal Palace on target | Crystal Palace shot xG"
        " | Crystal Palace corners | Arsenal shots | Arsenal on target | Arsenal shot xG"
        " | Arsenal corners |"
    )
    assert lines[-3:] == [
        live.LATE_COMMENTARY,
        "shot xG so far: Crystal Palace: 0.46, Arsenal: 0.81",
        live.SHOT_XG_NOTE,
    ]


def test_a_side_whose_shots_have_no_position_reads_as_unknown(tmp_path, monkeypatch):
    plays = (Play(9, 0, "shot-blocked", "Home", ""), Play(10, 0, "shot-on-target", "Away", "", 88.5, 50.0))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(12, 0), plays=plays))
    assert section(text, "By period").splitlines()[2:] == [
        "| 0-15 | 1 | 0 | N/A | 0 | 1 | 1 | 0.19 | 0 |",
        "",
        live.LATE_COMMENTARY,
        "shot xG so far: Home: N/A, Away: 0.19",
        live.SHOT_XG_NOTE,
        "shot xG leaves out 1 shot by Home that the feed gave no position for",
    ]


def test_a_band_with_some_positions_shows_the_sum_of_those(tmp_path, monkeypatch):
    plays = (
        Play(9, 0, "shot-blocked", "Home", ""),
        Play(10, 0, "shot-off-target", "Home", "", 88.5, 50.0),
        Play(11, 0, "shot-blocked", "Home", ""),
        Play(20, 0, "shot-blocked", "Away", ""),
    )
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(25, 0), plays=plays))
    lines = section(text, "By period").splitlines()
    assert lines[2:4] == [
        "| 0-15 | 3 | 0 | 0.19 | 0 | 0 | 0 | 0.00 | 0 |",
        "| 16-30 | 0 | 0 | 0.00 | 0 | 1 | 0 | N/A | 0 |",
    ]
    assert lines[-4:] == [
        "shot xG so far: Home: 0.19, Away: N/A",
        live.SHOT_XG_NOTE,
        "shot xG leaves out 2 shots by Home that the feed gave no position for",
        "shot xG leaves out 1 shot by Away that the feed gave no position for",
    ]


def test_a_penalty_has_its_value_without_a_position_and_an_own_goal_has_none(tmp_path, monkeypatch):
    plays = (Play(9, 0, "penalty---saved", "Home", ""), Play(12, 0, "own-goal", "Away", "", 98.5, 46.4))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(14, 0), plays=plays))
    lines = section(text, "By period").splitlines()
    assert lines[2] == "| 0-15 | 1 | 1 | 0.78 | 0 | 0 | 0 | 0.00 | 0 |"
    assert lines[-2:] == ["shot xG so far: Home: 0.78, Away: 0.00", live.SHOT_XG_NOTE]


def test_no_shots_is_zero_and_not_unknown(tmp_path, monkeypatch):
    plays = (Play(9, 0, "corner-awarded", "Home", "Corner."),)
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(12, 0), plays=plays))
    assert section(text, "By period").splitlines()[2:] == [
        "| 0-15 | 0 | 0 | 0.00 | 1 | 0 | 0 | 0.00 | 0 |",
        "",
        live.LATE_COMMENTARY,
        "shot xG so far: Home: 0.00, Away: 0.00",
        live.SHOT_XG_NOTE,
    ]


def test_the_total_is_summed_before_it_is_rounded(tmp_path, monkeypatch):
    # Three shots worth 0.1446 each: 0.14 in each band, and 0.43 together.
    plays = tuple(Play(minute, 0, "shot-off-target", "Home", "", 86.0, 50.0) for minute in (9, 20, 40))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(44, 0), plays=plays))
    lines = section(text, "By period").splitlines()
    assert [line.split(" | ")[3] for line in lines[2:5]] == ["0.14", "0.14", "0.14"]
    assert "shot xG so far: Home: 0.43, Away: 0.00" in lines


def test_a_number_in_a_club_s_name_is_kept_apart_from_its_figure(tmp_path, monkeypatch):
    home = make_side("10", "Schalke 04", eleven("H"), goals=0)
    away = make_side("20", "1. FC Union Berlin", eleven("A"), goals=0)
    plays = (Play(9, 0, "penalty---saved", "Schalke 04", ""), Play(10, 0, "shot-blocked", "1. FC Union Berlin", ""))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(12, 0), home=home, away=away, plays=plays))
    lines = section(text, "By period").splitlines()
    assert "shot xG so far: Schalke 04: 0.78, 1. FC Union Berlin: N/A" in lines
    assert "shot xG leaves out 1 shot by 1. FC Union Berlin that the feed gave no position for" in lines


def test_changes():
    before = live.live_state(make_summary(state="in", clock=(45, 0))).to_json()
    scored = make_summary(state="in", clock=(52, 0), away=make_side("20", "Away", make_summary().away.players, goals=1))
    names = {"10": "Home", "20": "Away"}
    assert live.changes(before, live.live_state(scored), names) == ["score 0-0 to 0-1"]
    assert live.changes(before, live.live_state(make_summary(state="in", clock=(52, 0))), names) == []
    sub = make_player("New", starter=False, position="SUB", on_minute=50)
    gone = replace(make_summary().away.players[0], off_minute=50)
    away = make_side("20", "Away", (gone, *make_summary().away.players[1:], sub))
    swapped = replace(
        make_summary(state="in", clock=(52, 0), away=away),
        events=(Event(50, 0, "substitution", "20", ("New", "A1"), ""),),
    )
    assert live.changes(before, live.live_state(swapped), names) == ["substitution: Away New for A1 50'"]
    off = replace(make_summary().home.players[0], red=True, off_minute=48)
    red = make_summary(state="in", clock=(52, 0), home=make_side("10", "Home", (off, *make_summary().home.players[1:])))
    assert live.changes(before, live.live_state(red), names) == ["sent off: Home H1 48'"]


NAMES = {"10": "Home", "20": "Away"}


def with_events(*sent_off, substitutions=()):
    """A match in play, given its sendings-off (minute, home player number) and its substitutions."""
    minutes = {f"H{number}": minute for minute, number in sent_off}
    home = [
        replace(p, red=True, off_minute=minutes[p.name]) if p.name in minutes else p
        for p in make_summary().home.players
    ]
    events = tuple(Event(minute, 0, "substitution", "20", players, "") for minute, *players in substitutions)
    return live.live_state(make_summary(state="in", clock=(60, 0), home=make_side("10", "Home", home), events=events))


def changed(before, after):
    # As price reads it: live.json turns the tuples into lists.
    return live.changes(json.loads(json.dumps(before.to_json())), after, NAMES)


def test_only_what_is_new_since_live_json_is_a_change():
    before = with_events((30, 1), substitutions=[(46, "New", "A1")])
    after = with_events((30, 1), (55, 2), substitutions=[(46, "New", "A1"), (57, "Newer", "A2")])
    assert changed(before, before) == []
    assert changed(before, after) == ["sent off: Home H2 55'", "substitution: Away Newer for A2 57'"]


def test_what_is_taken_back_is_a_change():
    booked = with_events((30, 1), substitutions=[(46, "New", "A1")])
    assert changed(booked, with_events((30, 1))) == ["substitution no longer listed: Away New for A1"]
    assert changed(booked, with_events(substitutions=[(46, "New", "A1")])) == ["no longer sent off: Home H1"]
    # The card was given to the wrong player.
    assert changed(with_events((30, 1)), with_events((30, 2))) == [
        "sent off: Home H2 30'",
        "no longer sent off: Home H1",
    ]


def test_a_corrected_minute_is_not_a_change():
    before = with_events((30, 1), substitutions=[(46, "New", "A1")])
    assert changed(before, with_events((31, 1), substitutions=[(47, "New", "A1")])) == []


def test_build_live(tmp_path, in_play, monkeypatch):
    players = {
        **BASELINE["players"],
        "away": [
            {"id": "282716", "name": "Jurriën Timber", "listed_position": "D", "usual_position": None, "figure": 0.0}
        ],
    }
    run = write_run(tmp_path, state="live-90", baseline={"players": players})
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: in_play)
    live.build_live(run)
    text = (run / "live.md").read_text()
    assert text.splitlines()[0] == "LIVE 401878735 90 1-1"
    assert [line for line in text.splitlines() if line.startswith("## ")] == [
        "## State",
        "## Events",
        "## Substitutions",
        "## On the pitch",
        "## Sent off",
        "## By period",
        "## Totals",
        "## Last 15 minutes",
        "## Baseline from here",
    ]
    subs = text.split("## Substitutions")[1].split("## On the pitch")[0]
    assert "56' Arsenal: Jurriën Timber (D) for Ben White (RB)" in subs
    assert "Noni Madueke (unknown) for Max Dowman (RF)" in subs
    last = text.split("## Last 15 minutes")[1].split("## Baseline from here")[0]
    assert len([line for line in last.splitlines() if line.strip()]) == 21
    assert "draw 100.0" in text.split("## Baseline from here")[1]
    assert text.endswith("\nminute 90: added time is not modelled, so the score is taken as final\n")
    state = json.loads((run / "live.json").read_text())
    assert set(state) == {"minute", "home_goals", "away_goals", "reds", "sent_off", "substitutions", "on_pitch"}
    assert (state["minute"], state["home_goals"], state["away_goals"]) == (90, 1, 1)


def test_no_betting_data_reaches_the_folder(tmp_path, web):
    raw = json.loads((FIXTURES / "summary_live.json").read_text())
    written = []
    for body in (raw, with_betting(raw)):
        # The saved match, under the id that write_run gives.
        web.add("eng.1/summary?event=401878735", json.dumps(body).encode())
        run = tmp_path / str(len(written))
        run.mkdir()
        live.build_live(write_run(run, state="live-48", baseline=with_betting(BASELINE) if written else None))
        written.append((run / "live.md").read_text() + (run / "live.json").read_text())
    plain, planted = written
    assert planted == plain and BOOKMAKER not in planted
    assert not [key for key in BETTING_KEYS if key in planted.lower()]


def test_no_commentary(tmp_path, monkeypatch):
    run = write_run(tmp_path, state="live-30")
    quiet = make_summary(event_id="401878735", state="in", clock=(30, 0))
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: quiet)
    live.build_live(run)
    assert "commentary not available" in (run / "live.md").read_text()


def test_live_refuses_a_run_that_is_not_live(tmp_path, capsys):
    run = write_run(tmp_path)
    assert cli.main(["live", str(run)]) == 1
    assert capsys.readouterr().err == (
        f"{run}: not a live run, it was opened before kickoff; open a new run with golazo open once the match is in play\n"
    )


def test_live_needs_the_low_score_correction(tmp_path):
    run = write_run(tmp_path, state="live-30")
    (run / "baseline.json").write_text(json.dumps({key: BASELINE[key] for key in BASELINE if key != "rho"}))
    with pytest.raises(GolazoError, match="baseline.json is not as golazo sheet writes it .missing 'rho'"):
        live.build_live(run)
    assert not list(tmp_path.glob("live.*"))


def test_live_refuses_a_baseline_of_another_match(tmp_path):
    run = write_run(tmp_path, state="live-30", baseline={"event_id": "7"})
    with pytest.raises(GolazoError, match="match 7.*; open a new run with golazo open"):
        live.build_live(run)
    assert not list(tmp_path.glob("live.*"))


@pytest.mark.parametrize("damage", DEEP_DAMAGE)
def test_live_refuses_a_baseline_damaged_at_depth(tmp_path, monkeypatch, damage):
    run = write_run(tmp_path, state="live-30", baseline=damage)
    quiet = make_summary(event_id="401878735", state="in", clock=(30, 0))
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: quiet)
    with pytest.raises(GolazoError, match="baseline.json is not as golazo sheet writes it .*; open a new run"):
        live.build_live(run)
    assert not list(tmp_path.glob("live.*"))


def test_live_needs_the_baseline(tmp_path):
    run = write_run(tmp_path, state="live-30")
    (run / "baseline.json").unlink()
    with pytest.raises(GolazoError, match="baseline.json is missing"):
        live.build_live(run)


def test_live_refuses_a_match_that_is_not_in_play(tmp_path, monkeypatch):
    run = write_run(tmp_path, state="half-time")
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: make_summary(state="post"))
    with pytest.raises(GolazoError, match="not in play"):
        live.build_live(run)


def section(text, heading):
    return text.split(f"## {heading}\n")[1].split("\n## ")[0].strip()


def built(tmp_path, monkeypatch, fetched, baseline=None):
    run = write_run(tmp_path, state="live-30", baseline=baseline)

    def summary(league, event_id, cache=False):
        assert cache is False, "the state of a match in play must not come from the cache"
        return fetched

    monkeypatch.setattr("golazo.live.espn.summary", summary)
    live.build_live(run)
    return (run / "live.md").read_text(), json.loads((run / "live.json").read_text())


@pytest.mark.parametrize(
    "plays, last", [((), "commentary not available"), ((Play(28, 0, None, None, "A foul."),), "28' A foul.")]
)
def test_counts_that_are_unknown_are_not_zeros(tmp_path, monkeypatch, plays, last):
    text, data = built(tmp_path, monkeypatch, make_summary(state="in", clock=(30, 0), plays=plays))
    assert section(text, "By period") == "commentary not available"
    assert section(text, "Last 15 minutes") == last
    assert data.keys() == live.LiveState.__annotations__.keys()
    assert "| corners | N/A | N/A |" in section(text, "Totals")


def test_the_bands_reached_so_far(tmp_path, monkeypatch):
    plays = (Play(0, 0, None, None, "Line-ups."), Play(9, 0, "shot-blocked", "Home", "Blocked."))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(12, 0), plays=plays))
    assert section(text, "By period").splitlines()[2:] == [
        "| 0-15 | 1 | 0 | N/A | 0 | 0 | 0 | 0.00 | 0 |",
        "",
        live.LATE_COMMENTARY,
        "shot xG so far: Home: N/A, Away: 0.00",
        live.SHOT_XG_NOTE,
        "shot xG leaves out 1 shot by Home that the feed gave no position for",
    ]
    # A line with no clock is not a line from minute 0.
    assert section(text, "Last 15 minutes") == "9' Blocked."


@pytest.mark.parametrize(
    "broken, message",
    [
        (dict(clock=None), "the feed has no clock"),
        (dict(status="STATUS_SUSPENDED"), "STATUS_SUSPENDED"),
        (dict(home=make_side("10", "Home")), "no line-up for Home"),
        (dict(away=make_side("20", "Away", eleven("A"), goals=None)), "no score for Away"),
        (
            dict(home=make_side("10", "Home", (make_player("H1", red=True),))),
            "no minute for H1's red card; run the command again in a minute",
        ),
        (dict(events=(Event(20, 0, "substitution", "20", ("A12",), "A12 is on."),)), "minute 20: A12 is on."),
        (dict(plays=(Play(9, 0, "shot-blocked", "Hame", ""),)), "not playing: Hame"),
    ],
)
def test_a_feed_that_cannot_be_read_writes_nothing(tmp_path, monkeypatch, broken, message):
    with pytest.raises(GolazoError, match=message):
        built(tmp_path, monkeypatch, make_summary(**(dict(state="in", clock=(30, 0)) | broken)))
    assert not list(tmp_path.glob("live.*"))


def test_a_substitution_of_a_team_that_is_not_playing_is_refused(tmp_path, monkeypatch, in_play):
    foreign = [replace(e, team_id="999") if e.kind == "substitution" else e for e in in_play.events]
    with pytest.raises(GolazoError, match="unreadable substitution in minute"):
        built(tmp_path, monkeypatch, replace(in_play, events=tuple(foreign)))


def test_the_command_prints_the_path(tmp_path, in_play, monkeypatch, capsys):
    run = write_run(tmp_path, state="live-90")
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: in_play)
    assert cli.main(["live", str(run)]) == 0
    assert capsys.readouterr().out == f"{run / 'live.md'}\n"


def test_a_folder_that_already_has_a_live_file_is_refused(tmp_path, monkeypatch):
    built(tmp_path, monkeypatch, make_summary(state="in", clock=(30, 0)))
    written = {path: path.read_bytes() for path in tmp_path.iterdir()}
    with pytest.raises(GolazoError, match="already has a live file; open a new run with golazo open"):
        built(tmp_path, monkeypatch, make_summary(state="in", clock=(52, 0)))
    assert {path: path.read_bytes() for path in tmp_path.iterdir()} == written


def test_a_play_ahead_of_the_clock_is_still_shown(tmp_path, monkeypatch):
    # Event 401913213: the clock read 34' beside commentary from minute 35.
    plays = (Play(31, 0, "corner-awarded", "Away", "Corner."),)
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(30, 0), plays=plays))
    assert "| 31-45+ | 0 | 0 | 0.00 | 0 | 0 | 0 | 0.00 | 1 |" in section(text, "By period").splitlines()


@pytest.mark.parametrize("fixture, minute", [("summary_live.json", 48), ("summary_halftime.json", 45)])
def test_a_real_match_in_play(web, fixture, minute):
    web.add("aus.w.1/summary?event=401913213", fixture)
    s = espn.summary("aus.w.1", "401913213")
    state = live.live_state(s)
    assert (state.minute, state.home_goals, state.away_goals, state.reds) == (minute, 0, 1, (0, 0))
    assert [len(ids) for ids in state.on_pitch.values()] == [11, 11]
    # Counted from the commentary, the shots and corners agree with the feed's own totals.
    for side, bands in zip((s.home, s.away), live.band_counts(s).values(), strict=True):
        counted = [sum(row[key] for row in bands) for key in ("shots", "on_target", "corners")]
        assert counted == [side.totals[key] for key in ("totalShots", "shotsOnTarget", "wonCorners")]
    home, away = live.band_xg(s).values()
    assert [b.shown for b in home[:3]] == pytest.approx([0.1357, 0.1607, 0.0653], abs=0.0005)
    assert [b.shown for b in away[:3]] == pytest.approx([0.0250, 0.1261, 0.0588], abs=0.0005)
    assert [sum(b.value for b in bands) for bands in (home, away)] == pytest.approx([0.3617, 0.2099], abs=0.0005)
    assert all(b.unknown == 0 for b in (*home, *away))


def test_the_totals_of_a_real_match(tmp_path, in_play, monkeypatch):
    text, _ = built(tmp_path, monkeypatch, in_play)
    assert section(text, "Totals").splitlines() == [
        "| total | Crystal Palace | Arsenal |",
        "| --- | --- | --- |",
        "| possession, % | 33.5 | 66.5 |",
        "| shots | 6 | 9 |",
        "| shots on target | 1 | 7 |",
        "| corners | 1 | 9 |",
    ]


def test_the_first_half_is_a_period_too(tmp_path, monkeypatch):
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(30, 0)))
    assert "period: first half" in section(text, "State").splitlines()


@pytest.mark.parametrize(
    "fixture, period", [("summary_live.json", "second half"), ("summary_halftime.json", "half-time")]
)
def test_the_period(tmp_path, web, monkeypatch, fixture, period):
    web.add("aus.w.1/summary?event=401913213", fixture)
    text, _ = built(tmp_path, monkeypatch, espn.summary("aus.w.1", "401913213"))
    assert f"\nperiod: {period}\n" in text


def test_the_baseline_from_a_score_that_is_not_level(tmp_path, web, monkeypatch):
    web.add("aus.w.1/summary?event=401913213", "summary_live.json")
    text, _ = built(tmp_path, monkeypatch, espn.summary("aus.w.1", "401913213"))
    # 0-1 after 48 minutes. Level, the same rates would give 19.0, 40.2 and 40.8.
    assert section(text, "Baseline from here").splitlines()[:3] == [
        "goals still expected in the time left: home 0.4433 away 0.7933",
        "final result, %: home 3.7 draw 15.3 away 81.0",
        "most likely final result: away",
    ]


def test_the_baseline_from_here_has_the_low_score_correction(tmp_path, monkeypatch):
    baseline = {"rho": -0.14, "timing": UNEVEN}
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(60, 0)), baseline)
    final = conditioned((0.95, 1.70), -0.14, 60, (0, 0))
    home, draw, away = (f"{100 * p:.1f}" for p in result(final))
    lines = section(text, "Baseline from here").splitlines()
    assert lines[1] == f"final result, %: home {home} draw {draw} away {away}"
    assert f" none {100 * final[0, 0]:.1f} " in lines[3]


def red_card(*players, team="10"):
    return Event(29, 0, "red-card", team, players, "")


def test_a_red_card_the_line_ups_do_not_show_yet_is_refused():
    playing = make_summary(state="in", clock=(30, 0))
    for team in ("10", None):
        with pytest.raises(GolazoError) as err:
            live.live_state(replace(playing, events=(red_card("H1", team=team),)))
        assert str(err.value) == (
            "the feed has not settled: it lists a red card for H1 and its line-up still has the player on the pitch;"
            " run the command again in a minute"
        )
    # A substitute who has come on is on the pitch too.
    on = make_player("H12", starter=False, on_minute=20)
    came_on = make_side("10", "Home", (replace(playing.home.players[0], off_minute=20), *playing.home.players[1:], on))
    with pytest.raises(GolazoError, match="has not settled.* H12 "):
        live.live_state(replace(playing, home=came_on, events=(red_card("H12"),)))


@pytest.mark.parametrize(
    "unsettled",
    [
        dict(events=(red_card("H1"),)),
        dict(home=make_side("10", "Home", (make_player("H1", red=True),))),
        dict(events=(Event(20, 0, "substitution", "20", ("A12",), "A12 is on."),)),
    ],
)
def test_a_feed_that_has_not_settled_is_read_again(tmp_path, monkeypatch, unsettled):
    playing = make_summary(state="in", clock=(30, 0))
    feed = [replace(playing, **unsettled), playing]
    waits: list[float] = []
    monkeypatch.setattr("golazo.live.time.sleep", waits.append)
    monkeypatch.setattr("golazo.live.SETTLE_WAITS", (20.0, 20.0))
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: feed.pop(0))
    live.build_live(write_run(tmp_path, state="live-30"))
    assert waits == [20.0] and not feed and (tmp_path / "live.md").exists()


def test_a_feed_that_does_not_settle_ends_the_run_with_the_same_message(tmp_path, monkeypatch):
    unsettled = replace(make_summary(state="in", clock=(30, 0)), events=(red_card("H1"),))
    waits: list[float] = []
    monkeypatch.setattr("golazo.live.time.sleep", waits.append)
    monkeypatch.setattr("golazo.live.SETTLE_WAITS", (20.0, 20.0))
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: unsettled)
    with pytest.raises(GolazoError, match="run the command again in a minute$"):
        live.build_live(write_run(tmp_path, state="live-30"))
    assert waits == [20.0, 20.0] and not list(tmp_path.glob("live.*"))


def test_any_other_fault_of_the_feed_is_not_read_again(tmp_path, monkeypatch):
    reads = []

    def summary(league, event_id, cache=False):
        reads.append(event_id)
        return make_summary(state="post")

    monkeypatch.setattr("golazo.live.espn.summary", summary)
    with pytest.raises(GolazoError, match="not in play"):
        live.build_live(write_run(tmp_path, state="live-30"))
    assert len(reads) == 1


def test_a_red_card_that_takes_nobody_off_the_pitch_is_ignored():
    off, bench = make_player("H1", off_minute=20), make_player("H12", starter=False)
    home = make_side("10", "Home", (off, *eleven("H")[1:], bench))
    playing = make_summary(state="in", clock=(30, 0), home=home)
    # A member of staff has no name, or one that is not in the line-up.
    for players in ((), ("The Coach",), ("H1",), ("H12",)):
        assert live.live_state(replace(playing, events=(red_card(*players),))).reds == (0, 0)


def test_a_red_card_the_line_ups_show_is_counted_once():
    off = make_player("H1", red=True, off_minute=29)
    home = make_side("10", "Home", (off, *eleven("H")[1:]))
    # Another player of the same name is still on the pitch.
    for side in (home, replace(home, players=(*home.players[:10], make_player("H1", athlete_id="other")))):
        state = live.live_state(make_summary(state="in", clock=(30, 0), home=side, events=(red_card("H1"),)))
        assert state.reds == (1, 0) and len(state.on_pitch["home"]) == 10


HALF = "minute 45: first-half added time is not modelled, so the half is priced as over"
WHISTLE, RESTART = Event(45, 2, "halftime", None, (), ""), Event(45, 0, "start-2nd-half", None, (), "")


@pytest.mark.parametrize(
    "clock, events, noted",
    [
        ((45, 2), (), True),
        ((45, 0), (), False),
        ((44, 0), (), False),
        ((45, 2), (WHISTLE,), False),
        ((45, 2), (WHISTLE, RESTART), False),
        ((46, 0), (WHISTLE, RESTART), False),
    ],
)
def test_first_half_added_time_is_noted(tmp_path, monkeypatch, clock, events, noted):
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=clock, events=events))
    assert (section(text, "Baseline from here").splitlines()[-1] == HALF) is noted
    assert "added time is not modelled" not in text or noted


STATE = {
    "minute": 60,
    "home_goals": 0,
    "away_goals": 0,
    "reds": [0, 0],
    "sent_off": [[30, "Home", "H1"]],
    "substitutions": [[46, "359", "New", "A1"]],
    "on_pitch": {"home": ["h1"], "away": ["a1"]},
}
MATCH = {"home": BASELINE["home"], "away": BASELINE["away"]}


def test_read_state(tmp_path):
    (tmp_path / "live.json").write_text(json.dumps(STATE))
    assert live.read_state(tmp_path, MATCH) == STATE


@pytest.mark.parametrize(
    "damage",
    [
        {"minute": "60"},
        {"minute": None},
        {"minute": 60.5},
        {"minute": True},
        {"home_goals": None},
        {"away_goals": "0"},
        {"reds": None},
        {"reds": [0]},
        {"reds": [0, None]},
        {"reds": [0, 0, 0]},
        {"sent_off": None},
        {"sent_off": [None]},
        {"sent_off": [[30, "Home"]]},
        {"sent_off": [["30", "Home", "H1"]]},
        {"substitutions": {}},
        {"substitutions": [[46, "20", "New"]]},
        {"substitutions": [[46, 359, "New", "A1"]]},
        {"on_pitch": None},
        {"on_pitch": {"home": ["h1"]}},
        {"on_pitch": {"home": "h1", "away": []}},
        {"on_pitch": {"home": [1], "away": []}},
    ],
)
def test_a_live_json_with_a_wrong_value_at_any_depth_is_refused(tmp_path, damage):
    (tmp_path / "live.json").write_text(json.dumps(STATE | damage))
    with pytest.raises(GolazoError) as err:
        live.read_state(tmp_path, MATCH)
    assert str(err.value).startswith(f"{tmp_path}: live.json is not as golazo live writes it (")
    assert str(err.value).endswith("; open a new run with golazo open")


@pytest.mark.parametrize(
    "damage, named",
    [
        ({"minute": -1}, "'minute' must be from 0 to 90, not -1"),
        ({"minute": 91}, "'minute' must be from 0 to 90, not 91"),
        ({"home_goals": -1}, "'home_goals' must be 0 or more, not -1"),
        ({"away_goals": -3}, "'away_goals' must be 0 or more, not -3"),
        ({"reds": [40, 0]}, "'reds[0]' must be from 0 to 10, not 40"),
        ({"reds": [0, 11]}, "'reds[1]' must be from 0 to 10, not 11"),
        ({"reds": [0, -1]}, "'reds[1]' must be from 0 to 10, not -1"),
        (
            {"substitutions": [[46, "384", "a", "b"], [50, "999", "a", "b"]]},
            "'substitutions[1]' must be of team 384 or 359, not 999",
        ),
    ],
)
@pytest.mark.parametrize("command", ["check", "price"])
def test_a_live_state_out_of_range_is_refused(tmp_path, capsys, damage, named, command):
    run = write_run(tmp_path, state="half-time")
    (run / "live.json").write_text(json.dumps(STATE | damage))
    assert cli.main([command, str(run)]) == 1
    assert capsys.readouterr().err.endswith(
        f"live.json is not as golazo live writes it ({named}); open a new run with golazo open\n"
    )


@pytest.mark.parametrize("minute", [0, 90])
@pytest.mark.parametrize("reds", [[0, 0], [10, 0], [10, 10]])
def test_a_live_state_at_the_edge_of_its_range_is_read_and_priced(tmp_path, minute, reds):
    (tmp_path / "live.json").write_text(json.dumps(STATE | {"minute": minute, "reds": reds}))
    read = live.read_state(tmp_path, MATCH)
    assert (read["minute"], read["reds"]) == (minute, reds)
    final = live.final_scores(BASELINE, (0, 0), live.here(BASELINE, minute, reds))
    assert sum(final.values()) == pytest.approx(1)


def test_a_baseline_at_the_edge_of_its_range_is_priced():
    # The most that a baseline may hold, moved up as far as the rulings can, with ten sent off on each side.
    rate = 10 * (1 + NET_CAPS["home_rate"] / 100) * (1 + NET_CAPS["tempo"] / 100)
    baseline = BASELINE | {"rates": {"home": rate, "away": rate}, "red": {"own": 1, "opp": 1.4}}
    final = live.final_scores(baseline, (0, 0), live.here(baseline, 0, [10, 10]))
    assert sum(final.values()) == pytest.approx(1)


@pytest.mark.parametrize(
    "damage, key",
    [
        ({"rates": {"home": 800, "away": 1.7}}, "rates.home"),
        ({"rates": {"home": 1e200, "away": 1.7}}, "rates.home"),
        ({"rates": {"home": 100, "away": 1.7}}, "rates.home"),
        ({"red": {"own": 0.67, "opp": 3}}, "red.opp"),
        (
            {"players": {**BASELINE["players"], "away": [{**BASELINE["players"]["away"][0], "figure": -1}]}},
            "players.away[0].figure",
        ),
    ],
)
@pytest.mark.parametrize(
    "state, command",
    [
        ("live-0", "live"),
        ("live-0", "check"),
        ("live-0", "price"),
        ("pre-confirmed", "check"),
        ("pre-confirmed", "price"),
    ],
)
def test_a_baseline_that_cannot_be_priced_is_refused(tmp_path, capsys, damage, key, state, command):
    run = write_run(tmp_path, state=state, baseline=damage)
    if command != "live" and state != "pre-confirmed":
        (run / "live.json").write_text(json.dumps(STATE | {"minute": 0, "reds": [0, 10]}))
    there = {path: path.read_text() for path in run.iterdir()}
    assert cli.main([command, str(run)]) == 1
    err = capsys.readouterr().err
    assert f"baseline.json is not as golazo sheet writes it ('{key}' must be " in err
    assert err.endswith("; open a new run with golazo open\n")
    assert {path: path.read_text() for path in run.iterdir()} == there


@pytest.mark.parametrize("fixture", ["summary_live.json", "summary_halftime.json"])
def test_the_state_of_a_real_match_is_read_back_and_priced(tmp_path, web, monkeypatch, fixture):
    web.add("aus.w.1/summary?event=401913213", fixture)
    s = espn.summary("aus.w.1", "401913213")
    built(tmp_path, monkeypatch, s)
    # As golazo open would have written it: write_run's match.json has the teams of another match.
    match = json.loads((tmp_path / "match.json").read_text())
    match |= {"home": {"id": s.home.team_id, "name": s.home.name}, "away": {"id": s.away.team_id, "name": s.away.name}}
    (tmp_path / "match.json").write_text(json.dumps(match))
    assert live.read_state(tmp_path, match) == json.loads(json.dumps(live.live_state(s).to_json()))
    assert cli.main(["check", str(tmp_path)]) == 0
    assert cli.main(["price", str(tmp_path)]) == 0


def test_the_substitutions_of_both_sides_are_read_back(tmp_path, monkeypatch, in_play):
    _, written = built(tmp_path, monkeypatch, in_play)
    assert {team_id for _, team_id, _, _ in written["substitutions"]} == {"384", "359"}
    assert live.read_state(tmp_path, MATCH) == written


@pytest.mark.parametrize("text", ["", "[]", "{}"])
def test_a_live_json_that_is_not_a_state_is_refused(tmp_path, text):
    (tmp_path / "live.json").write_text(text)
    with pytest.raises(GolazoError, match="live.json is not as golazo live writes it"):
        live.read_state(tmp_path, MATCH)

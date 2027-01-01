import json
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from golazo.data import espn
from golazo.errors import GolazoError, NotSettled
from tests.conftest import FIXTURES
from tests.factory import (
    BETTING_KEYS,
    BOOKMAKER,
    keys_at_every_depth,
    make_player,
    make_summary,
    with_betting,
)


@pytest.fixture
def post(web):
    web.add("eng.1/summary?event=401878735", "summary_post.json")
    return espn.summary("eng.1", "401878735")


def altered(web, change):
    """The finished match, read again after `change` has edited its raw body."""
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    change(raw)
    web.add("eng.1/summary?event=401878735", json.dumps(raw).encode())
    return espn.summary("eng.1", "401878735")


def named(side, name):
    return next(p for p in side.players if p.name == name)


def test_header(post):
    assert (post.event_id, post.league, post.state, post.status) == (
        "401878735",
        "eng.1",
        "post",
        "STATUS_FULL_TIME",
    )
    assert post.kickoff == datetime(2026, 12, 27, 19, 0, tzinfo=UTC)
    assert post.venue == "Selhurst Park"
    assert (post.home.team_id, post.home.name, post.home.goals) == ("384", "Crystal Palace", 1)
    assert (post.away.team_id, post.away.name, post.away.goals) == ("359", "Arsenal", 1)


def test_lineups(post):
    assert (post.home.formation, post.away.formation) == ("3-4-2-1", "4-3-3")
    assert len(post.home.players) == 20 and len(post.away.players) == 20
    assert sum(p.starter for p in post.home.players) == 11
    assert sum(p.starter for p in post.away.players) == 11


def test_a_starter_who_went_off(post):
    white = named(post.away, "Ben White")
    assert (white.starter, white.position, white.off_minute, white.minutes) == (True, "RB", 56, 56)
    assert white.yellow is True and white.red is False


def test_a_substitute_who_came_on(post):
    timber = named(post.away, "Jurriën Timber")
    assert (timber.starter, timber.position, timber.on_minute, timber.minutes) == (False, "SUB", 56, 34)


def test_a_player_the_feed_gives_no_position_has_an_unknown_one(web, post):
    # Event 401874772, ita.1: nine substitutes have no position, and some of them came on.
    def change(raw):
        for player in (raw_player(raw, name) for name in ("Jurriën Timber", "Noni Madueke")):
            del player["position"]
        raw_player(raw, "Ben White")["position"] = {}

    summary = altered(web, change)
    for name in ("Jurriën Timber", "Noni Madueke", "Ben White"):
        assert named(summary.away, name) == replace(named(post.away, name), position=None)
    assert named(summary.away, "Kai Havertz") == named(post.away, "Kai Havertz")


def test_minutes_for_everyone_else(post):
    assert named(post.away, "Kai Havertz").minutes == 86
    assert named(post.away, "Viktor Gyökeres").minutes == 4
    assert named(post.away, "David Raya").minutes == 90
    assert named(post.home, "Yéremy Pino").minutes == 90
    assert named(post.home, "Evann Guessand").minutes == 0
    unused = [p for p in post.away.players if not p.starter and p.on_minute is None]
    assert len(unused) == 4 and all(p.minutes == 0 for p in unused)


def test_minutes_property_edges():
    assert make_player("a", starter=True, off_minute=97).minutes == 90
    assert make_player("b", starter=False, on_minute=93).minutes == 0
    assert make_player("c", starter=False, on_minute=60, off_minute=80).minutes == 20


def test_player_match_stats(post):
    havertz = named(post.away, "Kai Havertz")
    assert (havertz.shots, havertz.shots_on_target, havertz.goals, havertz.assists) == (3, 3, 1, 0)
    assert named(post.away, "Martin Ødegaard").assists == 1


def test_events(post):
    goals = [(e.minute, e.team_id, e.players) for e in post.events if e.kind == "goal"]
    assert goals == [
        (71, "359", ("Kai Havertz", "Martin Ødegaard")),
        (80, "384", ("Axel Disasi", "Daichi Kamada")),
    ]
    subs = [e for e in post.events if e.kind == "substitution"]
    assert len(subs) == 9
    assert (subs[0].minute, subs[0].team_id, subs[0].players) == (56, "359", ("Jurriën Timber", "Ben White"))
    assert (subs[-1].minute, subs[-1].added) == (90, 3)
    assert sum(e.kind == "yellow-card" for e in post.events) == 5


def test_an_own_goal_is_a_goal_for_the_side_credited(web):
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    raw["keyEvents"] = [
        {
            "type": {"type": "own-goal"},
            "clock": {"displayValue": "9'"},
            "team": {"id": "361"},
            "participants": [{"athlete": {"displayName": "Dara O'Shea"}}],
            "text": "Own Goal by Dara O'Shea.",
        }
    ]
    web.add("eng.1/summary?event=401878735", json.dumps(raw).encode())
    (event,) = espn.summary("eng.1", "401878735").events
    assert (event.kind, event.minute, event.team_id, event.players) == ("goal", 9, "361", ("Dara O'Shea",))


def test_plays(post):
    assert len(post.plays) == 104
    arsenal = [p for p in post.plays if p.team == "Arsenal"]
    assert sum(p.kind == "shot-on-target" for p in arsenal) == 6
    assert sum(p.kind == "corner-awarded" for p in arsenal) == 9


def test_a_shot_play_carries_its_position(post):
    blocked = next(p for p in post.plays if p.kind == "shot-blocked")
    assert (blocked.minute, blocked.team, blocked.x, blocked.y) == (5, "Crystal Palace", 81.5, 37.2)


def raw_block(raw):
    """The raw body's first blocked shot, the play that the position tests edit."""
    plays = (line.get("play") or {} for line in raw["commentary"])
    return next(play for play in plays if play.get("type", {}).get("type") == "shot-blocked")


@pytest.mark.parametrize("value", ["missing", None, "81.5", True, 100.5, -0.1])
@pytest.mark.parametrize("field", ["fieldPositionX", "fieldPositionY"])
def test_a_position_that_is_not_a_number_on_the_pitch_is_no_position(web, field, value):
    def change(raw):
        play = raw_block(raw)
        if value == "missing":
            del play[field]
        else:
            play[field] = value

    blocked = next(p for p in altered(web, change).plays if p.kind == "shot-blocked")
    assert (blocked.x, blocked.y) == (None, None)


@pytest.mark.parametrize("x, y", [(0.23, 0.5), (0.0, 0.0), (1, 1)])
def test_a_position_on_the_scale_of_earlier_seasons_is_no_position(web, x, y):
    # Until 2025/26 the feed's penalty spot was at 0.23, 0.5, and 0, 0 stood for a position it did not have.
    blocked = next(
        p
        for p in altered(web, lambda raw: raw_block(raw).update(fieldPositionX=x, fieldPositionY=y)).plays
        if p.kind == "shot-blocked"
    )
    assert (blocked.x, blocked.y) == (None, None)


def test_the_edges_of_the_pitch_are_on_it(web):
    def change(raw):
        raw_block(raw).update(fieldPositionX=100, fieldPositionY=0)

    blocked = next(p for p in altered(web, change).plays if p.kind == "shot-blocked")
    assert (blocked.x, blocked.y) == (100, 0)


def test_totals(post):
    assert post.home.totals["possessionPct"] == 33.5
    assert post.away.totals["wonCorners"] == 9
    assert post.away.totals["totalPasses"] == 567


def test_recent_games_cross_competitions(post):
    palace = post.recent["384"]
    assert len(palace) == 5
    assert palace[1] == espn.RecentGame(
        date(2026, 12, 10), "UEFA Europa League", "11505", False, 2, 2, "Jagiellonia Bialystok"
    )
    assert palace[2] == espn.RecentGame(
        date(2026, 12, 13), "English Premier League", "360", True, 2, 1, "Manchester United"
    )


def test_half_time_flag(post):
    assert post.at_half_time is False


def test_before_team_sheets(web):
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    pre = espn.summary("eng.1", "401879191")
    assert (pre.state, pre.status, pre.clock) == ("pre", "STATUS_SCHEDULED", None)
    assert (pre.home.team_id, pre.away.team_id) == ("370", "359")
    assert pre.home.players == () and pre.home.formation is None
    # The builder most tests use has to be a match the feed can send.
    built = make_summary()
    assert (built.state, built.home.goals, built.away.goals) == (pre.state, pre.home.goals, pre.away.goals)
    assert (pre.home.goals, pre.away.goals) == (None, None)
    assert pre.events == () and pre.plays == ()
    assert pre.venue == "Craven Cottage"


def test_season_figures_before_kick_off_are_not_match_totals(web):
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    pre = espn.summary("eng.1", "401879191")
    assert pre.home.totals == {} and pre.away.totals == {}


def test_betting_keys_are_dropped():
    raw = json.loads((FIXTURES / "summary_pre.json").read_text())
    assert "odds" in raw and "pickcenter" in raw and "news" in raw
    assert "odds" in raw["header"]["competitions"][0]
    assert BETTING_KEYS.isdisjoint(keys_at_every_depth(espn.clean(raw)))
    # The other two are in no saved body.
    planted = with_betting(raw)
    assert keys_at_every_depth(planted) >= {"odds", "pickcenter", "news", "article", "videos"}
    assert BETTING_KEYS.isdisjoint(keys_at_every_depth(espn.clean(planted)))
    assert espn.clean(planted) == espn.clean(raw)


@pytest.mark.parametrize("fixture", ["summary_pre.json", "summary_post.json"])
def test_a_summary_is_read_without_its_betting_keys(web, monkeypatch, fixture):
    raw = json.loads((FIXTURES / fixture).read_text())
    web.add("eng.1/summary?event=1", fixture)
    plain = espn.summary("eng.1", "1")
    parse, handed = espn._summary, []
    monkeypatch.setattr(espn, "_summary", lambda body: handed.append(body) or parse(body))
    web.add("eng.1/summary?event=1", json.dumps(with_betting(raw)).encode())
    assert espn.summary("eng.1", "1") == plain
    [body] = handed
    assert BETTING_KEYS.isdisjoint(keys_at_every_depth(body)) and BOOKMAKER not in json.dumps(body)


def test_a_missing_field_is_named(web):
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    del raw["header"]
    web.add("eng.1/summary?event=401878735", json.dumps(raw).encode())
    with pytest.raises(GolazoError, match="header"):
        espn.summary("eng.1", "401878735")


def raw_player(raw, name):
    return next(p for side in raw["rosters"] for p in side["roster"] if p["athlete"]["displayName"] == name)


def send_off(player, minute):
    next(stat for stat in player["stats"] if stat["name"] == "redCards")["value"] = 1.0
    # Listed first, so that nothing passes by trusting the order of the list.
    player["plays"] = [
        {"clock": {"displayValue": minute}, "substitution": False, "redCard": True},
        *(player["plays"] or []),
    ]


def carded(web, name, minute):
    summary = altered(web, lambda raw: send_off(raw_player(raw, name), minute))
    player = named(summary.home if name in {p.name for p in summary.home.players} else summary.away, name)
    return player.red, player.on_minute, player.off_minute, player.minutes


def test_a_sending_off_on_the_pitch(web):
    assert carded(web, "David Raya", "30'") == (True, None, 30, 30)
    assert carded(web, "Jurriën Timber", "90'+2'") == (True, 56, 90, 34)
    # The feed also has him going off in minute 87. The earlier exit counts.
    assert carded(web, "Jaydee Canvot", "30'") == (True, None, 30, 30)


def test_a_red_card_on_the_bench_is_not_a_sending_off(web):
    assert carded(web, "Will Hughes", "70'") == (False, None, None, 0)


def test_a_red_card_after_being_substituted_is_not_a_sending_off(web):
    assert carded(web, "Ben White", "70'") == (False, None, 56, 56)
    # Both in minute 90: only the added time says that the substitution came first.
    assert carded(web, "Yéremy Pino", "90'+5'") == (False, None, 90, 90)


def test_a_card_in_the_minute_he_came_on_is_a_sending_off(web):
    assert carded(web, "Jurriën Timber", "56'") == (True, 56, 56, 0)


def test_a_card_in_the_minute_he_went_off_came_after_it(web):
    assert carded(web, "Ben White", "56'") == (False, None, 56, 56)


@pytest.mark.parametrize("name", ["David Raya", "Jurriën Timber"])
def test_a_red_card_with_no_readable_clock_is_an_error(web, name):
    with pytest.raises(GolazoError, match="ESPN summary 401878735: unreadable clock ''"):
        carded(web, name, "")


def move(minute, **flags):
    return {"clock": {"displayValue": minute}, "substitution": False, "redCard": False, "yellowCard": False} | flags


@pytest.mark.parametrize(
    "name, starter, plays, text, yellow, expected",
    [
        # Event 401882761: a second yellow is a red-card play, the slug is red-card too, and the
        # feed counts no yellow card for him.
        (
            "Nacho Pérez",
            True,
            [move("43'", yellowCard=True), move("90'+2'", redCard=True)],
            "Second yellow card to Nacho Pérez (Levante) for a bad foul.",
            True,
            (None, 90, 90),
        ),
        # Event 401882776: a substitute sent off.
        (
            "Hugo Duro",
            False,
            [move("65'", substitution=True), move("87'", redCard=True)],
            "Hugo Duro (Valencia) is shown the red card.",
            False,
            (65, 87, 22),
        ),
    ],
)
def test_sendings_off_as_the_feed_writes_them(web, name, starter, plays, text, yellow, expected):
    counts = {
        "totalShots": 0.0,
        "shotsOnTarget": 0.0,
        "totalGoals": 0.0,
        "goalAssists": 0.0,
        "yellowCards": 0.0,
        "redCards": 1.0,
    }
    athlete = {"id": "1", "displayName": name}

    def change(raw):
        raw["rosters"][0]["roster"].append(
            {
                "athlete": athlete,
                "starter": starter,
                "position": {"abbreviation": "F"},
                "plays": plays,
                "stats": [{"name": stat, "value": value} for stat, value in counts.items()],
            }
        )
        raw["keyEvents"] = [
            {
                "type": {"type": "red-card"},
                "clock": plays[-1]["clock"],
                "team": {"id": "384"},
                "participants": [{"athlete": athlete}],
                "text": text,
            }
        ]

    summary = altered(web, change)
    player = named(summary.home, name)
    assert (player.red, player.yellow) == (True, yellow)
    assert (player.on_minute, player.off_minute, player.minutes) == expected
    assert [(e.kind, e.players) for e in summary.events] == [("red-card", (name,))]


def test_a_red_card_with_no_minute_is_an_error(web):
    def change(raw):
        raya = raw_player(raw, "David Raya")
        send_off(raya, "30'")
        raya["plays"] = None

    with pytest.raises(
        NotSettled,
        match="ESPN summary 401878735: no minute for David Raya's red card; run the command again in a minute$",
    ):
        altered(web, change)


@pytest.mark.parametrize("nobody", [{}, {"participants": None}, {"participants": [{}]}])
def test_a_red_card_with_no_player_sends_nobody_off(web, nobody):
    def change(raw):
        card = {"type": {"type": "red-card"}, "clock": {"displayValue": "60'"}, "team": {"id": "384"}}
        raw["keyEvents"].append(card | nobody)
        line = {"time": card["clock"], "text": "Red card.", "play": {"type": card["type"]} | nobody}
        raw["commentary"].append(line)
        cards = next(s for s in raw["boxscore"]["teams"][0]["statistics"] if s["name"] == "redCards")
        cards["displayValue"] = "1"

    summary = altered(web, change)
    everyone = summary.home.players + summary.away.players
    assert not any(p.red for p in everyone)
    assert sum(p.minutes for p in summary.home.players) == 11 * 90
    assert summary.events[-1] == espn.Event(60, 0, "red-card", "384", (), "")
    assert summary.plays[-1] == espn.Play(60, 0, "red-card", None, "Red card.")


def in_play(raw):
    raw["header"]["competitions"][0]["status"]["type"].update(state="in", name="STATUS_IN_PLAY")


def test_the_clock_in_play(web):
    def shown(raw):
        in_play(raw)
        raw["header"]["competitions"][0]["status"]["displayClock"] = "45'+1'"

    assert altered(web, shown).clock == (45, 1)
    # No clock in the header: the last line of commentary that has one, not the blank last line.
    assert altered(web, in_play).clock == (90, 6)


def test_half_time_is_the_gap_between_the_whistles():
    def at(*kinds, state="in"):
        events = tuple(espn.Event(45, 0, kind, None, (), "") for kind in kinds)
        return make_summary(state=state, events=events).at_half_time

    assert at("goal", "halftime") is True
    assert at("halftime", "substitution") is True
    assert at("halftime", "start-2nd-half") is False
    assert at("goal") is False
    assert at("halftime", state="post") is False


def test_team_sheets_before_kick_off_may_have_no_player_stats(web):
    def change(raw):
        raw["header"]["competitions"][0]["status"]["type"].update(state="pre", name="STATUS_SCHEDULED")
        for side in raw["rosters"]:
            for player in side["roster"]:
                del player["stats"]

    summary = altered(web, change)
    assert sum(p.starter for p in summary.home.players) == 11
    assert named(summary.away, "Kai Havertz").shots == 0


def test_a_player_without_a_stat_after_kick_off_is_an_error(web):
    def change(raw):
        hughes = raw_player(raw, "Will Hughes")
        hughes["stats"] = [stat for stat in hughes["stats"] if stat["name"] != "totalShots"]

    with pytest.raises(GolazoError, match="ESPN summary 401878735: missing 'totalShots'"):
        altered(web, change)


@pytest.mark.parametrize(
    "body, reason",
    [
        (b'{"code": 500}', "missing 'header'"),
        (b"null", "NoneType"),
        (b'{"header": {"competitions": [null]}}', "NoneType"),
    ],
)
def test_a_bad_summary_is_an_error_and_is_not_kept(web, body, reason):
    web.add("eng.1/summary?event=401878735", body)
    for _ in range(2):
        with pytest.raises(GolazoError, match=f"ESPN summary 401878735: .*{reason}"):
            espn.summary("eng.1", "401878735", cache=True)
    assert len(web.calls) == 2


@pytest.mark.parametrize(
    "fixture, status, clock, half_time, last",
    [
        ("summary_live.json", "STATUS_SECOND_HALF", (48, 0), False, espn.Event(45, 0, "start-2nd-half", None, (), "")),
        ("summary_halftime.json", "STATUS_HALFTIME", (45, 2), True, espn.Event(45, 3, "halftime", None, (), "")),
    ],
)
def test_a_real_match_in_play(web, fixture, status, clock, half_time, last):
    web.add("aus.w.1/summary?event=401913213", fixture)
    s = espn.summary("aus.w.1", "401913213")
    assert (s.state, s.status, s.clock, s.at_half_time) == ("in", status, clock, half_time)
    assert (s.home.goals, s.away.goals) == (0, 1)
    assert s.events[-1] == last
    assert [sum(p.starter for p in side.players) for side in (s.home, s.away)] == [11, 11]
    scorer, booked = named(s.away, "Hayley Taylor-Young"), named(s.away, "Bethany Gordon")
    assert (scorer.goals, scorer.shots, scorer.shots_on_target, scorer.off_minute) == (1, 2, 1, None)
    assert (booked.assists, booked.yellow, booked.red) == (1, True, False)
    assert s.plays[-1].kind == last.kind and s.plays[-1].minute == 45


@pytest.mark.parametrize("fixture", ["summary_live.json", "summary_halftime.json"])
def test_the_saved_matches_in_play_hold_no_betting_keys(fixture):
    raw = json.loads((FIXTURES / fixture).read_text())
    assert BETTING_KEYS.isdisjoint(keys_at_every_depth(raw))


def offer(home, draw, away):
    return {"homeTeamOdds": {"moneyLine": home}, "drawOdds": {"moneyLine": draw}, "awayTeamOdds": {"moneyLine": away}}


def test_result_odds_are_read_from_a_saved_summary(web):
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    # 550, 350 and -205 in the feed.
    assert espn.result_odds("eng.1", "401879191") == pytest.approx((6.5, 4.5, 1.4878), abs=1e-4)


@pytest.mark.parametrize(
    ("pickcenter", "expected"),
    [
        ([offer(100, 250, -100)], (2.0, 3.5, 2.0)),
        ([offer(100, None, -100), offer(200, 300, -200)], (3.0, 4.0, 1.5)),
        ([offer(150, 0, -150)], None),
        ([offer(150, 99, -150)], None),
        ([offer("+150", 250, -150)], None),
        ([offer(True, 250, -150)], None),
        ([offer(float("inf"), 250, -150)], None),
        ([offer(float("nan"), 250, -150)], None),
        ([{"homeTeamOdds": None, "drawOdds": "OFF"}], None),
        ([], None),
        (None, None),
    ],
)
def test_result_odds_need_three_usable_prices(web, pickcenter, expected):
    raw = json.loads((FIXTURES / "summary_pre.json").read_text()) | {"pickcenter": pickcenter}
    web.add("eng.1/summary?event=1", json.dumps(raw).encode())
    assert espn.result_odds("eng.1", "1") == expected


def test_a_summary_without_an_odds_block_has_no_odds(web):
    web.add("eng.1/summary?event=1", "summary_post.json")
    assert espn.result_odds("eng.1", "1") is None


@pytest.mark.parametrize("body", [b"{}", b"[]", b'{"code": 404}'])
def test_a_body_that_is_no_summary_is_not_a_match_without_odds(web, body):
    web.add("eng.1/summary?event=1", body)
    with pytest.raises(GolazoError, match="ESPN odds 1: "):
        espn.result_odds("eng.1", "1")

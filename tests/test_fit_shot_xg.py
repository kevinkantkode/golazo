import json
import math
import random
from datetime import date
from types import SimpleNamespace

import pytest

from golazo import shotxg
from golazo.data import espn
from golazo.errors import GolazoError
from scripts import fit_shot_xg as refit
from scripts.fit_shot_xg import Match, Shot
from tests.conftest import FIXTURES
from tests.factory import BETTING_KEYS, BOOKMAKER, keys_at_every_depth, with_betting

DAY = date(2026, 12, 1).toordinal()


def line(shots, **changed):
    return {"league": "eng.1", "event": "1", "day": "2026-12-01", "xg": None, "shots": shots} | changed


def saved(folder, season, *lines):
    refit.save(folder, season, lines)
    return refit.load(folder)


def shot(x, *, goal=False, kind="shot-blocked", weight=1.0):
    return Shot(0, "goal" if goal else kind, x, 50.0, False, weight)


def kind_of(each):
    return (each.get("play") or {}).get("type", {}).get("type")


def test_a_match_is_read_with_its_shots_and_no_betting_keys():
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    shots = refit.shots_of(with_betting(raw))
    assert len(shots) == 15 and [side for side, *_ in shots].count(0) == 6
    assert shots[0] == [0, "shot-blocked", 81.5, 37.2, 0, "5'"]
    assert BOOKMAKER not in json.dumps(shots) and BETTING_KEYS.isdisjoint(keys_at_every_depth(shots))


def test_an_own_goal_is_left_out_and_a_header_is_marked():
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    next(each for each in raw["commentary"] if kind_of(each) == "goal")["play"]["type"]["type"] = "own-goal"
    shots = refit.shots_of(raw)
    assert len(shots) == 14 and sum(shot[4] for shot in shots) == 3


def test_the_scale_of_earlier_seasons_becomes_todays(tmp_path):
    (old,) = saved(tmp_path, 2025, line([[None, "goal", 0.23, 0.5, 0], [None, "shot-blocked", 0.6, 0.25, 0]]))
    assert [(s.x, s.y) for s in old.shots] == [(88.5, 50.0), (70.0, 25.0)]
    (new,) = saved(tmp_path, 2025, line([[0, "goal", 88.5, 50.0, 0], [1, "shot-blocked", 70, 25, 0]]))
    assert [(s.x, s.y) for s in new.shots] == [(88.5, 50.0), (70, 25)]


def test_the_placed_misses_stand_in_for_the_lost_ones(tmp_path):
    placed, lost = [None, "shot-off-target", 0.2, 0.5, 0], [None, "shot-off-target", 0.0, 0.0, 0]
    (match,) = saved(tmp_path, 2025, line([placed, placed, lost, [None, "goal", 0.1, 0.5, 0]]))
    assert [(s.x, s.weight) for s in match.shots] == [(90.0, 1.5), (90.0, 1.5), (None, 0.0), (95.0, 1.0)]
    assert len(refit.rows([match], DAY + 1, None)) == 3


def test_a_match_counts_once(tmp_path):
    assert len(saved(tmp_path, 2026, line([]), line([]), line([], event="2"))) == 2


def test_the_last_three_seasons_are_read_and_no_earlier_one(tmp_path):
    for year in (2024, 2025, 2026, 2027):
        found = saved(tmp_path, year, line([], day=f"{year}-12-01"))
    assert [date.fromordinal(match.day).year for match in found] == [2025, 2026, 2027]


def test_a_shot_is_read_with_or_without_its_minute(tmp_path):
    (match,) = saved(tmp_path, 2026, line([[0, "goal", 90, 50, 0], [1, "shot-blocked", 80, 40, 1, "45'+2'"]]))
    assert [(s.side, s.x, s.header) for s in match.shots] == [(0, 90, False), (1, 80, True)]


def test_a_match_says_its_season_its_clubs_and_its_score(tmp_path):
    known = line([], day="2020-08-02", home="111", away="222", ft=[2, 1])
    saved(tmp_path, 2019, known)
    old, new = saved(tmp_path, 2020, line([], day="2020-09-12"))
    # The season of 2019/20 ended in August, so the day alone does not tell it.
    assert (old.season, old.home, old.away, old.score) == (2019, "111", "222", (2, 1))
    assert (new.season, new.home, new.away, new.score) == (2020, None, None, None)


def test_every_season_is_read_when_asked_for(tmp_path):
    for year in (2024, 2025, 2026, 2027):
        saved(tmp_path, year, line([], day=f"{year}-12-01"))
    assert [match.season for match in refit.load(tmp_path, None)] == [2024, 2025, 2026, 2027]


def test_the_same_shots_make_the_same_file(tmp_path):
    for folder in ("a", "b"):
        (tmp_path / folder).mkdir()
        refit.save(tmp_path / folder, 2026, [line([])])
    first, second = (next((tmp_path / folder).iterdir()).read_bytes() for folder in ("a", "b"))
    assert first == second


def test_a_shot_counts_for_half_at_the_half_life_and_a_later_one_not_at_all():
    matches = [Match(DAY - 180, "eng.1", (shot(80),), None), Match(DAY, "eng.1", (shot(85),), None)]
    assert [weight for _, _, weight in refit.rows(matches, DAY, 180)] == [0.5]
    assert [weight for _, _, weight in refit.rows(matches, DAY + 180, 180)] == [0.25, 0.5]
    assert [weight for _, _, weight in refit.rows(matches, DAY + 1, None)] == [1.0, 1.0]


def test_a_penalty_is_not_in_the_fit():
    matches = [Match(DAY, "eng.1", (shot(88.5, kind="penalty---saved"), shot(80)), None)]
    assert len(refit.rows(matches, DAY + 1, None)) == 1


def test_the_fit_finds_the_constants_that_made_the_goals():
    made = random.Random(7)
    truth = (-1.7, -0.08, 1.5)
    found = []
    for _ in range(20000):
        seen = shotxg.inputs(made.uniform(65, 99), made.uniform(25, 75), header=False)[:3]
        chance = 1 / (1 + math.exp(-sum(a * b for a, b in zip(truth, seen, strict=True))))
        found.append((seen, made.random() < chance, 1.0))
    assert refit.fit(found) == pytest.approx(truth, abs=0.25)


def test_a_match_is_scored_by_the_formula_that_ships():
    shots = (shot(88.5), shot(94.2, goal=True), shot(50), shot(88.5, kind="penalty---saved"))
    match = Match(DAY, "eng.1", shots, None)
    blocked, goal, long = (shotxg.shot_value(x, 50) for x in (88.5, 94.2, 50))
    assert refit.loss(shotxg.CONSTANTS, match) == pytest.approx(
        -math.log(1 - blocked) - math.log(goal) - math.log(1 - long)
    )
    assert refit.totals(shotxg.CONSTANTS, match) == pytest.approx((blocked + goal + long + 0.78, 0))


def test_each_month_of_the_last_season_is_predicted_from_the_days_before_it():
    august, september = date(2026, 8, 20).toordinal(), date(2026, 9, 5).toordinal()
    # The season is the file's: 2019/20 ran into August, so the day alone does not tell it.
    july = date(2027, 7, 10).toordinal()
    days = ((DAY - 400, 2025), (august, 2026), (september, 2026), (september + 3, 2026), (july, 2026))
    matches = [Match(day, "eng.1", (shot(80),), None, season) for day, season in days]
    found = refit.months_of_last_season(matches)
    assert found == [(august, matches[1:2]), (september, matches[2:4]), (july, matches[4:])]


def test_a_shot_of_a_team_that_is_not_named_has_no_side():
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    shots = [each["play"] for each in raw["commentary"] if (kind_of(each) or "").startswith("shot")]
    shots[0]["team"], shots[1]["team"] = None, {}
    del shots[2]["team"], shots[2]["clock"]
    found = refit.shots_of(raw)
    assert [side for side, *_ in found][:3] == [None, None, None] and found[2][5] is None


@pytest.fixture
def season(tmp_path, monkeypatch):
    """Two finished matches, of which the season file has the first. The value is the feed: change it or fetch."""
    raw = json.loads((FIXTURES / "summary_post.json").read_text())
    feed = {"401878735": raw, "2": raw}
    day = date(2026, 12, 27)
    board = [
        SimpleNamespace(event_id=event, home_id=home, away_id="359", status=espn.FULL_TIME, home_goals=1, away_goals=1)
        for event, home in (("401878735", "384"), ("2", "1"))
    ]
    rows = [SimpleNamespace(home="384", away="359", date=day, home_xg=0.5, away_xg=1.1)]
    files = {"eng.1": rows}

    def read(source, url, parse, *, cache=False):
        found = feed[url.rpartition("=")[2]]
        if isinstance(found, GolazoError):
            raise found
        return parse(found)

    monkeypatch.setattr(refit.history, "load_season", lambda league, season, current: files.get(league, []))
    monkeypatch.setattr(refit.espn, "scoreboard", lambda league, day, cache: board)
    monkeypatch.setattr(refit.espn, "read", read)
    monkeypatch.setattr(refit, "SHOTS", tmp_path / "shots")
    return feed


def test_a_season_is_fetched_with_the_files_xg_beside_the_shots(season, capsys):
    refit.fetch(2026)
    found = refit.load(refit.SHOTS)
    assert [(match.league, match.xg, len(match.shots)) for match in found] == [
        ("eng.1", None, 15),
        ("eng.1", (0.5, 1.1), 15),
    ]
    assert [(match.home, match.away, match.score) for match in found] == [("1", "359", (1, 1)), ("384", "359", (1, 1))]
    assert "2 matches, and the season files have 1" in capsys.readouterr().out


@pytest.mark.parametrize("pair", [(1.2, None), (None, 1.2)])
def test_xg_for_one_side_only_is_not_taken_from_the_season_file(season, monkeypatch, pair):
    day = date(2026, 12, 27)
    rows = [SimpleNamespace(home=home, away="359", date=day, home_xg=pair[0], away_xg=pair[1]) for home in ("384", "1")]
    files = {"eng.1": rows}
    monkeypatch.setattr(refit.history, "load_season", lambda league, season, current: files.get(league, []))
    refit.SHOTS.mkdir()
    refit.save(refit.SHOTS, 2026, [line([], event="401878735", day="2026-12-27", xg=[0.3, 0.2])])
    refit.fetch(2026)
    kept = refit._lines(refit.SHOTS / "2026.jsonl.gz")
    assert (kept["401878735"]["xg"], kept["2"]["xg"]) == ([0.3, 0.2], None)


def test_a_score_the_feed_does_not_give_is_not_written(season, monkeypatch):
    board = refit.espn.scoreboard("eng.1", date(2026, 12, 27), cache=False)
    board[0].away_goals = None
    refit.fetch(2026)
    assert [match.score for match in refit.load(refit.SHOTS)] == [(1, 1), None]


def test_a_match_that_cannot_be_read_does_not_lose_the_others(season):
    season["2"] = GolazoError("ESPN summary 2: no answer")
    with pytest.raises(GolazoError, match="1 matches could not be read.*run the same command again.*summary 2"):
        refit.fetch(2026)
    assert len(refit.load(refit.SHOTS)) == 1
    # The second time only the one that is missing is asked for.
    season["2"] = season.pop("401878735")
    refit.fetch(2026)
    assert len(refit.load(refit.SHOTS)) == 2


def test_a_later_fetch_keeps_the_xg_it_had_and_asks_again_for_a_match_with_no_shots(season):
    kept = [line([], event="2", day="2026-12-27", xg=[1.1, 0.4]), line([[0, "goal", 90, 50, 0]], event="401878735")]
    refit.SHOTS.mkdir()
    refit.save(refit.SHOTS, 2026, kept)
    refit.fetch(2026)
    # The season file has no row for event 2. For the other one it has, and the shots are not read again.
    found = refit.load(refit.SHOTS)
    assert {len(match.shots): match.xg for match in found} == {15: (1.1, 0.4), 1: (0.5, 1.1)}
    # A match whose shots were kept gains its clubs and score all the same.
    assert [(match.home, match.score) for match in found] == [("1", (1, 1)), ("384", (1, 1))]


def test_the_constants_that_ship_come_from_the_shots_that_are_kept():
    """After a season is fetched this fails until the new constants are in golazo/shotxg.py."""
    matches = refit.load(refit.SHOTS)
    found = refit.rows(matches, matches[-1].day + 1, refit.HALF_LIFE)
    assert tuple(round(value, 4) for value in refit.fit(found, shotxg.CONSTANTS)) == shotxg.CONSTANTS


def test_the_kept_seasons_say_which_side_took_every_shot_and_when():
    no_side, no_minute, no_club, events = [], [], [], []
    for year in range(2018, 2026):
        pairs = []
        for event, found in refit._lines(refit.SHOTS / f"{year}.jsonl.gz").items():
            events.append(event)
            pairs.append((found.get("home"), found.get("away")))
            no_side += [event] if any(shot[0] is None for shot in found["shots"]) else []
            no_minute += [event] if any(len(shot) < 6 for shot in found["shots"]) else []
            no_club += [event] if not all(found.get(key) for key in ("home", "away", "ft")) else []
        assert len(set(pairs)) == len(pairs), year
    # The one match that was stored and could not be fetched again.
    assert no_side == no_minute == no_club == ["746714"]
    # A match in two seasons' files, or a play-off beside the league match of the same clubs, would take its place.
    assert len(set(events)) == len(events)

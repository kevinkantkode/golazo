import pytest

from golazo import shotxg

SPOT = (88.5, 50.0)


@pytest.mark.parametrize(
    "x, y, header, value",
    [
        (88.5, 50, False, 0.193),
        (88.5, 50, True, 0.031),
        (94.2, 50, False, 0.408),
        (94.2, 50, True, 0.200),
        (83.0, 50, False, 0.101),
        (90.0, 30, False, 0.069),
        (90.0, 70, False, 0.069),
        (97.0, 36, False, 0.070),
    ],
)
def test_the_values_of_the_design(x, y, header, value):
    assert shotxg.shot_value(x, y, header=header) == pytest.approx(value, abs=0.0005)


def test_a_shot_on_the_goal_line_is_still_a_chance():
    assert shotxg.shot_value(100, 50) == pytest.approx(0.849, abs=0.0005)
    assert shotxg.shot_value(100, 20) == pytest.approx(0.025, abs=0.0005)
    assert 0 < shotxg.shot_value(0, 0, header=True) < 0.001


@pytest.mark.parametrize("header", [False, True])
def test_a_shot_from_nearer_the_goal_is_worth_more(header):
    # Up to a metre out. Nearer than that the value dips, and almost no shot is taken there.
    values = [shotxg.shot_value(x, 50, header=header) for x in range(40, 100)]
    assert values == sorted(values)
    assert all(shotxg.shot_value(x, 50, header=True) < shotxg.shot_value(x, 50) for x in range(40, 100))


def test_a_long_shot_with_the_foot_is_worth_what_long_shots_are():
    assert shotxg.shot_value(74, 50) > shotxg.LONG_SHOT == 0.025
    assert {shotxg.shot_value(x, 50) for x in (0, 35, 50, 65, 72)} == {shotxg.LONG_SHOT}
    assert shotxg.shot_value(72, 50, header=True) < 0.001


@pytest.mark.parametrize(
    "kind, x, y",
    [
        ("penalty---scored", 88.5, 50.0),
        ("penalty---saved", None, None),
        ("penalty---missed", 10.0, 10.0),
        ("penalty---hit-woodwork", None, 50.0),
    ],
)
def test_a_penalty_is_worth_the_same_wherever_the_feed_puts_it(kind, x, y):
    assert shotxg.play_value(kind, x, y, "") == shotxg.PENALTY == 0.78


@pytest.mark.parametrize("x, y", [(None, 50.0), (88.5, None), (None, None)])
def test_a_shot_with_no_position_has_no_value(x, y):
    assert shotxg.play_value("shot-blocked", x, y, "") is None


@pytest.mark.parametrize(
    "text, value",
    [
        ("Attempt missed. A (Home) header from the centre of the box misses to the left.", 0.031),
        ("Attempt saved. A (Home) Header from the centre of the box is saved.", 0.031),
        ("Attempt saved. A (Home) right footed shot is saved. Assisted by B with a headed pass.", 0.193),
        ("", 0.193),
    ],
)
def test_a_header_is_told_by_the_word_in_the_text(text, value):
    assert shotxg.play_value("shot-off-target", *SPOT, text) == pytest.approx(value, abs=0.0005)

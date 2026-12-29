import pytest

from golazo import shotxg

SPOT = (88.5, 50.0)


@pytest.mark.parametrize(
    "x, y, header, value",
    [
        (88.5, 50, False, 0.148), (88.5, 50, True, 0.043), (94.2, 50, False, 0.375), (83.0, 50, False, 0.076),
        (90.0, 30, False, 0.066), (90.0, 70, False, 0.066), (97.0, 36, False, 0.110),
    ],
)
def test_the_values_of_the_design(x, y, header, value):
    assert shotxg.shot_value(x, y, header=header) == pytest.approx(value, abs=0.0005)


def test_a_shot_on_the_goal_line_is_still_a_chance():
    assert shotxg.shot_value(100, 50) == pytest.approx(0.959, abs=0.0005)
    assert shotxg.shot_value(100, 20) == pytest.approx(0.035, abs=0.0005)
    assert 0 < shotxg.shot_value(0, 0) < 0.001


def test_a_shot_from_nearer_the_goal_is_worth_more():
    assert shotxg.shot_value(94.2, 50) > shotxg.shot_value(88.5, 50) > shotxg.shot_value(83.0, 50)


@pytest.mark.parametrize("kind, x, y", [("penalty---scored", 88.5, 50.0), ("penalty---saved", None, None),
                                        ("penalty---missed", 10.0, 10.0), ("penalty---hit-woodwork", None, 50.0)])
def test_a_penalty_is_worth_the_same_wherever_the_feed_puts_it(kind, x, y):
    assert shotxg.play_value(kind, x, y, "") == shotxg.PENALTY == 0.78


@pytest.mark.parametrize("x, y", [(None, 50.0), (88.5, None), (None, None)])
def test_a_shot_with_no_position_has_no_value(x, y):
    assert shotxg.play_value("shot-blocked", x, y, "") is None


@pytest.mark.parametrize(
    "text, value",
    [
        ("Attempt missed. A (Home) header from the centre of the box misses to the left.", 0.043),
        ("Attempt saved. A (Home) Header from the centre of the box is saved.", 0.043),
        ("Attempt saved. A (Home) right footed shot is saved. Assisted by B with a headed pass.", 0.148),
        ("", 0.148),
    ],
)
def test_a_header_is_told_by_the_word_in_the_text(text, value):
    assert shotxg.play_value("shot-off-target", *SPOT, text) == pytest.approx(value, abs=0.0005)

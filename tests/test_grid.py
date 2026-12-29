import pytest

from golazo.grid import markets, score_grid

BASELINE = dict(
    home=0.2098,
    draw=0.2400,
    away=0.5502,
    home_by_2=0.072,
    home_by_1=0.138,
    away_by_1=0.247,
    away_by_2=0.303,
    over15=0.742,
    over25=0.494,
    over35=0.275,
    btts=0.501,
    fails=0.4498,
)
ADJUSTED = dict(
    home=0.224,
    draw=0.259,
    away=0.517,
    home_by_2=0.075,
    home_by_1=0.149,
    away_by_1=0.251,
    away_by_2=0.266,
    over15=0.696,
    over25=0.436,
    over35=0.226,
    btts=0.464,
    fails=0.483,
)


@pytest.mark.parametrize("rates, expected", [((0.95, 1.70), BASELINE), ((0.9025, 1.5181), ADJUSTED)])
def test_worked_example(rates, expected):
    m = markets(score_grid(*rates))
    for name, value in expected.items():
        assert getattr(m, name) == pytest.approx(value, abs=6e-4), name
    assert [score for score, _ in m.top_scores] == ["0-1", "1-1", "0-2", "1-2", "0-0"]
    assert m.most_likely == "away"


def test_grid_sums_to_one_and_markets_agree():
    for rho in (0.0, -0.1, 0.1):
        scores = score_grid(0.95, 1.70, rho)
        assert sum(scores.values()) == pytest.approx(1.0)
        m = markets(scores)
        assert m.home + m.draw + m.away == pytest.approx(1.0)
        assert m.home_by_2 + m.home_by_1 == pytest.approx(m.home)
        assert m.away_by_2 + m.away_by_1 == pytest.approx(m.away)
        assert m.fails == pytest.approx(1 - max(m.home, m.draw, m.away))


def test_low_score_correction_moves_weight_to_draws():
    plain, corrected = score_grid(0.95, 1.70), score_grid(0.95, 1.70, -0.1)
    assert corrected[(0, 0)] == pytest.approx(0.0821, abs=1e-4)
    assert corrected[(1, 1)] > plain[(1, 1)] and corrected[(1, 0)] < plain[(1, 0)]
    m = markets(corrected)
    assert (m.home, m.draw, m.away) == pytest.approx((0.1984, 0.2628, 0.5388), abs=1e-4)


def test_markets_accept_a_shifted_grid():
    shifted = {(h, a + 1): p for (h, a), p in score_grid(0.3, 0.5).items()}
    assert markets(shifted).home < markets(score_grid(0.3, 0.5)).home


def test_extreme_rates_leave_no_negative_cell():
    scores = score_grid(3.0, 2.0, 0.2)
    assert min(scores.values()) >= 0
    assert sum(scores.values()) == pytest.approx(1.0)


def test_top_scores_leaves_out_impossible_scores():
    assert markets(score_grid(0.0, 0.0)).top_scores == (("0-0", 1.0),)

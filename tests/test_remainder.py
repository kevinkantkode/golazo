import math

import pytest

from golazo import remainder
from golazo.grid import markets, score_grid

H, A = 0.9025, 1.5181
HT55 = (0.15, 0.15, 0.15, 0.55 / 3, 0.55 / 3, 0.55 / 3)
UNEVEN = (0.1, 0.2, 0.15, 0.15, 0.15, 0.25)
ROUNDS_OVER_1 = tuple(goals / 127 for goals in (17, 12, 29, 23, 27, 19))


def result(scores):
    m = markets(scores)
    return (m.home, m.draw, m.away)


@pytest.mark.parametrize("minute, expected", [(0, 1.0), (45, 0.5), (60, 1 / 3), (90, 0.0), (93, 0.0), (120, 0.0)])
def test_share_left_even(minute, expected):
    assert remainder.share_left(minute) == pytest.approx(expected)


def test_share_left_uses_the_timing():
    assert remainder.share_left(45, HT55) == pytest.approx(0.55)
    assert remainder.share_left(0, HT55) == pytest.approx(1.0)


def test_rates_left_and_red_cards():
    assert remainder.rates_left(H, A, minute=60) == pytest.approx((0.3008, 0.5060), abs=1e-4)
    assert remainder.rates_left(H, A, minute=60, reds=(0, 1)) == pytest.approx((0.3760, 0.3390), abs=1e-4)
    assert remainder.rates_left(H, A, minute=45, timing=HT55) == pytest.approx((0.4964, 0.8350), abs=1e-4)
    assert remainder.rates_left(H, A, minute=95) == (0.0, 0.0)


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        (dict(minute=60), (0.168, 0.517, 0.315)),
        (dict(minute=71, score=(0, 1)), (0.012, 0.118, 0.870)),
        (dict(minute=45, timing=HT55), (0.204, 0.385, 0.410)),
        (dict(minute=60, reds=(0, 1)), (0.237, 0.554, 0.210)),
        (dict(minute=90, score=(1, 1)), (0.0, 1.0, 0.0)),
        (dict(minute=96, score=(2, 1)), (1.0, 0.0, 0.0)),
    ],
)
def test_remainder(kwargs, expected):
    assert result(remainder.remainder(H, A, rho=0.0, **kwargs)) == pytest.approx(expected, abs=6e-4)


def test_next_goal():
    goal = remainder.next_goal(H, A, rho=0.0, minute=45, score=(0, 0), timing=HT55)
    assert goal == pytest.approx((0.274, 0.462, 0.264), abs=6e-4)
    assert remainder.next_goal(0.0, 0.0, rho=-0.1, minute=45, score=(0, 0)) == (0.0, 0.0, 1.0)


def test_pre_match_branches():
    branches = remainder.pre_match_branches(H, A, rho=0.0)
    assert [b.name for b in branches] == ["home scores first", "away scores first", "no goals", "0-0 at 60"]
    expected = [
        (0.340, 0.571, 0.251, 0.179),
        (0.571, 0.053, 0.149, 0.798),
        (0.089, 0.0, 1.0, 0.0),
        (0.199, 0.168, 0.517, 0.315),
    ]
    for branch, values in zip(branches, expected, strict=True):
        assert (branch.chance, branch.home, branch.draw, branch.away) == pytest.approx(values, abs=1e-3)
    assert sum(b.chance for b in branches[:3]) == pytest.approx(1.0)


def test_live_branches():
    branches = remainder.live_branches(H, A, rho=0.0, minute=60, score=(0, 0))
    assert [b.name for b in branches] == ["home scores next", "away scores next", "no goal in the next 15 minutes"]
    expected = [(0.206, 0.797, 0.171, 0.033), (0.347, 0.011, 0.102, 0.888), (0.668, 0.110, 0.694, 0.196)]
    for branch, values in zip(branches, expected, strict=True):
        assert (branch.chance, branch.home, branch.draw, branch.away) == pytest.approx(values, abs=1e-3)


def test_live_branches_at_the_end():
    branches = remainder.live_branches(H, A, rho=-0.1, minute=90, score=(1, 1))
    assert branches[0].chance == 0.0 and branches[2].chance == 1.0
    assert (branches[2].home, branches[2].draw, branches[2].away) == (0.0, 1.0, 0.0)


@pytest.mark.parametrize(
    "minute, expected",
    [(3, 0.98), (15, 0.9), (18, 0.86), (33, 0.67), (45, 0.55), (48, 0.52), (63, 0.37), (78, 0.2)],
)
def test_share_left_inside_each_band(minute, expected):
    assert remainder.share_left(minute, UNEVEN) == pytest.approx(expected)


@pytest.mark.parametrize("timing", [remainder.EVEN_TIMING, UNEVEN, ROUNDS_OVER_1, (0.0, 0.3, 0.0, 0.3, 0.4, 0.0)])
def test_share_left_only_falls_from_1_to_0(timing):
    shares = [remainder.share_left(minute, timing) for minute in range(100)]
    assert shares[0] == pytest.approx(1.0) and shares[0] <= 1.0
    assert shares == sorted(shares, reverse=True)
    assert shares[90:] == [0.0] * 10


def test_a_red_card_cuts_its_own_side_and_lifts_the_other():
    assert remainder.rates_left(1.0, 1.0, minute=0, reds=(1, 0)) == pytest.approx((0.67, 1.25))
    assert remainder.rates_left(1.0, 1.0, minute=0, reds=(2, 1)) == pytest.approx((0.67**2 * 1.25, 0.67 * 1.25**2))


@pytest.mark.parametrize("minute", [90, 96])
def test_nothing_is_left_after_90(minute):
    scores = remainder.remainder(H, A, rho=-0.1, minute=minute, score=(2, 1), reds=(1, 0))
    assert {score: p for score, p in scores.items() if p} == {(2, 1): 1.0}
    branches = remainder.live_branches(H, A, rho=-0.1, minute=minute, score=(2, 1), reds=(1, 0))
    assert [b.chance for b in branches] == [0.0, 0.0, 1.0]
    assert (branches[2].home, branches[2].draw, branches[2].away) == (1.0, 0.0, 0.0)


def recombined(home, away, none, score):
    """The result from the two next-goal branches and the chance of no further goal at this score."""
    return tuple(
        home.chance * given_home + away.chance * given_away + none * now
        for given_home, given_away, now in zip(
            (home.home, home.draw, home.away),
            (away.home, away.draw, away.away),
            result({score: 1.0}),
            strict=True,
        )
    )


@pytest.mark.parametrize("rates", [(H, A), (0.7705, 1.5827), (3.2, 0.4)])
@pytest.mark.parametrize("rho", [-0.14, -0.1, 0.0, 0.05])
def test_the_pre_match_branches_recombine_to_the_headline(rates, rho):
    home, away, none, _ = remainder.pre_match_branches(*rates, rho=rho, timing=UNEVEN)
    assert home.chance + away.chance + none.chance == pytest.approx(1.0, abs=1e-12)
    headline = result(score_grid(*rates, rho))
    assert recombined(home, away, none.chance, (0, 0)) == pytest.approx(headline, abs=1e-9)


@pytest.mark.parametrize("score, reds", [((0, 0), (0, 0)), ((1, 1), (0, 1)), ((1, 0), (1, 0)), ((0, 2), (2, 1))])
@pytest.mark.parametrize("minute", [0, 7, 45, 60, 75, 80, 89, 90])
@pytest.mark.parametrize("rho", [-0.14, 0.0])
def test_the_live_branches_recombine_to_the_headline(rho, minute, score, reds):
    state = dict(rho=rho, minute=minute, score=score, reds=reds, timing=UNEVEN)
    home, away, later = remainder.live_branches(H, A, **state)
    chances = remainder.next_goal(H, A, **state)
    assert (home.chance, away.chance) == chances[:2]
    assert sum(chances) == pytest.approx(1.0, abs=1e-12)
    for branch in (home, away, later):
        assert branch.home + branch.draw + branch.away == pytest.approx(1.0 if branch.chance else 0.0)
    headline = result(remainder.remainder(H, A, **state))
    assert recombined(home, away, chances[2], score) == pytest.approx(headline, abs=1e-9)


def test_with_no_rate_there_is_no_further_goal():
    home, away, none, at_60 = remainder.pre_match_branches(0.0, 0.0, rho=-0.1)
    assert (home.chance, away.chance, none.chance, at_60.chance) == (0.0, 0.0, 1.0, 1.0)
    home, away, later = remainder.live_branches(0.0, 0.0, rho=-0.1, minute=30, score=(1, 0))
    assert (home.chance, away.chance, later.chance) == (0.0, 0.0, 1.0)
    # Floats, or the table would show 0 in a column of 0.0.
    assert [str(p) for p in (home.home, home.draw, home.away)] == ["0.0"] * 3


def test_given_the_next_goal_its_side_has_added_one():
    grid = score_grid(H, A, -0.1)
    for side, chance_of in enumerate((remainder._home_next, remainder._away_next)):
        _, after = remainder._given(grid, chance_of)
        assert math.fsum(after.values()) == pytest.approx(1.0)
        assert {p for goals, p in after.items() if goals[side] == 0} == {0.0}
        assert all(p > 0 for goals, p in after.items() if goals[side] > 0)


def conditioned(rates, rho, minute, score):
    """The pre-match grid given this score at this minute, by Bayes: of the goals a side ends with,
    each came by now with the chance of the scoring already played."""
    played = 1 - remainder.share_left(minute, UNEVEN)

    def so_far(final, now):
        return math.comb(final, now) * played**now * (1 - played) ** (final - now)

    joint = {
        (h, a): p * so_far(h, score[0]) * so_far(a, score[1])
        for (h, a), p in score_grid(*rates, rho).items()
        if h >= score[0] and a >= score[1]
    }
    return {final: p / sum(joint.values()) for final, p in joint.items()}


@pytest.mark.parametrize("rates", [(H, A), (0.7705, 1.5827)])
@pytest.mark.parametrize("rho", [-0.14, 0.0, 0.1])
@pytest.mark.parametrize("score", [(0, 0), (1, 0), (0, 1), (1, 1), (2, 1)])
@pytest.mark.parametrize("minute", [7, 45, 60, 75, 89])
def test_the_remainder_is_the_pre_match_grid_given_the_state(rates, rho, score, minute):
    scores = remainder.remainder(*rates, rho=rho, minute=minute, score=score, timing=UNEVEN)
    # The one grid stops at ten goals in the match, the other at ten more.
    for final, p in conditioned(rates, rho, minute, score).items():
        assert scores[final] == pytest.approx(p, abs=1e-6)


@pytest.mark.parametrize("rho", [-0.14, 0.0, 0.1])
def test_at_kickoff_the_remainder_is_the_pre_match_grid(rho):
    assert remainder.remainder(H, A, rho=rho, minute=0) == pytest.approx(score_grid(H, A, rho), abs=1e-12)


@pytest.mark.parametrize("rho", [-0.14, 0.0, 0.1])
def test_0_0_at_60_is_what_a_live_run_prices_then(rho):
    at_60 = remainder.pre_match_branches(H, A, rho=rho, timing=UNEVEN)[3]
    live = result(remainder.remainder(H, A, rho=rho, minute=60, timing=UNEVEN))
    assert (at_60.home, at_60.draw, at_60.away) == pytest.approx(live, abs=1e-12)


def test_0_0_at_60_goes_by_the_leagues_timing():
    at_60 = remainder.pre_match_branches(H, A, rho=0.0, timing=UNEVEN)[3]
    assert at_60.chance == pytest.approx(math.exp(-(H + A) * (1 - remainder.share_left(60, UNEVEN))), abs=1e-6)


def test_a_red_card_leaves_the_correction_at_the_full_match_rates():
    state = dict(minute=60, reds=(0, 1), timing=UNEVEN)
    left = remainder.rates_left(H, A, **state)
    scores, plain = remainder.remainder(H, A, rho=-0.1, **state), score_grid(*left)
    assert scores[0, 0] / scores[2, 2] == pytest.approx(plain[0, 0] / plain[2, 2] * (1 + 0.1 * H * A))


def test_a_score_the_correction_rules_out_is_still_priced_at_the_end():
    # Here the correction on 0-0 is 1 - 3 x 2 x 0.2, below zero, and 0-0 is the only score left.
    scores = remainder.remainder(3.0, 2.0, rho=0.2, minute=90)
    assert {score: p for score, p in scores.items() if p} == {(0, 0): 1.0}


# A goalless spell leaves what the remainder gives from its end.
@pytest.mark.parametrize("rho", [-0.14, 0.0])
@pytest.mark.parametrize("minute, end", [(0, 15), (45, 60), (70, 85), (80, 95)])
def test_no_goal_in_the_next_15_minutes(minute, end, rho):
    state = dict(reds=(0, 1), timing=UNEVEN)
    branch = remainder.live_branches(H, A, rho=rho, minute=minute, score=(1, 0), **state)[2]
    later = result(remainder.remainder(H, A, rho=rho, minute=end, score=(1, 0), **state))
    assert (branch.home, branch.draw, branch.away) == pytest.approx(later, abs=1e-6)
    if not rho:
        # Independent scoring: the chance of a quiet spell is the exponential of the scoring in it.
        now, then = (sum(remainder.rates_left(H, A, minute=m, **state)) for m in (minute, end))
        assert branch.chance == pytest.approx(math.exp(then - now), abs=1e-6)


def test_the_low_score_correction_reaches_0_0_at_60():
    plain, corrected = (remainder.pre_match_branches(H, A, rho=rho) for rho in (0.0, -0.1))
    # A negative rho makes 0-0 and 1-1 likelier.
    assert corrected[2].chance == score_grid(H, A, -0.1)[0, 0] > plain[2].chance
    assert corrected[3].chance > plain[3].chance and corrected[3].draw > plain[3].draw


def test_every_pricing_function_needs_the_correction():
    state = dict(minute=60, score=(0, 0))
    for price in (remainder.remainder, remainder.live_branches, remainder.next_goal):
        with pytest.raises(TypeError, match="'rho'"):
            price(H, A, **state)
    with pytest.raises(TypeError, match="'rho'"):
        remainder.pre_match_branches(H, A)

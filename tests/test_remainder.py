import pytest

from golazo import remainder
from golazo.grid import markets

H, A = 0.9025, 1.5181
HT55 = (0.15, 0.15, 0.15, 0.55 / 3, 0.55 / 3, 0.55 / 3)
UNEVEN = (0.1, 0.2, 0.15, 0.15, 0.15, 0.25)
ROUNDS_OVER_1 = tuple(goals / 127 for goals in (17, 12, 29, 23, 27, 19))


def result(scores):
    m = markets(scores)
    return (m.home, m.draw, m.away)


@pytest.mark.parametrize(
    "minute, expected", [(0, 1.0), (45, 0.5), (60, 1 / 3), (90, 0.0), (93, 0.0), (120, 0.0)]
)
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
    assert result(remainder.remainder(H, A, **kwargs)) == pytest.approx(expected, abs=6e-4)


def test_next_goal():
    left = remainder.rates_left(H, A, minute=45, timing=HT55)
    assert remainder.next_goal(*left) == pytest.approx((0.274, 0.462, 0.264), abs=6e-4)
    assert remainder.next_goal(0.0, 0.0) == (0.0, 0.0, 1.0)


def test_pre_match_branches():
    branches = remainder.pre_match_branches(H, A)
    assert [b.name for b in branches] == ["home scores first", "away scores first", "no goals", "0-0 at 60"]
    expected = [(0.340, 0.573, 0.250, 0.177), (0.571, 0.053, 0.149, 0.799),
                (0.089, 0.0, 1.0, 0.0), (0.199, 0.168, 0.517, 0.315)]
    for branch, values in zip(branches, expected, strict=True):
        assert (branch.chance, branch.home, branch.draw, branch.away) == pytest.approx(values, abs=1e-3)
    assert sum(b.chance for b in branches[:3]) == pytest.approx(1.0)


def test_live_branches():
    branches = remainder.live_branches(H, A, minute=60, score=(0, 0))
    assert [b.name for b in branches] == ["home scores next", "away scores next", "no goal in the next 15 minutes"]
    expected = [(0.206, 0.801, 0.167, 0.031), (0.347, 0.010, 0.099, 0.890), (0.668, 0.110, 0.694, 0.196)]
    for branch, values in zip(branches, expected, strict=True):
        assert (branch.chance, branch.home, branch.draw, branch.away) == pytest.approx(values, abs=1e-3)


def test_live_branches_at_the_end():
    branches = remainder.live_branches(H, A, minute=90, score=(1, 1))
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
    scores = remainder.remainder(H, A, minute=minute, score=(2, 1), reds=(1, 0))
    assert {score: p for score, p in scores.items() if p} == {(2, 1): 1.0}
    branches = remainder.live_branches(H, A, minute=minute, score=(2, 1), reds=(1, 0))
    assert [b.chance for b in branches] == [0.0, 0.0, 1.0]
    assert (branches[2].home, branches[2].draw, branches[2].away) == (1.0, 0.0, 0.0)


@pytest.mark.parametrize("score, reds", [((1, 1), (0, 1)), ((1, 0), (1, 0))])
@pytest.mark.parametrize("minute", [0, 7, 45, 60, 75, 80, 89])
def test_branches_agree_with_next_goal_and_the_remainder(minute, score, reds):
    state = dict(minute=minute, reds=reds, timing=UNEVEN)
    left = remainder.rates_left(H, A, **state)
    home, away, later = remainder.live_branches(H, A, score=score, **state)
    none = remainder.next_goal(*left)[2]
    assert (home.chance, away.chance, none) == pytest.approx(remainder.next_goal(*left))
    assert home.chance + away.chance + none == pytest.approx(1.0)
    for branch in (home, away, later):
        assert branch.home + branch.draw + branch.away == pytest.approx(1.0)
    whole = [
        home.chance * given_home + away.chance * given_away + none * now
        for given_home, given_away, now in zip(
            (home.home, home.draw, home.away),
            (away.home, away.draw, away.away),
            result({score: 1.0}),
            strict=True,
        )
    ]
    # A goal is placed at the end of its minute, which leaves too little time after it. The widest gap
    # measured is 0.0046, on the draw at minute 75, 1-0 up with a home player sent off.
    assert whole == pytest.approx(result(remainder.remainder(H, A, score=score, **state)), abs=0.005)

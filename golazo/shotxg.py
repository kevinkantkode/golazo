"""shot xG: the value of one shot from where it was taken. golazo's own figure, not the season file's xG."""

import math

# ponytail: a logistic fit on 2026-12-29, on the 4,411 shots that were not penalties in the 160 Premier
# League matches of 2026/27 in the season file, of which 406 were goals. It knows nothing of defenders, the
# goalkeeper or the kind of chance, rests on one league and half a season, and values a direct free kick as
# open play: the feed writes `direct free kick` only on a miss, so the words are not read. Upgrade: refit
# on all five leagues, and back-test whether a half-time figure improves the price of the second half.
INTERCEPT, PER_METRE, PER_RADIAN, HEADER = -1.6909, -0.0800, 1.5389, -1.3407
# The frame the constants were fitted in, and the only one they hold in. The feed's scale is not even, so
# metres is a fitted measure: the feed's penalty spot is at x 88.5, which is 12.1 here.
PITCH_LENGTH, PITCH_WIDTH, GOAL_WIDTH = 105.0, 68.0, 7.32
# ponytail: the usual published conversion rate, the same for every taker and league. Upgrade: count it from
# the penalties in the feed's commentary, which has the scored and the unscored ones.
PENALTY = 0.78


def shot_value(x: float, y: float, *, header: bool = False) -> float:
    """The value of a shot that is not a penalty. x and y are the feed's, each from 0 to 100."""
    along = (100 - x) / 100 * PITCH_LENGTH
    across = (y - 50) / 100 * PITCH_WIDTH
    metres = math.hypot(along, across)
    # along is never negative, so the angle between the posts comes out from 0 to pi.
    angle = math.atan2(GOAL_WIDTH * along, along**2 + across**2 - (GOAL_WIDTH / 2) ** 2)
    z = INTERCEPT + PER_METRE * metres + PER_RADIAN * angle + HEADER * header
    return 1 / (1 + math.exp(-z))


def play_value(kind: str, x: float | None, y: float | None, text: str) -> float | None:
    """The value of one of the feed's plays, or None when a shot has no position."""
    if kind.startswith("penalty"):
        return PENALTY
    if x is None or y is None:
        return None
    return shot_value(x, y, header="header" in text.lower())

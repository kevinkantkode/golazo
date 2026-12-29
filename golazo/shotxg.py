"""shot xG: the value of one shot from where it was taken. golazo's own figure, not the season file's xG."""

import math
from collections.abc import Sequence

# ponytail: one logistic fit for the five leagues, on the 102,292 shots with a position that were not penalties,
# 10,718 of them goals, of the present season and the two before it: 2024/25 to 2026-12-21. A shot's weight halves
# with every 180 days of age, because what a shot is worth moves from season to season. It knows nothing of
# defenders, the goalkeeper or the kind of chance, and values a direct free kick as open play: the feed writes
# `direct free kick` only on a miss, so the words are not read. Upgrade: refit it once a season with
# scripts/fit_shot_xg.py. docs/shot-xg.md says how, and how this form was chosen.
# The weight of each of `inputs`, in their order.
CONSTANTS = (-8.6119, -0.2195, 3.2898, 3.0705, 1.7725, -0.2570, -1.1292)
# ponytail: a level for every long shot. Of the 4,732 with the foot from 30 metres or more, 2.6% were scored, and
# the fit falls to nothing out there. Upgrade: check it again with each refit.
LONG_SHOT = 0.025
# The frame the constants were fitted in, and the only one they hold in. The feed's scale is not even, so
# metres is a fitted measure: the feed's penalty spot is at x 88.5, which is 12.1 here.
PITCH_LENGTH, PITCH_WIDTH, GOAL_WIDTH = 105.0, 68.0, 7.32
# ponytail: the usual published rate, the same for every taker and league. Of the 1,297 in the same seasons 77.0%
# were scored, which is within what chance allows. Upgrade: count it again with each refit.
PENALTY = 0.78


def inputs(x: float, y: float, *, header: bool) -> tuple[float, ...]:
    """What the fit reads of a shot. x and y are the feed's, each from 0 to 100."""
    along = (100 - x) / 100 * PITCH_LENGTH
    across = (y - 50) / 100 * PITCH_WIDTH
    metres = math.hypot(along, across)
    # along is never negative, so the angle between the posts comes out from 0 to pi.
    angle = math.atan2(GOAL_WIDTH * along, along**2 + across**2 - (GOAL_WIDTH / 2) ** 2)
    # A header fades with distance much faster than a shot with the foot.
    return 1.0, metres, angle, math.log(metres + 1), float(header), header * metres, header * angle


def shot_value(x: float, y: float, *, header: bool = False, constants: Sequence[float] = CONSTANTS) -> float:
    """The value of a shot that is not a penalty. A refit scores its own constants with it."""
    z = sum(weight * value for weight, value in zip(constants, inputs(x, y, header=header), strict=True))
    value = 1 / (1 + math.exp(-z))
    return value if header else max(value, LONG_SHOT)


def play_value(kind: str, x: float | None, y: float | None, text: str) -> float | None:
    """The value of one of the feed's plays, or None when a shot has no position."""
    if kind.startswith("penalty"):
        return PENALTY
    if x is None or y is None:
        return None
    return shot_value(x, y, header="header" in text.lower())

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial

from golazo.data.espn import band
from golazo.grid import markets, score_grid

# ponytail: goals spread evenly, which understates the second half. Upgrade: pass the league's
# weights from baseline.json.
EVEN_TIMING = (1 / 6,) * 6
# ponytail: published averages used as constants, though the effect varies with minute and score.
# Upgrade: fit them from the red cards in the season files.
RED_OWN = 0.67
RED_OPP = 1.25


@dataclass(frozen=True)
class Branch:
    """chance is the branch's own; home, draw and away are the results given that it happens."""

    name: str
    chance: float
    home: float
    draw: float
    away: float


# ponytail: added time is folded into minutes 45 and 90, which understates late scoring a little: at
# 90 the score is final however long is still to play. Upgrade: model added time.
def share_left(minute: int, timing: Sequence[float] = EVEN_TIMING) -> float:
    # Weights that are shares of a count can add up to a rounding error over 1.
    return min(1.0, math.fsum(timing[band(m)] / 15 for m in range(minute + 1, 91)))


# ponytail: the rates do not change with the score, though a side that trails attacks more.
# Upgrade: a factor for the game state, fitted from the league's goal times.
def rates_left(
    home_rate: float,
    away_rate: float,
    *,
    minute: int,
    reds: tuple[int, int] = (0, 0),
    timing: Sequence[float] = EVEN_TIMING,
    red_own: float = RED_OWN,
    red_opp: float = RED_OPP,
) -> tuple[float, float]:
    share = share_left(minute, timing)
    home_reds, away_reds = reds
    return (
        home_rate * share * red_own**home_reds * red_opp**away_reds,
        away_rate * share * red_own**away_reds * red_opp**home_reds,
    )


# ponytail: plain Poisson, without the low-score correction, so slightly low on draws late in
# level matches. Upgrade: carry the correction into the remainder.
def remainder(
    home_rate: float,
    away_rate: float,
    *,
    minute: int,
    score: tuple[int, int] = (0, 0),
    reds: tuple[int, int] = (0, 0),
    timing: Sequence[float] = EVEN_TIMING,
    red_own: float = RED_OWN,
    red_opp: float = RED_OPP,
) -> dict[tuple[int, int], float]:
    left = rates_left(
        home_rate, away_rate, minute=minute, reds=reds, timing=timing, red_own=red_own, red_opp=red_opp
    )
    return {(score[0] + h, score[1] + a): p for (h, a), p in score_grid(*left).items()}


def next_goal(home_left: float, away_left: float) -> tuple[float, float, float]:
    total = home_left + away_left
    if total == 0:
        return (0.0, 0.0, 1.0)
    none = math.exp(-total)
    return (home_left / total * (1 - none), away_left / total * (1 - none), none)


def pre_match_branches(
    home_rate: float, away_rate: float, *, timing: Sequence[float] = EVEN_TIMING
) -> tuple[Branch, ...]:
    left = partial(rates_left, home_rate, away_rate, timing=timing)
    final = partial(remainder, home_rate, away_rate, timing=timing)
    return (
        _side_scores("home scores first", 0, 0, (0, 0), left, final),
        _side_scores("away scores first", 1, 0, (0, 0), left, final),
        Branch("no goals", next_goal(home_rate, away_rate)[2], 0.0, 1.0, 0.0),
        _branch("0-0 at 60", _no_goal(left, 0, 60), final(minute=60)),
    )


def live_branches(
    home_rate: float,
    away_rate: float,
    *,
    minute: int,
    score: tuple[int, int],
    reds: tuple[int, int] = (0, 0),
    timing: Sequence[float] = EVEN_TIMING,
    red_own: float = RED_OWN,
    red_opp: float = RED_OPP,
) -> tuple[Branch, ...]:
    left = partial(
        rates_left, home_rate, away_rate, reds=reds, timing=timing, red_own=red_own, red_opp=red_opp
    )
    final = partial(
        remainder, home_rate, away_rate, reds=reds, timing=timing, red_own=red_own, red_opp=red_opp
    )
    return (
        _side_scores("home scores next", 0, minute, score, left, final),
        _side_scores("away scores next", 1, minute, score, left, final),
        _branch(
            "no goal in the next 15 minutes",
            _no_goal(left, minute, minute + 15),
            final(minute=minute + 15, score=score),
        ),
    )


def _side_scores(
    name: str,
    side: int,
    start: int,
    score: tuple[int, int],
    left: Callable[..., tuple[float, float]],
    final: Callable[..., dict[tuple[int, int], float]],
) -> Branch:
    """The next goal is this side's (0 home, 1 away), summed over each minute it could come in."""
    home_goals, away_goals = score
    with_goal = (home_goals + 1, away_goals) if side == 0 else (home_goals, away_goals + 1)
    chance = home = draw = away = 0.0
    for t in range(start, 90):
        before, after = left(minute=t), left(minute=t + 1)
        in_this_minute = next_goal(before[0] - after[0], before[1] - after[1])[side]
        p = _no_goal(left, start, t) * in_this_minute
        given = markets(final(minute=t + 1, score=with_goal))
        chance += p
        home += p * given.home
        draw += p * given.draw
        away += p * given.away
    if chance == 0:
        return Branch(name, 0.0, 0.0, 0.0, 0.0)
    return Branch(name, chance, home / chance, draw / chance, away / chance)


def _no_goal(left: Callable[..., tuple[float, float]], start: int, end: int) -> float:
    return math.exp(sum(left(minute=end)) - sum(left(minute=start)))


def _branch(name: str, chance: float, scores: Mapping[tuple[int, int], float]) -> Branch:
    m = markets(scores)
    return Branch(name, chance, m.home, m.draw, m.away)

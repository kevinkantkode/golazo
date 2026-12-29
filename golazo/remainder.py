import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from golazo.data.espn import band
from golazo.grid import corrected, markets, score_grid

# ponytail: goals spread evenly, which understates the second half. Upgrade: pass the league's
# weights from baseline.json.
EVEN_TIMING = (1 / 6,) * 6
# ponytail: published averages used as constants, though the effect varies with minute and score.
# Upgrade: fit them from the red cards in the season files.
RED_OWN = 0.67
RED_OPP = 1.25
# The most that baseline.json may hold of each. A sending-off never raises its own side's rate.
# ponytail: a flat bound on the other side's factor, above the constant that golazo sheet writes. With
# ten sent off on each side, one of 1.42 on the highest rates leaves score_grid no chances to scale.
# Upgrade: a bound on the rates left, where they are worked out.
MOST_RED_OWN = 1
MOST_RED_OPP = 1.4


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


# The full-match model is independent scoring, times the low-score correction on the final score.
# Given the final score, the goals each side has by now are a binomial share of its total, so the
# correction stays a factor on the final score, at the full-match rates, whatever the state.
# ponytail: exact until a sending-off changes a rate. After one the correction still takes the
# full-match rates, which no longer describe the match. Upgrade: rates that join the part before
# the card to the part after it, which needs the minute of each card.
def remainder(
    home_rate: float,
    away_rate: float,
    *,
    rho: float,
    minute: int,
    score: tuple[int, int] = (0, 0),
    reds: tuple[int, int] = (0, 0),
    timing: Sequence[float] = EVEN_TIMING,
    red_own: float = RED_OWN,
    red_opp: float = RED_OPP,
) -> dict[tuple[int, int], float]:
    """The chances of the final scores. rho has no default here or below: a price without the
    pre-match grid's own would contradict it."""
    left = rates_left(home_rate, away_rate, minute=minute, reds=reds, timing=timing, red_own=red_own, red_opp=red_opp)
    final = {(score[0] + h, score[1] + a): p for (h, a), p in score_grid(*left).items()}
    return corrected(final, home_rate, away_rate, rho)


# Read from the grid, not from the rates left: in play the low-score correction moves the goals still
# expected, though before kickoff it leaves them at the rates.
# ponytail: score_grid stops at ten goals a side, so this falls short for a strong side early in the
# match: by 0.0005 at 2.5 goals left, by 0.015 at 3.8. Upgrade: a higher MAX_GOALS.
def goals_left(final: Mapping[tuple[int, int], float], score: tuple[int, int]) -> tuple[float, float]:
    """The goals each side is still expected to score, from the chances of the final scores."""
    return (
        sum(p * (home - score[0]) for (home, _), p in final.items()),
        sum(p * (away - score[1]) for (_, away), p in final.items()),
    )


def next_goal(
    home_rate: float,
    away_rate: float,
    *,
    rho: float,
    minute: int,
    score: tuple[int, int],
    reds: tuple[int, int] = (0, 0),
    timing: Sequence[float] = EVEN_TIMING,
    red_own: float = RED_OWN,
    red_opp: float = RED_OPP,
) -> tuple[float, float, float]:
    """The chances that the next goal is the home side's, the away side's, or does not come."""
    final = remainder(
        home_rate,
        away_rate,
        rho=rho,
        minute=minute,
        score=score,
        reds=reds,
        timing=timing,
        red_own=red_own,
        red_opp=red_opp,
    )
    return (
        _given(final, _home_next, score)[0],
        _given(final, _away_next, score)[0],
        _given(final, _none_left, score)[0],
    )


def pre_match_branches(
    home_rate: float, away_rate: float, *, rho: float, timing: Sequence[float] = EVEN_TIMING
) -> tuple[Branch, ...]:
    final = score_grid(home_rate, away_rate, rho)
    return (
        _branch("home scores first", final, _home_next),
        _branch("away scores first", final, _away_next),
        _branch("no goals", final, _none_left),
        _branch("0-0 at 60", final, _none_between(0, 60, timing)),
    )


def live_branches(
    home_rate: float,
    away_rate: float,
    *,
    rho: float,
    minute: int,
    score: tuple[int, int],
    reds: tuple[int, int] = (0, 0),
    timing: Sequence[float] = EVEN_TIMING,
    red_own: float = RED_OWN,
    red_opp: float = RED_OPP,
) -> tuple[Branch, ...]:
    final = remainder(
        home_rate,
        away_rate,
        rho=rho,
        minute=minute,
        score=score,
        reds=reds,
        timing=timing,
        red_own=red_own,
        red_opp=red_opp,
    )
    quiet = _none_between(minute, minute + 15, timing)
    return (
        _branch("home scores next", final, _home_next, score),
        _branch("away scores next", final, _away_next, score),
        _branch("no goal in the next 15 minutes", final, quiet, score),
    )


# The chance of each event, given the numbers of home and away goals still to come. Both sides'
# goals follow one timing, so with independent scoring every order of them is equally likely, and
# each falls in a spell of play with the same chance. The low-score correction is fitted on final
# scores and says nothing about when goals come: that the same holds under it is an assumption.
def _home_next(home: int, away: int) -> float:
    return home / (home + away) if home else 0.0


def _away_next(home: int, away: int) -> float:
    return away / (home + away) if away else 0.0


def _none_left(home: int, away: int) -> float:
    return 0.0 if home or away else 1.0


def _none_between(start: int, end: int, timing: Sequence[float]) -> Callable[[int, int], float]:
    left = share_left(start, timing)
    after = share_left(end, timing) / left if left else 0.0
    return lambda home, away: after ** (home + away)


def _given(
    final: Mapping[tuple[int, int], float],
    chance_of: Callable[[int, int], float],
    score: tuple[int, int] = (0, 0),
) -> tuple[float, dict[tuple[int, int], float]]:
    """The chance of an event, and the final scores given that it happens. score is the one now."""
    joint = {(h, a): p * chance_of(h - score[0], a - score[1]) for (h, a), p in final.items()}
    chance = sum(joint.values())
    return chance, {end: p / chance if chance else 0.0 for end, p in joint.items()}


def _branch(
    name: str,
    final: Mapping[tuple[int, int], float],
    chance_of: Callable[[int, int], float],
    score: tuple[int, int] = (0, 0),
) -> Branch:
    chance, given = _given(final, chance_of, score)
    m = markets(given)
    return Branch(name, chance, m.home, m.draw, m.away)

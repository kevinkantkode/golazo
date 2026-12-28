import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from golazo import model

MAX_GOALS = 10


@dataclass(frozen=True)
class Markets:
    home: float
    draw: float
    away: float
    home_by_2: float
    home_by_1: float
    away_by_1: float
    away_by_2: float
    over15: float
    over25: float
    over35: float
    btts: float
    fails: float
    top_scores: tuple[tuple[str, float], ...]

    @property
    def most_likely(self) -> str:
        results = {"home": self.home, "draw": self.draw, "away": self.away}
        return max(results, key=results.__getitem__)


def score_grid(home_rate: float, away_rate: float, rho: float = 0.0) -> dict[tuple[int, int], float]:
    home_goals, away_goals = _poisson(home_rate), _poisson(away_rate)
    independent = {
        (h, a): p * q for h, p in enumerate(home_goals) for a, q in enumerate(away_goals)
    }
    return corrected(independent, home_rate, away_rate, rho)


def corrected(
    scores: Mapping[tuple[int, int], float], home_rate: float, away_rate: float, rho: float
) -> dict[tuple[int, int], float]:
    """Chances of the final scores with the low-score correction, scaled to add up to one.

    The rates are the full match's, whatever part of it the scores were built from.
    """
    # ponytail: at extreme rates the fitted rho is outside the range where the low-score correction
    # is valid, so a cell that would go negative is clamped to zero rather than modelled.
    # Upgrade: bound rho per match to the Dixon and Coles range,
    # max(-1/home_rate, -1/away_rate) <= rho <= min(1/(home_rate*away_rate), 1).
    weighted = {
        (h, a): p * max(0.0, model.tau(h, a, home_rate, away_rate, rho))
        for (h, a), p in scores.items()
    }
    # At full time a clamped score can be the only one left, and it has happened.
    if not any(weighted.values()):
        weighted = dict(scores)
    total = sum(weighted.values())
    return {score: p / total for score, p in weighted.items()}


def markets(scores: Mapping[tuple[int, int], float]) -> Markets:
    def chance(wanted: Callable[[int, int], bool]) -> float:
        return sum(p for (h, a), p in scores.items() if wanted(h, a))

    home, draw, away = chance(lambda h, a: h > a), chance(lambda h, a: h == a), chance(lambda h, a: h < a)
    possible = [(score, p) for score, p in scores.items() if p > 0]
    likeliest = sorted(possible, key=lambda item: item[1], reverse=True)[:5]
    return Markets(
        home=home,
        draw=draw,
        away=away,
        home_by_2=chance(lambda h, a: h - a >= 2),
        home_by_1=chance(lambda h, a: h - a == 1),
        away_by_1=chance(lambda h, a: a - h == 1),
        away_by_2=chance(lambda h, a: a - h >= 2),
        over15=chance(lambda h, a: h + a >= 2),
        over25=chance(lambda h, a: h + a >= 3),
        over35=chance(lambda h, a: h + a >= 4),
        btts=chance(lambda h, a: h >= 1 and a >= 1),
        fails=1 - max(home, draw, away),
        top_scores=tuple((f"{h}-{a}", p) for (h, a), p in likeliest),
    )


def _poisson(rate: float) -> list[float]:
    return [math.exp(-rate) * rate**k / math.factorial(k) for k in range(MAX_GOALS + 1)]

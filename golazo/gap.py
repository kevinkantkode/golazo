"""How far a recorded run's price is from the market's, for the owner. No worker is given what this prints."""

from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from golazo import rundir
from golazo.data import espn
from golazo.data.history import devig
from golazo.errors import GolazoError
from golazo.grid import markets, score_grid
from golazo.live import percent

# ponytail: one threshold for every league and every hour before kickoff, measured on closing odds (issue 11).
# Upgrade: one measured on prices from hours before.
WARN_FROM = 12.0


def points(market: float, ours: float) -> float:
    """From the percentages as they are printed, so that the sum in the line is right."""
    return round(abs(round(100 * market, 1) - round(100 * ours, 1)), 1)


def widest(market: Sequence[float], ours: Iterable[Sequence[float]]) -> tuple[int, float]:
    """The side, 0 for home and 2 for away, that one of our prices has furthest from the market's, and by how much."""
    gaps = [(side, points(market[side], price[side])) for price in ours for side in (0, 2)]
    return max(gaps, key=lambda gap: (gap[1], -gap[0]))


def describe(
    match: Mapping[str, Any],
    market: Sequence[float],
    baseline: Sequence[float],
    adjusted: Sequence[float] | None,
) -> str:
    ours = {"baseline": baseline} | ({"adjusted": adjusted} if adjusted else {})
    side, size = widest(market, ours.values())
    prices = ", ".join(
        f"{name} {percent(price[side])}% ({points(market[side], price[side])} points)" for name, price in ours.items()
    )
    team = match["home" if side == 0 else "away"]["name"]
    return f"GAP {'WARNING ' if size >= WARN_FROM else ''}{team}: market {percent(market[side])}%, {prices}"


def gap_line(run_dir: Path) -> str:
    match = rundir.read_match(run_dir)
    # The judge has finished once the run is recorded, so nobody who still has to rule can learn the odds here.
    if not rundir.has_file(run_dir, "record.json"):
        raise GolazoError(f"{run_dir}: record.json is missing; run golazo record first")
    found = rundir.read_baseline(run_dir, match["event_id"])
    full_match = markets(score_grid(found["rates"]["home"], found["rates"]["away"], found["rho"]))
    adjusted = rundir.read_checked(run_dir, "record.json", "record", _adjusted)["chances"]
    odds = espn.result_odds(match["league"], match["event_id"])
    if odds is None:
        return "GAP N/A: ESPN has no usable odds for this match"
    return describe(
        match,
        devig(odds),
        (full_match.home, full_match.draw, full_match.away),
        # In play the adjusted price is for the rest of the match, and the market's is from before kickoff.
        None if rundir.is_live(match["state"]) else adjusted,
    )


def _adjusted(record: Mapping[str, Any]) -> dict[str, Any]:
    chances = tuple(record["adjusted"][key] for key in ("p_home", "p_draw", "p_away"))
    if not all(map(rundir.is_chance, chances)):
        raise ValueError(f"'adjusted' must be chances from 0 to 1, not {chances}")
    return {"chances": chances}

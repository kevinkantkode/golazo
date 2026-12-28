"""Holds every ruling to a real proposal and its caps: the last gate before a price moves."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import prod
from pathlib import Path

from golazo import rundir
from golazo.errors import GolazoError
from golazo.formats import (
    CASE_FILES,
    KIND_CAPS,
    NET_CAPS,
    Case,
    Ruling,
    legal,
    parse_case,
    parse_rulings,
)


@dataclass(frozen=True)
class Applied:
    home_factor: float
    away_factor: float
    tempo_factor: float
    rulings: tuple[Ruling, ...]


def validate(
    cases: Mapping[str, Case],
    given: Sequence[Ruling],
    *,
    live: bool,
    malformed: Sequence[GolazoError] = (),
) -> Applied:
    """The factors the rulings apply, or one error that lists every violation, one per line.

    `malformed` holds the errors of the lines that are not in `given` because they did not parse.
    """
    proposals = {
        f"{file}#{proposal.index}": (brief, proposal)
        for brief, file in CASE_FILES.items()
        for proposal in cases[file].proposals
    }
    problems = [str(error) for error in malformed]
    ruled: set[str] = set()
    moves: dict[str, list[float]] = {target: [] for target in NET_CAPS}
    for ruling in given:
        ref = f"{ruling.case}#{ruling.index}"
        if ref not in proposals:
            problems.append(f"rulings.md:{ruling.line}: no such proposal {ref}")
            continue
        brief, proposal = proposals[ref]
        applies = ruling.verdict != "reject"
        faults = []
        if (ruling.target, ruling.kind) != (proposal.target, proposal.kind):
            faults.append(f"does not match the target and kind of {ref}")
        # A second ruling and a banned proposal cannot stand once the file is corrected, so they
        # stay out of the net. Any other faulty ruling can, so it counts.
        stands = applies and ref not in ruled
        if ref in ruled:
            faults.append(f"a second ruling for {ref}")
        ruled.add(ref)
        if applies and (reason := legal(proposal, brief, live=live)):
            faults.append(f"{ref} must be rejected: {reason}")
            stands = False
        if ruling.verdict == "shrink":
            if not 0 < ruling.size / proposal.size < 1:
                faults.append("shrink must be smaller than the proposal and keep its sign")
        elif ruling.size != proposal.size:
            faults.append(f"{ruling.verdict} must repeat the proposed size")
        # The proposal's kind and target, not the ruling's: when they differ the ruling has to be
        # corrected to the proposal's, and the judge gets only one correction.
        cap = KIND_CAPS[proposal.kind]
        if applies and abs(ruling.size) > cap:
            faults.append(f"over the {proposal.kind} cap of {cap:g}")
        problems += [f"rulings.md:{ruling.line}: {fault}" for fault in faults]
        if stands:
            moves[proposal.target].append(ruling.size)
    if malformed:
        # A malformed line may be the missing ruling, or part of a net move, so neither can be
        # judged. Saying so tells the judge to check both before its one correction.
        problems.append(
            "rulings.md: not checked while a line is malformed:"
            " that every proposal has a ruling, and the net caps"
        )
        raise GolazoError("\n".join(problems))
    problems += [f"rulings.md: no ruling for {ref}" for ref in proposals if ref not in ruled]
    factors = {
        target: prod((1 + size / 100 for size in sizes), start=1.0)
        for target, sizes in moves.items()
    }
    for target, factor in factors.items():
        move, cap = (factor - 1) * 100, NET_CAPS[target]
        # 1.1 - 1 is not exactly 0.1, and a move of exactly the cap is allowed.
        # Eleven digits show any excess past the tolerance, so a refused move never reads as the cap.
        if abs(move) > cap + 1e-9:
            problems.append(
                f"rulings.md: net move on {target} is {move:+.11g}%, over the cap of {cap:g}"
            )
    if problems:
        raise GolazoError("\n".join(problems))
    return Applied(factors["home_rate"], factors["away_rate"], factors["tempo"], tuple(given))


def adjusted_rates(home_rate: float, away_rate: float, applied: Applied) -> tuple[float, float]:
    return (
        home_rate * applied.home_factor * applied.tempo_factor,
        away_rate * applied.away_factor * applied.tempo_factor,
    )


def load(run_dir: Path, *, live: bool) -> Applied:
    expected = rundir.read_match(run_dir)["event_id"]
    for name in (*CASE_FILES.values(), "rulings.md"):
        if not rundir.has_file(run_dir, name):
            raise GolazoError(f"{run_dir}: {name} is missing")
    cases = {}
    for brief, file in CASE_FILES.items():
        case = parse_case(run_dir / file, live=live)
        # `price` can run without a clean `check`. The wording is check_run's.
        if case.event_id != expected:
            raise GolazoError(f"{file}:1: event id {case.event_id} is not this match ({expected})")
        if case.brief != brief:
            raise GolazoError(f"{file}:1: brief '{case.brief}' does not belong in {file}")
        cases[file] = case
    malformed: list[GolazoError] = []
    given = parse_rulings(run_dir / "rulings.md", malformed)
    return validate(cases, given, live=live, malformed=malformed)

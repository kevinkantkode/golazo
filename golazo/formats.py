"""Parsers for the files the workers write, and the check that runs over a folder of them.

The files come from language models and the pricing applies what they say, so a line that is
not exactly in its format is an error that names the file and the line, never a guess.
"""

import re
from collections.abc import Callable, Collection, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any, TypeVar

from golazo import live as live_run
from golazo import rundir
from golazo.errors import GolazoError
from golazo.grid import markets
from golazo.sheet import SECTIONS

TARGETS = ("home_rate", "away_rate", "tempo")
KIND_CAPS = {"lineup": 12.0, "tactics": 8.0, "context": 4.0, "in-play": 10.0}
NET_CAPS = {"home_rate": 20.0, "away_rate": 20.0, "tempo": 10.0}
BRIEFS = {
    "home": {("home_rate", 1), ("away_rate", -1)},
    "away": {("away_rate", 1), ("home_rate", -1)},
    "open": {("tempo", 1)},
    "tight": {("tempo", -1)},
}
CASE_FILES = {
    "home": "case-home.md",
    "away": "case-away.md",
    "open": "case-open.md",
    "tight": "case-tight.md",
}
# What `check` reads, in this order.
WORKER_FILES = (
    "notes-home.md", "notes-away.md", "match-so-far.md", *CASE_FILES.values(), "wildcard.md"
)
# The gatherer looks into each of these, and says so when it found nothing.
NOTE_TOPICS = ("availability", "selection", "manager", "player-xg")
NOTE_CATEGORIES = (*NOTE_TOPICS, "other")
CHANGE_LABELS = ("attack", "defend", "control", "like-for-like", "forced")
FRAGILE_SECTIONS = ("Baseline", *SECTIONS)
# What a proposal may cite. By name and state only: a live run's notes are in an earlier run's folder.
SOURCES = (
    *(f"sheet: {section}" for section in ("Match", *FRAGILE_SECTIONS)),
    "notes-home.md",
    "notes-away.md",
)
LIVE_SOURCES = (*SOURCES, "live.md", "match-so-far.md")

SEPARATOR = " | "
CASE_KEYWORDS = ("CASE", "PROPOSE", "KILL")
SOFAR_KEYWORDS = ("SOFAR", "CHANGE")
WILDCARD_KEYWORDS = ("WILDCARD", "FRAGILE", "ROUTE")
COUNT_WORDS = {2: "two", 3: "three", 4: "four"}


@dataclass(frozen=True)
class Proposal:
    case: str
    index: int
    line: int
    target: str
    size: float
    kind: str
    fact: str
    source: str


@dataclass(frozen=True)
class Case:
    brief: str
    event_id: str
    proposals: tuple[Proposal, ...]
    kill: str | None


@dataclass(frozen=True)
class Ruling:
    line: int
    verdict: str
    target: str
    size: float
    kind: str
    reason: str
    case: str
    index: int


@dataclass(frozen=True)
class Fact:
    category: str
    status: str
    statement: str
    source: str
    date: str


@dataclass(frozen=True)
class Notes:
    team: str
    event_id: str
    facts: tuple[Fact, ...]
    quiet: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Change:
    minute: int
    team: str
    who: str
    label: str
    note: str


@dataclass(frozen=True)
class SoFar:
    event_id: str
    minute: int
    home_goals: int
    away_goals: int
    changes: tuple[Change, ...]


@dataclass(frozen=True)
class Wildcard:
    event_id: str
    against: str
    fragile: tuple[tuple[str, str, str], ...]
    route: str


def _error(path: Path, line: int, reason: str) -> GolazoError:
    return GolazoError(f"{path.name}:{line}: {reason}")


@contextmanager
def _collect(errors: list[GolazoError]) -> Iterator[None]:
    """Set a bad line aside, so that the lines after it are still read."""
    try:
        yield
    except GolazoError as exc:
        errors.append(exc)


def read_lines(path: Path) -> list[tuple[int, str]]:
    """The non-blank lines with their numbers. Reading as text turns every line ending into \\n."""
    try:
        text = path.read_text("utf-8")
    except UnicodeDecodeError as exc:
        line = len((exc.object[: exc.start] + b".").splitlines())
        raise _error(path, line, "not UTF-8 text") from exc
    except OSError as exc:
        raise GolazoError(f"{path.name}: cannot read the file: {exc}") from exc
    numbered = ((number, line.rstrip()) for number, line in enumerate(text.split("\n"), start=1))
    return [(number, line) for number, line in numbered if line]


def _open(
    path: Path, errors: list[GolazoError], pattern: str, form: str, keywords: tuple[str, ...]
) -> tuple[int, tuple[str, ...] | None, list[tuple[int, str]]]:
    """The first line's number, its groups (None when it is bad), and the lines still to read.

    `keywords` starts with the first line's own. A first line with one of the others means the
    real one was left out, so it is still to read.
    """
    lines = read_lines(path)
    if not lines:
        raise _error(path, 1, f"the file is empty, expected '{form}'")
    number, line = lines[0]
    if found := re.fullmatch(pattern, line):
        return number, found.groups(), lines[1:]
    errors.append(_error(path, number, f"the first line must be '{form}', got {line!r}"))
    return number, None, lines if _marked(line, keywords) in keywords[1:] else lines[1:]


def _fields(path: Path, number: int, line: str, head: str, form: str) -> list[str]:
    """The groups `head` finds in the first field, then the other fields. `form` fixes their count."""
    # Two separators may share a space, and the line has lost its trailing one. Splitting on
    # SEPARATOR would leave the bar of an empty field inside its neighbour.
    fields = [field.strip() for field in re.split(r" \|(?= |$)", line)]
    want = form.count(SEPARATOR) + 1
    if len(fields) != want:
        raise _error(
            path, number,
            f"expected {COUNT_WORDS[want]} fields separated by '{SEPARATOR}', got {len(fields)}: '{form}'",
        )
    found = re.fullmatch(head, fields[0])
    if not found or not all(fields):
        raise _error(path, number, f"expected '{form}', got {line!r}")
    return [*found.groups(), *fields[1:]]


def _marked(line: str, keywords: tuple[str, ...]) -> str | None:
    """The keyword of a machine line, even one with a bullet or a heading mark, or None for prose.

    Read as prose, a near miss would be lost without a word, and a lost PROPOSE shifts the
    position every later ruling refers to. _prose catches the near misses that have a bar.
    """
    # ponytail: a proposal with neither its keyword nor a bar (`home_rate +5 context - x - y`) reads as
    # prose and is lost, because a sentence about a rate can look the same. Upgrade: refuse a line that
    # starts with a target, a signed number and a kind.
    if found := re.match(rf"[\W\d_]*({'|'.join(keywords)})(?![^\W_])", line):
        return found[1]
    # The number keeps "Proposed tempo cuts are small" and "Proposed temporary changes" prose.
    propose = rf"[\W\d_]*propos\w*[\W\d_]+({'|'.join(TARGETS)})\W+[0-9]"
    if "PROPOSE" in keywords and re.match(propose, line, re.IGNORECASE):
        return "PROPOSE"
    return None


def _prose(path: Path, number: int, line: str, keywords: tuple[str, ...]) -> None:
    """Refuse a bar in prose: the line is a machine line gone wrong, or a table."""
    if "|" in line:
        raise _error(
            path, number,
            f"a line with '|' must start with {' or '.join(keywords[1:])} in capitals;"
            f" write prose without it (no tables), got {line!r}",
        )


def _exact(path: Path, number: int, line: str, keyword: str) -> None:
    if not line.startswith(keyword):
        raise _error(
            path, number, f"a {keyword} line must start with '{keyword}' in capitals, got {line!r}"
        )


def _known(path: Path, number: int, what: str, value: str, allowed: Collection[str]) -> None:
    if value not in allowed:
        raise _error(path, number, f"unknown {what} {value!r}, expected one of: {', '.join(allowed)}")


def _size(path: Path, number: int, target: str, size: str, kind: str) -> float:
    """The size of a proposal or a ruling, once its target and kind are known ones.

    The caps are not checked: a proposal may be over its cap, and the judge may shrink it.
    """
    _known(path, number, "target", target, TARGETS)
    _known(path, number, "kind", kind, KIND_CAPS)
    if not re.fullmatch(r"[+-][0-9]+(\.[0-9])?", size) or float(size) == 0:
        raise _error(
            path, number,
            f"the size must have a sign, at most one decimal and not be zero, like -6 or +2.5, got {size!r}",
        )
    return float(size)


T = TypeVar("T")


def _strict(read: Callable[[Path, list[GolazoError]], T], path: Path) -> T:
    errors: list[GolazoError] = []
    value = read(path, errors)
    if errors:
        raise errors[0]
    return value


# Each _read_* appends every bad line of its file to `errors` and returns what the good lines
# say. A bad first line leaves its fields empty. The parse_* functions never let that out: they
# raise the first error instead.


def _read_case(path: Path, errors: list[GolazoError], *, live: bool = False) -> Case:
    first, header, lines = _open(
        path, errors, r"CASE (\S+) ([0-9]+)", "CASE <brief> <event_id>", CASE_KEYWORDS
    )
    brief, event_id = header or ("", "")
    if header:
        with _collect(errors):
            _known(path, first, "brief", brief, BRIEFS)
    proposals: list[Proposal] = []
    count = 0
    none = killed = False
    kill = None
    for number, line in lines:
        with _collect(errors):
            keyword = _marked(line, CASE_KEYWORDS)
            if keyword == "CASE":
                raise _error(path, number, "only the first line may be a CASE line")
            if keyword == "KILL":
                if killed:
                    raise _error(path, number, "a second KILL line")
                killed = True
                _exact(path, number, line, "KILL")
                [kill] = _fields(path, number, line, "KILL", "KILL | <text>")
            if keyword is None:
                _prose(path, number, line, CASE_KEYWORDS)
            if keyword != "PROPOSE":
                continue
            if none or (count and line == "PROPOSE NONE"):
                raise _error(path, number, "PROPOSE NONE must be the only PROPOSE line")
            if line == "PROPOSE NONE":
                none = True
                continue
            # A malformed proposal keeps its place, in the limit and in the numbering.
            count += 1
            if count > 3:
                raise _error(path, number, "more than three proposals, a case has at most three")
            _exact(path, number, line, "PROPOSE")
            target, size, kind, fact, source = _fields(
                path, number, line, r"PROPOSE (\S+) (\S+) (\S+)",
                "PROPOSE <target> <size> <kind> | <fact> | <source>",
            )
            percent = _size(path, number, target, size, kind)
            _known(path, number, "source", source, LIVE_SOURCES if live else SOURCES)
            proposals.append(
                Proposal(path.name, count, number, target, percent, kind, fact, source)
            )
    if not count and not none:
        errors.append(_error(path, first, "no PROPOSE line, a thin case says PROPOSE NONE"))
    if not killed:
        errors.append(
            _error(path, first, "no KILL line, a case ends with 'KILL | <the fact that would kill it>'")
        )
    return Case(brief, event_id, tuple(proposals), kill)


def parse_case(path: Path, *, live: bool = False) -> Case:
    return _strict(partial(_read_case, live=live), path)


def parse_rulings(path: Path, errors: list[GolazoError] | None = None) -> tuple[Ruling, ...]:
    """The rulings. Bad lines are added to `errors`, or raised as one error when it is not given."""
    bad: list[GolazoError] = [] if errors is None else errors
    rulings = []
    for number, line in read_lines(path):
        if line.startswith("#"):
            continue
        with _collect(bad):
            verdict, target, size, kind, reason, ref = _fields(
                path, number, line, r"RULING (\S+) (\S+) (\S+) (\S+)",
                "RULING <verdict> <target> <size> <kind> | <reason> | <case file>#<n>",
            )
            _known(path, number, "verdict", verdict, ("accept", "shrink", "reject"))
            percent = _size(path, number, target, size, kind)
            found = re.fullmatch(r"(\S+)#([1-9][0-9]{0,2})", ref)
            if not found:
                raise _error(path, number, f"expected a reference like case-home.md#1, got {ref!r}")
            _known(path, number, "case file", found[1], CASE_FILES.values())
            rulings.append(
                Ruling(number, verdict, target, percent, kind, reason, found[1], int(found[2]))
            )
    if errors is None and bad:
        raise GolazoError("\n".join(map(str, bad)))
    return tuple(rulings)


def is_date(text: str) -> bool:
    try:
        # fromisoformat also takes 20261227 and 2026-W52-7.
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _read_notes(path: Path, errors: list[GolazoError]) -> Notes:
    first, header, lines = _open(
        path, errors, r"NOTES (\S(?:.*\S)?) ([0-9]+)", "NOTES <team> <event_id>", ("NOTES", "FACT", "QUIET")
    )
    team, event_id = header or ("", "")
    facts = []
    quiet = []
    covered = set()
    for number, line in lines:
        # A malformed line still covers its topic: it is one error, not two.
        if found := re.match(r"[\W\d_]*(?:FACT|QUIET)\s+([\w-]+)", line, re.IGNORECASE):
            covered.add(found[1])
        with _collect(errors):
            if line.startswith("FACT "):
                category, status, statement, source, day = _fields(
                    path, number, line, r"FACT (\S+) (\S+)",
                    "FACT <category> <status> | <statement> | <source> | <date>",
                )
                _known(path, number, "category", category, NOTE_CATEGORIES)
                _known(path, number, "status", status, ("confirmed", "reported"))
                if not is_date(day):
                    raise _error(path, number, f"the date must be YYYY-MM-DD, got {day!r}")
                facts.append(Fact(category, status, statement, source, day))
            elif line.startswith("QUIET "):
                category, text = _fields(
                    path, number, line, r"QUIET (\S+)", "QUIET <category> | <text>"
                )
                _known(path, number, "category", category, NOTE_CATEGORIES)
                quiet.append((category, text))
            else:
                raise _error(path, number, f"expected a FACT or a QUIET line, got {line!r}")
    # A topic left out would read as "no news", as if somebody had looked.
    # ponytail: a fact about the opponent covers its topic too, though nobody may have looked for this
    # team's own news. Upgrade: a field in FACT for the team it is about.
    errors += [
        _error(
            path, first,
            f"no FACT and no QUIET line for {topic}: add a FACT line, or a QUIET line when nothing was found",
        )
        for topic in NOTE_TOPICS
        if topic not in covered
    ]
    return Notes(team, event_id, tuple(facts), tuple(quiet))


def _read_sofar(
    path: Path, errors: list[GolazoError], teams: tuple[str, ...] | None = None
) -> SoFar:
    _, header, lines = _open(
        path, errors, r"SOFAR ([0-9]+) ([0-9]{1,3}) ([0-9]{1,2})-([0-9]{1,2})",
        "SOFAR <event_id> <minute, a whole number> <home>-<away>", SOFAR_KEYWORDS,
    )
    event_id, minute, home_goals, away_goals = header or ("", "0", "0", "0")
    changes = []
    for number, line in lines:
        with _collect(errors):
            keyword = _marked(line, SOFAR_KEYWORDS)
            if keyword == "SOFAR":
                raise _error(path, number, "only the first line may be a SOFAR line")
            if keyword is None:
                _prose(path, number, line, SOFAR_KEYWORDS)
                continue
            _exact(path, number, line, "CHANGE")
            change_minute, team, who, label, note = _fields(
                path, number, line, r"CHANGE (\S+) (\S.*)",
                "CHANGE <minute> <team> | <who> | <label> | <note>",
            )
            if not re.fullmatch(r"[0-9]{1,3}", change_minute):
                raise _error(
                    path, number,
                    f"the minute must be a whole number, like 56, got {change_minute!r}",
                )
            if teams:
                _known(path, number, "team", team, teams)
            _known(path, number, "label", label, CHANGE_LABELS)
            changes.append(Change(int(change_minute), team, who, label, note))
    return SoFar(event_id, int(minute), int(home_goals), int(away_goals), tuple(changes))


def _read_wildcard(path: Path, errors: list[GolazoError]) -> Wildcard:
    first, header, lines = _open(
        path, errors, r"WILDCARD ([0-9]+) against (home|draw|away)",
        "WILDCARD <event_id> against <home|draw|away>", WILDCARD_KEYWORDS,
    )
    event_id, against = header or ("", "")
    has_route = any(_marked(line, WILDCARD_KEYWORDS) == "ROUTE" for _, line in lines)
    fragile: list[tuple[str, str, str]] = []
    count = 0
    route_line = None
    route: list[str] = []
    for number, line in lines:
        with _collect(errors):
            keyword = _marked(line, WILDCARD_KEYWORDS)
            if route_line is not None:
                if keyword or "|" in line:
                    raise _error(
                        path, number,
                        f"only prose without '|' may follow the ROUTE line (no tables), got {line!r}",
                    )
                route += line.split()
            elif keyword == "ROUTE":
                route_line = number
                if line != "ROUTE":
                    raise _error(path, number, f"the ROUTE line must be only that word, got {line!r}")
            elif keyword == "FRAGILE":
                count += 1
                if count > 3:
                    raise _error(path, number, "more than three FRAGILE lines, at most three are allowed")
                _exact(path, number, line, "FRAGILE")
                section, figure, why = _fields(
                    path, number, line, r"FRAGILE (\S.*)", "FRAGILE <section> | <number> | <why>"
                )
                _known(path, number, "section", section, FRAGILE_SECTIONS)
                fragile.append((section, figure, why))
            # With no ROUTE line this prose is the route, and the missing line is the one error.
            elif keyword or has_route:
                raise _error(path, number, f"expected a FRAGILE line or a line that is only ROUTE, got {line!r}")
            else:
                _prose(path, number, line, ("WILDCARD", "FRAGILE"))
    if route_line is None:
        last = lines[-1][0] if lines else first
        errors.append(_error(path, last, "no ROUTE line, the route goes under a line that is only ROUTE"))
    elif not 1 <= len(route) <= 250:
        errors.append(
            _error(path, route_line, f"the route must have 1 to 250 words, it has {len(route)}")
        )
    return Wildcard(event_id, against, tuple(fragile), " ".join(route))


def parse_wildcard(path: Path) -> Wildcard:
    return _strict(_read_wildcard, path)


def legal(proposal: Proposal, brief: str, *, live: bool) -> str | None:
    """The rule a proposal breaks, or None. Its cap is not one: the judge may shrink it."""
    up = proposal.size > 0
    if (proposal.target, 1 if up else -1) not in BRIEFS[brief]:
        return f"{brief} may not propose {proposal.target} {'up' if up else 'down'}"
    if proposal.kind == "in-play" and not live:
        return "in-play is allowed only in a live run"
    return None


def target_fault(run_dir: Path, match: Mapping[str, Any], against: str) -> str | None:
    """What is wrong with the result a wild card argues against. A file it needs and cannot read raises."""
    baseline = rundir.read_baseline(run_dir, match["event_id"])
    likeliest, where = baseline["most_likely"], "the most likely result in the sheet's baseline"
    if rundir.is_live(match["state"]):
        now = live_run.read_state(run_dir, match)
        score = (now["home_goals"], now["away_goals"])
        state = live_run.here(baseline, now["minute"], now["reds"])
        final = live_run.final_scores(baseline, score, state)
        likeliest, where = markets(final).most_likely, "the most likely final result in live.md"
    if against == likeliest:
        return None
    return f"wildcard.md:1: against {against}, expected against {likeliest}, {where}"


def _sofar_fault(run_dir: Path, match: Mapping[str, Any], sofar: SoFar) -> str | None:
    """As target_fault, for the state that match-so-far.md repeats."""
    now = live_run.read_state(run_dir, match)
    said = f"{sofar.minute} {sofar.home_goals}-{sofar.away_goals}"
    expected = f"{now['minute']} {now['home_goals']}-{now['away_goals']}"
    if said == expected:
        return None
    return (
        f"match-so-far.md:1: minute and score {said}, expected {expected}, as on the first line of live.md"
    )


def first_line_faults(
    file: str, parsed: Notes | SoFar | Case | Wildcard, event_id: str
) -> list[str]:
    """What a first line in the right form still has wrong: another match, or another file's brief."""
    faults = []
    # A field is empty when the first line was bad, which is an error of its own.
    if parsed.event_id and parsed.event_id != event_id:
        faults.append(f"{file}:1: event id {parsed.event_id} is not this match ({event_id})")
    if isinstance(parsed, Case) and parsed.brief in BRIEFS and CASE_FILES[parsed.brief] != file:
        faults.append(f"{file}:1: brief '{parsed.brief}' does not belong in {file}")
    return faults


def worker_files(run_dir: Path) -> list[str]:
    """The files there that check_run reads."""
    return [file for file in WORKER_FILES if rundir.has_file(run_dir, file)]


def check_run(run_dir: Path) -> list[str]:
    match = rundir.read_match(run_dir)
    expected, live = match["event_id"], rundir.is_live(match["state"])
    home, away = match["home"]["name"], match["away"]["name"]
    note_sides = {"notes-home.md": ("home", home), "notes-away.md": ("away", away)}
    briefs = {file: brief for brief, file in CASE_FILES.items()}
    readers: dict[str, Callable[[Path, list[GolazoError]], Notes | SoFar | Case | Wildcard]] = {
        **dict.fromkeys(note_sides, _read_notes),
        "match-so-far.md": partial(_read_sofar, teams=(home, away)),
        **dict.fromkeys(briefs, partial(_read_case, live=live)),
        "wildcard.md": _read_wildcard,
    }
    problems: list[str] = []
    for file in worker_files(run_dir):
        errors: list[GolazoError] = []
        try:
            parsed = readers[file](run_dir / file, errors)
        except GolazoError as exc:
            problems.append(str(exc))
            continue
        problems += map(str, errors)
        problems += first_line_faults(file, parsed, expected)
        if isinstance(parsed, Notes):
            side, name = note_sides[file]
            if parsed.team and parsed.team != name:
                problems.append(f"{file}:1: team {parsed.team!r} is not the {side} team ({name})")
        # A file with a bad first line has no event id here, and nothing to compare.
        try:
            fault = None
            if isinstance(parsed, SoFar) and parsed.event_id:
                fault = _sofar_fault(run_dir, match, parsed)
            if isinstance(parsed, Wildcard) and parsed.event_id:
                fault = target_fault(run_dir, match, parsed.against)
        except GolazoError as exc:
            # A file of the run that cannot be used. Each problem begins with the name of its file.
            fault = str(exc).removeprefix(f"{run_dir}: ")
        # Both comparisons need live.json, and it is one problem.
        if fault and fault not in problems:
            problems.append(fault)
        if isinstance(parsed, Case):
            # Held to the file's brief: a wrong first line must not hide a wrong direction.
            for proposal in parsed.proposals:
                if reason := legal(proposal, briefs[file], live=live):
                    problems.append(f"{file}:{proposal.line}: {reason}")
    return problems

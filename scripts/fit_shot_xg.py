"""Refit shot xG. docs/shot-xg.md says when, how to read what this prints, and how the form was chosen.

Usage: python scripts/fit_shot_xg.py fetch SEASON
       python scripts/fit_shot_xg.py fit

fetch adds the finished matches of a season to scripts/shots/<SEASON>.jsonl.gz, where SEASON is the year it starts
in. A whole season takes from ten minutes to an hour, as fast as the feed answers. One that was fetched part-way
through only asks for the rest.
fit prints the constants for golazo/shotxg.py and what they were checked against. It takes some seconds.
It reads the last three files. The older ones are for scripts/backtest_xg.py.
"""

import gzip
import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

from golazo import model, shotxg
from golazo.data import espn, history
from golazo.data.names import LEAGUES
from golazo.errors import GolazoError
from golazo.live import SHOTS as SHOT_KINDS

SHOTS = Path(__file__).parent / "shots"
# The present season and the two before it. An earlier one would have a fiftieth of the weight, so fit leaves
# the older files to scripts/backtest_xg.py.
SEASONS = 3
HALF_LIFE = 180.0
# What fit tries beside it. None counts every day the same.
OTHERS = (90.0, 365.0, None)
Row = tuple[tuple[float, ...], bool, float]


class Shot(NamedTuple):
    """side is 0 for home, 1 for away and None where it was not kept. x and y are on today's scale, or None."""

    side: int | None
    kind: str
    x: float | None
    y: float | None
    header: bool
    weight: float


class Match(NamedTuple):
    day: int
    league: str
    shots: tuple[Shot, ...]
    xg: tuple[float, float] | None
    # The year the season starts in, from the file's name. home and away are ESPN ids.
    season: int = 0
    home: str | None = None
    away: str | None = None
    score: tuple[int, int] | None = None


def shots_of(raw: Mapping[str, Any]) -> list[list[Any]]:
    """Side, kind, x, y, header and minute of each shot in a match's summary, as the feed gives them."""
    sides = {
        espn.display_name(each["team"]): int(each["homeAway"] == "away")
        for each in raw["header"]["competitions"][0]["competitors"]
    }
    found = []
    for line in raw.get("commentary") or []:
        play = line.get("play") or {}
        kind = (play.get("type") or {}).get("type") or ""
        if kind.startswith(SHOT_KINDS):
            team = play.get("team") or {}
            found.append([
                sides.get(espn.display_name(team)) if team.get("displayName") else None, kind,
                play.get("fieldPositionX"), play.get("fieldPositionY"), int("header" in line["text"].lower()),
                (play.get("clock") or {}).get("displayValue"),
            ])  # fmt: skip
    return found


def save(folder: Path, season: int, lines: Iterable[Mapping[str, Any]]) -> None:
    text = "".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines)
    # With no time in the file, the same shots make the same bytes.
    (folder / f"{season}.jsonl.gz").write_bytes(gzip.compress(text.encode(), mtime=0))


def _lines(path: Path) -> dict[str, dict[str, Any]]:
    """The matches in a season's file by event. A match in it twice counts once."""
    text = gzip.decompress(path.read_bytes()) if path.exists() else b""
    return {line["event"]: line for line in map(json.loads, text.splitlines())}


def fetch(season: int) -> None:
    """Add a season's finished matches to its file. One that is there with its shots is not asked for again."""
    today = date.today()
    current = season == history.current_season(today)
    results = {league: history.load_season(league, season, current=current) for league in LEAGUES}
    days = [(league, day) for league, rows in results.items() for day in sorted({row.date for row in rows})]
    kept = _lines(SHOTS / f"{season}.jsonl.gz")

    def board(job: tuple[str, date]) -> list[tuple[str, date, espn.BoardMatch]]:
        found = espn.scoreboard(*job, cache=history.board_is_final(job[1], today))
        return [(*job, match) for match in found if match.status == espn.FULL_TIME]

    def one(league: str, day: date, match: espn.BoardMatch) -> dict[str, Any]:
        event = match.event_id
        before = kept.get(event, {})
        rows = [row for row in results[league] if history.same_match(row, match.home_id, match.away_id, day)]
        # The file of a finished season no longer finds the clubs that went down, so what was there stays.
        xg = [rows[0].home_xg, rows[0].away_xg] if rows and model.has_xg(rows[0]) else before.get("xg")
        score = [match.home_goals, match.away_goals]
        url = f"{espn.BASE}/{league}/summary?event={event}"
        shots = before.get("shots") or espn.read(f"ESPN summary {event}", url, shots_of)
        return {
            "league": league, "event": event, "day": day.isoformat(), "xg": xg,
            "home": match.home_id, "away": match.away_id, "ft": None if None in score else score, "shots": shots,
        }  # fmt: skip

    failed = []
    with ThreadPoolExecutor(8) as pool:
        jobs = {job[2].event_id: job for found in pool.map(board, days) for job in found}
        asked = [pool.submit(one, *job) for job in jobs.values()]
        for each in asked:
            try:
                line = each.result()
                kept[line["event"]] = line
            except GolazoError as exc:
                failed.append(exc)
    SHOTS.mkdir(exist_ok=True)
    save(SHOTS, season, sorted(kept.values(), key=lambda line: (line["day"], line["event"])))
    in_files = sum(map(len, results.values()))
    print(f"{SHOTS / f'{season}.jsonl.gz'}: {len(kept)} matches, and the season files have {in_files}")
    if failed:
        again = "run the same command again for them"
        raise GolazoError(f"{len(failed)} matches could not be read; {again}. The first: {failed[0]}")


def load(folder: Path, seasons: int | None = SEASONS) -> list[Match]:
    """The matches of the last `seasons` files, or of every file for None, in order of day."""
    matches = []
    paths = sorted(folder.glob("*.jsonl.gz"))
    for path in paths if seasons is None else paths[-seasons:]:
        season = int(path.name.removesuffix(".jsonl.gz"))
        lines = _lines(path)
        every: Counter[str] = Counter()
        placed: Counter[str] = Counter()
        read = []
        for line in lines.values():
            positions = [value for shot in line["shots"] for value in shot[2:4] if value is not None]
            # Until 2025/26 x was the share of half the pitch from the goal line, and 0, 0 was no position.
            old = max(positions, default=100) <= 1
            shots = []
            for side, kind, x, y, header, *_ in line["shots"]:
                if x is None or y is None or (x, y) == (0, 0):
                    x = y = None
                elif old:
                    x, y = 100 - 50 * x, 100 * y
                every[kind] += 1
                placed[kind] += x is not None
                shots.append((side, kind, x, y, bool(header)))
            read.append((line, shots))
        for line, shots in read:
            # Nearly every shot with no position is a miss. The placed ones of its kind stand in for it, or the
            # season would seem to have scored from more of its shots than it did.
            weighed = tuple(Shot(*shot, 0.0 if shot[2] is None else every[shot[1]] / placed[shot[1]]) for shot in shots)
            xg = tuple(line["xg"]) if line["xg"] else None
            score = tuple(line["ft"]) if line.get("ft") else None
            day = date.fromisoformat(line["day"]).toordinal()
            clubs = line.get("home"), line.get("away")
            matches.append(Match(day, line["league"], weighed, xg, season, *clubs, score))
    return sorted(matches, key=lambda match: match.day)


def _open_play(match: Match) -> list[Shot]:
    return [shot for shot in match.shots if shot.x is not None and not shot.kind.startswith("penalty")]


def rows(matches: Sequence[Match], as_of: int, half_life: float | None) -> list[Row]:
    """The shots of the days before as_of: what the fit reads of each, whether it was a goal, and its weight."""
    return [
        (
            shotxg.inputs(shot.x, shot.y, header=shot.header),
            shot.kind.startswith("goal"),
            shot.weight * (0.5 ** ((as_of - match.day) / half_life) if half_life else 1.0),
        )
        for match in matches
        if match.day < as_of
        for shot in _open_play(match)
        if shot.x is not None and shot.y is not None
    ]


def fit(found: Sequence[Row], start: Sequence[float] | None = None) -> tuple[float, ...]:
    """A weighted logistic regression by Newton's method."""
    size = len(found[0][0])
    beta = list(start or [0.0] * size)
    for _ in range(50):
        slope = [0.0] * size
        curve = [[0.0] * size for _ in range(size)]
        for seen, goal, weight in found:
            chance = 1 / (1 + math.exp(-sum(b * v for b, v in zip(beta, seen, strict=True))))
            miss, spread = weight * (goal - chance), weight * chance * (1 - chance)
            for i, value in enumerate(seen):
                slope[i] += miss * value
                scaled, line = spread * value, curve[i]
                for j in range(i + 1):
                    line[j] += scaled * seen[j]
        step = _solve([[curve[max(i, j)][min(i, j)] for j in range(size)] for i in range(size)], slope)
        beta = [b + s for b, s in zip(beta, step, strict=True)]
        if max(map(abs, step)) < 1e-6:
            return tuple(beta)
    raise GolazoError("the fit did not settle")


def _solve(matrix: list[list[float]], right: list[float]) -> list[float]:
    size = len(right)
    table = [[*line, value] for line, value in zip(matrix, right, strict=True)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda line: abs(table[line][column]))
        table[column], table[pivot] = table[pivot], table[column]
        for line in range(size):
            if line != column:
                factor = table[line][column] / table[column][column]
                table[line] = [a - factor * b for a, b in zip(table[line], table[column], strict=True)]
    return [table[i][size] / table[i][i] for i in range(size)]


def loss(constants: Sequence[float], match: Match) -> float:
    """How wrong the constants were about a match's shots: the log loss. Less is better."""
    total = 0.0
    for shot in _open_play(match):
        assert shot.x is not None and shot.y is not None
        value = shotxg.shot_value(shot.x, shot.y, header=shot.header, constants=constants)
        total -= shot.weight * math.log(value if shot.kind.startswith("goal") else 1 - value)
    return total


def totals(constants: Sequence[float], match: Match) -> tuple[float, float]:
    sums = [0.0, 0.0]
    for shot in match.shots:
        if shot.side is None:
            continue
        if shot.kind.startswith("penalty"):
            sums[shot.side] += shotxg.PENALTY
        elif shot.x is not None and shot.y is not None:
            sums[shot.side] += shotxg.shot_value(shot.x, shot.y, header=shot.header, constants=constants)
    return sums[0], sums[1]


def months_of_last_season(matches: Sequence[Match]) -> list[tuple[int, list[Match]]]:
    """The first day and the matches of each month of the season of the last match."""
    season = max(match.season for match in matches)
    months: dict[tuple[int, int], list[Match]] = defaultdict(list)
    for match in matches:
        if match.season == season:
            day = date.fromordinal(match.day)
            months[day.year, day.month].append(match)
    return [(min(match.day for match in found), found) for _, found in sorted(months.items())]


def walk(half_life: float | None) -> list[float]:
    """The loss of each match of the last season, each month predicted from the days before it."""
    matches = load(SHOTS)
    losses = []
    constants: tuple[float, ...] | None = None
    for first, month in months_of_last_season(matches):
        constants = fit(rows(matches, first, half_life), constants)
        losses += [loss(constants, match) for match in month]
    return losses


def against(losses: Sequence[float], other: Sequence[float]) -> str:
    gaps = [a - b for a, b in zip(losses, other, strict=True)]
    mean = sum(gaps) / len(gaps)
    error = math.sqrt(sum((gap - mean) ** 2 for gap in gaps) / (len(gaps) - 1) / len(gaps))
    return f"{mean:+.4f} (se {error:.4f})"


def report() -> None:
    matches = load(SHOTS)
    last = max(match.day for match in matches)
    with ProcessPoolExecutor() as pool:
        walks = [pool.submit(walk, half_life) for half_life in (HALF_LIFE, *OTHERS)]
        # From the constants that ship, a refit has not far to go.
        new = tuple(round(value, 4) for value in fit(rows(matches, last + 1, HALF_LIFE), shotxg.CONSTANTS))
        chosen, *others = [each.result() for each in walks]
    season = [match for _, month in months_of_last_season(matches) for match in month]
    fitted = rows(matches, last + 1, None)
    goals = sum(goal for _, goal, _ in fitted)
    print(f"{len(matches)} matches to {date.fromordinal(last)}, {len(fitted)} shots, {goals} goals")
    print(f"\nCONSTANTS = {new}\n   now {shotxg.CONSTANTS}")
    print(f"\nLog loss a match over the {len(season)} of the last season, against a half-life of {HALF_LIFE:g} days:")
    for half_life, found in zip(OTHERS, others, strict=True):
        print(f"   {f'{half_life:g} days' if half_life else 'every day the same':20s} {against(found, chosen)}")
    # These may have been fitted on some of the same matches, which flatters them.
    print(f"   {'the constants now':20s} {against([loss(shotxg.CONSTANTS, match) for match in season], chosen)}")
    print("\nTotal against the season file's xG, last season, with the new constants:")
    for league in LEAGUES:
        both = [(sum(totals(new, match)), sum(match.xg)) for match in season if match.league == league and match.xg]
        if both:
            print(f"   {league} {sum(ours for ours, _ in both) / sum(theirs for _, theirs in both):.3f}")
    every = [shot for match in matches for shot in match.shots]
    for name, of in (
        ("PENALTY", [shot for shot in every if shot.kind.startswith("penalty")]),
        ("LONG_SHOT", [
            shot for shot in every
            if not shot.kind.startswith("penalty") and shot.x is not None and shot.y is not None and not shot.header
            and shotxg.inputs(shot.x, shot.y, header=False)[1] >= 30
        ]),
    ):  # fmt: skip
        scored = sum(shot.kind.startswith(("goal", "penalty---scored")) for shot in of)
        print(f"\n{name}: {scored} of {len(of)} scored, {scored / len(of):.3f}, now {getattr(shotxg, name)}", end="")
    print()


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["fit"]:
            report()
        elif len(sys.argv) == 3 and sys.argv[1] == "fetch" and sys.argv[2].isdecimal():
            fetch(int(sys.argv[2]))
        else:
            sys.exit("usage: python scripts/fit_shot_xg.py fetch SEASON | fit")
    except GolazoError as exc:
        sys.exit(str(exc))

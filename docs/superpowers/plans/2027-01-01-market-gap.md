# Market Gap Warning: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every finished `/match` run tells the owner how far our price is from the market's, and `golazo score` lists the largest gaps.

**Architecture:** One new function in `golazo/data/espn.py` reads the result odds. A new module, `golazo/gap.py`, compares them with a recorded run and returns one line, which `golazo gap` prints. `golazo/record.py` uses the same comparison, on the closing odds it already loads, for a new table. The match skill runs `golazo gap` as its last command.

**Tech Stack:** Python 3.11+, standard library. `pytest`, `ruff`, `mypy`. One Claude Code skill.

**Spec:** `docs/superpowers/specs/2027-01-01-market-gap-design.md`. Read it first. "The design" below is `docs/superpowers/specs/2026-12-28-golazo-design.md`.

## Before Task 1

- [x] **The tools** are not on PATH in Claude's shell. Build an environment outside the repository from this worktree: `uv venv <folder> && VIRTUAL_ENV=<folder> uv pip install -e ".[dev]"`. `$V` below is its `bin` folder.
- [x] **A clean start.** `$V/python -m pytest -q -p no:cacheprovider` passes: 1504 tests on 2027-01-01.

The plan names what to change by its text. If that text is not in the file exactly once, stop and say which.

## Global Constraints

- The odds and the gap are never written to a file. `golazo gap` leaves the run folder exactly as it was, and its request is not cached.
- No worker is given the line or anything from it.
- The warning starts at 12.0 points. The constant carries a `# ponytail:` comment with its ceiling and its upgrade.
- Points are worked out from the percentages as printed, to one decimal, so that the sum in the line is right and 12.0 always warns.
- Nothing that `golazo gap` does or prints ends a run.
- Our price is not moved by the gap, and no text says why there is one.
- No new dependency. Tests run with no network. `ruff check .`, `ruff format --check .` and `mypy` are clean, and coverage of `golazo/` stays at 98% or more.
- Nothing is committed to `main`. One commit per task, without the spec and this plan. Under subagent-driven execution the controller makes it after the review has passed, and implementers leave their changes uncommitted.

## Review Focus

Inputs the spec implies and a person will hit. Each has a test in Task 1.

1. **An even-money price,** `100` or `-100`. ESPN had it on several matches of the last two weeks. It is usable, not "between -100 and 100".
2. **A price that is text, zero, missing or not finite.** The line is `GAP N/A`, and there is no traceback.
3. **A body that is not a match summary.** An error and exit 1, not `GAP N/A`: "no odds" must not hide a broken feed.
4. **ESPN is down at the end of a run.** Exit 1 with the reason, and the recorded run is untouched.
5. **A `record.json` damaged by hand.** An error that names the file.

---

### Task 1: `golazo gap`

Risky task: it reads an outside system.

**Files:**
- Create: `golazo/gap.py`, `tests/test_gap.py`
- Modify: `golazo/data/espn.py`, `golazo/cli.py`
- Test: `tests/test_espn_summary.py`, `tests/test_layering.py`, `tests/test_e2e.py`

**Interfaces:**
- Consumes: `espn.read`, `history.devig`, `grid.markets`, `grid.score_grid`, `live.percent`, `rundir.read_match`, `rundir.read_baseline`, `rundir.read_checked`, `rundir.has_file`, `rundir.is_live`, `rundir.typed`.
- Produces:
  - `espn.result_odds(league: str, event_id: str) -> tuple[float, float, float] | None`: decimal odds for home, draw and away. None when no entry has three usable prices.
  - `gap.WARN_FROM = 12.0`
  - `gap.points(market: float, ours: float) -> float`: from two chances between 0 and 1.
  - `gap.widest(market: Sequence[float], ours: Iterable[Sequence[float]]) -> tuple[int, float]`: the index of the side in a home, draw, away triple (0 or 2) and its points. Home when both sides are equal.
  - `gap.describe(match: Mapping[str, Any], market: Sequence[float], baseline: Sequence[float], adjusted: Sequence[float] | None) -> str`
  - `gap.gap_line(run_dir: Path) -> str`

- [x] **Step 1: Write the failing tests for the odds,** in `tests/test_espn_summary.py`

```python
def offer(home, draw, away):
    return {"homeTeamOdds": {"moneyLine": home}, "drawOdds": {"moneyLine": draw}, "awayTeamOdds": {"moneyLine": away}}


def test_result_odds_are_read_from_a_saved_summary(web):
    web.add("eng.1/summary?event=401879191", "summary_pre.json")
    # 550, 350 and -205 in the feed.
    assert espn.result_odds("eng.1", "401879191") == pytest.approx((6.5, 4.5, 1.4878), abs=1e-4)


@pytest.mark.parametrize(
    ("pickcenter", "expected"),
    [
        ([offer(100, 250, -100)], (2.0, 3.5, 2.0)),
        ([offer(100, None, -100), offer(200, 300, -200)], (3.0, 4.0, 1.5)),
        ([offer(150, 0, -150)], None),
        ([offer(150, 99, -150)], None),
        ([offer("+150", 250, -150)], None),
        ([offer(True, 250, -150)], None),
        ([offer(float("inf"), 250, -150)], None),
        ([offer(float("nan"), 250, -150)], None),
        ([{"homeTeamOdds": None, "drawOdds": "OFF"}], None),
        ([], None),
        (None, None),
    ],
)
def test_result_odds_need_three_usable_prices(web, pickcenter, expected):
    raw = json.loads((FIXTURES / "summary_pre.json").read_text()) | {"pickcenter": pickcenter}
    web.add("eng.1/summary?event=1", json.dumps(raw).encode())
    assert espn.result_odds("eng.1", "1") == expected


def test_a_summary_without_an_odds_block_has_no_odds(web):
    web.add("eng.1/summary?event=1", "summary_post.json")
    assert espn.result_odds("eng.1", "1") is None


@pytest.mark.parametrize("body", [b"{}", b"[]", b'{"code": 404}'])
def test_a_body_that_is_no_summary_is_not_a_match_without_odds(web, body):
    web.add("eng.1/summary?event=1", body)
    with pytest.raises(GolazoError, match="ESPN odds 1: "):
        espn.result_odds("eng.1", "1")
```

- [x] **Step 2: Run them.** `$V/python -m pytest -q -p no:cacheprovider tests/test_espn_summary.py -k "odds"`. Expected: the new tests fail with `has no attribute 'result_odds'`.

- [x] **Step 3: Implement `result_odds`** in `golazo/data/espn.py`, below `summary`. It goes through `read` with the source `ESPN odds <event_id>` and without the cache, and it needs `raw["header"]` before it looks at `pickcenter`. Its docstring says that it is the one reader of a betting key, for `golazo gap` alone. `summary` and `clean` do not change.

- [x] **Step 4: Run them again.** Expected: PASS.

- [x] **Step 5: Write the failing tests for the command,** in `tests/test_gap.py`

```python
import json

import pytest

from golazo import cli, gap
from tests.factory import write_run

HULL = {"home": {"id": "306", "name": "Hull City"}, "away": {"id": "357", "name": "Leeds United"}}
ROUTE = "eng.1/summary?event=401878735"
NO_ODDS = "GAP N/A: ESPN has no usable odds for this match\n"


def recorded(folder, *, state="pre-confirmed", record=None):
    folder.mkdir()
    run = write_run(folder, state=state)
    adjusted = {"p_home": 0.224, "p_draw": 0.259, "p_away": 0.517}
    (run / "record.json").write_text(json.dumps(record or {"adjusted": adjusted}))
    return run


def files(run):
    return {path.name: path.read_bytes() for path in run.iterdir()}


@pytest.mark.parametrize(
    ("market", "ours", "expected"),
    [
        ((0.33, 0.27, 0.40), [(0.21, 0.35, 0.44)], (0, 12.0)),
        ((0.329, 0.271, 0.40), [(0.21, 0.35, 0.44)], (0, 11.9)),
        ((0.20, 0.27, 0.53), [(0.28, 0.27, 0.45), (0.31, 0.28, 0.41)], (2, 12.0)),
        # The draw is not a side.
        ((0.30, 0.40, 0.30), [(0.32, 0.37, 0.31)], (0, 2.0)),
        ((0.40, 0.30, 0.30), [(0.35, 0.30, 0.35)], (0, 5.0)),
    ],
)
def test_the_widest_gap(market, ours, expected):
    assert gap.widest(market, ours) == expected


def test_a_large_gap_warns():
    line = gap.describe(HULL, (0.191, 0.269, 0.540), (0.329, 0.319, 0.352), (0.291, 0.322, 0.387))
    assert line == (
        "GAP WARNING Leeds United: market 54.0%, baseline 35.2% (18.8 points), adjusted 38.7% (15.3 points)"
    )


def test_the_adjusted_price_alone_can_warn():
    line = gap.describe(HULL, (0.20, 0.27, 0.53), (0.28, 0.27, 0.45), (0.31, 0.28, 0.41))
    assert line == (
        "GAP WARNING Leeds United: market 53.0%, baseline 45.0% (8.0 points), adjusted 41.0% (12.0 points)"
    )


def test_a_small_gap_is_still_a_line():
    line = gap.describe(HULL, (0.329, 0.271, 0.40), (0.21, 0.35, 0.44), None)
    assert line == "GAP Hull City: market 32.9%, baseline 21.0% (11.9 points)"


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        (
            "pre-confirmed",
            "GAP WARNING Arsenal: market 64.1%, baseline 55.0% (9.1 points), adjusted 51.7% (12.4 points)\n",
        ),
        ("half-time", "GAP Arsenal: market 64.1%, baseline 55.0% (9.1 points)\n"),
        ("live-60", "GAP Arsenal: market 64.1%, baseline 55.0% (9.1 points)\n"),
    ],
)
def test_the_command_prints_one_line_and_writes_nothing(web, tmp_path, capsys, state, expected):
    web.add(ROUTE, "summary_pre.json")
    run = recorded(tmp_path / "run", state=state)
    before = files(run)
    assert cli.main(["gap", str(run)]) == 0
    assert capsys.readouterr() == (expected, "")
    assert files(run) == before and not (tmp_path / "cache").exists()


def test_no_odds_is_said(web, tmp_path, capsys):
    web.add(ROUTE, "summary_post.json")
    assert cli.main(["gap", str(recorded(tmp_path / "run"))]) == 0
    assert capsys.readouterr() == (NO_ODDS, "")


def test_a_run_that_is_not_recorded_is_refused_before_the_odds_are_fetched(web, tmp_path, capsys):
    run = recorded(tmp_path / "run")
    (run / "record.json").unlink()
    assert cli.main(["gap", str(run)]) == 1
    assert capsys.readouterr() == ("", f"{run}: record.json is missing; run golazo record first\n")
    assert web.calls == []


def test_a_feed_that_cannot_be_read_leaves_the_run(web, tmp_path, capsys):
    web.add(ROUTE, b"<html>")
    run = recorded(tmp_path / "run")
    before = files(run)
    assert cli.main(["gap", str(run)]) == 1
    shown = capsys.readouterr()
    assert shown.out == "" and "not JSON" in shown.err
    assert files(run) == before


@pytest.mark.parametrize("record", [{"x": 1}, {"adjusted": None}, {"adjusted": {"p_home": "0.2", "p_draw": 0, "p_away": 0}}])
def test_a_damaged_record_is_named(web, tmp_path, capsys, record):
    web.add(ROUTE, "summary_pre.json")
    assert cli.main(["gap", str(recorded(tmp_path / "run", record=record))]) == 1
    assert "record.json is not as golazo record writes it" in capsys.readouterr().err
```

- [x] **Step 6: Write the layering test,** in `tests/test_layering.py`

```python
def test_only_the_gap_command_reads_the_odds_of_a_match():
    # Not history._result_odds, which reads the season file.
    users = sorted(path.name for path in PACKAGE.rglob("*.py") if re.search(r"(?<!_)result_odds\b", path.read_text()))
    assert users == ["espn.py", "gap.py"]
```

- [x] **Step 7: Run both files.** Expected: FAIL, `cannot import name 'gap'`.

- [x] **Step 8: Implement `golazo/gap.py` and the `gap` command.**
  - `gap_line` refuses a run without `record.json` before any request. It reads the baseline with `read_baseline` and prices it with `markets(score_grid(...))`, and reads `adjusted` from `record.json` through `read_checked`, also in a live run. In a live run, by the state in `match.json`, it passes None for the adjusted price.
  - `WARN_FROM` carries this comment: `# ponytail: one threshold for every league and every hour before kickoff, measured on closing odds (issue 11). Upgrade: one measured on prices from hours before.`
  - In `cli.py`, `gap` takes `RUN_DIR` like `record`, with the help text `compare a recorded run with the market's price, for the owner`.

- [x] **Step 9: Run both files again.** Expected: PASS.

- [x] **Step 10: Put the command in the whole run.** In `tests/test_e2e.py`, `test_a_run_before_kickoff` ends by running `command("gap", run)` after the score report, and asserts that the output is `GAP N/A: ESPN has no usable odds for this match\n` and that the files in `run` are the same as before. It takes `capsys` for that, and empties it just before the command. This shows that `gap` accepts the `baseline.json` and `record.json` that the real commands write.

- [x] **Step 11: Run everything,** in one call and side by side: `$V/python -m pytest -q -p no:cacheprovider --cov`, `$V/ruff check .`, `$V/ruff format --check .`, `$V/mypy`. Expected: all clean, coverage at 98% or more. Delete the `.coverage` file this leaves.

- [x] **Step 12: Commit** `golazo/gap.py`, `golazo/cli.py`, `golazo/data/espn.py` and the four test files: `feat: golazo gap compares a recorded run with the market's price`

---

### Task 2: the largest gaps in `golazo score`

**Files:**
- Modify: `golazo/record.py`
- Test: `tests/test_record.py`

**Interfaces:**
- Consumes: `gap.widest` from Task 1.
- Produces: a section `Largest gaps` in the report, always printed, after By state and after No closing odds when that is there. Its head is `league date match score side baseline adjusted closing closer`.

- [x] **Step 1: Write the failing tests,** in `tests/test_record.py`. `GAPS = "Largest gaps"`.

```python
def test_score_largest_gaps(scored):
    # Sunderland 2-2 Crystal Palace. The draw had 35.0% from us and 30.7% from the market.
    assert table(scored, GAPS) == [
        "eng.1 2026-12-20 Sunderland v Crystal Palace 2-2 Sunderland 40.0 35.0 36.8 ours".split()
    ]


def test_the_largest_gap_can_be_the_away_side(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "forest-v-arsenal",
        home={"id": "393", "name": "Nottingham Forest"},
        away=ARSENAL,
        kickoff="2026-10-18T15:30:00+00:00",
        baseline=probs(0.20, 0.25, 0.55, 0.38, 0.42),
        adjusted=probs(0.15, 0.25, 0.60, 0.30, 0.35),
    )
    assert table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS) == [
        "eng.1 2026-10-18 Nottingham Forest v Arsenal 0-1 Arsenal 55.0 60.0 63.1 market".split()
    ]


def test_a_match_has_one_gap_from_its_last_run_before_kickoff(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    teams = {"home": SUNDERLAND, "away": PALACE, "kickoff": "2026-12-20T15:00:00+00:00", "event_id": "1"}
    # The folders sort the other way round from the times.
    for name, at, state, home in (
        ("a", "2026-12-20T14:00:00+00:00", "pre-confirmed", 0.50),
        ("b", "2026-12-20T09:00:00+00:00", "pre-expected", 0.60),
        ("c", "2026-12-20T16:00:00+00:00", "live-60", 0.90),
    ):
        chances = probs(home, 0.05, 0.95 - home, 0.5, 0.5)
        a_record(tmp_path, name, **teams, state=state, priced_at_utc=at, baseline=chances, adjusted=chances)
    [row] = table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS)
    assert row[-4:] == ["50.0", "50.0", "36.8", "market"]


def test_equal_chances_are_a_tie(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    a_record(
        tmp_path,
        "sunderland-v-palace",
        home=SUNDERLAND,
        away=PALACE,
        kickoff="2026-12-20T15:00:00+00:00",
        adjusted=probs(0.34, 0.307, 0.353, 0.5, 0.5),
    )
    assert table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS)[0][-1] == "tie"


def test_the_ten_largest_gaps_come_largest_first(web, tmp_path):
    web.add("mmz4281/2627/E0.csv", "E0_2627.csv")
    played = history.load_season("eng.1", 2026, current=True)[:11]
    odds = history.load_odds("eng.1", 2026, current=True)
    for points, row in enumerate(played, start=1):
        home, draw, away = history.devig(odds[row.date, row.home, row.away].result)
        chances = probs(home + points / 100, draw - points / 100, away, 0.5, 0.5)
        teams = [{"id": one, "name": names.by_espn_id("eng.1", one).name} for one in (row.home, row.away)]
        kickoff = f"{row.date}T15:00:00+00:00"
        a_record(tmp_path, f"m{points}", home=teams[0], away=teams[1], kickoff=kickoff, baseline=chances, adjusted=chances)
    found = table(record.score_report(tmp_path, today=date(2026, 12, 28)), GAPS)
    gaps = [float(row[-4]) - float(row[-2]) for row in found]
    assert gaps == pytest.approx(list(range(11, 1, -1)), abs=0.11)


def test_a_match_without_closing_odds_has_no_gap(no_odds):
    assert table(record.score_report(no_odds, today=date(2026, 12, 28)), GAPS) == []


def test_a_gap_to_earlier_prices_says_so(web, tmp_path):
    cells = {"AvgCH": "", "AvgH": "2.0", "AvgD": "4.0", "AvgA": "4.0"}
    web.add("mmz4281/2627/E0.csv", season_file("Sunderland", "Crystal Palace", cells))
    a_record(tmp_path, "one", home=SUNDERLAND, away=PALACE, kickoff="2026-12-20T15:00:00+00:00")
    report = record.score_report(tmp_path, today=date(2026, 12, 28))
    assert " Sunderland 40.0 35.0 50.0 ours (earlier prices)\n" in report
```

Import `history` and `names` from `golazo.data`. Add `({"priced_at_utc": None}, "priced_at_utc")` to the cases of `test_a_damaged_record_is_named`. In `test_commands`, the expected report gets `"Largest gaps\nleague date match score side baseline adjusted closing closer\n\n"` between By state and Wild card.

- [x] **Step 2: Run the file.** Expected: the new tests, the new case and `test_commands` fail.

- [x] **Step 3: Implement** in `golazo/record.py`:
  - `_Scored` also keeps the match's `MatchRow` and the market's three result chances with the margin removed, or None.
  - `_gaps(scored: Sequence[_Scored]) -> list[str]` takes the runs whose state starts with `pre-` and that have those chances, keeps the one with the latest `priced_at_utc` for each `event_id`, and prints the `MOST_GAPS = 10` largest by `gap.widest` over the baseline and the adjusted price.
  - The date is the kickoff's, as in Pending. The side is the team's name. `closer` compares the adjusted and the closing chance of the actual result as printed, to one decimal.
  - `_read_record` refuses a `priced_at_utc` that is not text, because the report now sorts by it.

- [x] **Step 4: Run the file again.** Expected: PASS, `test_every_committed_record_can_still_be_read` included.

- [x] **Step 5: Run everything,** as in Task 1, step 11.

- [x] **Step 6: Commit** `golazo/record.py` and `tests/test_record.py`: `feat: golazo score lists the largest gaps to the closing odds`

---

### Task 3: the skill runs it, and the documents say so

**Files:**
- Modify: `.claude/skills/match/SKILL.md`, `CLAUDE.md`, `README.md`, the design
- Test: `tests/test_agents.py`

**Interfaces:**
- Consumes: the three lines and the exit codes of `golazo gap` from Task 1, and the section name `Largest gaps` from Task 2.

- [x] **Step 1: Write the failing test,** in `tests/test_agents.py`

```python
def test_the_skill_ends_with_the_gap_and_keeps_it_from_the_workers():
    text = (ROOT / ".claude" / "skills" / "match" / "SKILL.md").read_text()
    before, finish = text.split("\n## Finish\n")
    steps = ("Run `golazo record <run>`", "git push origin HEAD", "Run `golazo gap <run>`", "Tell the owner the first line")
    places = [finish.index(step) for step in steps]
    assert places == sorted(places)
    assert "Run `golazo gap" not in before
    assert "- Give a worker the line that `golazo gap` printed, or anything from it, in this run or a later one." in before
    assert "If it exits with an error, the run still stands" in finish
    assert "never end the run: the check of an earlier run's folder in Live step 2, and `golazo gap` at Finish." in finish
    # On main the commit is skipped and the gap is not. The lines of check are kept for the step that shows them.
    assert "and go to step 5. Otherwise commit" in finish and "Keep its lines for step 6." in finish
    assert 'f"GAP ' in (ROOT / "golazo" / "gap.py").read_text()
```

If `gap.py` builds its lines another way, the last assertion may look for that text instead. It is there so that the skill and the code cannot name different lines.

- [x] **Step 2: Run it.** `$V/python -m pytest -q -p no:cacheprovider tests/test_agents.py`. Expected: the new test fails.

- [x] **Step 3: Change the skill.** The wording is exact.
  - What you may do, first bullet: after `` `golazo check` and `golazo record` `` the list becomes `` Run `golazo open`, `golazo sheet`, `golazo live`, `golazo check`, `golazo record` and, at Finish only, `golazo gap`, each on its own, … ``. The rest of the sentence stays.
  - What you must not do, a new bullet after "Tell a worker what another worker was given, wrote or got wrong.": `- Give a worker the line that `golazo gap` printed, or anything from it, in this run or a later one.`
  - Finish step 2: `Keep its lines for step 5.` becomes `Keep its lines for step 6.` Step 4 keeps `go to step 5`, which is now the gap.
  - A new Finish step 5: ``Run `golazo gap <run>`. It prints one line that begins with `GAP`: how far the run's price is from the market's. If it exits with an error, the run still stands: keep the error in place of the line.``
  - The old step 5 becomes step 6. Its first sentence ends: ``…any `CHANGED` lines, the line from step 5 word for word, and the path to `read.md`.`` Its last sentence becomes `Do not recap the argument, and do not explain the gap.`
  - When something fails, last bullet: its last sentence, on the check of an earlier run's folder, becomes ``Two commands are exceptions and never end the run: the check of an earlier run's folder in Live step 2, and `golazo gap` at Finish.``

- [x] **Step 4: Run the file again.** Expected: PASS.

- [x] **Step 5: Change the documents.** Each place, and what it must say:

| File | Place | Change |
|---|---|---|
| `CLAUDE.md` | Rules, "No worker sees bookmaker odds…" | No worker sees bookmaker odds, the line of `golazo gap` or the report of `golazo score`. `score` and `backtest` are for the owner. The dispatcher runs `gap` once the run is recorded, and only shows the owner its line |
| `README.md` | Commands | A row for `golazo gap RUN_DIR`: refused before `record`, writes nothing, warns from 12 points on either side, the baseline only in a live run, `GAP N/A` without odds. It can be run again by hand near kickoff |
| `README.md` | The run folder | `gap` reads `baseline.json` and `record.json` |
| `README.md` | Scoring | One more table, `Largest gaps`, with its columns, one row per match, and what `closer` compares. The number of tables in the sentence above the list goes up by one |
| `README.md` | Data sources, ESPN | Its summary also has one bookmaker's odds. Only `gap` reads them, after the read is written |
| The design | 2, Purpose | Add: since 2027-01-01 a finished run is compared with the market's price, for the owner only |
| The design | 3, both lines on odds | Prices are not used inside a run. They are read once it is recorded |
| The design | 6, "The payload carries bookmaker odds" | `result_odds` is the one reader. What was seen on 2027-01-01: the prices stay after kickoff and after the match, and the one match seen in play had its closing price at minute 89. 22 finished matches were within 1.6 points of the average closing odds, and 0.5 on average |
| The design | 8, the two run diagrams and the file table | `gap` after `record`, and the two files it reads |
| The design | 9 | A section for `golazo gap RUN_DIR`, after `record`: the three lines, the rule for the side, and the exit codes |
| The design | 15 | May do, must not do, step 7 of Before kickoff, and Failure, as in the skill |
| The design | 17 | The `Largest gaps` section, and the two rules on odds |
| The design | 20 | One threshold for every league and hour, measured on closing odds. Upgrade: one measured on prices from hours before |
| The design | 26, Odds | In `score`, `backtest` and `gap`. Never before the run is recorded |
| The design | 27 | One entry: why the warning exists (Hull v Leeds, 18.8 points), that the owner chose a command of its own that the run starts by itself, and that the judge is kept from it by instruction only |

Then run `grep -rnE "odds|backtest" README.md CLAUDE.md docs/superpowers/specs/2026-12-28-golazo-design.md` and correct any line that still says odds are read only by `score` and `backtest`. Lines about the season files' odds columns stay, because `gap` does not read those.

- [x] **Step 6: Run everything,** as in Task 1, step 11.

- [x] **Step 7: Try it on the real feed,** from the repository root:

```bash
$V/golazo gap runs/eng.1/2026-12-29-hull-city-v-leeds-united/150902-pre-expected
```

Expected, if ESPN still has the closing price: `GAP WARNING Leeds United: market 54.0%, baseline 35.2% (18.8 points), adjusted 38.7% (15.3 points)`. Run it on `201853-live-45` of the same match too, which ends after the baseline. Then `git status --short runs` prints nothing. Report what was printed, also when it differs.

- [x] **Step 8: Commit** the skill, `CLAUDE.md`, `README.md`, the design of 2026-12-28 and `tests/test_agents.py`: `feat: a run ends by showing the owner the gap to the market`

## After the last task

In the desktop app a session in a worktree reads the skill from the main checkout. Until this is merged and the main checkout has it, `/match` in such a session ends without the gap. Tell the owner.

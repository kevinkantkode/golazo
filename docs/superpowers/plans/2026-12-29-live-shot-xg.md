# Shot xG in a Live Run Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `golazo live` prints, for each side, a `shot xG` figure by 15-minute band and in total, worked out in Python from the shot positions in the feed's commentary.

**Architecture:** A new pure module values one shot from its position. The feed parser keeps each play's position. `golazo/live.py` sums the values by side and band beside the counts it already makes, and prints one more column and three kinds of line under the By period table. Nothing in pricing reads the figure.

**Tech Stack:** Python 3.11+, standard library only (`math`). Tests with `pytest`, lint with `ruff`, types with `mypy`.

**Spec:** `docs/superpowers/specs/2026-12-29-live-shot-xg-design.md`. Read it before any task. The main design is `docs/superpowers/specs/2026-12-28-golazo-design.md`.

**Status:** Built. After it was, the figure was refitted, so the constants, the values in the sample tests and the printed note here are the first ones. The design and the code are the authority.

## Global Constraints

- The branch is `kevin-claude/recursing-chatelet-51379c`, at `ef7012a` when this plan was written.
- No implementer commits, stages or stashes. Each task ends by reporting the files it changed. The controller commits after review.
- Tools are not on `PATH`. Run them from the repo root as `$PY -m pytest -p no:cacheprovider`, `$PY -m ruff check .` and `$PY -m mypy golazo`, with `PY=/private/tmp/claude-501/s/412199867591/scratchpad/venv/bin/python`. If that file is gone, rebuild it: `uv venv --python 3.13 <folder>` and then `uv pip install --python <folder>/bin/python pytest ruff mypy requests types-requests`.
- Every task ends with the whole suite, `ruff` and `mypy` clean. The suite had 1,382 tests before this plan, all passing, with `ruff` and `mypy` clean.
- The figure's name is exactly `shot xG`. It is never called xG alone.
- No new dependency. No change to `live.json`, `priced.md`, `record.json`, the sheet or `golazo check`.
- A naive constant carries a `# ponytail:` comment with its ceiling and its upgrade (`CLAUDE.md`).
- Test names are sentences, as in the files they join. Lines are at most 120 characters. `ruff` does not check this: E501 is ignored in `pyproject.toml`.
- Worker prompts are written in short plain sentences, like the ones around them. No em dash, and no sentence that sets up a contrast with "not X, but Y".

## Review Focus

Inputs the design implies and that are most likely to bite. Each has its test in the task named.

1. **A position that is not a usable number**: missing, `null`, a string, a boolean, below 0 or above 100. It is no position, the shot has no value, and nothing crashes (Task 2, `test_a_position_that_is_not_a_number_on_the_pitch_is_no_position`).
2. **A shot on the goal line**, between the posts or outside them. The value stays a chance between 0 and 1 (Task 1, `test_a_shot_on_the_goal_line_is_still_a_chance`).
3. **One side with no position for any shot, the other with all of them.** The first reads `N/A` in the band and the total and gets the line that says so. The second is untouched (Task 2, `test_a_side_whose_shots_have_no_position_reads_as_unknown`).
4. **Commentary with shots for nobody.** Both sides read `0.00`, which is true, and no shot is said to be left out (Task 2, `test_no_shots_is_zero_and_not_unknown`).
5. **Bands that round up while the total does not.** The total is the sum before rounding (Task 2, `test_the_total_is_summed_before_it_is_rounded`).

---

### Task 1: The value of one shot

**Files:**
- Create: `golazo/shotxg.py`
- Test: `tests/test_shotxg.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `shotxg.PENALTY: float`, equal to `0.78`.
  - `shotxg.shot_value(x: float, y: float, *, header: bool = False) -> float`. The value of a shot that is not a penalty. `x` and `y` are the feed's, each from 0 to 100.
  - `shotxg.play_value(kind: str, x: float | None, y: float | None, text: str) -> float | None`. `PENALTY` when `kind` starts with `penalty`. Otherwise `None` when `x` or `y` is `None`. Otherwise `shot_value(x, y, header="header" in text.lower())`.

- [ ] **Step 1: Write the failing tests** in `tests/test_shotxg.py`

```python
import pytest

from golazo import shotxg

SPOT = (88.5, 50.0)


@pytest.mark.parametrize(
    "x, y, header, value",
    [
        (88.5, 50, False, 0.148), (88.5, 50, True, 0.043), (94.2, 50, False, 0.375), (83.0, 50, False, 0.076),
        (90.0, 30, False, 0.066), (90.0, 70, False, 0.066), (97.0, 36, False, 0.110),
    ],
)
def test_the_values_of_the_design(x, y, header, value):
    assert shotxg.shot_value(x, y, header=header) == pytest.approx(value, abs=0.0005)


def test_a_shot_on_the_goal_line_is_still_a_chance():
    assert shotxg.shot_value(100, 50) == pytest.approx(0.959, abs=0.0005)
    assert shotxg.shot_value(100, 20) == pytest.approx(0.035, abs=0.0005)
    assert 0 < shotxg.shot_value(0, 0) < 0.001


def test_a_shot_from_nearer_the_goal_is_worth_more():
    assert shotxg.shot_value(94.2, 50) > shotxg.shot_value(88.5, 50) > shotxg.shot_value(83.0, 50)


@pytest.mark.parametrize("kind, x, y", [("penalty---scored", 88.5, 50.0), ("penalty---saved", None, None),
                                        ("penalty---missed", 10.0, 10.0), ("penalty---hit-woodwork", None, 50.0)])
def test_a_penalty_is_worth_the_same_wherever_the_feed_puts_it(kind, x, y):
    assert shotxg.play_value(kind, x, y, "") == shotxg.PENALTY == 0.78


@pytest.mark.parametrize("x, y", [(None, 50.0), (88.5, None), (None, None)])
def test_a_shot_with_no_position_has_no_value(x, y):
    assert shotxg.play_value("shot-blocked", x, y, "") is None


@pytest.mark.parametrize(
    "text, value",
    [
        ("Attempt missed. A (Home) header from the centre of the box misses to the left.", 0.043),
        ("Attempt saved. A (Home) Header from the centre of the box is saved.", 0.043),
        ("Attempt saved. A (Home) right footed shot is saved. Assisted by B with a headed pass.", 0.148),
        ("", 0.148),
    ],
)
def test_a_header_is_told_by_the_word_in_the_text(text, value):
    assert shotxg.play_value("shot-off-target", *SPOT, text) == pytest.approx(value, abs=0.0005)
```

- [ ] **Step 2: Run them and see them fail**

Run: `$PY -m pytest -p no:cacheprovider tests/test_shotxg.py -q`
Expected: an import error, because `golazo/shotxg.py` does not exist.

- [ ] **Step 3: Write `golazo/shotxg.py`**

The geometry is fixed by the design, so it is given here. The constants were fitted in this frame and hold only in it.

```python
PITCH_LENGTH, PITCH_WIDTH, GOAL_WIDTH = 105.0, 68.0, 7.32
INTERCEPT, PER_METRE, PER_RADIAN, HEADER = -1.6909, -0.0800, 1.5389, -1.3407
PENALTY = 0.78

along = (100 - x) / 100 * PITCH_LENGTH
across = (y - 50) / 100 * PITCH_WIDTH
metres = math.hypot(along, across)
angle = math.atan2(GOAL_WIDTH * along, along**2 + across**2 - (GOAL_WIDTH / 2) ** 2)
if angle < 0:
    angle += math.pi
z = INTERCEPT + PER_METRE * metres + PER_RADIAN * angle + HEADER * header
value = 1 / (1 + math.exp(-z))
```

The module's docstring and the `# ponytail:` comment beside the constants say, in the repo's plain style:

- What it is: golazo's own figure, not the season file's xG.
- How the constants were got: a logistic fit on 2026-12-29, on the 4,411 shots that were not penalties in the 160 Premier League matches of 2026/27 in the season file, of which 406 were goals.
- That the feed's scale is not even, so `metres` is a fitted measure: the feed's penalty spot is at `x` 88.5, which is 12.1 here.
- Ceiling: nothing of defenders, the goalkeeper or the kind of chance; one league and half a season; a direct free kick is valued as open play. The feed's words `direct free kick` are not read, because it writes them only on a miss.
- Upgrade: refit on all five leagues, and back-test whether a half-time figure improves the price of the second half.
- `PENALTY` is the usual published conversion rate.

- [ ] **Step 4: Run the tests and see them pass**

Run: `$PY -m pytest -p no:cacheprovider tests/test_shotxg.py -q`
Expected: 20 passed.

- [ ] **Step 5: Run everything**

Run: `$PY -m pytest -p no:cacheprovider -q && $PY -m ruff check . && $PY -m mypy golazo`
Expected: 1,402 passed, `All checks passed!`, and `Success: no issues found in 23 source files`.

- [ ] **Step 6: Hand over.** Report the two files. Do not commit.

---

### Task 2: Positions from the feed, the penalty count, and the By period table

**Files:**
- Modify: `golazo/data/espn.py` (`Play`, `_play`)
- Modify: `golazo/live.py` (`ON_TARGET`, `SHOTS`, new constants, `band_xg`, `_by_period`)
- Test: `tests/test_espn_summary.py`, `tests/test_live.py`

**Interfaces:**
- Consumes: `shotxg.play_value(kind, x, y, text) -> float | None` and `shotxg.PENALTY` from Task 1.
- Produces:
  - `espn.Play` gains two fields after `text`: `x: float | None = None` and `y: float | None = None`. The defaults keep every existing `Play(minute, added, kind, team, text)` valid.
  - `live.SHOT_XG = "shot xG"`.
  - `live.SHOT_XG_NOTE`, the exact line below.
  - `live.ShotXG`, a dataclass with `value: float = 0.0`, `known: int = 0`, `unknown: int = 0`, and a property `shown -> float | None` that is `None` when `unknown` is not zero and `known` is zero, and `value` otherwise.
  - `live.band_xg(s: Summary) -> dict[str, list[ShotXG]]`: six per side, keyed by side name, home first, as `band_counts` is.

**Rules that the tests pin:**

- `_play` reads `play["fieldPositionX"]` and `play["fieldPositionY"]`. A position counts only when both are an `int` or a `float`, not a `bool`, and both are from 0 to 100. Otherwise `x` and `y` are both `None`.
- `ON_TARGET = ("shot-on-target", "goal", "penalty---scored", "penalty---saved")`.
- `SHOTS = (*ON_TARGET, "shot-off-target", "shot-blocked", "shot-hit-woodwork", "penalty---missed", "penalty---hit-woodwork")`. The comment above it stays true: an own goal is no shot.
- `band_xg` goes over the plays that `band_counts` counts as shots, skips the plays it skips, and refuses the team it refuses. Share that loop. Do not copy it. A play whose `play_value` is `None` adds one to `unknown`. Any other adds its value and one to `known`.
- `band_counts` keeps its shape: three whole numbers per band.
- The table's columns for each side, in order: `shots`, `on target`, `shot xG`, `corners`. A `shot xG` cell is `fmt(band.shown)`, which prints two places, or `N/A` for `None`.
- Under the table, in this order:
  1. An empty line, then `LATE_COMMENTARY`, as today.
  2. `shot xG so far: <home>: <total>, <away>: <total>`. A side's total follows the rule of `shown` over all its shots, and its value is summed before rounding.
  3. `SHOT_XG_NOTE`.
  4. For each side with a shot of no value, home first: `shot xG leaves out 1 shot by <side> that the feed gave no position for`, or `2 shots by <side>` and so on.
- `SHOT_XG_NOTE` is exactly: `shot xG is golazo's own figure, from where each shot in the commentary was taken and whether it was a header, with a penalty at 0.78. A shot the commentary does not have yet is not in it. It is not the xG in the sheet's Scoring section, which is the season file's, and it has run 11 to 17% below that one, by league`. Build the `0.78` in it from `shotxg.PENALTY`, so the two cannot drift.
- When the commentary cannot be counted, By period is `commentary not available` and nothing else, as today.

- [ ] **Step 1: Write the failing tests for the feed** in `tests/test_espn_summary.py`

```python
def test_a_shot_play_carries_its_position(post):
    blocked = next(p for p in post.plays if p.kind == "shot-blocked")
    assert (blocked.minute, blocked.team, blocked.x, blocked.y) == (5, "Crystal Palace", 81.5, 37.2)


@pytest.mark.parametrize("x", ["missing", None, "81.5", True, 100.5, -0.1])
@pytest.mark.parametrize("field", ["fieldPositionX", "fieldPositionY"])
def test_a_position_that_is_not_a_number_on_the_pitch_is_no_position(web, field, x):
    def change(raw):
        play = next(line["play"] for line in raw["commentary"] if (line.get("play") or {}).get("type", {}).get("type") == "shot-blocked")
        if x == "missing":
            del play[field]
        else:
            play[field] = x

    blocked = next(p for p in altered(web, change).plays if p.kind == "shot-blocked")
    assert (blocked.x, blocked.y) == (None, None)


def test_the_edges_of_the_pitch_are_on_it(web):
    def change(raw):
        play = next(line["play"] for line in raw["commentary"] if (line.get("play") or {}).get("type", {}).get("type") == "shot-blocked")
        play["fieldPositionX"], play["fieldPositionY"] = 100, 0

    blocked = next(p for p in altered(web, change).plays if p.kind == "shot-blocked")
    assert (blocked.x, blocked.y) == (100, 0)
```

Wrap the long lines to 120 characters.

- [ ] **Step 2: Write the failing tests for the table** in `tests/test_live.py`

New tests. `LATE` below stands for `live.LATE_COMMENTARY`, and `under` for a helper that returns `section(text, "By period").splitlines()`.

```python
def test_a_penalty_that_is_not_scored_is_a_shot():
    plays = (Play(9, 0, "penalty---saved", "Home", ""), Play(12, 0, "penalty---missed", "Home", ""),
             Play(14, 0, "penalty---hit-woodwork", "Home", ""))
    s = make_summary(state="in", clock=(30, 0), plays=plays)
    assert live.band_counts(s)["Home"][0] == {"shots": 3, "on_target": 1, "corners": 0}
    assert live.band_xg(s)["Home"][0] == live.ShotXG(value=pytest.approx(3 * 0.78), known=3, unknown=0)


def test_shot_xg_of_a_real_match(tmp_path, in_play, monkeypatch):
    by_side = live.band_xg(in_play)
    palace = [0.0515, 0.0844, 0.0858, 0.0536, 0.0484, 0.0657]
    arsenal = [0.0, 0.0670, 0.2843, 0.0, 0.2888, 0.0752]
    assert [b.shown for b in by_side["Crystal Palace"]] == pytest.approx(palace, abs=0.0005)
    assert [b.shown for b in by_side["Arsenal"]] == pytest.approx(arsenal, abs=0.0005)
    assert all(b.unknown == 0 for bands in by_side.values() for b in bands)
    text, _ = built(tmp_path, monkeypatch, in_play)
    lines = section(text, "By period").splitlines()
    assert lines[0] == ("| minutes | Crystal Palace shots | Crystal Palace on target | Crystal Palace shot xG"
                        " | Crystal Palace corners | Arsenal shots | Arsenal on target | Arsenal shot xG | Arsenal corners |")
    assert lines[-3:] == [live.LATE_COMMENTARY, "shot xG so far: Crystal Palace: 0.39, Arsenal: 0.72", live.SHOT_XG_NOTE]


def test_a_side_whose_shots_have_no_position_reads_as_unknown(tmp_path, monkeypatch):
    plays = (Play(9, 0, "shot-blocked", "Home", ""), Play(10, 0, "shot-on-target", "Away", "", 88.5, 50.0))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(12, 0), plays=plays))
    assert section(text, "By period").splitlines()[2:] == [
        "| 0-15 | 1 | 0 | N/A | 0 | 1 | 1 | 0.15 | 0 |", "", live.LATE_COMMENTARY,
        "shot xG so far: Home: N/A, Away: 0.15", live.SHOT_XG_NOTE,
        "shot xG leaves out 1 shot by Home that the feed gave no position for"]


def test_a_band_with_some_positions_shows_the_sum_of_those(tmp_path, monkeypatch):
    plays = (Play(9, 0, "shot-blocked", "Home", ""), Play(10, 0, "shot-off-target", "Home", "", 88.5, 50.0),
             Play(11, 0, "shot-blocked", "Home", ""), Play(20, 0, "shot-blocked", "Away", ""))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(25, 0), plays=plays))
    lines = section(text, "By period").splitlines()
    assert lines[2:4] == ["| 0-15 | 3 | 0 | 0.15 | 0 | 0 | 0 | 0.00 | 0 |", "| 16-30 | 0 | 0 | 0.00 | 0 | 1 | 0 | N/A | 0 |"]
    assert lines[-4:] == ["shot xG so far: Home: 0.15, Away: N/A", live.SHOT_XG_NOTE,
                          "shot xG leaves out 2 shots by Home that the feed gave no position for",
                          "shot xG leaves out 1 shot by Away that the feed gave no position for"]


def test_a_penalty_has_its_value_without_a_position_and_an_own_goal_has_none(tmp_path, monkeypatch):
    plays = (Play(9, 0, "penalty---saved", "Home", ""), Play(12, 0, "own-goal", "Away", "", 98.5, 46.4))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(14, 0), plays=plays))
    lines = section(text, "By period").splitlines()
    assert lines[2] == "| 0-15 | 1 | 1 | 0.78 | 0 | 0 | 0 | 0.00 | 0 |"
    assert lines[-2:] == ["shot xG so far: Home: 0.78, Away: 0.00", live.SHOT_XG_NOTE]


def test_no_shots_is_zero_and_not_unknown(tmp_path, monkeypatch):
    plays = (Play(9, 0, "corner-awarded", "Home", "Corner."),)
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(12, 0), plays=plays))
    assert section(text, "By period").splitlines()[2:] == [
        "| 0-15 | 0 | 0 | 0.00 | 1 | 0 | 0 | 0.00 | 0 |", "", live.LATE_COMMENTARY,
        "shot xG so far: Home: 0.00, Away: 0.00", live.SHOT_XG_NOTE]


def test_the_total_is_summed_before_it_is_rounded(tmp_path, monkeypatch):
    # Three shots worth 0.0761 each: 0.08 in each band, and 0.23 together.
    plays = tuple(Play(minute, 0, "shot-off-target", "Home", "", 83.0, 50.0) for minute in (9, 20, 40))
    text, _ = built(tmp_path, monkeypatch, make_summary(state="in", clock=(44, 0), plays=plays))
    lines = section(text, "By period").splitlines()
    assert [line.split(" | ")[3] for line in lines[2:5]] == ["0.08", "0.08", "0.08"]
    assert "shot xG so far: Home: 0.23, Away: 0.00" in lines
```

Existing tests to change:

- `test_the_bands_reached_so_far`: its shot has no position, so the expected lines become
  `"| 0-15 | 1 | 0 | N/A | 0 | 0 | 0 | 0.00 | 0 |", "", LATE, "shot xG so far: Home: N/A, Away: 0.00", live.SHOT_XG_NOTE, "shot xG leaves out 1 shot by Home that the feed gave no position for"`.
- `test_a_play_ahead_of_the_clock_is_still_shown`: assert that `"| 31-45+ | 0 | 0 | 0.00 | 0 | 0 | 0 | 0.00 | 1 |"` is among the lines, and no longer index from the end.
- `test_a_real_match_in_play`: add that the first three bands of `band_xg` are `pytest.approx([0.1223, 0.2163, 0.0528], abs=0.0005)` for the home side and `pytest.approx([0.0162, 0.1011, 0.0674], abs=0.0005)` for the away side, that the two sides' values sum to `pytest.approx([0.3914, 0.1848], abs=0.0005)`, and that no band has an unknown shot. Both fixtures are one match with the same 14 shots, all in the first half.

`test_band_counts` and `test_a_scored_penalty_is_a_shot_on_target_and_an_own_goal_is_not` must pass unchanged.

- [ ] **Step 3: Run them and see them fail**

Run: `$PY -m pytest -p no:cacheprovider tests/test_espn_summary.py tests/test_live.py -q`
Expected: the new and changed tests fail, on `Play` having no `x`, on `live.band_xg` and on the table rows. Every other test passes.

- [ ] **Step 4: Add `x` and `y` to `Play` and read them in `_play`**, in `golazo/data/espn.py`, by the first rule above.

- [ ] **Step 5: Change `ON_TARGET` and `SHOTS`, and add `SHOT_XG`, `SHOT_XG_NOTE`, `ShotXG` and `band_xg`**, in `golazo/live.py`.

- [ ] **Step 6: Print the column and the lines in `_by_period`**, by the rules above.

- [ ] **Step 7: Run the two files and see them pass**

Run: `$PY -m pytest -p no:cacheprovider tests/test_espn_summary.py tests/test_live.py -q`
Expected: all pass.

- [ ] **Step 8: Run everything**

Run: `$PY -m pytest -p no:cacheprovider -q && $PY -m ruff check . && $PY -m mypy golazo`
Expected: all pass and both tools are clean. If a test outside these two files fails because it pinned a By period line, bring its expected line up to date and name it in the report.

- [ ] **Step 9: Hand over.** Report the files changed. Do not commit.

---

### Task 3: What the workers are told

**Files:**
- Modify: `.claude/agents/match-reader.md`, `.claude/agents/advocate.md`, `.claude/agents/judge.md`, `.claude/agents/wildcard.md`
- Test: `tests/test_agents.py`

**Interfaces:**
- Consumes: `live.SHOT_XG` from Task 2.
- Produces: nothing that code uses.

- [ ] **Step 1: Write the failing test** in `tests/test_agents.py`, beside `test_the_workers_name_the_live_labels_as_the_code_prints_them`

```python
def test_the_workers_are_told_what_shot_xg_is_and_what_it_is_not():
    prompts = {name: frontmatter(name)[1] for name in ("match-reader", "advocate", "wildcard", "judge")}
    for name, prompt in prompts.items():
        assert f"`{live.SHOT_XG}`" in prompt, name
        assert "It is not the xG on the sheet." in prompt, name
        short = "the goals in this match against it"
        assert short in prompt, name
        assert prompt.count(short) == prompt.count(f"{short} as a sign of what comes next"), name
    for name in ("advocate", "judge"):
        assert "are the same shots, measured three ways" in prompts[name], name
        assert "for periods that overlap" in prompts[name], name
    assert "An `in-play` proposal may rest on them." in prompts["advocate"]
    assert "Reject a proposal whose fact compares the two" in prompts["judge"]
    assert f"`{live.SHOT_XG} so far`" in prompts["match-reader"]
    assert "Do not work one out." in prompts["match-reader"]
    for name in ("match-reader", "judge"):
        assert "the feed gave no position for the shots" in prompts[name], name
    for name in ("match-reader", "advocate", "judge"):
        assert f"`{live.SHOT_XG} leaves out`" in prompts[name], name
    assert "argues few chances from a figure" in prompts["judge"]
    assert "A penalty that is not scored is a shot, and a saved one is on target. An own goal is not a shot." in prompts["match-reader"]
    assert "Do not write a `FRAGILE` line on it" in prompts["wildcard"]
```

- [ ] **Step 2: Run it and see it fail**

Run: `$PY -m pytest -p no:cacheprovider tests/test_agents.py -q -k shot_xg`
Expected: 1 failed, on the first prompt.

- [ ] **Step 3: Add the sentences.** The text below is fixed. Where it goes is given for each.

`match-reader.md`, at the end of item 1, **Chances by period**:

> The table has a `shot xG` column for each side too, and the line `shot xG so far` under it gives each side's total. Quote both beside the counts, by that name. `shot xG` is the tool's own figure for the chances a side has had, worked out from where each shot was taken. It is not the xG on the sheet. Do not compare the two, do not subtract one from the other, and do not set the goals in this match against it as a sign of what comes next. `N/A` in that column or in that line means that the feed gave no position for the shots. It does not mean that there were no chances: say that it is not available, and do not write none or zero. When a line under the table begins `shot xG leaves out`, the shots it counts are not in that side's figure: say how many, beside the total.

`match-reader.md`, in item 2, **Last 15 minutes**, after "These are the only counts you make yourself.":

> A penalty that is not scored is a shot, and a saved one is on target. An own goal is not a shot.

`match-reader.md`, at the end of item 2:

> `live.md` has no `shot xG` for this period. Do not work one out.

`advocate.md`, two bullets after the one that begins "Two measures of the same thing are one reason":

> - In a live run, the shots, the shots on target and the `shot xG` in `live.md` are the same shots, measured three ways. For one period, or for periods that overlap, they are one fact and one reason. An `in-play` proposal may rest on them.
> - `shot xG` is the tool's own figure for the chances a side has had, worked out from where each shot was taken. It is not the xG on the sheet. Do not compare the two, do not subtract one from the other, and do not set the goals in this match against it as a sign of what comes next. When a line in `live.md` begins `shot xG leaves out`, that side's figure is too low by those shots: say so in the fact, and do not argue from it, or from `N/A`, that the side has had few chances.

`judge.md`, two checks after **One fact, one move**:

> - **The shots, three ways.** In a live run, the shots, the shots on target and the `shot xG` in `live.md` are the same shots, measured three ways. For one period, or for periods that overlap, they are one fact.
> - **Shot xG.** `shot xG` in `live.md` is the tool's own figure for the chances a side has had, worked out from where each shot was taken. It is not the xG on the sheet. Reject a proposal whose fact compares the two, subtracts one from the other, or sets the goals in this match against it as a sign of what comes next. Reject a proposal that argues few chances from a figure that a `shot xG leaves out` line says is incomplete, or from `N/A`.

`judge.md`, in the rules for the read, after the sentence that ends "the counts you take from it and from `match-so-far.md`.":

> Give `shot xG` by that name, with that minute. Do not compare it with the xG on the sheet, and do not set the goals in this match against it as a sign of what comes next. `N/A` there means that the feed gave no position for the shots. When a line in `live.md` begins `shot xG leaves out`, say so, once, where you give that side's figure.

`wildcard.md`, as its own paragraph after the list under **1. Flag where the baseline is thin**:

> In a live run, `shot xG` in `live.md` is the tool's own figure for the chances a side has had in this match. It is not the xG on the sheet. Do not write a `FRAGILE` line on it, do not compare the two, and do not set the goals in this match against it as a sign of what comes next.

- [ ] **Step 4: Run the prompt tests and see them pass**

Run: `$PY -m pytest -p no:cacheprovider tests/test_agents.py -q`
Expected: all pass.

- [ ] **Step 5: Run everything**

Run: `$PY -m pytest -p no:cacheprovider -q && $PY -m ruff check . && $PY -m mypy golazo`
Expected: all pass and both tools are clean.

- [ ] **Step 6: Hand over.** Report the files changed. Do not commit.

---

### Task 4: The documents

**Files:**
- Modify: `README.md`
- Modify: `docs/superpowers/specs/2026-12-28-golazo-design.md`
- Modify: `docs/superpowers/plans/2026-12-28-golazo.md`, two descriptive lines only

**Interfaces:**
- Consumes: the names and lines of Tasks 1 to 3, as built.
- Produces: nothing.

No test pins these lines, so the check is the whole suite and a reading against the code. Write in the plain style of the text around each change.

- [ ] **Step 1: `README.md`.** Where it describes `golazo live` and a live run, say in one or two sentences that `live.md` gives each side a `shot xG` by 15-minute band and in total, that it is golazo's own figure from the feed's shot positions and not the season file's xG, and that no price is worked out from it.

- [ ] **Step 2: The main design**, each in the section named:

| Section | Change |
|---|---|
| 6, the ESPN findings | Beside the line that says xG appears for one leading shooter: every shot play in `commentary` has `fieldPositionX` and `fieldPositionY`, from 0 to 100, towards the goal attacked, in finished matches and in the one watched in play. Beside "Not yet seen in play": the play types of a penalty that is not scored have been seen in finished matches, and name the three |
| 9, `golazo live`, By period | The `shot xG` column, the three kinds of line under the table, `N/A`, and that a penalty that is not scored is a shot |
| 14, the rows of the four workers | What Task 3 told each of them, in a clause or two |
| 20, Known simplifications | One row: the shot xG fit, its ceiling and its upgrade, as in `golazo/shotxg.py` |
| 22, Tests, under Sheet and live | The values of the design, a position that is no position, a penalty that is not scored, and the three states of a band: a value, `0.00` and `N/A` |
| 27, Decided after the draft | One line: what was decided, the measurement behind it in a sentence, and the path of the short design |

- [ ] **Step 3: The first build plan.** In `docs/superpowers/plans/2026-12-28-golazo.md`, bring up to date only the line that lists the constants of `live` that the prompts quote and the line that describes the By period table. Leave its sample tests as they are: they are a record.

- [ ] **Step 4: Run everything**

Run: `$PY -m pytest -p no:cacheprovider -q && $PY -m ruff check . && $PY -m mypy golazo`
Expected: all pass and both tools are clean.

- [ ] **Step 5: Hand over.** Report the files changed. Do not commit. The two files under `docs/superpowers` are left for the owner, or committed right before the pull request.

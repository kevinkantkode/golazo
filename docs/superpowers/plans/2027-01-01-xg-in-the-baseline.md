# xG in the Baseline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The baseline gives the season file's xG 40% of the weight in every match that has it, no worker argues from goals against xG any more, and the evidence can be run again with one command.

**Architecture:** One new setting, `xg_weight`, mixes xG into what the fit observes. It lands at 0, where every price is the one of today, and is turned on only after a saved script has reproduced the measurement. The sheet, the priced file and `golazo backtest` say what the weight is and how many matches had xG. The past shots are kept in `scripts/shots/` with the side that took them, and `scripts/backtest_xg.py` rebuilds `shot xG` from them.

**Tech Stack:** Python 3.11+, standard library and `requests` only. `pytest`, `ruff`, `mypy --strict`.

**Spec:** `docs/superpowers/specs/2027-01-01-xg-in-the-baseline-design.md`. Read it before any task. The main design is `docs/superpowers/specs/2026-12-28-golazo-design.md`.

## Global Constraints

- Work on a branch in a worktree, never on `main`. The base is `86a8903`.
- No implementer commits, stages or stashes. Each task ends by reporting the files it changed. The controller commits after review. The spec and this plan are left for the owner to commit. They are untracked in the main checkout, so copy both into the worktree at the start.
- Nothing here has states, retries or more than one actor, so there is no event table.
- Tools are not on `PATH`. Build an environment once, in the worktree: `~/.local/bin/uv venv --python 3.13 .venv`, then `~/.local/bin/uv pip install --python .venv/bin/python "pytest>=8.0" "pytest-cov>=5.0" "ruff==0.17.8" "mypy==2.5.0" requests types-requests`. `.venv/` is ignored by git. Commands below write `$PY` for `.venv/bin/python`.
- Every task ends with these clean, run side by side: `$PY -m pytest -p no:cacheprovider -q --cov`, `$PY -m ruff check .`, `$PY -m ruff format --check .`, `$PY -m mypy`. Before this plan the suite has 1,504 tests, all passing in about 12 seconds. Coverage of `golazo/` must not fall under 98%.
- The code must run on Python 3.11.
- No new dependency. Tests use no network.
- `shot xG` is golazo's own figure and is never called xG alone. `golazo/shotxg.py` does not change, and its `CONSTANTS` must not move.
- A naive constant carries a `# ponytail:` comment with its ceiling and its upgrade.
- Test names are sentences, as in the files they join.
- Worker prompts are short plain sentences, like the ones around them, with no em dash. Where this plan gives their words, use exactly those.
- The fetched shots are in the main checkout and not in the worktree: `/Users/kevinshi/Projects/golazo/.cache/issue-8/shots/`. Read them there. Never change or delete them.
- Do not touch `.DS_Store` files, `.claude/rules/` or anything under `runs/`.

## Review Focus

Inputs the design implies and that are most likely to bite. Each has its test in the task named.

1. **An xG of exactly 0.0.** It is a figure, and it counts in the fit (Task 1, `test_an_xg_of_zero_is_an_xg` and `test_an_xg_of_zero_counts_in_the_fit`).
2. **A run folder from before this change.** It has no `xg_weight`, still reads, and prices as it did (Task 2, `test_a_baseline_from_before_xg_was_used_reads_as_a_weight_of_zero`).
3. **A season file that stops giving xG.** The run goes on, and the sheet says `0 of` (Task 2, `test_the_baseline_shows_when_no_match_has_xg`).
4. **`--xg-weight` on a past season, whose file has no xG.** Nothing changes, and the output shows why (Task 3, `test_a_season_without_xg_says_so_and_the_weight_changes_nothing`).
5. **A past match whose shots are missing or have no side.** It has no `shot xG`, which is not a `shot xG` of 0 (Task 5, `test_a_match_without_usable_shots_has_no_figure`).

---

### Task 1: The fit takes xG

**Files:**
- Modify: `golazo/model.py` (`FitSettings`, `fit`, `load_settings`), `golazo/fit_settings.json`, `golazo/data/history.py` (an xG cell that is not a finite number from 0 up is read as missing, as `_price` does with impossible odds)
- Test: `tests/test_model.py`, `tests/test_history.py`

**Interfaces:**
- Produces:
  - `FitSettings(half_life_days: float, goal_weight: float, xg_weight: float = 0.0)`
  - `model.has_xg(row: MatchRow) -> bool`: both sides' xG are there.
  - `fit_settings.json` has `"xg_weight": 0.0` after `goal_weight`. Task 6 turns it to 0.4.

- [ ] **Step 1: Write the failing tests** in `tests/test_model.py`. Add `from dataclasses import replace`.

```python
def strengths(f):
    return f.attack, f.defence, f.home_advantage, f.rho


def test_xg_takes_its_share_of_the_blend():
    f = model.fit("eng.1", ROWS, AS_OF, FitSettings(NO_DECAY, 0.5, 0.4))
    xg = sum(r.home_xg for r in ROWS if r.home == "359") + sum(r.away_xg for r in ROWS if r.away == "359")
    goals_and_shots = 0.5 * 28 + 0.5 * 81 * 453 / 1423
    assert fitted_for(f, "359") == pytest.approx(0.6 * goals_and_shots + 0.4 * xg, abs=1e-6)


def test_matches_with_and_without_xg_are_fitted_together():
    mixed = [replace(r, home_xg=None, away_xg=None) if i % 2 else r for i, r in enumerate(ROWS)]
    f = model.fit("eng.1", mixed, AS_OF, FitSettings(NO_DECAY, 1.0, 0.4))
    wanted = 0.0
    for r in mixed:
        if "359" in (r.home, r.away):
            goals, xg = (r.home_goals, r.home_xg) if r.home == "359" else (r.away_goals, r.away_xg)
            wanted += goals if xg is None else 0.6 * goals + 0.4 * xg
    assert fitted_for(f, "359") == pytest.approx(wanted, abs=1e-6)


@pytest.mark.parametrize("xg", [(None, None), (1.2, None), (None, 0.7)])
def test_a_match_without_xg_for_both_sides_is_fitted_as_before(xg):
    bare = [replace(r, home_xg=xg[0], away_xg=xg[1]) for r in ROWS]
    before = model.fit("eng.1", bare, AS_OF, FitSettings(365, 0.6))
    assert strengths(model.fit("eng.1", bare, AS_OF, FitSettings(365, 0.6, 0.4))) == strengths(before)


def test_a_weight_of_zero_is_the_fit_without_xg():
    bare = [replace(r, home_xg=None, away_xg=None) for r in ROWS]
    assert strengths(model.fit("eng.1", ROWS, AS_OF, FitSettings(365, 0.6, 0.0))) == strengths(
        model.fit("eng.1", bare, AS_OF, FitSettings(365, 0.6))
    )


def test_an_xg_of_zero_is_an_xg():
    nil = replace(ROWS[0], home_xg=0.0, away_xg=0.0)
    assert model.has_xg(nil) and not model.has_xg(replace(nil, away_xg=None))


def test_an_xg_of_zero_counts_in_the_fit():
    nil = [replace(r, home_xg=0.0) for r in ROWS]
    f = model.fit("eng.1", nil, AS_OF, FitSettings(NO_DECAY, 1.0, 0.4))
    assert sum(f.rates(r.home, r.away)[0] for r in ROWS) == pytest.approx(0.6 * 253, abs=1e-6)


@pytest.mark.parametrize("xg_weight", [-0.1, 1.1, float("nan")])
def test_an_xg_weight_must_be_a_share(xg_weight):
    with pytest.raises(GolazoError, match="^xG weight must be between 0 and 1$"):
        FitSettings(365, 0.6, xg_weight)
```

  In the settings tests: `WHOLE` becomes `{"half_life_days": 240, "goal_weight": 0.6, "xg_weight": 0.3, "promoted_prior": [0.8, 1.2]}`, which also adds the case of a missing key. Add the case `(json.dumps(WHOLE | {"xg_weight": "0.4"}), "'xg_weight' must be a number, not '0.4'")`. The last assertion of that test becomes `== (FitSettings(240, 0.6, 0.3), (0.8, 1.2))`.

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_model.py`. Expected: the new tests fail, because `FitSettings` takes two values and `has_xg` does not exist.

- [ ] **Step 3: Implement.** For a row with `has_xg`, each side's observation is `(1 - xg_weight) * base + xg_weight * xG`, where `base` is today's blend. For any other row it is `base`, untouched, so that it is equal to the last digit. Everything else in `fit` stays on actual goals and shots: `goals_per_sot`, `rho`, the promoted teams. `promoted_prior` keeps its weight of 0 by the default.

  Replace the `ponytail:` comment in `fit` with:

```python
    # ponytail: one xG weight for the five leagues, chosen on shot xG, because the season files have xG
    # from 2026/27 on only. docs/baseline-xg.md has the measurement. Upgrade: choose it again on the
    # files' own xG, with scripts/backtest_xg.py, once two seasons of them have it.
```

- [ ] **Step 4: Run the four checks.** Expected: all clean. No test outside `tests/test_model.py` had to change, which shows that a weight of 0 moves nothing.

- [ ] **Step 5: Report the files changed.** Proposed commit: `feat(model): let the fit take xG, at a weight of 0`

---

### Task 2: The run says what the fit used

**Files:**
- Modify: `golazo/sheet.py` (`build_sheet`, `_baseline`), `golazo/rundir.py` (`_baseline`), `golazo/price.py` (the Fit section), `tests/factory.py` (`BASELINE["fit"]` gains `"xg_weight": 0.4`)
- Test: `tests/test_sheet.py`, `tests/test_rundir.py`, `tests/test_price.py`

**Interfaces:**
- Consumes: `FitSettings.xg_weight`, `model.has_xg`.
- Produces: `baseline["fit"]["xg_weight"]: float`, in `baseline.json`, `priced.json` and `record.json`. The last two copy `fit` whole and need no change of their own.

- [ ] **Step 1: Write the failing tests.**

  `tests/test_sheet.py`, beside `test_the_baseline_says_what_the_fit_uses`, which stays as it is in this task:

```python
def test_the_baseline_says_how_many_matches_had_xg(run, monkeypatch):
    monkeypatch.setattr(model, "load_settings", lambda: (FitSettings(240, 0.6, 0.4), (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    assert (
        "fitted on goals (0.60) and shots on target (0.40), half-life 240 days;"
        " xG has 0.40 of the weight in the 160 of 200 matches that have it"
    ) in section_of_the_baseline(run)
    assert json.loads((run / "baseline.json").read_text())["fit"]["xg_weight"] == 0.4


def test_the_baseline_shows_when_no_match_has_xg(run, web, monkeypatch):
    web.add("mmz4281/2627/E0.csv", (FIXTURES / "E0_2627.csv").read_bytes().replace(b"HxG", b"Gone"))
    monkeypatch.setattr(model, "load_settings", lambda: (FitSettings(240, 0.6, 0.4), (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    assert any(
        line.endswith("; xG has 0.40 of the weight in the 0 of 200 matches that have it")
        for line in section_of_the_baseline(run)
    )
```

  The expected `fit` in `test_the_fit_uses_both_seasons_the_promoted_teams_and_the_saved_settings` gains `"xg_weight": 0.0`.

  `tests/test_rundir.py`:

```python
def test_a_baseline_from_before_xg_was_used_reads_as_a_weight_of_zero(tmp_path):
    old = {key: value for key, value in BASELINE["fit"].items() if key != "xg_weight"}
    run = write_run(tmp_path, baseline={"fit": old})
    assert rundir.read_baseline(run, "401878735")["fit"] == old | {"xg_weight": 0.0}
```

  and `{"fit": {**BASELINE["fit"], "xg_weight": "0.4"}}` in the damage list of `test_a_baseline_with_a_wrong_value_at_any_depth_is_refused`.

  `tests/test_price.py`, in the test that holds `assert data["fit"] == BASELINE["fit"]`: the Fit section has the line `xG weight: 0.40` right after `goal weight: 0.60`. Add a test that prices a folder whose `fit` has no `xg_weight`: it succeeds and prints `xG weight: 0.00`.

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_sheet.py tests/test_rundir.py tests/test_price.py`. Expected: the new ones fail on the missing text and key.

- [ ] **Step 3: Implement.** The matches counted are those in the fit, `fitted` in `build_sheet`, as the league average line counts them. At a weight of 0 the line still ends `xG is not used`. In `rundir`, a missing key reads as `0.0` and not `0`, because `fmt` prints a whole number without decimals.

- [ ] **Step 4: Run the four checks.** Expected: all clean.

- [ ] **Step 5: Report the files changed.** Proposed commit: `feat(sheet): say what weight xG has and how many matches have it`

---

### Task 3: `golazo backtest` can try a weight

**Files:**
- Modify: `golazo/backtest.py` (`Backtest`, `run`, `report`, `season_report`), `golazo/cli.py`
- Test: `tests/test_backtest.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `FitSettings.xg_weight`, `model.has_xg`.
- Produces:
  - `Backtest(lines, fits: int, at_bound: int, xg_rows: int, rows: int)`. `rows` are the matches the last fit read, those before the last match day. `xg_rows` are the ones among them with xG.
  - `season_report(league, season, half_life_days, goal_weight, xg_weight, *, today)`. `xg_weight: float | None`, where `None` takes the saved one.
  - `golazo backtest ... [--xg-weight W]`

- [ ] **Step 1: Write the failing tests** in `tests/test_backtest.py`.

```python
WITH_XG = [replace(r, home_xg=1.5, away_xg=0.4) for r in SEASON]


def test_the_xg_weight_moves_the_prices_and_the_matches_with_xg_are_counted():
    off, on = (
        backtest.run("x", WITH_XG, EARLIER, ODDS, FitSettings(365, 1.0, w), model.DEFAULT_PRIOR) for w in (0.0, 0.4)
    )
    assert off.lines[0].baseline != on.lines[0].baseline
    # The last of the twelve match days is priced from the eleven before it and the season before.
    assert (on.xg_rows, on.rows) == (off.xg_rows, off.rows) == (11, 23)


def test_a_season_without_xg_says_so_and_the_weight_changes_nothing():
    off, on = (
        backtest.run("x", SEASON, EARLIER, ODDS, FitSettings(365, 1.0, w), model.DEFAULT_PRIOR) for w in (0.0, 0.4)
    )
    assert on == off and (on.xg_rows, on.rows) == (0, 23)
```

  Changes to what is there:
  - `test_report_format`: settings `FitSettings(365, 0.6, 0.4)`, `Backtest(lines, fits=98, at_bound=20, xg_rows=170, rows=550)`. The first line is `BACKTEST eng.1 2025 half_life=365 goal_weight=0.6 xg_weight=0.4`, the last `fits=98 rho_at_bound=20 xg_rows=170/550`.
  - `test_command`: add `"--xg-weight", "0.3"`, and the first line ends `goal_weight=0.8 xg_weight=0.3`.
  - `test_command_uses_the_saved_settings_unless_told_otherwise`: saved settings `FitSettings(300, 0.7, 0.2)`. The cases are no option, `--goal-weight 0`, and `--xg-weight 0`, which prints `xg_weight=0`, so that a 0 is not taken for no option.
  - `test_only_a_completed_season_is_cached` and `test_an_earlier_season_still_in_progress_is_not_cached` call `season_report` with two `None`. They get a third.
  - `tests/test_cli.py`: the stand-in `report` takes `xg_weight` after `goal_weight`.

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_backtest.py tests/test_cli.py`. Expected: the new and changed ones fail.

- [ ] **Step 3: Implement.** `xg_weight` is printed with `:g`, like the others.

- [ ] **Step 4: Run the four checks.** Expected: all clean.

- [ ] **Step 5: Report the files changed.** Proposed commit: `feat(backtest): try an xG weight, and show how many matches have xG`

---

### Task 4: Nine seasons of shots, with the side

**Files:**
- Create: `scripts/shots/2018.jsonl.gz` to `scripts/shots/2023.jsonl.gz`
- Replace: `scripts/shots/2024.jsonl.gz`, `scripts/shots/2025.jsonl.gz`. `2026.jsonl.gz` does not change.
- Modify: `scripts/fit_shot_xg.py` (`Match`, `shots_of`, `fetch`, `load`), `docs/shot-xg.md`
- Test: `tests/test_fit_shot_xg.py`

**Interfaces:**
- Produces:
  - A line of a shots file: `league`, `event`, `day`, `xg`, `home`, `away`, `ft`, `shots`. `home` and `away` are ESPN ids, `ft` is `[home goals, away goals]`. The last three may be missing. A shot is `[side, kind, x, y, header]` or the same with the minute after it, as the feed writes it, such as `"45'+2'"`.
  - `Match(day, league, shots, xg, season: int = 0, home: str | None = None, away: str | None = None, score: tuple[int, int] | None = None)`. `season` comes from the file's name.
  - `load(folder: Path, seasons: int | None = SEASONS) -> list[Match]`. `None` reads every file.

- [ ] **Step 1: Convert the files.** Put this in a scratch folder, not in the repository, and run it from the worktree root with `PYTHONPATH=$PWD`. It changes only what has to change: a stored shot keeps its own values and gains the side.

```python
from pathlib import Path

from scripts.fit_shot_xg import SHOTS, _lines, save

FETCHED = Path("/Users/kevinshi/Projects/golazo/.cache/issue-8/shots")


def stray(season, line):
    # Fetched by the month: August 2020 had matches of two seasons. The last is a play-off.
    league, day = line["league"], line["day"]
    return (
        (season == 2019 and league == "fra.1" and day >= "2020-08-01")
        or (season == 2020 and league == "ita.1" and day < "2020-09-01")
        or (season == 2022 and league == "ita.1" and day == "2023-06-11")
    )


for season in range(2018, 2026):
    name = f"{season}.jsonl.gz"
    fetched, stored, lines = _lines(FETCHED / name), _lines(SHOTS / name), []
    for event in stored.keys() | fetched.keys():
        new, old = fetched.get(event), stored.get(event)
        line = {key: (old or new).get(key) for key in ("league", "event", "day", "xg")}
        if new:
            line |= {key: new[key] for key in ("home", "away", "ft")}
        line["shots"] = (old or new)["shots"]
        if old and new:
            # Same order, kind and position in every match, or this must not run.
            assert [s[1:4] for s in old["shots"]] == [s[1:4] for s in new["shots"]], event
            line["shots"] = [[n[0], *o[1:]] for o, n in zip(old["shots"], new["shots"], strict=True)]
        if not stray(season, line):
            lines.append(line)
    save(SHOTS, season, sorted(lines, key=lambda line: (line["day"], line["event"])))
    print(season, len(lines))
```

  Expected: 1830, 1725, 1826, 1826, 1821, 1752, 1752 and 1752 matches, and about 2.5 MB in the folder.

- [ ] **Step 2: Run the constants' test, before any change to the script.** `$PY -m pytest -p no:cacheprovider -q tests/test_fit_shot_xg.py -k constants_that_ship`. Expected: it passes. If it does not, stop and report. Do not touch the constants.

- [ ] **Step 3: Write the failing tests.**

```python
def test_a_shot_is_read_with_or_without_its_minute(tmp_path):
    (match,) = saved(tmp_path, 2026, line([[0, "goal", 90, 50, 0], [1, "shot-blocked", 80, 40, 1, "45'+2'"]]))
    assert [(s.side, s.x, s.header) for s in match.shots] == [(0, 90, False), (1, 80, True)]


def test_a_match_says_its_season_its_clubs_and_its_score(tmp_path):
    known = line([], day="2020-08-02", home="111", away="222", ft=[2, 1])
    saved(tmp_path, 2019, known)
    old, new = saved(tmp_path, 2020, line([], day="2020-09-12"))
    # The season of 2019/20 ended in August, so the day alone does not tell it.
    assert (old.season, old.home, old.away, old.score) == (2019, "111", "222", (2, 1))
    assert (new.season, new.home, new.away, new.score) == (2020, None, None, None)


def test_every_season_is_read_when_asked_for(tmp_path):
    for year in (2024, 2025, 2026, 2027):
        saved(tmp_path, year, line([], day=f"{year}-12-01"))
    assert [match.season for match in refit.load(tmp_path, None)] == [2024, 2025, 2026, 2027]


def test_the_kept_seasons_say_which_side_took_every_shot():
    no_side, no_club, events, repeated, pairs = [], [], [], [], set()
    for year in range(2018, 2026):
        for event, found in refit._lines(refit.SHOTS / f"{year}.jsonl.gz").items():
            events.append(event)
            no_side += [event] if any(shot[0] is None for shot in found["shots"]) else []
            no_club += [event] if not all(found.get(key) for key in ("home", "away", "ft")) else []
            pair = year, found.get("home"), found.get("away")
            repeated += [event] if pair in pairs else []
            pairs.add(pair)
    # The one match that was stored and could not be fetched again.
    assert no_side == no_club == ["746714"]
    # A match in the wrong season's file, or a play-off, would stand in for another one of the same clubs.
    assert len(set(events)) == len(events) and not repeated
```

  Changes to what is there:
  - In `test_a_match_is_read_with_its_shots_and_no_betting_keys`, the first shot is `[0, "shot-blocked", 81.5, 37.2, 0, "5'"]`.
  - In `test_an_own_goal_is_left_out_and_a_header_is_marked`, the header is the fifth value and no longer the last.
  - The board in the `season` fixture gains `home_goals=1, away_goals=1`.
  - A test that a season-file row with xG for one side only does not put a half pair in the file: `fetch` keeps the pair it had, or `null`. Today it checks the home side alone, and `[1.2, null]` ends the yearly refit in a `TypeError`.
  - `test_a_season_is_fetched_with_the_files_xg_beside_the_shots` also asserts that each match has its clubs and the score `(1, 1)`.

- [ ] **Step 4: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_fit_shot_xg.py`. Expected: the new and changed ones fail, except the one on the kept seasons.

- [ ] **Step 5: Implement.** `fetch` takes the file's xG when `model.has_xg` says the row has it for both sides. It writes `home`, `away` and `ft` for every match it lists, also one whose shots it kept. `shots_of` adds the play's `clock.displayValue`, or `None`. `months_of_last_season` goes by `Match.season` and no longer by the day, because 2019/20 ran to August 2020 and its last weeks would be judged alone. The module docstring and the comment on `SEASONS` say that `fit` reads the last three files and that the older ones are for `scripts/backtest_xg.py`.

- [ ] **Step 6: Bring `docs/shot-xg.md` in line.**
  - Under How to refit: `Then delete the oldest file, so that three are left.` goes. In its place: `Keep the older files. fit reads the last three, and scripts/backtest_xg.py reads them all.`
  - `A season that is over has 1,752` becomes: a season from 2023/24 on that is over has 1,752, and the ones before have 1,725 to 1,830.
  - The paragraph that says 2023/24 is no longer kept says that it is in the folder again, and that setting `SEASONS` to 4 repeats the tests, with `SHOTS` pointed at a folder without the files after 2026.
  - Where the page says to keep the older files, it says why: the weight of xG in the baseline is chosen on them, and the gain is too small to see on a few seasons.
  - Under What does not work, the point `It has not been shown to predict` gains what the comment on issue 8 found on 743 matches of 2026/27: a side whose first-half `shot xG` is one standard deviation above what its rate implies scores 5.5% (2.7) more in the second half, and 2.6% (2.8) more when the market's rates are the start. Added to the forecast, it made second-half goals worse on leagues left out of the fit, by 0.0054 (0.0020) a side. So Python still prices nothing from it.
  - Under How to refit, the time a season takes: in January 2027 seven whole seasons took about eight minutes each.
  - The row on the shots under Where things are: every season from 2018/19 on. A shot is `[side, kind, x, y, header]`, in most seasons with the minute after it. Only event 746714 has no side. The stored shots of 2024/25 and 2025/26 kept their values and gained the side.

- [ ] **Step 7: Run the four checks.** Expected: all clean, `test_the_constants_that_ship_come_from_the_shots_that_are_kept` among them, and `git diff --stat golazo/` is empty.

- [ ] **Step 8: Report the files changed.** Proposed commit: `feat(shots): keep nine seasons of shots, with the side that took each`

---

### Task 5: The evidence can be run again

**Files:**
- Create: `scripts/backtest_xg.py`, `scripts/__init__.py` (empty: without it `mypy` stops at `Source file found twice under different module names`), `tests/test_backtest_xg.py`, `docs/baseline-xg.md`

**Interfaces:**
- Consumes: `refit.load(folder, None)`, `refit.rows`, `refit.fit`, `refit.against`, `refit.HALF_LIFE`, `refit.Match` and `refit.Shot` of Task 4, with `refit` for `scripts.fit_shot_xg`; `FitSettings.xg_weight`; `backtest.log_loss`, `result_outcome`, `over25_outcome`.
- Produces, in `scripts/backtest_xg.py`:
  - `Figures = dict[tuple[int, str, str, str], tuple[float, float]]`: `shot xG` for home and away, by season, league, home id and away id.
  - `figure(match: Match, constants: Sequence[float], miss: float) -> tuple[float, float] | None`
  - `figures(matches: Sequence[Match], first: int, season: int) -> Figures`
  - `club_ids(rows: Sequence[MatchRow], matches: Sequence[Match]) -> dict[str, str]`
  - `with_figures(rows: Sequence[MatchRow], season: int, ids: Mapping[str, str], found: Figures) -> list[MatchRow]`
  - `Priced`, a `NamedTuple`: `row: MatchRow`, `result: tuple[float, float, float]`, `over25: float`
  - `price(league: str, rows: Sequence[MatchRow], days: Sequence[date], settings: FitSettings, promoted: frozenset[str], prior: tuple[float, float]) -> list[Priced]`
  - `losses(priced: Sequence[Priced]) -> list[tuple[float, float]]`: the log loss of the result and of over 2.5, match by match
  - `favourites(chosen: Sequence[Priced], priced: Sequence[Priced]) -> tuple[int, float, float]`: of the sides that `chosen` puts at 60% or more to win, how many there are, the mean chance that `priced` gives them, and the share that won. Both hold the same matches in the same order.
  - The commands `python -m scripts.backtest_xg shots [WEIGHT ...]` and `python -m scripts.backtest_xg file SEASON [WEIGHT ...]`, from the root of the repository. With no weight given it tries 0.4. Started as `python scripts/backtest_xg.py` it cannot find `scripts`, so the usage text and the page give the `-m` form.

A prototype that reproduces the table is in `/Users/kevinshi/Projects/golazo/.cache/issue-8/prototype/bx.py`. It is there to settle a doubt about the method. Do not copy it: it swaps a private class of `golazo.model` while it runs, which the setting of Task 1 makes needless.

- [ ] **Step 1: Write the failing tests** in `tests/test_backtest_xg.py`.

```python
from dataclasses import replace
from datetime import date

import pytest

from golazo import backtest, model, shotxg
from golazo.model import FitSettings
from scripts import backtest_xg as evidence
from scripts import fit_shot_xg as refit
from scripts.fit_shot_xg import Match, Shot
from tests.test_backtest import EARLIER, SEASON

OCTOBER = date(2025, 10, 1)


def shot(side, kind="shot-blocked", x=88.5, y=50.0):
    return Shot(side, kind, x, y, False, 0.0 if x is None else 1.0)


def match(day, *shots, season=2025, home="1", away="2", score=(1, 0)):
    return Match(day.toordinal(), "eng.1", shots, None, season, home, away, score)


def test_the_figure_of_a_side_is_the_sum_of_its_shots():
    spot = shotxg.shot_value(88.5, 50.0)
    found = match(OCTOBER, shot(0), shot(0, "penalty---saved"), shot(1), shot(1, "shot-off-target", None, None))
    # A shot without a position counts as the average miss.
    assert evidence.figure(found, shotxg.CONSTANTS, 0.07) == pytest.approx((spot + shotxg.PENALTY, spot + 0.07))


@pytest.mark.parametrize("shots", [(), (shot(None),), (shot(0), shot(None))])
def test_a_match_without_usable_shots_has_no_figure(shots):
    assert evidence.figure(match(OCTOBER, *shots), shotxg.CONSTANTS, 0.07) is None


def test_a_side_without_a_shot_has_a_figure_of_zero():
    assert evidence.figure(match(OCTOBER, shot(0)), shotxg.CONSTANTS, 0.07)[1] == 0.0


def test_the_constants_of_a_month_never_see_a_shot_of_that_month_or_later(monkeypatch):
    seen = []

    def fit(rows, start=None):
        seen.append(len(rows))
        return shotxg.CONSTANTS

    monkeypatch.setattr(refit, "fit", fit)
    matches = [
        match(date(2024, 11, 2), shot(0), season=2024, home="3"),
        match(date(2025, 9, 30), shot(0), shot(1)),
        match(OCTOBER, shot(0), shot(0), shot(1), home="4"),
        match(date(2025, 11, 1), shot(0), home="5"),
    ]
    found = evidence.figures(matches, OCTOBER.toordinal(), 2025)
    assert seen == [3]
    # A match of the month has a figure all the same: a later day of the month is priced from it.
    assert {key[2] for key in found} >= {"1", "3", "4"}


def test_only_the_season_and_the_one_before_it_get_figures(monkeypatch):
    monkeypatch.setattr(refit, "fit", lambda rows, start=None: shotxg.CONSTANTS)
    matches = [match(date(year, 9, 1), shot(0), season=year) for year in (2023, 2024, 2025)]
    assert {key[0] for key in evidence.figures(matches, OCTOBER.toordinal(), 2025)} == {2024, 2025}


def test_a_club_under_another_name_is_found_by_its_dates_and_scores():
    rows = [
        replace(SEASON[0], date=date(2025, 9, day), home=home, away=away, home_goals=goals, away_goals=0)
        for day, home, away, goals in ((1, "csv:Gone Down", "359", 3), (8, "384", "csv:Gone Down", 1))
    ]
    matches = [
        match(date(2025, 9, 2), home="77", away="359", score=(3, 0)),  # the feed dates it a day later
        match(date(2025, 9, 1), home="384", away="5", score=(3, 0)),
        match(date(2025, 9, 8), home="384", away="77", score=(1, 0)),
    ]
    assert evidence.club_ids(rows, matches)["csv:Gone Down"] == "77"


def test_a_row_gets_the_figures_of_its_match_or_none():
    rows = [replace(SEASON[0], league="eng.1", home_xg=9.0, away_xg=9.0), replace(SEASON[1], league="eng.1")]
    ids = {rows[0].home: "1", rows[0].away: "2", rows[1].home: "1", rows[1].away: "3"}
    first, second = evidence.with_figures(rows, 2025, ids, {(2025, "eng.1", "1", "2"): (1.4, 0.6)})
    assert (first.home_xg, first.away_xg) == (1.4, 0.6)
    assert (second.home_xg, second.away_xg) == (None, None)


def test_the_losses_are_those_of_the_backtest():
    settings, days = FitSettings(365, 1.0), sorted({r.date for r in SEASON})
    found = evidence.losses(
        evidence.price("x", [*EARLIER, *SEASON], days, settings, frozenset(), model.DEFAULT_PRIOR)
    )
    odds = {(r.date, r.home, r.away): backtest.Odds((2.0, 4.0, 4.0), (2.0, 2.0)) for r in SEASON}
    lines = backtest.run("x", SEASON, EARLIER, odds, settings, model.DEFAULT_PRIOR).lines
    assert [sum(each) / len(found) for each in zip(*found, strict=True)] == pytest.approx([x.baseline for x in lines])
```

```python
def test_favourites_are_counted_on_the_sides_the_first_prices_choose():
    won, lost = replace(SEASON[0], home_goals=2, away_goals=0), replace(SEASON[1], home_goals=2, away_goals=0)
    first = [evidence.Priced(won, (0.7, 0.2, 0.1), 0.5), evidence.Priced(lost, (0.1, 0.3, 0.6), 0.5)]
    second = [evidence.Priced(won, (0.5, 0.3, 0.2), 0.5), evidence.Priced(lost, (0.1, 0.2, 0.7), 0.5)]
    # A home side that won and an away side that lost.
    assert evidence.favourites(first, second) == (2, pytest.approx(0.6), 0.5)
```

  If `test_a_club_under_another_name_is_found_by_its_dates_and_scores` ties, the made-up matches are at fault: give the club one more match. Do not loosen the join.

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_backtest_xg.py`. Expected: they fail, because the module does not exist.

- [ ] **Step 3: Implement the functions.**
  - `figures`: the constants are `refit.fit(refit.rows(matches, first, refit.HALF_LIFE), shotxg.CONSTANTS)`. `miss` is the mean `shot_value` under them of the placed shots before `first` that are neither goals nor penalties. Every match of `season` and of `season - 1` that has clubs and a figure is in the result, whatever its day.
  - `club_ids`: a row and a match agree when the league file and the feed are at most a day apart and the score is the same. Each agreement counts once for the home name and the home id, and once for the away ones. The id with the most counts wins.
  - `with_figures` replaces the file's own xG in every row, with `None` where there is no figure.
  - `price`: for each day in order, one `model.fit` on `rows`, then every row of that day, also one without closing odds.

- [ ] **Step 4: Implement the two commands.** Both compare with a weight of 0 on the same matches, through `refit.against`, and use the saved half-life, goal weight and prior. Season files come from `history.load_season`, with `current` as `backtest.season_report` sets it.
  - `shots` covers 2019/20 to 2025/26 in the five leagues. Each month of a season is priced with that month's `figures`. It prints how many of the rows priced have a figure, and for each weight four lines: chosen on 2019/20 to 2023/24 and judged on 2024/25 and 2025/26, each with xG in both seasons of the fit and in the present one only. For the second kind the rows of the season before carry no xG. After them, for each weight, with xG in the present season only and over all seven seasons, three lines on favourites: the sides today's fit puts at 60% or more priced by today's fit, the same sides priced with xG, and the sides that the fit with xG puts there.
  - `file SEASON` takes the files' own xG as they give it and prints one line for each weight. After them come the same three lines on favourites for each weight. When no row of the season has xG it stops with a `GolazoError` that says so.
  - Work is split with `ProcessPoolExecutor`, as in `fit_shot_xg.report`. The prototype takes half a minute on ten cores. The module docstring gives the usage and points to `docs/baseline-xg.md`. Errors and a wrong usage end as in `fit_shot_xg.py`.

- [ ] **Step 5: Run the tests, then the evidence.** `$PY -m scripts.backtest_xg shots 0.4`, from the worktree root. It needs the network once, for the season files. Expected, each mean within 0.0002. The first row differs a little from the spec's, because the matches fetched into the wrong season are out:

| | Matches | Result | Over 2.5 |
|---|---|---|---|
| chosen on, both seasons | 8,955 | -0.0013 (0.0006) | -0.0020 (0.0006) |
| chosen on, present season | 8,955 | -0.0011 (0.0005) | -0.0021 (0.0004) |
| judged on, both seasons | 3,504 | -0.0024 (0.0009) | -0.0027 (0.0009) |
| judged on, present season | 3,504 | -0.0016 (0.0007) | -0.0023 (0.0007) |

  and 12,448 of 12,459 rows with a figure. On favourites: 2,876 sides, 68.8% said and 70.9% won; the same with 67.6% said; 2,659 sides, 68.5% and 72.5%. Each within 0.1 points and 10 sides. Then `$PY -m scripts.backtest_xg file 2026 0.4`, which was -0.0012 (0.0014) and -0.0006 (0.0013) on 764 matches on 2027-01-01. The file grows, so this one only has to be close.

  This run is also the test of the two commands and of the present season only. They have no unit test of their own.

  **If the first table is not met, stop and report.** Task 6 must not start on a number that could not be repeated.

- [ ] **Step 6: Write `docs/baseline-xg.md`,** in the style of `docs/shot-xg.md`. It holds, from the spec's What was measured: the question and the answer; the table, with the figures of this run; the cost to favourites, with its table, and the stretch as a lead that is not proven; how the weight was chosen, in full, with the first rule's pick and the fact that the judged figures of the final form are not untouched; the limits; why goals minus xG is no longer an argument, with the two slopes; and the spec's points on seasons and leagues, on promoted sides, on the distance to the market and on sides whose goals run ahead of their xG. It says which figures `shots` prints again, and that the others were measured once, on 2027-01-01, with scripts that were not kept. Then how to run it again, and when: once the 2026/27 season is over, with `file 2026` and the weights 0.2 to 0.6, and again when two seasons have xG. Then what was refused: three separate weights, `shot xG` in place of the file's, filling in last season, scaling xG to goals, and xG alone. Then a table of where things are.

- [ ] **Step 7: Run the four checks.** Expected: all clean.

- [ ] **Step 8: Report the files changed, with the full output of both commands.** Proposed commit: `feat(scripts): back-test xG in the baseline over seven seasons`

---

### Task 6: Turn it on, and stop the workers counting it twice

**Files:**
- Modify: `golazo/fit_settings.json` (`"xg_weight": 0.4`), `.claude/agents/advocate.md`, `.claude/agents/judge.md`, `.claude/agents/wildcard.md`, `.claude/agents/gatherer.md`, `README.md`, `docs/superpowers/specs/2026-12-28-golazo-design.md`
- Test: `tests/test_sheet.py`, `tests/test_agents.py`

**Interfaces:**
- Consumes: everything above. Task 5 must have reproduced its table.

- [ ] **Step 1: Write the failing tests.**

  `tests/test_sheet.py`: the first assertion of `test_the_baseline_says_what_the_fit_uses` becomes the line for the saved settings:

```python
    assert (
        "fitted on goals (0.60) and shots on target (0.40), half-life 240 days;"
        " xG has 0.40 of the weight in the 160 of 200 matches that have it"
    ) in lines
```

  `tests/test_agents.py`:

```python
def test_no_worker_argues_from_goals_against_xg():
    prompts = {name: frontmatter(name)[1] for name in ("advocate", "judge", "wildcard", "gatherer")}
    assert "Do not propose a change because goals run ahead of or behind xG" in prompts["advocate"]
    assert "**Goals against xG.**" in prompts["judge"] and "goals run ahead of or behind xG" in prompts["judge"]
    assert "The gap is no figure for the last section of the read either" in prompts["judge"]
    assert "already allows for the gap" in prompts["wildcard"]
    for gone in ("fair material", "finishing against xG", "goals against xG, "):
        assert gone not in prompts["advocate"], gone
    # An example the new check would reject.
    assert "sit well below its xG" not in prompts["judge"]
    assert "tells the later workers the most" not in prompts["gatherer"]
```

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_sheet.py tests/test_agents.py`. Expected: both fail.

- [ ] **Step 3: Set the weight to 0.4** in `golazo/fit_settings.json`.

- [ ] **Step 4: Change the workers' files,** with exactly these words.

  `advocate.md`:
  - The `tactics` row ends `shape, style match-up, recent form`. `Finishing and recent form are` becomes `Recent form is` in the line on kinds below the table.
  - The point that starts `The goals minus xG figures on the sheet are fair material` becomes: `Do not propose a change because goals run ahead of or behind xG, for a side, for both sides together, for a split of their matches or for their scorers. Season xG set against the baseline's goal rate is the same argument. The first line of the Baseline section says what the rates are fitted on. Goals and xG are both in them, so the baseline already allows for the gap. xG by itself is treated as goals are: a last-six or a venue figure may be set against the season's, as recent form.`
  - In the point on `home` and `away`, `goals against xG, ` goes.

  `judge.md`:
  - A new check after **One fact, one move.**: `- **Goals against xG.** The baseline is fitted on goals and on xG, so it already allows for the gap between them. Reject a proposal whose reason is that goals run ahead of or behind xG, for a side, for both sides together, for a split of their matches or for their scorers, or that season xG differs from the baseline's goal rate. A last-six or a venue xG figure set against the season's is recent form, and is tested as goals are. The gap is no figure for the last section of the read either: a case left it out because it is in the rate.`
  - In **The wild card.**, the example from `An invented example:` to `so the flag is no reason to shrink.` becomes: `An invented example: the wild card flags Side A's goals as thin, because the man who scored a third of them is out, and says that they are likely to fall. A case proposes lowering Side A's rate because he is missing, and his minutes share passes the minutes rule. Both say that Side A is likely to score less, so the flag is no reason to shrink.` Opponent strength is no reason to use here: the fit already has it. After the example: `A flag on goals against xG is never support for a proposal.`
  - In section 9 of the read, **What the numbers do with that**: `The gap between goals and xG is never that figure.` In section 7, after the sentence that asks for the `FRAGILE` lines: `When one is about goals against xG, say with it that the baseline already allows for this.`

  `wildcard.md`: the point `Goals far above or below xG.` gains at its end: `The baseline is fitted on both and already allows for the gap. Such a line says that a number on the sheet may not last. It is no comment on the goal rate. End its last field with: the baseline already allows for this.` The heading `Flag where the baseline is thin` becomes `Flag where a number on the sheet is thin`, and the invented example of a `FRAGILE` line is one that is not about xG: `FRAGILE Scoring | Side A 2.40 goals a match at home over 5 matches against 1.50 over the season, Side A's goals likely to fall | five matches are a small sample`. The owner reads these lines in the read, beside a price that already has the gap in it.

  `gatherer.md`: `because a scorer whose goals run far from his xG tells the later workers the most` becomes `so that the read can describe the side's main scorers`.

- [ ] **Step 5: Bring the two documents in line.**

  `README.md`:
  - The `golazo backtest` row: `[--xg-weight W]`, and the last line as `fits=98 rho_at_bound=20 xg_rows=170/550`, where the new part is how many of the matches behind the last fit have xG.
  - Baseline check, one paragraph more: xG has 0.4 of the weight in a match whose season file has it, which the files do from 2026/27 on. The weight was chosen and judged on golazo's own `shot xG` over seven seasons, as `docs/baseline-xg.md` describes. The table below is on 2025/26, whose files have no xG, so its figures are the same at any xG weight.

  - Baseline check, the paragraph that starts `The baseline is behind the closing odds because it knows less, not because it leans`: its figures are of the fit without xG, and it says so. One sentence more: with xG, the sides it puts at 60% or more won 72.5% against the 68.5% it gave them, so it now leans about 4 points low on favourites. It names `shot xG` and the seven seasons as the source, and `docs/baseline-xg.md` for the rest.

  The main design, each found by the words quoted:
  - `### The gap to the market`: one line under `Measured on 2026-12-29`, that every figure there is of the fit without xG, and that with xG the baseline does lean low on favourites, with the two figures above, their source and a pointer to `docs/baseline-xg.md`. The conclusions in bold and in the last sentence are put in the past tense, as being of the fit without xG.
  - `and fit_shot_xg.py with the shots it reads`: `backtest_xg.py` joins the list.
  - `| \`fit\` | \`half_life_days\`, \`goal_weight\`` gains `xg_weight`.
  - `golazo backtest LEAGUE SEASON [--half-life DAYS]`: the option, and `xg_rows` in the last line.
  - The `Baseline` row of the sheet table: `and that xG is not used` becomes the weight of xG and how many of the matches have it.
  - Section 11, **What is fitted** and **xG**: the blend as the spec's The fit gives it, and where it was measured. `It enters the fit only if` and what follows goes.
  - The `tactics` row: `finishing against xG, ` goes.
  - The advocate's `Must not` and the judge's `Must check`: one sentence each, as in their files. The `home` and `away` briefs: `goals against xG, ` goes. The wild card's list of what counts as thin: the sentence from `wildcard.md`.
  - Known simplifications: `The fit ignores xG` becomes `One xG weight for the five leagues, chosen on \`shot xG\``, with the effect that the season files' own xG has been tested on half a season only, and the upgrade to choose it again on two seasons of them.
  - The decision `xG is on the sheet as a fact to argue from.` becomes that it is in the fit from 2027-01 on, with the spec named.

- [ ] **Step 6: Look for what is left.** `grep -rn "xG is not used\|goals against xG\|finishing against xG\|fair material\|ignores xG" golazo .claude/agents .claude/skills README.md CLAUDE.md docs/*.md docs/superpowers/specs/2026-12-28-golazo-design.md tests`. Expected: only `xG is not used` in `golazo/sheet.py` and its tests, for a weight of 0, and the new rules themselves.

- [ ] **Step 7: Check the pass mark.** `for l in eng.1 esp.1 ger.1 ita.1 fra.1; do $PY -m golazo.cli backtest $l 2026 & done; wait`. Expected: the gap on the `result` line is at most 5% in every league. On 2027-01-01 it was -0.2%, +4.0%, +1.7%, +0.8% and +2.4%. `xg_rows` is above 0 in each. The mark also holds at a weight of 0, so this shows that nothing broke, and is no evidence for the weight. Report the output.

- [ ] **Step 8: Run the four checks.** Expected: all clean.

- [ ] **Step 9: Report the files changed.** Proposed commits, in this order: `feat(model): give xG 0.4 of the weight in the baseline, and keep the workers from counting it twice` and `docs: xG in the baseline`

---

## After the last task

The review of the whole branch added these, and the spec has them: the sheet counts the two seasons apart, `shots` prints the favourites for xG in both seasons too and stops when a season has no figure, and the page says how to add 2026/27 and what to change with the weight.

- The workers' new rules cannot be tried in a desktop worktree session before they are on `main`. The pull request says so, and asks the owner for one real run after the merge.
- The pull request says that the gain is small, that Italy has none on the result, and that favourites come out lower than they win.
- The pull request closes issue 8 only if the owner agrees: the half-time questions in its comment stay open.
- Task 4 left the shots of 2024/25 and 2025/26 without their minute. It was added on 2027-01-02, before the merge, for issue 14.
- `.cache/issue-8/` in the main checkout can go once the shots are on `main`. That is the owner's to delete.

# Warning Reasons Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The wild card ticks fixed reasons for each warning, `golazo price` prints which of them the baseline has, and the read copies those lines.

**Architecture:** `golazo/sheet.py` owns the codes and works out which of them this fit has. `golazo sheet` saves the answer in `baseline.json`. `golazo/formats.py` reads the ticks and compares the read with `priced.md`. `golazo/price.py` prints the lines. Whether workers tick well is tested first, before any code.

**Tech Stack:** Python 3.11+, standard library and `requests` only. `pytest`, `ruff`, `mypy --strict`.

**Spec:** `docs/superpowers/specs/2027-01-02-warning-reasons-design.md`. Read it before any task. The main design is `docs/superpowers/specs/2026-12-28-golazo-design.md`.

## Global Constraints

- Work on a branch in a worktree, never on `main`. The base is `94a1950`. Copy the spec and this plan into the worktree. They are untracked in the main checkout, and the owner commits them. From then on the copies in the worktree are the ones that are changed and read.
- **Task 1 decides whether the rest is built.** When it does not hold, stop and ask the owner.
- No implementer commits, stages or stashes. Each task ends by reporting the files it changed. The controller commits a task once its reviewer has approved all of it, without the spec and this plan. When the plan is carried out natively, that is after the four checks are clean.
- The files of the two trials stay in the main checkout, so that removing the worktree does not lose them. Nobody deletes that folder.
- Nothing here has states, retries or more than one actor, so there is no event table. All tasks are normal, none is risky.
- Tools are not on `PATH`. Build an environment once, in the worktree: `~/.local/bin/uv venv --python 3.13 .venv`, then `~/.local/bin/uv pip install --python .venv/bin/python "pytest>=8.0" "pytest-cov>=5.0" "ruff==0.17.8" "mypy==2.5.0" requests types-requests`. Commands below write `$PY` for `.venv/bin/python`.
- Tasks 2 to 5 end with these clean: `$PY -m pytest -p no:cacheprovider -q --cov`, `$PY -m ruff check .`, `$PY -m ruff format --check .`, `$PY -m mypy`. Coverage of `golazo/` must not fall under 98%.
- No new dependency. Tests use no network. `.superpowers/sdd/2027-01-02-what-the-price-holds/check.sh` in the main checkout runs the four checks side by side and is quicker.
- Printed lines say `baseline` and never `price`. No worker's file says which reason the baseline has.
- Where this plan gives words for a worker's file, the sheet or `priced.md`, use exactly those. Plain short sentences, no em dash. Test names are sentences.
- `advocate.md`, `gatherer.md`, `match-reader.md`, `SKILL.md`, the settings and everything under `runs/` do not change.
- No worker sees odds or works out a probability.

## Review Focus

1. **A code in a slightly different form,** such as `goals-vs-xG`, `lineup` or `small sample`. It is read, and the worker is not sent back (Task 3, `test_small_slips_in_a_code_are_read`).
2. **A known code after `other:`.** It counts as a tick, so that a reason the baseline has is not printed as not checked (Task 3, `test_a_code_after_other_is_a_tick`).
3. **A warning on xG alone.** Its ending nearly always says `goals`, and that must not add `goals-vs-xg` (Task 3, `test_goals_beside_xg_is_found_without_the_ending`).
4. **Two warnings with the same lines, and a read that gives them once.** `check` counts them (Task 4, `test_check_refuses_a_read_that_changes_what_python_said_of_a_warning`).
5. **A judge that writes the lines in bold, with other bullets or capitals.** That is no fault (Task 4, `test_check_takes_the_lines_in_another_dress`).

---

### Task 1: Test the ticking

The controller does this itself. It changes no file of the repository but the spec.

**Files:**
- Create, ignored by git: `.superpowers/sdd/2027-01-02-warning-reasons/ticking/` in the main checkout
- Modify: the spec (a new section, `## The result of the ticking test`, after the section on the test)

**Interfaces:**
- Produces: `ticking/wildcard.md`, the whole new worker's file, which Task 5 puts into the repository unchanged. And six wild cards, which Task 6 uses.

- [ ] **Step 1: Write `ticking/wildcard.md`:** `.claude/agents/wildcard.md` of `94a1950` with these changes and no other.

  The paragraph that begins `The Baseline section ends with a list of what is already in the goal rates.` is replaced by:

```markdown
**Say why it is thin in fixed words.** The third field of a `FRAGILE` line has one or more of these codes, with a comma between them:

| Code | Tick it when the number is thin because |
|---|---|
| `goals-vs-xg` | goals run far above or below xG |
| `opponents` | the opponents were weak, or strong |
| `small-sample` | it rests on a handful of matches, or on one big score |
| `line-up` | a usual starter behind it is out or doubtful, or a player is only just back |
| `penalties` | it rests on penalties |
| `red-card` | a sending-off may explain one of the results |
| `recent-change` | the line argues that things are different now, as with a new manager or more chances allowed of late. When it only argues that six matches are few, tick `small-sample` |
| `shots` | it is about the number of shots, or goals from shots. Not shots on target |
| `other: <text>` | none of these fits. Put it last, and give the reason in a few words |

Tick every reason that the line gives, in its number or in its sentence. Do not write whether the baseline allows for a reason. Python works that out.
```

  The form in the code fence becomes `FRAGILE <sheet section> | <the number>, <which way it is likely to move> | <reasons> | <why it is thin>`. The invented example becomes `` `FRAGILE Scoring | Side A 2.40 goals a match at home over 5 matches against 1.50 over the season, Side A's goals likely to fall | small-sample | five matches are a small sample` ``. After the bullet on the second field comes a new bullet: `` - `<reasons>` is one or more of the codes above, such as `small-sample, line-up`. `golazo check` refuses a line without one. ``

- [ ] **Step 2: Build six folders** with random names, two for each match, and save the key unread. Each has `definition.md` (the new file without its frontmatter), and `sheet.md`, `notes-home.md` and `notes-away.md` copied from a folder in `.superpowers/sdd/2027-01-02-what-the-price-holds/trial2/runs/`: Hull `w34ff4c`, Villa `w980b71`, Fulham `w5af6fa`. Do not copy the `wildcard.md` there. If the owner has made a new run before kickoff since `94a1950`, add two folders with its sheet and notes.

- [ ] **Step 3: Run the wild cards** as general-purpose agents, model `sonnet`, effort `medium`, all in one message. Not the agent type `wildcard`: it carries the definition of `main`. Each prompt names the folder, says that `definition.md` is its instructions and that nothing adds to them, and names the three inputs and the output `wildcard.md`.

- [ ] **Step 4: Sort.** First read each third field by the rules of Task 3, Step 3, and check the rest of the line by today's rules. A line that would be refused is written down as refused and goes no further. Do not mend it. Put the other `FRAGILE` lines in random order as `W1`, `W2` and so on, with the third field cut out. Two fresh readers (`opus`, `medium`), each alone, get the lines, the table of codes and the rule `every reason that the line gives, in its number or in its sentence`. They get no ticks, no sheet, no notes and no word on what the baseline has. Each answers `W1: code, code`, with `other` as a code without its text.

- [ ] **Step 5: Count with a short script.** For each warning: `W` is the worker's codes, `A` and `B` the readers', and `held = {goals-vs-xg, opponents}`. `G` is `{goals-vs-xg}` when `xG` stands with `goals`, `scored` or `conceded` in the second field after the ending is taken off, as in Task 3, and else empty. `extra` is `W - (A | B) - G`. A code is *in* when it is in `held`, *not in* when it is another code, and `other` is neither. Try the script on invented warnings first: a worker that ticks all eight codes must be a fault, also with goals beside xG.

| Measure | How | Holds when |
|---|---|---|
| Fault, one for each warning | `(A & B) - W - G` is not empty. Or `extra` has two or more codes. Or the one code in `extra` is *in* or *not in*, and no code in `A \| B` has that same answer | at most 2 for 14 to 22 warnings, at most 3 for 23 or more. Fewer than 14: not tested |
| Refused lines | Step 4 | at most 1 |
| Agreement | `A == B` | in at least three quarters of the warnings |
| Enough to go on | `A & B` has a code that is *not in* | in at least 8 warnings |

  Write down without a limit: each tick too many that is no fault, how often Python had to add `goals-vs-xg`, how often `other` was used, and how many warnings have `opponents`. With none, `opponents` is not tested.

- [ ] **Step 6: Write the result on the spec,** whichever way it went: the four measures against their limits, each fault with its line, and what else the runs showed.

- [ ] **Step 7: Decide.** All four hold: go on. Otherwise stop here, show the owner the result and ask. Do not change a limit, and do not run a worker again for a better count.

---

### Task 2: The codes, and which of them a fit has

**Files:**
- Modify: `golazo/sheet.py` (`_in_the_rates`, `build_sheet`), `golazo/rundir.py` (`_baseline`), `tests/factory.py` (`BASELINE`)
- Modify: `docs/superpowers/specs/2026-12-28-golazo-design.md` (the table of keys of `baseline.json`, near line 405)
- Test: `tests/test_sheet.py`, `tests/test_rundir.py`, `tests/test_gap.py`

**Interfaces:**
- Produces: `sheet.REASONS: dict[str, str]`, the eight codes in the order of the spec's table, each with its printed words. `other` is not in it.
- Produces: `sheet.reasons_in_the_rates(strengths: model.Fit, fitted: Sequence[MatchRow]) -> list[str]`, codes in the order of `REASONS`.
- Produces: `"reasons_in_the_rates"` in `baseline.json`, a list of codes. `rundir.read_baseline(...)["reasons_in_the_rates"]` is `list[str]`, or `None` for a file without the key.

- [ ] **Step 1: Write the failing tests.** In `tests/test_sheet.py`, beside the tests of the list:

```python
# The entry of the sheet's list that covers each reason, or None for one that is never in the rates.
# A new reason needs a row here.
COVERED_BY = {
    "goals-vs-xg": "and xG over the season",
    "opponents": "- how strong the opponents were",
    "small-sample": None,
    "line-up": None,
    "penalties": None,
    "red-card": None,
    "recent-change": None,
    "shots": None,
}


def saved_reasons(run_dir) -> list[str]:
    return json.loads((run_dir / "baseline.json").read_text())["reasons_in_the_rates"]


def reasons_on_the_list(run_dir) -> list[str]:
    printed = "\n".join(what_the_rates_hold(run_dir))
    return [reason for reason, entry in COVERED_BY.items() if entry and entry in printed]


def test_every_reason_has_a_row_and_its_words():
    assert list(sheet.REASONS) == list(COVERED_BY)
    assert list(sheet.REASONS.values()) == [
        "goals far from xG",
        "the strength of the opponents",
        "a small sample",
        "who plays",
        "penalties",
        "a sending-off",
        "a recent change",
        "shots",
    ]
```

  In `test_the_baseline_ends_with_what_the_rates_hold` add `assert saved_reasons(run) == reasons_on_the_list(run) == ["goals-vs-xg", "opponents"]`, and change its expected last entry to ` So, with as many matches at home as away, a side scores about 1.10 times its season figure at home and 0.90 times away, and concedes the other way round.` In `test_the_list_names_only_what_the_fit_had` add `assert saved_reasons(run) == reasons_on_the_list(run)` and `assert ("goals-vs-xg" in saved_reasons(run)) == ("xG" in entry)`. In `test_the_baseline_shows_which_season_has_the_xg` add `assert saved_reasons(run) == reasons_on_the_list(run) == ["goals-vs-xg", "opponents"]`, for a fit whose only xG is last season's. `KEYS` gets `"reasons_in_the_rates"`.

  In `tests/test_rundir.py`: `test_a_baseline_from_before_the_reasons_were_saved_reads_as_none` (the key left out gives `None`), and two more rows for `test_a_baseline_with_a_wrong_value_at_any_depth_is_refused`: `{"reasons_in_the_rates": "opponents"}` and `{"reasons_in_the_rates": [1]}`. In `tests/test_gap.py`: `test_a_baseline_without_the_saved_reasons_still_has_a_gap`, where `golazo gap` on `recorded(...)` without the key exits with 0 and prints a line that begins with `GAP`.

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_sheet.py tests/test_rundir.py tests/test_gap.py`. Expected: failures on `REASONS`, on the missing key and on the sheet's sentence. The test on `gap` passes already, so break it on purpose once the key is read: make the key required and see it fail.

- [ ] **Step 3: Implement.** Take the list `measures` out of `_in_the_rates` into `_measures(settings: FitSettings, fitted: Sequence[MatchRow]) -> list[str]`, and let both functions use it, so that the list and the saved reasons cannot differ. `goals-vs-xg` is in when `xG` is among the measures. `opponents` is always in. Add `"reasons_in_the_rates": ["goals-vs-xg", "opponents"]` to `BASELINE` in `tests/factory.py`. Above `REASONS`, one comment: the fit has shots on target and not shots, so `shots` is never in the rates, and a gap between goals and shots on target is on the list and belongs under `other`.

- [ ] **Step 4: Run the four checks.** Expected: clean.

- [ ] **Step 5: Show that the tests catch the breaks.** One at a time, and undone after each: return `goals-vs-xg` always; leave `opponents` out; look at this season's matches only; add a ninth code. Report which test fails for each.

---

### Task 3: Read the ticks, and print the answer

**Files:**
- Modify: `golazo/formats.py` (`Wildcard`, `_read_wildcard`), `golazo/price.py` (`price_run`, `_fragile`), `tests/factory.py` (`WILDCARD`)
- Test: `tests/test_formats.py`, `tests/test_price.py`

**Interfaces:**
- Consumes: `sheet.REASONS`, and `read_baseline(...)["reasons_in_the_rates"]` from Task 2.
- Produces, in `formats`:
  - `@dataclass(frozen=True) class Fragile` with `section: str`, `number: str`, `reasons: tuple[str, ...]` (the known codes the worker ticked, each once, in the order of `REASONS`), `other: str | None`, `why: str`. `Wildcard.fragile` becomes `tuple[Fragile, ...]`.
  - `goals_beside_xg(number: str) -> bool`
  - `REASON_STARTS = ("in the baseline: ", "not in the baseline: ", "not checked: ")`
  - `REASON_NOTE = "What follows says whether the baseline allows for a reason. It does not say that the baseline rests on the flagged number."`

- [ ] **Step 1: Write the failing tests.** In `tests/test_formats.py`, with `from golazo.sheet import REASONS` and a helper `ticks(tmp_path, reasons, number="a, likely to fall")` that parses a wild card with one warning and returns its `Fragile`:

```python
def test_each_reason_is_read_alone_and_with_others(tmp_path):
    for code in REASONS:
        assert ticks(tmp_path, code).reasons == (code,) and ticks(tmp_path, code).other is None
    found = ticks(tmp_path, "line-up, small-sample, line-up, other: one big score, at home")
    assert (found.reasons, found.other) == (("small-sample", "line-up"), "one big score, at home")


@pytest.mark.parametrize("text", ["goals-vs-xG", "`goals-vs-xg`", "**goals-vs-xg**", "Goals vs xG", "goals_vs_xg,"])
def test_small_slips_in_a_code_are_read(tmp_path, text):
    assert ticks(tmp_path, text).reasons == ("goals-vs-xg",)
    assert ticks(tmp_path, "lineup").reasons == ("line-up",)


def test_a_code_after_other_is_a_tick(tmp_path):
    found = ticks(tmp_path, "other: set pieces, goals-vs-xg")
    assert (found.reasons, found.other) == (("goals-vs-xg",), "set pieces")
    found = ticks(tmp_path, "other: penalties")
    assert (found.reasons, found.other) == (("penalties",), None)


@pytest.mark.parametrize("text", ["luck", "small-sample, luck", "small-sample; line-up", "other", "other:", "small-sample, other:", ","])
def test_a_warning_without_a_known_reason_is_refused(tmp_path, text):
    with pytest.raises(GolazoError) as err:
        ticks(tmp_path, text)
    assert str(err.value) == (
        f"wildcard.md:2: the third field must have one or more of: {', '.join(REASONS)}, other: <text>; got {text!r}"
    )


@pytest.mark.parametrize(
    ("number", "beside"),
    [
        ("Fulham 2.00 goals against at home from 1.46 xG against, Fulham's goals against likely to fall", True),
        ("Hull City conceded 17 from 27.24 xG against, Hull City's goals against likely to rise", True),
        ("Everton have scored 18 from 22.28 xG, could go either way", True),
        ("Fulham 1.46 xG against, with 2.00 goals against likely to fall", True),
        ("Arsenal 1.72 xG against in the last six and 1.12 before, Arsenal's goals against likely to rise", False),
        ("Wolves 1.72 xG in the last six and 1.12 before, Wolves\u2019 goals likely to fall", False),
        ("Aston Villa 2.83 goals a match over the last six, Aston Villa's goals likely to fall", False),
        ("Arsenal 1.72 xG against in the last six, Arsenal's away goals against likely to rise", False),
        ("Arsenal 1.72 xG in the last six, Arsenal's goals are likely to fall", False),
        ("Fulham 1 goal from 4.1 xG, Fulham's goals likely to rise", True),
    ],
)
def test_goals_beside_xg_is_found_without_the_ending(number, beside):
    assert formats.goals_beside_xg(number) is beside
```

  The old three-field lines in the tests get `small-sample` as their third field where the line has to parse, and keep failing for the same reason where it has to fail. The message for a wrong number of fields ends with the form, `'FRAGILE <section> | <number>, <direction> | <one or more of: goals-vs-xg, ..., other: <text>> | <why>'` with all eight codes written out, so that a worker who has never seen them is told.

  In `tests/test_price.py`:

```python
def warned(tmp_path, *warnings, **changes):
    """The Fragile section of priced.md, and what priced.json counts."""
    lines = "".join(f"FRAGILE Scoring | {warning}\n" for warning in warnings)
    run = write_run(tmp_path, wildcard=f"WILDCARD 401878735 against away\n{lines}ROUTE\nA set piece.\n", **changes)
    price.price_run(run, now=NOW)
    text, data = priced(run)
    return section(text, "Fragile").splitlines(), data["fragile"]


GAP = "Arsenal 0.88 goals against from 1.12 xG against, Arsenal's goals against likely to rise"


def test_each_warning_has_what_the_baseline_allows_for_under_it(tmp_path):
    first, second = f"{GAP} | small-sample | nine matches", "a, likely to fall | other: set pieces | b"
    assert warned(tmp_path, first, second) == (
        [
            formats.REASON_NOTE,
            f"FRAGILE Scoring | {first}",
            "- in the baseline: goals far from xG",
            "- not in the baseline: a small sample",
            f"FRAGILE Scoring | {second}",
            "- not checked: set pieces",
        ],
        2,
    )


def test_reasons_of_one_kind_share_a_line(tmp_path):
    lines, _ = warned(tmp_path, "a, likely to fall | penalties, opponents, small-sample, goals-vs-xg | b")
    assert lines[2:] == [
        "- in the baseline: goals far from xG, the strength of the opponents",
        "- not in the baseline: a small sample, penalties",
    ]


def test_goals_against_xg_is_not_in_a_baseline_without_xg(tmp_path):
    lines, _ = warned(tmp_path, f"{GAP} | goals-vs-xg | b", baseline={"reasons_in_the_rates": ["opponents"]})
    assert lines[2:] == ["- not in the baseline: goals far from xG"]


def test_a_baseline_without_the_saved_reasons_is_not_priced(tmp_path):
    run = write_run(tmp_path)
    (run / "baseline.json").write_text(
        json.dumps({key: value for key, value in BASELINE.items() if key != "reasons_in_the_rates"})
    )
    with pytest.raises(GolazoError, match="baseline.json does not say which reasons .*; open a new run"):
        price.price_run(run, now=NOW)
    assert not list(run.glob("priced.*"))
```

  `test_no_fragile_lines` stays as it is: `none`, no sentence, and a count of 0.

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_formats.py tests/test_price.py`. Expected: failures on the fourth field and the missing names.

- [ ] **Step 3: Implement the parser.** Split the third field on commas and leave out empty parts. A part is a code when its letters alone, in lower case, are those of one in `REASONS`. From the part that begins with `other:` on, a part that is no code is text, and the texts are joined with `, `. Before it, a part that is no code is an error. So is a field with no code and no text, and an `other:` with neither a text nor a code after it, also when a code stands before it. Call it after the section and before the direction, so that one line gives one error, as today.

- [ ] **Step 4: Implement `goals_beside_xg`.** Take off the ending: one of `DIRECTIONS`, and before it, when it is there, `'s goals` or `' goals` with up to two words before `goals`, and `against` or `are` after it. The apostrophe may be the typographic one. Then look for the word `xG` or `xGA`, and for one of `goal`, `goals`, `scored` and `conceded`, in any case. Run it over the 37 warnings of `runs/` and of `trial2/flags-blind.txt`: it finds 25. Comment: `# ponytail: goes by the words, so 1.33 goals from 1.35 xG is called a gap too, and so is an ending in other words. Upgrade: a field for each figure.`

- [ ] **Step 5: Implement the lines in `price.py`.** `_fragile` returns the lines and the count apart. `priced.json` keeps the count of warnings. The worker's line is copied as it stands in the file. Python adds `goals-vs-xg` here and not in the parser, so that `Fragile.reasons` stays what the worker ticked. The message for a missing key: `{run_dir}: baseline.json does not say which reasons the goal rates hold, so an older golazo wrote it; {rundir.NEW_RUN}`. In `tests/factory.py` the warning of `WILDCARD` gets `goals-vs-xg` as its third field.

- [ ] **Step 6: Run the four checks.** Expected: clean.

- [ ] **Step 7: Show that the tests catch the breaks.** One at a time: do not add `goals-vs-xg`; do not take the ending off; treat every part after `other:` as text; count lines in place of warnings. Report which test fails for each.

---

### Task 4: Hold the read to the lines

**Files:**
- Modify: `golazo/formats.py` (`_read_faults`)
- Test: `tests/test_formats.py`

**Interfaces:**
- Consumes: `REASON_STARTS` and `REASON_NOTE` from Task 3.

- [ ] **Step 1: Write the failing tests.** `read_faults` gets a keyword `fragile=""`, whose text it puts under `## Fragile` in the `priced.md` it writes.

```python
SAID = (
    f"{formats.REASON_NOTE}\n"
    "FRAGILE Scoring | a | small-sample | b\n- in the baseline: goals far from xG\n- not in the baseline: a small sample\n"
    "FRAGILE Scoring | c | small-sample | d\n- not in the baseline: a small sample\n"
)
COPIED = (
    f"The route.\n\n{formats.REASON_NOTE}\n\n"
    "- One flag.\n  - in the baseline: goals far from xG\n  - not in the baseline: a small sample\n"
    "- Another flag.\n  - not in the baseline: a small sample"
)
LAST = "\n- Another flag.\n  - not in the baseline: a small sample"


@pytest.mark.parametrize("read, state", [(READ, "pre-confirmed"), (LIVE_READ, "live-60")])
def test_check_passes_a_read_with_the_lines_of_priced_md(tmp_path, read, state):
    assert read_faults(tmp_path, under("The wild card", COPIED, read), state=state, fragile=SAID) == []


@pytest.mark.parametrize(
    "text",
    [
        COPIED.replace("  - in", "* **In").replace("baseline: goals", "baseline:** goals"),
        COPIED.replace("  - ", "> "),
        COPIED.replace("  - ", ""),
        COPIED.replace(formats.REASON_NOTE, f'"{formats.REASON_NOTE}"').replace("far from xG", "far from xG."),
    ],
)
def test_check_takes_the_lines_in_another_dress(tmp_path, text):
    assert read_faults(tmp_path, under("The wild card", text), fragile=SAID) == []


@pytest.mark.parametrize(
    "text",
    [
        "The route.",
        COPIED.replace(formats.REASON_NOTE, ""),
        COPIED.replace(LAST, "\n- Another flag."),
        COPIED.replace("- in the baseline: goals", "- not in the baseline: goals"),
        COPIED.replace("a small sample", "a small sample of matches", 1),
        COPIED + "\n  - not checked: set pieces",
        COPIED.replace("  - in the baseline: goals far from xG\n", "") + "\n  - in the baseline: goals far from xG",
    ],
)
def test_check_refuses_a_read_that_changes_what_python_said_of_a_warning(tmp_path, text):
    [fault] = read_faults(tmp_path, under("The wild card", text), fragile=SAID)
    line = READ.splitlines().index("## The wild card") + 1
    assert fault.startswith(f"read.md:{line}: The wild card must have these lines of priced.md, in this order: ")


def test_check_looks_for_the_lines_under_the_wild_card_only(tmp_path):
    [fault] = read_faults(tmp_path, under("What would change this read", COPIED), fragile=SAID)
    assert fault.endswith("; got: none")
    # A read without that heading has a fault already.
    [fault] = read_faults(tmp_path, READ.replace("## The wild card\n", ""), fragile=SAID)
    assert fault.startswith("read.md:1: the ## headings")


def test_check_asks_an_older_read_for_no_lines(tmp_path):
    assert read_faults(tmp_path, READ, fragile="FRAGILE Scoring | a | b\n") == []
```

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_formats.py`. Expected: `test_check_refuses_...` fails for each text, and so does the first half of `test_check_looks_for_...`. The others pass already and guard the next step.

- [ ] **Step 3: Implement.** One function takes the lines of a section and gives those that are `REASON_NOTE` or begin with one of `REASON_STARTS`, each after it has lost `*`, `_` and backticks, its leading bullet or quote marks and its capitals, and has gone through `_same`. Strip quote marks and a full stop from its end too, and treat `REASON_NOTE` in the same way. Compare the two lists, from `## Fragile` in `priced.md` and `## The wild card` in `read.md`. Unequal lists are one fault, on the line of the heading: `read.md:<n>: The wild card must have these lines of priced.md, in this order: <joined with '; ', or 'none'>; got: <the same>`. The message shows the lines as `priced.md` and the read have them, without their bullets. Without that heading in the read there is a fault already, so add none.

- [ ] **Step 4: Run the four checks.** Expected: clean, with `test_check_counts_the_third_real_read_as_the_design_does` unchanged.

- [ ] **Step 5: Show that the tests catch the breaks.** Compare as sets; then compare sorted; then take the lines from anywhere in the read. Report which text gets through each time.

---

### Task 5: The workers' files and the documents

**Files:**
- Modify: `.claude/agents/wildcard.md`, `.claude/agents/judge.md`, `README.md`, `docs/superpowers/specs/2026-12-28-golazo-design.md`
- Test: `tests/test_agents.py`

**Interfaces:**
- Consumes: `ticking/wildcard.md` from Task 1, `sheet.REASONS`, `formats.REASON_STARTS`, `formats.REASON_NOTE`.

- [ ] **Step 1: Write the failing tests** in `tests/test_agents.py`:

```python
def test_the_wild_card_is_told_the_reasons_check_accepts():
    wildcard = frontmatter("wildcard")[1]
    assert re.findall(r"^\| `([^`]+)` \|", wildcard, re.MULTILINE) == [*sheet.REASONS, "other: <text>"]
    assert "Tick every reason that the line gives, in its number or in its sentence." in wildcard
    assert "Do not write whether the baseline allows for a reason. Python works that out." in wildcard
    # Python says it, from the fit of the run.
    assert "the baseline already allows for this" not in wildcard
    assert "already in the goal rates" not in wildcard


def test_the_judge_copies_what_python_said_of_each_flag():
    [item] = re.findall(r"^\d\. \*\*The wild card\.\*\* (.+)$", frontmatter("judge")[1], re.MULTILINE)
    assert f"`{formats.REASON_NOTE.split(' whether')[0]}`" in item
    for start in formats.REASON_STARTS:
        assert f"`{start.removesuffix(': ')}`" in item
    assert "each as a bullet of its own" in item
    assert "Give them in the order of `priced.md` and leave their codes out." in item
    assert "do not say in your own words what the baseline allows for" in item
    assert "or on its reason, such as the same absence, say so, with the size" in item
    assert "the code of this run is older than the workers' files" in item
    assert "already allows for this" not in item and "apart from" not in item
```

  Change the two tests that hold the old words. In `test_the_workers_are_told_what_check_holds_their_lines_to`, the form has four fields. In `test_the_workers_point_to_the_list_on_the_sheet`, drop the lines on `wildcard` (the pointer, the caveat, `leave those words out`, `apart from`) and the lines on section 7 of the read (`Do not say it of any other.`, `add apart from ...`, `When a ruling you applied ...`). Keep those on the rulings, on The match and on the example without xG.

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_agents.py`. Expected: both new tests and the changed form fail.

- [ ] **Step 3: `wildcard.md`** becomes `ticking/wildcard.md`, unchanged.

- [ ] **Step 4: `judge.md`, section 7 of the read.** Everything from `Then the FRAGILE lines.` to the end of the item is replaced by:

> Then the `FRAGILE` lines. Give them in the order of `priced.md` and leave their codes out. Above them `priced.md` has a sentence that begins `What follows says`. Copy it, word for word, on a line of its own. Under each flag `priced.md` has lines that begin with `in the baseline`, `not in the baseline` or `not checked`. Copy them under that flag, word for word and in the same order, each as a bullet of its own. In this section do not say in your own words what the baseline allows for, because these lines say it. They are about the baseline and not about your rulings. So when a ruling you applied rests on the figure of a flag, or on its reason, such as the same absence, say so, with the size. When `priced.md` has flags and no such lines, say that it is not known whether the baseline allows for them, because the code of this run is older than the workers' files.

  In Step 4 of `judge.md`, after `Replace a wrong price with the one in priced.md.`, add: `Copy a missing or a changed line under The wild card from priced.md again, under the flag it belongs to. When only the order is wrong, move the whole flag with its lines.` with `priced.md` in backticks. Nothing else in the file changes.

- [ ] **Step 5: The documents.**
  - Main design: the list of what `check` refuses (near line 469) gets a warning with no known reason, and a read that does not have the lines of `priced.md`. The paragraph on `priced.md` (529), the wild card's `Must`, its paragraph on what counts as thin and its output form (961 to 970), and section 7 of the read (1003) say what the new files say. One entry at the end of Decided after the draft: the wild card ticks reasons and Python says which the baseline has, because a caveat in words went wrong in eight findings (issue 16), and it says `baseline` because a ruling can put a reason into the price. The entry also says that Python adds `goals-vs-xg` where goals stand beside xG, and that `check` does not refuse the line, because a refusal uses up the one send-back.
  - Also in the main design: what `price` refuses gets a `baseline.json` without the saved reasons, and the part on how `check` tests `read.md` (near line 472) gets the lines under The wild card.
  - README, the row on `golazo check`: it also holds the lines on the baseline under The wild card to `priced.md`.
  - README: run `golazo check` on all seven folders under `runs/eng.1`, and let the paragraph that begins `The three committed runs were made before` say how many there are and what is refused in them. It now refuses their warnings too, which have no reasons.

- [ ] **Step 6: Run the four checks.** Expected: clean. `test_no_worker_is_told_by_hand_what_the_fit_has` passes without a new entry in `MAY_SAY`.

- [ ] **Step 7: Run `$PY -m golazo.cli score`** from the worktree. It needs the network for the season files. Expected: its tables, over the kept runs, and no error. Report the output.

---

### Task 6: Try the read before the merge

The controller does this itself. It changes only the spec.

**Files:**
- Create, ignored by git: `.superpowers/sdd/2027-01-02-warning-reasons/read/` in the main checkout
- Modify: the spec (`## The result of the read test`, after the result of Task 1)

- [ ] **Step 1: Build three folders,** one for each match, from `trial2/runs/`: Villa `w4486d6`, Fulham `w77c3bd`, Hull `w7d2eb2`. Copy `match.json`, `baseline.json`, `sheet.md`, both notes files and the four cases, and nothing else. Add `"reasons_in_the_rates": ["goals-vs-xg", "opponents"]` to each `baseline.json`. Add the new `judge.md` without its frontmatter as `definition.md`, and a `wildcard.md` from Task 1: of the two for that match, the one with a warning on `line-up`. When both or neither have one, the first by folder name. Run `golazo check` on each folder before a judge starts. If it refuses the wild card, take the other one for that match and write that down. If it refuses both, stop and ask the owner.

- [ ] **Step 2: Run three judges** as general-purpose agents, model `opus`, effort `high`, as in the frontmatter of `judge.md`. Each prompt names the folder, says that `definition.md` is its instructions and that nothing adds to them, and says that `golazo` stands for `<worktree>/.venv/bin/python -m golazo.cli`, run from the worktree. All four steps of the file are done. `priced.md` will have a `PRICED_LATE` line, which does no harm.

- [ ] **Step 3: Read all three** and run `golazo check` on each once more.

| It holds when | Limit |
|---|---|
| `check` prints no fault on the lines under The wild card | in all three |
| each block of lines stands under its own flag | in all three |
| under The wild card no sentence of the judge's own says what the baseline allows for | in all three |
| each applied ruling that rests on the figure or the reason of a flag is named beside that flag, with its size | in all three. With no such ruling in any of them: not tested, and the owner is told before the pull request is opened |
| an applied ruling has its reason on the sheet's list | at most 1 over the three |

  Other faults that `check` prints, such as crowded paragraphs, are written down and not counted.

- [ ] **Step 4: Write the result on the spec,** whichever way it went. When it does not hold, stop and ask the owner before a pull request is opened.

---

## After the last task

- The pull request says what the owner still has to do after the merge: read the first real run by hand, for the warnings, for goals set beside xG in The match (finding 5), and for an absence that a warning and a ruling share. It also names what the trials did not test: a live run, and `opponents` when no warning had it.
- The files in `.claude/` take effect only once they are on `main`.
- A run whose sheet was written before the merge cannot be priced after it. Finish it before, or start it again. The pull request says this too, because only the owner knows of an open run.

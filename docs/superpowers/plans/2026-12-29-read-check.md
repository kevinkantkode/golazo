# The Read Is Checked: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `golazo check` tests `read.md`, the judge corrects its read once from what `check` prints, and the dispatcher shows the owner what is left.

**Architecture:** `golazo/formats.py` gets one function that counts figures and one that lists the faults of a read. `check_run` calls the second when the folder has a `read.md`. The judge's definition gets the countable rule and a fourth step, and the match skill runs `check` once more at Finish.

**Tech Stack:** Python 3.11+, standard library. `pytest`, `ruff`, `mypy`. Claude Code worker definitions and one skill.

**Spec:** `docs/superpowers/specs/2026-12-29-read-check-design.md`. Read it first. "The design" below is `docs/superpowers/specs/2026-12-28-golazo-design.md`.

## Before Task 1

- [ ] **`main` has the deferred-items work.** `grep -c DIRECTIONS golazo/formats.py` prints 1 or more, and `.claude/hooks/write_guard.py` exists. Without it, stop: that work rewrites `check_run` and `tests/test_agents.py`, and this plan is written against the result.
- [ ] **The branch.** `kevin-claude/mystifying-hermann-aaea28` has the spec and this plan. Bring it up to the new `main` first.
- [ ] **The tools.** They are not on PATH in Claude's shell. Build a scratch environment outside the repository, which can take several minutes, and call its `bin` folder `$V` below: `uv venv venv && uv pip install --python venv/bin/python -e "<repository>[dev]"`. `<repository>` is the checkout you work in: `$V/golazo` runs the code of the folder it was installed from, so one installed from another checkout prints `OK` in step 9 of Task 1.
- [ ] **A clean start.** `$V/python -m pytest -p no:cacheprovider -q` passes from the repository root.

The plan names what to change by its text and not by line number. If a text it says to find is not in the file exactly once, something has changed since: stop and say which.

## Global Constraints

- At most 4 figures in a paragraph, at most 60 in the counted topics together. Before kickoff only. A live read gets the headings and the prices tests.
- The counted topics are `Where they stand and how they come in`, `How each side scores and concedes` and `Style`.
- Each fault is one line, `read.md:<line>: <what is wrong>`, and all of them are listed at once.
- The judge has one correction and is never sent back. No line that `check` prints at Finish ends the run.
- No new dependency and no new module. Each naive constant carries a `# ponytail:` comment with its ceiling and its upgrade.
- Tests run with no network. `ruff check .` and `mypy golazo` stay clean.
- No worker definition names a real side or player.
- Nothing is committed to `main`. Under subagent-driven execution the controller runs a task's commit step after its review has passed, and implementers leave their changes uncommitted. The spec and this plan are not part of a task's commit.

## Decided here, beyond the spec

- **A club's name is not a figure.** ESPN calls three Bundesliga sides `1. FC Union Berlin`, `Schalke 04` and `SC Paderborn 07`. The names of the five leagues' teams that contain a digit are taken out of a paragraph before it is counted, whatever the match's league, because Schedule has the European matches too.
- **An en dash counts as a hyphen, and a minus sign belongs to its number.** `2–1` is one figure, and so is `-12`.
- **A whole number with a `%` or `percent`, or alone in a table's cell, is always refused** in the Headline and the branch table, because `priced.md` prints every price with a decimal. The table's cell came from the final review, so the tests printed below do not have it: the committed ones stand. That is how "about 40%" is caught, even when a ruling's reason in `priced.md` happens to say 40.
- **A read with no `priced.md` beside it** gives the one line `priced.md: cannot read the file: ...`, from `read_lines`.
- **The owner is shown the problems, and not the `OK checked` line.**

## Review Focus

Inputs the spec implies and a person will hit. Each has a test in Task 1.

1. **A Bundesliga match.** Naming Schalke 04 twice must not use up half a paragraph's figures.
2. **A read typed with en dashes,** `2–1` and `76–90+`. The same count as with hyphens.
3. **A price rounded to a whole number,** "about 40%". Refused.
4. **A topic written in bold and not as a heading.** Refused as a heading, because nothing under it would be counted and the read would pass unread.
5. **Windows line endings and trailing spaces.** Tolerated, as in every other worker's file.

---

### Task 1: `golazo check` reads the read

**Files:**
- Modify: `golazo/formats.py`, `golazo/rundir.py` (`AFTER_SHEET`)
- Modify: `README.md`, the design (sections 9, 20 and 22)
- Test: `tests/factory.py`, `tests/test_formats.py`, `tests/test_e2e.py`, `tests/test_agents.py` (one line)

**Interfaces:**
- Consumes: `read_lines(path) -> list[tuple[int, str]]`, which drops blank lines and keeps the numbers, so a gap in the numbers is a paragraph break. `sheet.BANDS`. `names.teams(league) -> tuple[Team, ...]` from `golazo.data`.
- Produces, in `golazo/formats.py`, for Task 2:
  - `LIVE_SECTION: str`, `READ_SECTIONS: tuple[str, ...]` (seven), `MATCH_TOPICS: tuple[str, ...]` (five, `Style` last), `COUNTED_TOPICS: tuple[str, ...]` (three of them)
  - `PARAGRAPH_FIGURES = 4`, `READ_FIGURES = 60`
  - `figures(text: str) -> list[str]`, the figures in the order they stand
- Produces, in `tests/factory.py`: `READ`, `LIVE_READ` and `under(heading, text, read=READ) -> str`.

- [ ] **Step 1: Write the failing tests for the count**

In `tests/test_formats.py`:

```python
@pytest.mark.parametrize(
    "text, counted",
    [
        ("0.44 of them, in 13 matches", ["0.44", "13"]),
        ("It ended 2-1.", ["2-1"]),
        ("a 4-2-3-1", ["4-2-3-1"]),
        ("won 6, drawn 3, lost 0", ["won 6, drawn 3, lost 0"]),
        ("Won 6, drawn 3 and lost 0.", ["Won 6, drawn 3 and lost 0"]),
        ("Liverpool 7, 2 and 0", ["7", "2", "0"]),
        ("over 2.5, and after minute 75", ["2.5", "75"]),
        ("**2.83** a match (0.29), and a goal difference of -12", ["2.83", "0.29", "-12"]),
        ("on 2027-01-02", []),
        ("in 0-15, 31-45+ and 76-90+", []),
        ("the 5th, the 77th minute, Starting11", []),
        ("fifth, with three", []),
        # A dash that an editor or a model sets in place of the hyphen.
        ("2\u20131, and in 76\u201390+", ["2-1"]),
    ],
)
def test_what_counts_as_a_figure(text, counted):
    assert formats.figures(text) == counted
```

- [ ] **Step 2: Run them to see them fail**

Run: `$V/python -m pytest -p no:cacheprovider -q tests/test_formats.py -k counts_as`
Expected: 13 failed, `module 'golazo.formats' has no attribute 'figures'`

- [ ] **Step 3: Implement `figures(text: str) -> list[str]`**

Add the constants named under Interfaces, with the headings exactly as the spec has them. The pattern is the one part the tests do not settle. A date and a band match outside the group, so that neither is read as a score:

```python
FIGURE = re.compile(
    r"(?<![\w.])(?<!\w-)"
    rf"(?:\d{{4}}-\d\d-\d\d|{'|'.join(map(re.escape, BANDS))}"
    r"|(won \d+,\s+drawn \d+(?:,|,?\s+and)\s+lost \d+|-?\d+(?:\.\d+)?(?:-\d+)*))"
    r"(?![\w-]|\.\d)",
    re.IGNORECASE,
)
```

`figures` returns group 1 of every match that has one, after replacing the en dash `\u2013` with a hyphen. The two limits carry a `# ponytail:` comment: held before kickoff only, because no live read exists to set one from. The upgrade is to set both from the first live read, and to leave out a minute (`56'`) and the score beside it.

- [ ] **Step 4: Run them to see them pass**

Run: the command of step 2. Expected: 13 passed.

- [ ] **Step 5: Write the failing tests for the read**

In `tests/factory.py`, above `write_run`:

```python
# The least a read may have. under() puts a paragraph beneath one of its headings.
READ = """# Crystal Palace v Arsenal

## Headline

## How it plays out

## The match

### Who is in and who is out

### Where they stand and how they come in

### How each side scores and concedes

### What is around this match

### Style

## Scorers and corners

## The wild card

## What would change this read

## What the numbers do with that
"""
LIVE_READ = READ.replace("## Headline\n", "## State now\n\n## Headline\n")


def under(heading: str, text: str, read: str = READ) -> str:
    assert f" {heading}\n" in read
    return read.replace(f" {heading}\n", f" {heading}\n\n{text}\n")
```

In `tests/test_formats.py`, with `from pathlib import Path` and the three new names from `tests.factory` imported at the top:

```python
STAND, SCORES = formats.COUNTED_TOPICS[:2]


def read_faults(tmp_path, read, *, state="pre-confirmed", league="eng.1", priced="| Home win | 39.9 | 40.1 |\n"):
    """What check says of read.md, in a run with nothing else wrong."""
    run = run_folder(tmp_path, state=state)
    match = json.loads((run / "match.json").read_text())
    write(run, "match.json", json.dumps({**match, "league": league}))
    write(run, "priced.md", priced)
    write(run, "read.md", read)
    return formats.check_run(run)


def test_check_passes_a_read_and_names_it(tmp_path, capsys):
    assert read_faults(tmp_path, READ) == []
    assert cli.main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "OK checked case-home.md, read.md\n"
    # A contrast in style is not always there.
    assert read_faults(tmp_path, READ.replace("### Style\n", "")) == []
    assert read_faults(tmp_path, LIVE_READ, state="live-60") == []


@pytest.mark.parametrize(
    "read, state, starts",
    [
        (READ.replace("# Crystal", "Crystal", 1), "pre-confirmed", ["read.md:1: the first line"]),
        ("", "pre-confirmed", ["read.md:1: the first line", "read.md:1: the ## headings"]),
        (READ.replace("## The wild card\n", ""), "pre-confirmed", ["read.md:1: the ## headings"]),
        (READ.replace("## Headline", "## The headline"), "pre-confirmed", ["read.md:1: the ## headings"]),
        # State now is for a live run, and a live run has it.
        (LIVE_READ, "pre-confirmed", ["read.md:1: the ## headings"]),
        (READ, "live-60", ["read.md:1: the ## headings"]),
        (READ.replace("### What is around this match\n", ""), "pre-confirmed", ["read.md:7: the ### headings"]),
        # A topic in bold is no heading, and nothing under it would be counted.
        (READ.replace("### How each", "**How each"), "pre-confirmed", ["read.md:7: the ### headings"]),
        (READ.replace("\n", "  \r\n"), "pre-confirmed", []),
    ],
)
def test_the_headings_of_a_read(tmp_path, read, state, starts):
    faults = read_faults(tmp_path, read, state=state)
    assert len(faults) == len(starts) and all(map(str.startswith, faults, starts)), faults


def test_a_paragraph_of_a_counted_topic_has_at_most_four_figures(tmp_path):
    assert read_faults(tmp_path, under(STAND, "1, 2, 3 and 4.\n\n5, 6, 7 and 8.")) == []
    for topic in formats.COUNTED_TOPICS:
        # Bullets belong to the paragraph they stand in.
        read = under(topic, "Level.\n\nThe point:\n- 1.10 and 2-1\n- won 6, drawn 3, lost 0, then 13 and 7")
        line = read[: read.index("The point:")].count("\n") + 1
        assert read_faults(tmp_path, read) == [
            f"read.md:{line}: 5 figures in one paragraph, at most 4: 1.10; 2-1; won 6, drawn 3, lost 0; 13; 7"
        ]


def test_team_news_and_the_schedule_are_not_counted(tmp_path):
    crowded = "1, 2, 3, 4, 5 and 6."
    for topic in set(formats.MATCH_TOPICS) - set(formats.COUNTED_TOPICS):
        assert read_faults(tmp_path, under(topic, crowded)) == []


def test_the_counted_topics_have_at_most_sixty_figures_together(tmp_path):
    fours = "\n\n".join(["1, 2, 3 and 4."] * 15)
    assert read_faults(tmp_path, under(STAND, fours)) == []
    [fault] = read_faults(tmp_path, under(SCORES, "One more: 5.", under(STAND, fours)))
    assert fault == f"read.md:13: 61 figures in {', '.join(formats.COUNTED_TOPICS)} together, at most 60"


def test_the_figures_of_a_live_read_are_not_counted(tmp_path):
    crowded = "At 58' and 1-0: 9 shots to 4, 3 on target to 1, 5 corners to 2, 61 to 39."
    assert read_faults(tmp_path, under(SCORES, crowded, LIVE_READ), state="live-60") == []


def test_a_name_with_a_number_in_it_is_not_a_figure(tmp_path):
    text = "Schalke 04 beat 1. FC Union Berlin 2-0, SC Paderborn 07 3-1 and Schalke 04 are on 30 from 17."
    assert read_faults(tmp_path, under(STAND, text), league="ger.1") == []


@pytest.mark.parametrize(
    "heading, text, wrong",
    [
        ("Headline", "| Home win | 40.1 | (39.9) |\n\nPalace 40.1%.", []),
        ("Headline", "| Home win | 40.2 | (39.9) |", ["40.2"]),
        # Rounded: priced.md prints no price without a decimal.
        ("Headline", "Palace win about 40% of the time.", ["40"]),
        ("Headline", "40.2 here, 40.2 there and 7.5.", ["40.2", "7.5"]),
        ("How it plays out", "| first goal | 41.0 |", ["41.0"]),
        # The script may quote the sheet, as with a share from Timing.
        ("How it plays out", "They score 0.26 of their goals late.", []),
        ("The wild card", "It fails 12.3 of the time.", []),
    ],
)
def test_the_prices_of_a_read_are_those_of_priced_md(tmp_path, heading, text, wrong):
    faults = read_faults(tmp_path, under(heading, text))
    assert [fault.split(": ", 1)[1] for fault in faults] == [f"{figure} is not a figure of priced.md" for figure in wrong]
    live_read = under(heading, text, LIVE_READ)
    assert len(read_faults(tmp_path, live_read, state="live-60")) == len(wrong)


def test_check_needs_priced_md_beside_a_read(tmp_path):
    run = run_folder(tmp_path)
    write(run, "read.md", READ)
    [problem] = formats.check_run(run)
    assert problem.startswith("priced.md: cannot read the file")


def test_check_counts_the_third_real_read_as_the_design_does():
    runs = Path(__file__).parent.parent / "runs" / "eng.1"
    third = runs / "2026-12-30-aston-villa-v-liverpool" / "071740-pre-expected"
    said = [line for line in formats.check_run(third) if line.startswith("read.md:")]
    assert [line.split(" figures")[0] for line in said] == [
        "read.md:68: 8", "read.md:70: 8", "read.md:72: 8", "read.md:78: 6", "read.md:86: 7", "read.md:90: 6",
        "read.md:92: 6", "read.md:66: 70",
    ]
    second = runs / "2026-12-30-fulham-v-arsenal" / "064142-pre-expected"
    assert [line[:12] for line in formats.check_run(second) if line.startswith("read.md:")] == [
        "read.md:1: t", "read.md:25: ",
    ]
```

In `tests/test_e2e.py`, both whole runs do what Finish will do. The run before kickoff writes `{"read.md": READ}` and the live run `{"read.md": LIVE_READ}` in place of `"The read.\n"`, and each then runs `command("check", run)` before `command("record", run)`.

In `tests/test_agents.py`, `test_the_guard_lets_each_worker_write_its_own_files` adds `"read.md"` to `formats.WORKER_FILES` by hand. That name is now in the tuple, so the line becomes `sorted([*formats.WORKER_FILES, "rulings.md"])`.

The stubs of `read.md` in `tests/test_record.py` and `tests/test_price.py` stay. Neither runs `check`.

- [ ] **Step 6: Run them to see them fail**

Run: `$V/python -m pytest -p no:cacheprovider -q tests/test_formats.py tests/test_agents.py tests/test_e2e.py`
Expected: 18 failed, because `check` does not read `read.md` yet.

- [ ] **Step 7: Implement the faults of a read**

In `golazo/formats.py`:

- `"read.md"` goes last in `WORKER_FILES`. In `golazo/rundir.py` it goes last in `AFTER_SHEET`.
- `_read_faults(run_dir: Path, league: str, *, live: bool) -> list[str]`, called from `check_run` for `read.md` inside the `try` that already turns a `GolazoError` into a problem, in place of a reader.

The lines it returns, in this order. A read with no first line gets the first two:

| Line | When |
|---|---|
| `read.md:1: the first line must be the title, '# <title>'` | It does not begin with `# ` |
| `read.md:1: the ## headings must be, in this order: <expected>; got: <found>` | They differ. `LIVE_SECTION` is expected first in a live run, and only there |
| `read.md:<n>: the ### headings of The match must be, in this order: <expected> (Style may be left out); got: <found>` | They differ, and the read has `## The match`, whose line is `<n>` |
| `read.md:<n>: <figure> is not a figure of priced.md` | Under `## Headline`, or in a line beginning with `\|` under `## How it plays out`: a number with a decimal point, or a whole number before a `%`, that is not among the decimals in `priced.md`. Once for each figure on a line |
| `read.md:<n>: <count> figures in one paragraph, at most 4: <a>; <b>; ...` | Before kickoff, a paragraph under a counted topic. `<n>` is its first line |
| `read.md:<n>: <count> figures in <topic>, <topic>, <topic> together, at most 60` | Before kickoff. `<n>` is the first line counted |

Lists are joined with `, ` and figures with `; `, because a record has commas in it. A line that begins with `#` is no part of a paragraph. The lines of a paragraph are joined with a space before they are counted, so that a record broken over two lines is still one figure.

- [ ] **Step 8: Run everything**

Run: `$V/python -m pytest -p no:cacheprovider -q`, `$V/ruff check .` and `$V/mypy golazo`
Expected: all pass, all clean.

- [ ] **Step 9: See it on the real runs**

Run: `$V/golazo check runs/eng.1/2026-12-30-aston-villa-v-liverpool/071740-pre-expected`
Expected: exit 1 and eight lines, all about `read.md`: 8, 8, 8, 6, 7, 6 and 6 figures, and 70 together.

- [ ] **Step 10: Bring the documents into line**

- **`README.md`:** the row for `golazo check` says that it also tests the read, and how. `read.md` is read by `check` and by you. The judge runs `check` as well as `price`. The paragraph on the first committed run says that `check` refuses all three committed runs, that the other two are refused for their reads only, and that all three are kept as they were.
- **The design, section 9, `golazo check`:** what it tests in `read.md`, from the spec's table of tests. That it compares the read with `priced.md`, and which line stands when that file is missing.
- **The design, section 20:** the rows of the spec's Known ceilings. If a row there says that the rules for the read are held by the judge's definition alone, the spec's last row takes its place.
- **The design, section 22:** the read's tests, in one or two lines, and that both whole runs check their read.

- [ ] **Step 11: Commit**

```bash
git add golazo/formats.py golazo/rundir.py tests/factory.py tests/test_formats.py tests/test_e2e.py tests/test_agents.py README.md docs/superpowers/specs/2026-12-28-golazo-design.md
git commit -m "feat(check): the read's headings, its figures and its prices"
```

---

### Task 2: The judge corrects its read, and the owner sees what is left

**Files:**
- Modify: `.claude/agents/judge.md`, `.claude/skills/match/SKILL.md`
- Modify: the design (sections 8, 14, 15 and 27)
- Test: `tests/test_agents.py`

**Interfaces:**
- Consumes: from Task 1, `formats.LIVE_SECTION`, `READ_SECTIONS`, `MATCH_TOPICS`, `COUNTED_TOPICS`, `PARAGRAPH_FIGURES`, `READ_FIGURES`, `figures`. Already there: `formats.COUNT_WORDS`, and `frontmatter(name)` in the test file.

- [ ] **Step 1: Write the failing tests**

In `EXPECTED`, the judge's tools become `"Read, Write, Edit, Bash"`. Then:

```python
def test_the_judge_is_told_what_check_holds_the_read_to():
    step = frontmatter("judge")[1].split("\n## Step 3: Write the read\n")[1].split("\n## Step 4: Check the read\n")[0]
    assert f"{', '.join(f'`## {name}`' for name in formats.READ_SECTIONS)}. In a live run" in step
    assert f"In a live run `## {formats.LIVE_SECTION}` comes before `## {formats.READ_SECTIONS[0]}`." in step
    *topics, last = (f"`### {name}`" for name in formats.MATCH_TOPICS)
    assert f"{', '.join(topics)} and {last}. Leave the last one out" in step
    assert f"two or three, and never more than {formats.COUNT_WORDS[formats.PARAGRAPH_FIGURES]}." in step
    first, second, third = formats.COUNTED_TOPICS
    assert f"{first}, {second} and {third} have at most {formats.READ_FIGURES} figures between them." in step
    # The form it is told to write a record in is the one that counts as one figure.
    [record] = re.findall(r"a record written as `(.+?)`", step)
    assert formats.figures(record) == [record]


def test_the_judge_checks_its_read_and_corrects_it_once():
    body = frontmatter("judge")[1]
    check = body.split("\n## Step 4: Check the read\n")[1]
    assert "You work in four steps" in body and "\ngolazo check <run folder>\n" in check
    assert "That is your one correction" in check and "Do not touch `rulings.md`" in check
    assert "You run no command but `golazo price` and `golazo check`." in check
```

In `test_the_skill_runs_every_command_on_both_paths`, after the line on `golazo live`, in place of the line on `golazo record`:

```python
    # What is left wrong in the read reaches the owner, and a priced run is not lost for it.
    assert finish.index("Run `golazo check <run>`") < finish.index("Run `golazo record <run>`")
    assert "The one at Finish ends no run and sends no worker back." in finish
```

- [ ] **Step 2: Run them to see them fail**

Run: `$V/python -m pytest -p no:cacheprovider -q tests/test_agents.py`
Expected: 4 failed: the judge's frontmatter, the two new tests, and the skill's commands.

- [ ] **Step 3: Change the judge's definition**

The wording is the product here, so it is given in full. Each text to find stands in the file once.

1. **In the frontmatter.** Find `tools: Read, Write, Bash`. Put:

   > tools: Read, Write, Edit, Bash

2. **Before Step 1.** Find `You work in three steps, in this order.`. Put:

   > You work in four steps, in this order.

3. **Before the list of sections.** Find `The read has these sections, in this order:`. Put:

   > The read has these sections, in this order. The title is the first line and begins with `# `. Every other section stands under its heading, word for word, because `golazo check` finds it by that: `## Headline`, `## How it plays out`, `## The match`, `## Scorers and corners`, `## The wild card`, `## What would change this read`, `## What the numbers do with that`. In a live run `## State now` comes before `## Headline`. Begin no other line with `## `.

4. **In section 5, The match.** Find `Write on each of the topics below, in this order.`. Put:

   > Write on each of the topics below, in this order, each under its heading, word for word: `### Who is in and who is out`, `### Where they stand and how they come in`, `### How each side scores and concedes`, `### What is around this match` and `### Style`. Leave the last one out when you have nothing to write under it.

5. **In the paragraph on figures.** Find `and then gives the two or three figures that carry it.`. Put:

   > and then gives the figures that carry it: two or three, and never more than four. The topics Where they stand and how they come in, How each side scores and concedes and Style have at most 60 figures between them. `golazo check` counts them in a run before kickoff. A figure is a number in digits. Write a figure that you take from a file in digits, as its file has it, and a place in the table as a word, such as fifth. A match score counts as one figure, and so does a record written as `won 6, drawn 3, lost 0`. A date, written YYYY-MM-DD, and a band of Timing are not figures.

6. **Further on in the same paragraph.** Find `A won, drawn and lost record counts as one figure, and so does a match score. Team news and the schedule are facts, not figures: give each one`. Put:

   > Team news and the schedule are facts, not figures, and are not counted: give each one

7. **In the list of facts that are easy to pass over, at Game state.** Find `Give the record as the sheet prints it.`. Put:

   > Give the record in the words won, drawn and lost, with the numbers the sheet prints.

8. **In the first of the Rules for the read.** Find `Do not round one differently.`. Put:

   > Do not round one differently. `golazo check` looks up in `priced.md` every figure with a decimal point or a `%` under Headline and in the branch table.

9. **At the end.** The paragraph that begins `You do not search the web.` goes. In its place, before the line on success, comes the fourth step:

````markdown
## Step 4: Check the read

Run this:

```bash
golazo check <run folder>
```

A line that begins with `read.md` is about the read. A line that begins with any other name is not yours to mend. When no line begins with `read.md`, you are done.

Otherwise correct `read.md` for every one of those lines, with Edit, and run the command once more. That is your one correction: whatever the second run prints, change nothing more. Take out the figures that carry least. Do not write a figure as a word to pass, and do not move one to a topic that is not counted. A crowded paragraph may become two only when each has a point of its own. Do not touch `rulings.md` or any other file.

You do not search the web. You run no command but `golazo price` and `golazo check`.
````

- [ ] **Step 4: Change the skill**

Each text to find stands in the file once.

1. **Finish, a new step 2; the steps after it move down by one.** Find:

   > 2. Run `golazo record <run>`.

   Put:

   > 2. Run `golazo check <run>`. The judge has already corrected its read once, so nothing this prints ends the run, and no worker is sent back for it. Keep its lines for step 5.
   > 3. Run `golazo record <run>`.

2. **Finish, the step on the branch.** Find:

   > 3. Run `git branch --show-current`.

   Put:

   > 4. Run `git branch --show-current`.

3. **In the same step.** Find `and why, and go to step 4.`. Put:

   > and why, and go to step 5.

4. **Finish, the last step.** Find:

   > 4. Tell the owner the first line of `priced.md`,

   Put:

   > 5. Tell the owner the first line of `priced.md`,

5. **In the same step.** Find:

   > and the path to `read.md`. Do not recap

   Put:

   > and the path to `read.md`. When `golazo check` printed problems in step 2, give him every line after that path, word for word. Do not recap

6. **When something fails, a new first paragraph.** Find `## When something fails`. Put:

   > ## When something fails
   >
   > The lines below on `golazo check` are about the checks before the judge. The one at Finish ends no run and sends no worker back.

7. **The bullet on the judge.** Find `It has already had its one correction, and a run is priced once.`. Put:

   > It has had its corrections, one for the rulings and one for the read, and a run is priced once.

- [ ] **Step 5: Run everything**

Run: `$V/python -m pytest -p no:cacheprovider -q`, `$V/ruff check .` and `$V/mypy golazo`
Expected: all pass, all clean.

- [ ] **Step 6: Bring the design into line**

- **Section 8:** both diagrams: the judge runs `check` after `read.md`, and `check` runs again before `record`. `read.md` is read by `check` too.
- **Section 14:** the judge's tools and its order of work. `Run any command but golazo price` becomes `golazo price` and `golazo check`. The paragraph **Density** takes the limits, the counted topics and what a figure is, from the spec.
- **Section 15:** step 7 of both paths, and Failure: what `check` prints at Finish ends no run and sends nobody back.
- **Section 27:** one line for each decision, each with the finding behind it, in the section's own form: the read is checked, and the judge corrects it once (9 of the 20 paragraphs of The match in the third real read had more than three figures, under the rule that forbids it). Team news, the schedule and a live run are not counted, and why. No line ends the run at Finish, and why. A separate writer was weighed and stays open.

- [ ] **Step 7: Commit**

```bash
git add .claude/agents/judge.md .claude/skills/match/SKILL.md tests/test_agents.py docs/superpowers/specs/2026-12-28-golazo-design.md
git commit -m "feat(agents): the judge checks its read and corrects it once"
```

---

## After the merge

The first real run once `main` has both tasks is the measurement, and it is the owner's to start with `/match`. Three things to note from it: how many lines the judge's first check printed, which is in its transcript; how many were left; and which judgement rules the read still broke. In the desktop app the changed judge runs only once the main checkout has it.

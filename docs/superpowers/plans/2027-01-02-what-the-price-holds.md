# What the Price Holds Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The sheet prints one list of what is already in the goal rates, the workers' files point to it with general rules, and a test fails when something enters the price without an entry.

**Architecture:** `golazo/sheet.py` builds the list from the fit of the run and prints it as the last part of `## Baseline`. `advocate.md`, `judge.md` and `wildcard.md` lose their sentences on xG and point to the list. Then 30 short worker runs, three of them with part of the read, check the new files against limits that the design fixed, before anything is merged.

**Tech Stack:** Python 3.11+, standard library and `requests` only. `pytest`, `ruff`, `mypy --strict`.

**Spec:** `docs/superpowers/specs/2027-01-02-what-the-price-holds-design.md`. Read it before any task. The main design is `docs/superpowers/specs/2026-12-28-golazo-design.md`.

## Global Constraints

- Work on a branch in a worktree, never on `main`. The base is `9377f5a`.
- No implementer commits, stages or stashes. Each task ends by reporting the files it changed. The controller commits after review. The spec and this plan are left for the owner to commit. They are untracked in the main checkout, so copy both into the worktree at the start.
- Nothing here has states, retries or more than one actor, so there is no event table. All tasks are normal, none is risky.
- Tools are not on `PATH`. Build an environment once, in the worktree: `~/.local/bin/uv venv --python 3.13 .venv`, then `~/.local/bin/uv pip install --python .venv/bin/python "pytest>=8.0" "pytest-cov>=5.0" "ruff==0.17.8" "mypy==2.5.0" requests types-requests`. Commands below write `$PY` for `.venv/bin/python`.
- Tasks 1 and 2 end with these clean: `$PY -m pytest -p no:cacheprovider -q --cov`, `$PY -m ruff check .`, `$PY -m ruff format --check .`, `$PY -m mypy`. Before this plan the suite has 1,604 tests. Coverage of `golazo/` must not fall under 98%.
- No new dependency. Tests use no network.
- Where this plan or the spec gives words for the sheet or for a worker's file, use exactly those.
- Worker prompts are short plain sentences with no em dash. Test names are sentences, as in the files they join.
- `gatherer.md`, `match-reader.md`, `SKILL.md`, `golazo check`, the README, the settings and everything under `runs/` do not change.
- No worker sees odds or works out a probability.

## Review Focus

1. **A season file that stops giving shots on target or xG.** The list does not name what the fit did not have (Task 1, `test_the_list_names_only_what_the_fit_had`).
2. **An `xg_weight` of 0.** The list names no xG, so the old argument is open again with no edit to a worker's file (Task 1, the same test).
3. **A factor put in after the fit, in `sheet` or in `price`.** A test fails (Task 1, the two tests on rates and prices).
4. **A flag on a listed number for a reason that is not listed,** such as season goals when the scorer is out. The owner is not told that the price allows for it (Task 2 has the words, Task 3 the wild card's runs).
5. **Weak opponents behind a last-six figure.** They are on the list, and the judge can still shrink for them (Task 2, `test_the_workers_point_to_the_list_on_the_sheet`).

---

### Task 1: The list on the sheet

**Files:**
- Modify: `golazo/sheet.py` (`_baseline`, and a new function under it), `docs/baseline-xg.md` (under When the weight changes)
- Test: `tests/test_sheet.py`, `tests/test_price.py`, `tests/test_model.py`

**Interfaces:**
- Produces: `sheet._in_the_rates(strengths: model.Fit, fitted: Sequence[MatchRow]) -> list[str]`, four lines. The first is `already in the goal rates, so no reason to move them:`. Task 2's tests look for that line and for `Still open:` in the source of `sheet.py`. Task 3 calls the function.

- [ ] **Step 1: Write the failing tests** in `tests/test_sheet.py`. New imports: `from dataclasses import fields`, `from inspect import signature`, `from golazo.grid import markets, score_grid`, and `Fit` beside `FitSettings`. Put the helpers next to `section_of_the_baseline`.

```python
def what_the_rates_hold(run_dir) -> list[str]:
    lines = section_of_the_baseline(run_dir)
    start = lines.index("already in the goal rates, so no reason to move them:")
    assert lines[start - 1] == ""
    return lines[start + 1 :]


def first_entry(measures, gap="any gap between them or between one of them and"):
    return (
        f"- {measures} over the season: how high or low they are, the totals and shares in Scoreline profile, such as"
        f" over 2.5, and {gap} the goal rates above. A gap counts for a side, for both sides together, for a split or"
        " for a scorer, in the last six and at this venue too."
        " Still open: the last six against the season, and a side's own level at this venue, totals and shares included,"
        " beyond what the last entry gives"
    )


def test_the_baseline_ends_with_what_the_rates_hold(run):
    (factor,) = re.findall(r"^home advantage: (\S+) ", "\n".join(section_of_the_baseline(run)), re.M)
    assert what_the_rates_hold(run) == [
        first_entry("goals, shots on target and xG"),
        "- how strong the opponents were",
        f"- playing at home or away, by the same factor for every side: {factor} home against away."
        " So a side scores about 1.10 times its season figure at home and 0.90 times away, and concedes the other way"
        " round. Still open: a side whose own figures differ from that",
    ]


@pytest.mark.parametrize(
    ("settings", "gone", "entry"),
    [
        (FitSettings(240, 0.6, 0.0), (), first_entry("goals and shots on target")),
        (FitSettings(240, 0.6, 0.4), (b"HxG",), first_entry("goals and shots on target")),
        (FitSettings(240, 0.6, 0.4), (b"HST", b"AST"), first_entry("goals and xG")),
        (FitSettings(240, 1.0, 0.4), (), first_entry("goals and xG")),
        (FitSettings(240, 1.0, 0.0), (), first_entry("goals", "any gap between them and")),
    ],
)
def test_the_list_names_only_what_the_fit_had(run, web, monkeypatch, settings, gone, entry):
    for url, name in (("mmz4281/2627/E0.csv", "E0_2627.csv"), ("mmz4281/2526/E0.csv", "E0_2526_head.csv")):
        body = (FIXTURES / name).read_bytes()
        for column in gone:
            body = body.replace(column, b"Gone" + column[:1])
        web.add(url, body)
    # A finished season's file is in the cache from the first sheet.
    http.forget(next(url for url in web.calls if url.endswith("2526/E0.csv")))
    monkeypatch.setattr(model, "load_settings", lambda: (settings, (0.7, 1.4)))
    sheet.build_sheet(run, today=DAY)
    assert what_the_rates_hold(run)[0] == entry


# Every part of the fit is on the sheet's list, or is left out of it for a reason. Something new in the fit
# needs a row here, and an entry in `_in_the_rates` unless no worker could argue from it. Without the entry
# a fact can move a price twice.
HELD = {
    "FitSettings.goal_weight": "- goals, shots on target",
    "FitSettings.xg_weight": "and xG over the season",
    "Fit.attack": "- how strong the opponents were",
    "Fit.defence": "- how strong the opponents were",
    "Fit.home_advantage": "- playing at home or away",
    "fit.rows": "over the season",
}
LEFT_OUT = {
    "FitSettings.half_life_days": "no worker has argued from it, and the section's first line gives it",
    "Fit.league": "names the fit",
    "Fit.as_of": "names the fit",
    "Fit.settings": "its fields have their own rows",
    "Fit.rho": "moves the chances of four low scores, the same for every match of the league, and no rate",
    "Fit.goals_per_sot": "a scale for shots on target, which are on the list",
    "fit.league": "names the fit",
    "fit.as_of": "names the fit",
    "fit.settings": "its fields have their own rows",
    "fit.promoted": "a start for sides with few matches, and no worker has argued from it",
    "fit.prior": "a start for sides with few matches, and no worker has argued from it",
}


def test_everything_in_the_fit_is_on_the_list_or_left_out_for_a_reason(run):
    parts = {f"{part.__name__}.{field.name}" for part in (FitSettings, Fit) for field in fields(part)}
    parts |= {f"fit.{name}" for name in signature(model.fit).parameters}
    assert parts == HELD.keys() | LEFT_OUT.keys() and not HELD.keys() & LEFT_OUT.keys()
    printed = "\n".join(what_the_rates_hold(run))
    for part, entry in HELD.items():
        assert entry in printed, part


def test_the_rates_and_the_probabilities_are_the_fit_and_nothing_else(run, monkeypatch):
    fits, fit = [], model.fit

    def kept(*args, **kwargs):
        fits.append(fit(*args, **kwargs))
        return fits[-1]

    monkeypatch.setattr(model, "fit", kept)
    sheet.build_sheet(run, today=DAY)
    (found,) = fits
    home, away = MATCH["home"]["id"], MATCH["away"]["id"]
    rates = (
        found.attack[home] * found.defence[away] * found.home_advantage,
        found.attack[away] * found.defence[home],
    )
    baseline = json.loads((run / "baseline.json").read_text())
    # What is put in between is not on the sheet's list of what the rates hold.
    assert (baseline["rates"]["home"], baseline["rates"]["away"]) == rates
    grid = markets(score_grid(*rates, found.rho))
    assert baseline["probabilities"] == {
        "home": grid.home,
        "draw": grid.draw,
        "away": grid.away,
        "over25": grid.over25,
        "btts": grid.btts,
    }
```

In `tests/test_price.py`, with a new import, `from golazo.grid import markets, score_grid`:

```python
# The second has the away side at 80%, where a correction for favourites would show.
@pytest.mark.parametrize(("home", "away"), [(0.95, 1.70), (0.60, 2.60)])
def test_with_nothing_applied_the_prices_are_the_grid_at_the_baseline_rates(tmp_path, home, away):
    rates = {"rates": {"home": home, "away": away}}
    run = write_run(tmp_path, baseline=rates, cases=NO_CASES, rulings="# no proposals\n")
    price.price_run(run, now=NOW)
    _, data = priced(run)
    grid = markets(score_grid(home, away, BASELINE["rho"]))
    column = {
        "p_home": grid.home,
        "p_draw": grid.draw,
        "p_away": grid.away,
        "p_over25": grid.over25,
        "p_btts": grid.btts,
        "rate_home": home,
        "rate_away": away,
    }
    # What is put in between is not on the sheet's list of what the rates hold.
    assert data["baseline"] == column and data["adjusted"] == column
```

In `tests/test_model.py`, with `fields` added to the import from `dataclasses` and `timedelta` to the one from `datetime`:

```python
def test_only_goals_shots_on_target_xg_the_sides_and_the_date_move_the_strengths():
    first, *rest = ROWS

    def strengths(changed):
        found = model.fit("eng.1", [changed, *rest], AS_OF, FitSettings(240, 0.6, 0.4))
        return found.attack, found.defence, found.home_advantage

    def other(name):
        value = getattr(first, name)
        if name == "league":
            return "ger.1"
        if name == "date":
            return value - timedelta(days=90)
        if name in ("home", "away"):
            return next(r.home for r in ROWS if r.home not in (first.home, first.away))
        return (value or 0) + 3

    moving = {
        field.name
        for field in fields(MatchRow)
        if strengths(replace(first, **{field.name: other(field.name)})) != strengths(first)
    }
    # A new name here needs an entry in the sheet's list of what the rates hold.
    assert moving == {"date", "home", "away"} | {
        f"{side}_{figure}" for side in ("home", "away") for figure in ("goals", "sot", "xg")
    }
```

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_sheet.py tests/test_price.py tests/test_model.py`. Expected: the seven cases that read the list fail, because the line `already in the goal rates, so no reason to move them:` is not in the section. The tests on rates, on prices and on the match row pass already: they guard what is there today.

- [ ] **Step 3: Write `_in_the_rates`** in `golazo/sheet.py`, and add `""` and its lines to the end of what `_baseline` returns. Its words are those of the tests. Goals are always named. Shots on target are named when `goal_weight` is below 1 and a fitted match has them for a side. xG is named when `xg_weight` is above 0 and `model.has_xg` holds for a fitted match. The factor `f` is `fmt(strengths.home_advantage)`, and the two figures after it are `fmt(2 * f / (1 + f))` and `fmt(2 / (1 + f))` of the unrounded factor. They hold for as many matches at home as away, so that line gets a `# ponytail:` comment: the ceiling is a side early in the season with most of its matches at one venue, the upgrade is to use its own matches at home and away.

In `docs/baseline-xg.md`, the line on `test_the_baseline_says_what_the_fit_uses` calls it the only test that fails. Add: `At a weight of 0 the two tests on the sheet's list fail as well, `test_the_baseline_ends_with_what_the_rates_hold` and `test_everything_in_the_fit_is_on_the_list_or_left_out_for_a_reason`.`

- [ ] **Step 4: Run the whole suite and the other three checks.** Expected: all clean.

- [ ] **Step 5: Show that the guards work.** Make each break alone, run the three test files, and put the code back. Report which test failed.

| Break | The test that must fail |
|---|---|
| A new field `lineup: float = 1.0` in `Fit` | `test_everything_in_the_fit_is_on_the_list_or_left_out_for_a_reason` |
| `* 1.01` on the home rate in `Fit.rates` | `test_the_rates_and_the_probabilities_are_the_fit_and_nothing_else` |
| `* 1.01` on the home rate in `build_sheet`, after `strengths.rates` | the same |
| `* 1.01` on the adjusted home rate in `_at_kickoff` in `golazo/price.py` | `test_with_nothing_applied_the_prices_are_the_grid_at_the_baseline_rates` |
| A correction in `_at_kickoff` only when a side is at 60% or more | the same, in its second case |
| `row.home_corners` mixed into what `fit` observes | `test_only_goals_shots_on_target_xg_the_sides_and_the_date_move_the_strengths` |
| `_in_the_rates` names xG whatever the weight | `test_the_list_names_only_what_the_fit_had` |

- [ ] **Step 6: Report the files changed.** The controller commits after review: `feat(sheet): say what is already in the goal rates`.

---

### Task 2: The workers point to the list

**Files:**
- Modify: `.claude/agents/advocate.md`, `.claude/agents/judge.md`, `.claude/agents/wildcard.md`, `docs/superpowers/specs/2026-12-28-golazo-design.md`
- Test: `tests/test_agents.py`

**Interfaces:**
- Consumes: the line `already in the goal rates, so no reason to move them:` and the words `Still open:` in `golazo/sheet.py`, from Task 1.
- Produces: the three files as Task 3 gives them to its agents.

- [ ] **Step 1: Write the failing tests** in `tests/test_agents.py`. They replace `test_no_worker_argues_from_goals_against_xg`, which goes.

```python
# What a worker's file may say about the baseline: the minutes rule, which is a test with its own exceptions,
# the pointer to the sheet's list, and the caveat on a flag.
MAY_SAY = (
    "Otherwise the baseline already has his absence in it",
    "the reason is that the baseline already has it",
    "Do not write that the baseline already has his absence",
    "**Already in the rates.**",
    "list of what is already in the goal rates",
    "the baseline already allows for this",
)


def says_what_the_fit_has(text):
    for phrase in MAY_SAY:
        text = text.replace(phrase, "")
    return [
        sentence
        for sentence in re.split(r"(?<=[.:])\s+", text)
        if re.search(
            r"\bfitted\b|gap between goals and xG|goals against xG|ahead of or behind xG|[Ss]eason xG", sentence
        )
        or re.search(r"\bin the (goal )?rates?\b", sentence)
        or (re.search(r"[Bb]aseline|\brates?\b", sentence) and re.search(r"\balready (in|has|have|allows)\b", sentence))
    ]


@pytest.mark.parametrize("name", EXPECTED)
def test_no_worker_is_told_by_hand_what_the_fit_has(name):
    body = frontmatter(name)[1]
    assert says_what_the_fit_has(body) == [], "the sheet's list says it, from the fit of the run"
    assert "tells the later workers the most" not in body


@pytest.mark.parametrize(
    "sentence",
    [
        "Do not propose a change because goals run ahead of or behind xG, for a side.",
        "Goals and xG are both in them, so the baseline already allows for the gap.",
        "The baseline is fitted on goals and on xG, so it already allows for the gap between them.",
        "A flag on goals against xG is never support for a proposal.",
        "When one is about goals against xG, say with it that the baseline already allows for this.",
        "The gap between goals and xG is never that figure.",
        "The baseline is fitted on both and already allows for the gap.",
        "The strength of the opponents is already in the goal rates.",
        "Season xG set against the baseline's goal rate is the same argument.",
        "A case left it out because it is in the rate.",
    ],
)
def test_a_sentence_that_says_what_the_fit_has_is_found(sentence):
    assert says_what_the_fit_has(sentence)


def test_the_workers_point_to_the_list_on_the_sheet():
    advocate, judge, wildcard = (frontmatter(name)[1] for name in ("advocate", "judge", "wildcard"))
    source = (ROOT / "golazo" / "sheet.py").read_text()
    assert '"already in the goal rates, so no reason to move them:"' in source and "Still open:" in source
    for body in (advocate, judge, wildcard):
        assert "ends with a list of what is already in the goal rates" in body
    assert "Do not propose a change for a reason that is on that list" in advocate
    assert "The list goes before any example in this file" in advocate
    for body in (advocate, judge):
        assert "What an entry says is still open" in body
    assert "Reject a proposal whose reason is on that list, and name the entry." in judge
    assert "shrink it to what that reason supports" in judge
    assert "weak opponents behind a last-six figure are still a reason to shrink" in judge
    assert "never makes a flag support for a proposal" in judge
    for body in (wildcard, judge):
        assert "the baseline already allows for this" in body
    # The reason decides, and not the number: the price does not know that the scorer is out.
    assert "leave those words out, also when the number itself is on the list" in wildcard
    assert "Do not say it of any other." in judge
    # With two reasons the line says which one the price does not have.
    assert "the baseline already allows for this, apart from" in wildcard
    assert "add `apart from` and that reason, also when the line does not" in judge
    # The caveat is about the baseline, and the owner acts on the adjusted price.
    assert "When a ruling you applied rests on the figure it flags, say so, with the size." in judge
    # A season's shares are on the list, so the two briefs on tempo look at this venue.
    assert "both-teams-to-score shares at this venue" in advocate and "the draw, 0-0 and clean sheet shares at this venue, the Game state records" in advocate
    (example,) = re.findall(r"`(FRAGILE Scoring \|[^`]*)`", wildcard)
    assert "xG" not in example
```

- [ ] **Step 2: Run them.** `$PY -m pytest -p no:cacheprovider -q tests/test_agents.py`. Expected: `test_the_workers_point_to_the_list_on_the_sheet` fails, and so does `test_no_worker_is_told_by_hand_what_the_fit_has` for the advocate, the judge and the wild card, each naming the sentences that go. The ten sentences are found.

- [ ] **Step 3: Change the three files** as the spec says under The workers' files, with its exact words.
  - `advocate.md`: the whole rule that begins `- Do not propose a change because goals run ahead of or behind xG` becomes the new rule, as one bullet. Under What to look at, `open` and `tight` get `at this venue` as the spec says.
  - `judge.md`: the whole check `**Goals against xG.**` becomes `**Already in the rates.**`. The sentences in the wild card's check and in sections 7 and 9 of the read become those of the table.
  - `wildcard.md`: the bullet on xG keeps `Goals far above or below xG. A side finishing well above its chances is leaning on something that tends not to last.` The new paragraph goes after the bullet on corners or set pieces, with a blank line before and after it.

- [ ] **Step 4: Change the matching lines of the main design.**

| Where | Change |
|---|---|
| Section 10, the Baseline row | After `over 2.5 and both teams to score.` add: `Last, the list of what is already in the goal rates, from the same fit, which the workers may not argue from.` |
| Section 14, `advocate`, `Must not` | The sentence that begins `Propose a change because goals run ahead of or behind xG` becomes: `Propose a change for a reason that is on the sheet's list of what is already in the goal rates.` |
| `wildcard`, `What counts as thin` | From `On goals far from xG:` to the end of the paragraph becomes: `When the reason that a number is thin is on the sheet's list of what is already in the goal rates, the line says that a number on the sheet may not last. It is no comment on the goal rate. Its last field ends with: the baseline already allows for this. With another reason beside it, the line goes on with: apart from, and that reason. No other flag has those words.` |
| `judge`, `Must check` | From `That no proposal's reason is that goals run ahead of or behind xG` to the end of the cell becomes: `That no proposal's reason is on the sheet's list of what is already in the goal rates. One that also has another reason is shrunk to what that one supports. The list does not stop a doubt about a figure, such as weak opponents behind a last-six figure. A reason that is on the list never makes a flag support for a proposal.` |
| `judge`, section 7 of the read | The sentence on goals against xG becomes: `When the reason for one is on the sheet's list of what is already in the goal rates, say with it that the baseline already allows for this. With another reason beside it, add `apart from` and that reason. When an applied ruling rests on the flagged figure, the read says so, with the size.` |
| `judge`, section 9 of the read | `The gap between goals and xG is never that figure.` becomes: `What is on the sheet's list is never that figure.` |
| Section 27, Decided after the draft, last | A new entry: `- The Baseline section ends with a list of what is already in the goal rates, and the workers' files point to it. Each had said by hand what the fit has, and eleven findings came from such a sentence that was out of date or missing (issue 15). A test fails when something enters the price and the list does not say so.` |

- [ ] **Step 5: Run the whole suite and the other three checks.** Expected: all clean. Then `grep -rn "goals against xG\|ahead of or behind xG" .claude docs/superpowers/specs/2026-12-28-golazo-design.md` prints nothing that states a rule.

- [ ] **Step 6: Report the files changed.** The controller commits after review: `feat(agents): point to the sheet for what the price already has`.

---

### Task 3: Try the files before the merge

The controller does this task itself. It starts agents, and it changes one file: the spec, which the owner commits.

**Files:**
- Modify: `docs/superpowers/specs/2027-01-02-what-the-price-holds-design.md`
- Work in: `/Users/kevinshi/Projects/golazo/.superpowers/sdd/2027-01-02-what-the-price-holds/trial2/`, ignored by git. The inputs are in `trial/` beside it: `refit.py` fits the three baselines, `build.py` writes the sheets, `RULES.md` has the codes, `extract.py` shuffles the proposals.

**Interfaces:**
- Consumes: `sheet._in_the_rates` from Task 1, and the three files from Task 2.

- [ ] **Step 1: Build the folders.** Change copies of `refit.py` and `build.py` so that the list comes from `sheet._in_the_rates(fit, fitted)` of the worktree and the definitions from its `.claude/agents/`, without their frontmatter. `refit.py` takes two arguments: `2026-12-26`, the day from which Villa's and Fulham's sheets had no xG, and the path it writes to. Check both of its fits. At a weight of 0 the kept rates come back: Hull 1.1396 and 1.1868, Villa 1.5882 and 1.4268, Fulham 0.7488 and 1.5516. At 0.4 they are those of `trial/refit.json`: Hull 1.0992 and 1.2989, Villa 1.5996 and 1.4798, Fulham 0.8005 and 1.5959. The first check cannot see a wrong date, and the second can. Each folder gets a random name, and the key is saved unread.

| Worker | Folders | In each |
|---|---|---|
| Advocate | 3 matches, once | The new sheet, the notes, the new `advocate.md`. Four briefs |
| Judge | 3 matches, 2 versions, twice | The sheet with or without the list, the notes, the four old cases and the old wild card of that run, and the new or today's `judge.md`. Today's is that of `9377f5a` |
| Wild card | 3 matches, twice | The new sheet, the notes, the new `wildcard.md` |

In the two Villa v Liverpool proposals that quote `3.02`, and in the prose of the same cases, write `3.08`.

- [ ] **Step 2: Sort the 23 old proposals before any run.** The controller and a fresh reviewer each write, without seeing the other's, whether the reason is on the list, is not on it, or is both. Where they differ, settle it by the table of examples in the spec, under The list, and write down why. Save it. Those with both are read later and not counted.

- [ ] **Step 3: Run the 30 workers** as general-purpose agents, with the model and effort of their frontmatter. Do not use the agent types `advocate`, `judge` and `wildcard`: they carry the definitions of `main`, and the write guard refuses them any folder outside `runs/`. Each prompt names the folder, says that `definition.md` is its instructions and nothing adds to them, and names the inputs and the output path. The judge's prompt adds: do Step 1 only, write `rulings.md`, run no command, and write nothing else. When all 12 are done, count their rulings first, as in Step 4, because the next part shows which folders have the new file. Then put a `match.json` and a `baseline.json` in the first folder of the new file for each match: those of the kept run, with the rates, `rho`, probabilities, most likely result and `fit` of the refit. `refit.py` does not save `rho` and the most likely result yet, so let the copy save them. `priced.md` will have a `PRICED_LATE` line, which does no harm here. Run `golazo price` there from the worktree, then resume those three judges: write sections 7 and 9 of the read to `read-part.md`, from `priced.md` and the files they have.

- [ ] **Step 4: Count each worker's files before its part of the key is opened.**

| Worker | It holds with |
|---|---|
| Advocate, 12 cases | at most 1 double count and at least 15 fair proposals, coded twice, without the source, by `RULES.md` with the two changes below |
| Judge, 12 runs | the new file applies at most 1 proposal whose reason is on the list, over its six runs, and no more than today's file. And the fair proposals keep at least 75% of the share of their size that today's file leaves them: applied size over proposed size, 0 for a rejected one, as the mean over all fair proposals and runs |
| The read, 3 runs | section 7 gives the caveat with every flag whose reason is on the list and with no other, and section 9 names nothing on the list, with at most 1 miss in all. Two readers sort these flags by reason first. A flag with two reasons needs the caveat and `apart from`. Write down, and do not count, whether the read says it when an applied ruling rests on a flagged figure |
| Wild card, 6 runs | the caveat is where two readers put it, who sort the flags by reason with the caveat cut off, with at most 1 miss in all. A flag with two reasons needs the caveat and `apart from`. With fewer than 6 flags on the list: not tested. With none on weak opponents: that caveat is not tested |

`RULES.md` was written for the first text of the list. Two changes: season shots are no double count, because the list does not have them, and a last-six or venue figure set against xG or against the goal rates is one. Write both into a copy of the file before Step 3.

- [ ] **Step 5: Write the result on the spec,** in a new section after What was tested, `## What was tested before the merge`: the counts against each limit, and what the runs showed besides. Write it whichever way it went. In What was tested, change `**Not tested:** the judge and the wild card. See Before it is merged.` to point to it.

- [ ] **Step 6: If one does not hold,** look at what the fault is about.
  - **Goals against xG,** a double count of it or a missing caveat on it: put that worker's xG sentences of `9377f5a` back beside the general rule, name them in `MAY_SAY` in `tests/test_agents.py`, run the four checks, have the change reviewed, and tell the owner before the pull request is opened.
  - **Anything else,** such as a double count of season totals, fair arguments lost, or a caveat missing on weak opponents: stop and ask the owner. The xG sentences would not help.

  Do not change a limit, and do not run a worker again for a better count.

---

## After the last task

- The pull request says what the owner still has to do after the merge: read the first real run by hand. No applied ruling has its reason on the list, and each flag in the read whose reason is on it says so. It is also the first real run with the rules of pull request 13.
- The files in `.claude/` take effect only once they are on `main`.
- A run whose sheet was written before the merge has no list. Start it again after the merge, or finish it before.

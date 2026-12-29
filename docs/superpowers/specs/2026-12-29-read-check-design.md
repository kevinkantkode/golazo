# The read is checked: design

**Date:** 2026-12-29
**Status:** approved by the owner on 2026-12-29, after one review, and built the same day. The code and the design of 2026-12-28 are the authority where they differ
**Changes:** the design of 2026-12-28, in its sections 8, 9, 14, 15, 20, 22 and 27

## Why

A rule about the read is a sentence in `.claude/agents/judge.md`. Nothing reads `read.md` after the judge has written it, and the judge is never sent back. Each audit answers a breach with more sentences: the definition has grown from 1,261 words to 5,966, and 4,316 of them are Step 3.

Measured on 2026-12-29, on the three real reads:

- **The rule on figures does not hold.** The third read was written under it, in the wording the definition has today. The match has 73 figures in 20 paragraphs, and 9 paragraphs have more than three.
- **It is the only testable rule that read broke.** The order of the sections, the three sentences under the headline, one row for each branch, the route word for word and the sentence budget of the last section all held with no check. So did every decimal: each stands in one of the run's files as written.
- **A program reaches about a third of Step 3.** About 550 words state something a program can test, about 830 describe copying, and about 2,900 are judgement. Everything the audit of the third run found wrong in the read is judgement.

## Goals

- `golazo check` tests, on every run, the rule about the read that has been broken and the one rule the project stands on.
- The judge corrects its read once, while it still has every file in mind.
- A breach that is left reaches the owner with the read.

## Not in this change

- **The judgement rules.** They stay sentences in the definition. This design admits that nothing holds them.
- **A limit on figures in a live run.** No live read exists to set one from.
- **The testable rules that held unaided:** one row for each branch, the route word for word, the sentence budget of the last section, the three sentences under the headline. Each is a few lines in `check` on the day a run breaks it.
- **A smaller definition.** Step 3 stays in `judge.md`.

## What would make this a failure even if it runs

- A priced run is lost because of what `check` prints at the end.
- A run is ruled on or priced a second time.
- The check refuses a read that follows every rule in the definition.
- A read passes with every figure it had, by cutting its paragraphs in two or by writing figures as words.
- The dispatcher corrects the read, or tells the judge what to write.

## Approaches

| | What happens | Why not, or why |
|---|---|---|
| A. Tell the owner | The dispatcher runs `check` at Finish and shows the lines | Nothing is corrected. The rule is watched and does not hold |
| **B. The judge checks itself** | The judge runs `check` after writing, and has one correction, as it has with `price` | **Chosen by the owner.** The least that makes the rule hold. The correction costs an edit, because the judge still has its inputs in mind |
| C. A writer of its own | The judge rules and prices. A sixth worker writes the read, and the dispatcher sends it back once | One more worker start on every run. A send-back starts a worker with no memory, which reads about 8,000 words again to mend a few paragraphs. Its gain is a smaller definition, which might help the judgement rules, and those are not in this change |

C stays open. The check and the wording below move with Step 3 unchanged if the worker is split later. C would also let the dispatcher give the `PRICED` line before the read is written, which B cannot.

A judge cannot be started again in any of the three: its steps are in a fixed order, so it would rule again over a priced run.

## The design

### What `check` tests in `read.md`

`golazo check` reads `read.md` when the folder has one, and names it on the `OK checked` line. Each fault is one line, `read.md:<line>: <what is wrong>`, and every fault is listed at once.

| Test | Runs | Refused when |
|---|---|---|
| Sections | Always | The first line does not begin with `# `. Or the `## ` headings are not exactly these, in this order: `State now` in a live run only, `Headline`, `How it plays out`, `The match`, `Scorers and corners`, `The wild card`, `What would change this read`, `What the numbers do with that`. Or the `### ` headings of The match are not `Who is in and who is out`, `Where they stand and how they come in`, `How each side scores and concedes`, `What is around this match`, and then `Style` or nothing |
| Figures in a paragraph | Before kickoff | A paragraph of a counted topic has more than 4 figures. The line gives the count and the figures counted |
| Figures in all | Before kickoff | The counted topics have more than 60 figures between them |
| Prices | Always | In the Headline, or in a row of the table in How it plays out, a figure with a decimal point or a `%` is not one that `priced.md` prints |

**The counted topics** are `Where they stand and how they come in`, `How each side scores and concedes` and `Style`. The other two hold team news and the schedule, which the definition calls facts and not figures.

**A paragraph** is the lines between two blank lines, its bullets included. A heading is not a paragraph.

**A figure** is a number in digits that stands on its own:

| In the read | Counts as |
|---|---|
| `0.44`, `13` | One figure each |
| `2-1`, and any digits joined by hyphens, such as `4-2-3-1` | One figure |
| `won 6, drawn 3, lost 0`, with `and` before `lost` or without | One figure |
| `Liverpool 7, 2 and 0` | Three. A shortened record is not recognised, and the line that lists the figures shows it |
| `over 2.5`, `after minute 75` | One figure each |
| `2027-01-02` | None. It is a date |
| `76-90+`, and each band as `sheet.BANDS` has it | None. It is a label |
| `5th`, `77th`, `Starting11` | None. The digits have letters attached |
| `fifth`, `three` | None. Words are not counted |

**The two limits do different work.** The limit of 4 keeps one point from carrying a row of the sheet. The limit of 60 keeps the read from passing with every figure it had: the third read has 70 in the counted topics, so cutting its crowded paragraphs in two does not pass, and cut to four a paragraph it has 49. Under 60, a point may have a paragraph of its own. The definition already says that a topic may take more than one.

**A live run** gets the Sections and the Prices tests only. In a live read The match also carries the chances so far, the substitutions and the bookings, each with a minute. A limit set on reads from before kickoff would refuse sentences the definition asks for, at the moment a correction costs most.

**A read with a refused heading** is counted where its topics can be found by name, and not elsewhere.

### The rule in the definition

The sentence in Step 3 becomes countable, and says who counts:

> Each paragraph opens with its point in plain words, and then gives the figures that carry it: two or three, and never more than four. The topics Where they stand and how they come in, How each side scores and concedes and Style have at most 60 figures between them. `golazo check` counts them in a run before kickoff. A figure is a number in digits. Write a figure that you take from a file in digits, as its file has it, and a place in the table as a word, such as fifth. A match score counts as one figure, and so does a record written as `won 6, drawn 3, lost 0`. A date, written YYYY-MM-DD, and a band of Timing are not figures. Team news and the schedule are facts, not figures, and are not counted.

Step 3 also gives the `## ` and `### ` headings as the lines `check` expects.

### The judge

- **Tools:** `Read, Write, Edit, Bash`. `Edit` is new. With `Write` alone a correction means writing about 2,300 words again.
- **A fourth step, Check the read.** Run `golazo check <run folder>`. A line that begins with `read.md` is about the read. If there is one, correct `read.md` for every such line and run the command once more. That is the one correction. Whatever the second run prints, reply as before, with the path to `read.md` only.
- **How it corrects.** It takes out the figures that carry least. It never writes a figure as a word to pass.
- It changes no other file, and a line about another file is not its to mend.
- Two sentences of the definition change with it: "You work in three steps" and "You run no command but `golazo price`".

### The dispatcher

- **Finish, after the files are confirmed:** run `golazo check <run>`. No line it prints ends the run, and no worker is sent back.
- **In the last message to the owner:** every line it printed, word for word, after the path to `read.md`.
- **Two bullets of "When something fails" change.** The one that sends a worker back for a line with its file's name does not apply at Finish. The one on the judge says that the judge has had its corrections, one for the rulings and one for the read, and is still never sent back.

`price` reads the four cases, the rulings and the wild card again before it prices, so by Finish the prices stand on files that were valid. That is why a line there need not end the run.

### Tests

- `tests/test_formats.py`: a read that passes, and each fault alone printing its one line. Each row of the table of figures above. A live read with ten figures in a paragraph, which passes.
- `tests/test_agents.py`: the judge's tools. The headings and the two limits in the definition are the ones `formats.py` holds, so the words and the check cannot drift apart. The definition names `golazo check`.
- **The acceptance case:** on the third real read the check prints eight lines. Seven are paragraphs, with 8, 8, 8, 6, 7, 6 and 6 figures, and one is the total of 70. On the second real read it prints two lines, for the order of the sections and for the topics, which are not headings there.

## What to expect in use

- **The first check will often print lines at first.** The topics in Step 3 name 50 or more figures if each item is given once, and the third read gave 70. The correction is then used on most runs. It costs one command and an edit of the paragraphs named, tens of seconds.
- **The dispatcher sees what is left after the correction.** What the first check printed is in the judge's transcript.
- **The first real run is the measurement:** how many lines the first check printed, how many were left, and which judgement rules the read still broke.

## Known ceilings

| Simplification | Ceiling | Upgrade |
|---|---|---|
| No limit on figures in a live run | A live read can be as crowded as the third read was | Set the limits from the first real live read. A minute as `live.md` prints it, `56'`, and the score beside it must then not count |
| Only digits are counted | A figure written as a word passes. The second real read has a paragraph with no digit and 13 number words | Count number words |
| Figures are counted in three topics | A figure moved to team news, to the script or to another section is not counted | Count the whole read |
| The prices are tested in the Headline and the branch table | A probability written elsewhere, or rounded in the script, is not compared | Every figure written with `%`, once the notes and the live files are known to carry none |
| A decimal is compared with every figure in `priced.md` | A figure of the sheet that a ruling's reason also quotes passes in the Headline | Compare with the sections above Rulings only |
| Nothing tests that a paragraph opens with its point | A paragraph can open with a figure | Refuse a figure in a first sentence, if a run shows the need |
| The judgement rules are held by the definition alone | About 2,900 words of Step 3 | A writer of its own (C), Python writing the copied sections, or a second reader. Decide after a real run under this check |

## Left to the builder

- The names of the constants and the shape of the functions in `formats.py`, and the exact wording of the lines `check` prints.
- The wording of the fourth step in `judge.md` and of the changed lines in the skill.
- `rundir.AFTER_SHEET`: `tests/test_formats.py` holds it equal to `live.md`, `rulings.md` and the files `check` reads.
- The stubs of `read.md` in `tests/test_e2e.py`, `tests/test_record.py` and `tests/test_price.py`. They are one sentence today, and would be refused where a test runs `check` after writing them.
- What `check` prints for a `read.md` with no `priced.md` beside it.
- The text of the sections of the design of 2026-12-28 named at the top, and the README: its table of files, and its line on the first committed run, because `check` will now refuse all three committed runs.

## Order of work

- Start from `main` once `kevin-claude/deferred-items-8aecc5` and `kevin-claude/model-improvements-brainstorm-de85d3` have landed. Both change `tests/test_agents.py` and the design of 2026-12-28. The first also changes `judge.md` and `formats.py`, and adds the write guard, which lets the judge write `read.md` with `Edit` and holds it to `rulings.md` and `read.md`. The second pre-approves writing under `runs/`.
- In the desktop app a session in a worktree reads the worker definitions from the main checkout. The changed judge can be tried in a real run only once `main` has it.

## Changed in review

One review by a second model, and the author's own pass against the code, before the owner approved.

- **Team news and the schedule are not counted.** The first draft counted every paragraph of The match and told the judge to write every figure in digits. The team news of the third read counts 0 only because its numbers are words.
- **A live run is not counted.** Three substitutions and two bookings are six figures by their minutes alone, and the sentence on chances that the definition asks for is six as well, with its minute and score.
- **The total is 60, not 50.** The third read cut to four a paragraph has 49, so 50 left no room. The total is there to stop a read passing with every figure, not to squeeze it a second time.
- **The prices test covers the Headline and the branch table**, and a `%` as well as a decimal point. The first draft tested the script too, where a share from Timing is allowed, and let "about 40%" pass.
- **No line ends the run at Finish.** The first draft ended it on a line about another file. `price` has already read those files again, so that would lose a priced run to guard very little.

## Calls made here, for the owner to check

- **The limit is 4 and not 3.** The rule says two or three. Two sides compared on two measures is four figures. At 3 the third read is refused in 9 paragraphs, at 4 in 7.
- **The total is 60.** It is a new number. The third read has 70, and 49 once each paragraph is cut to four.
- **A live run is not counted** until a live read exists to set the limits from.
- **The topics of The match become headings that `check` expects**, so that team news and the schedule can be left out of the count.
- **The prices are tested** although no read has ever broken that rule. It is the project's first rule, the live path has never run, and the test is a few lines.
- **The judge gets `Edit`.**
- **No line ends the run at Finish.**
- **This is a file of its own**, and not an edit of the design of 2026-12-28, because both open branches change that file.

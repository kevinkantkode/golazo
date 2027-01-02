# Let the wild card tick its reasons, and let Python say which the baseline has

Approved by the owner on 2027-01-02, after an independent review. A second review, of this page and the plan together, built the change in a scratch copy. What it found is worked in and was not part of that approval. It answers [issue 16](https://github.com/kevinkantkode/golazo/issues/16), the first of three changes. Issues 18 and 19 are not part of it.

## Why

A `FRAGILE` line, called a warning here, says why a number on the sheet may not last. The owner also has to know whether the price already allows for that reason. Today the wild card says so in words, and the judge words it again for the read. That went wrong in eight findings. The owner could mark a price down a second time, or take something as priced that is not.

So the wild card ticks fixed reasons, Python prints which of them the baseline has, and the read copies what Python printed.

**Baseline, and not price.** The issue wanted the words `in the price`. But a ruling can put a reason into the price that the baseline does not have. In the kept run of Hull v Leeds the wild card flagged McBurnie's goals because he is out, and the judge took 8% off Hull's rate for the same absence. `not in the price: who plays` would then be false, and the owner would mark Hull down twice. So Python speaks of the baseline, and the judge says beside it what a ruling has added.

## What must stay true

1. The owner can tell, for each reason, whether the price has it. That matches the fit of that run, also when a setting is 0 or a season file has no xG.
2. A reason that the price does not have is never hidden behind one that it has.
3. What no reason covers can still be said, and is shown as not checked.
4. A worker says what it saw. It does not say what the price holds.
5. A doubt in a source stays a doubt, and the words of the source stay readable.
6. No worker sees odds or works out a probability.

## Approaches

| Approach | For | Against |
|---|---|---|
| **Python answers at pricing.** Chosen by the owner | The smallest change. No new step, command or file | While ruling, the judge still matches the ticks to the sheet's list itself |
| The same, and the entries of the sheet's list carry the codes | The judge looks a code up | The wild card sees which codes are priced just before it ticks. The list tested for issue 15 changes for the advocates too |
| A new command answers before the judge rules | The judge has the answer for the rulings as well | A command, a file and a step in the skill, for a fault that has not been seen: in the test runs for issue 15 the judge applied 0 of 14 proposals whose reason was on the list |

If rulings do go wrong later, the third can be built on the same saved answer.

**When a warning quotes goals beside xG and `goals-vs-xg` is not ticked, Python adds it.** Chosen by the owner, in place of a refusal by `check`. 25 of the 37 warnings so far quote both. In three of them two readers found that the gap was not the reason, so an honest worker can leave it out. The owner sees the same lines either way. A refusal would use up the worker's one send-back, and a second refusal ends the run.

## The warning

The line gets a field for the reasons, between the number and the sentence:

```text
FRAGILE <sheet section> | <the number>, <which way it is likely to move> | <reasons> | <why it is thin>
```

| Code | Tick it when the number is thin because | Printed as |
|---|---|---|
| `goals-vs-xg` | goals run far above or below xG | goals far from xG |
| `opponents` | the opponents were weak, or strong | the strength of the opponents |
| `small-sample` | it rests on a handful of matches, or on one big score | a small sample |
| `line-up` | a usual starter behind it is out or doubtful, or a player is only just back | who plays |
| `penalties` | it rests on penalties | penalties |
| `red-card` | a sending-off may explain one of the results | a sending-off |
| `recent-change` | the line argues that things are different now, as with a new manager or more chances allowed of late. When it only argues that six matches are few, tick `small-sample` | a recent change |
| `shots` | it is about the number of shots, or goals from shots. Not shots on target | shots |
| `other: <text>` | none of these fits | the text itself |

- **Tick every reason that the line gives,** in its number or in its sentence. A reason that is only in the notes helps nobody who reads the line.
- One or more, with a comma between them, and `other:` last. A code given twice counts once.
- **Small slips in the form are read and not refused,** because a refusal uses up the worker's one send-back. A code is known by its letters alone, so `goals-vs-xG`, `lineup`, `**small-sample**` and `small sample` all count. Two codes with no comma between them are refused.
- **`line-up` is for a usual starter,** because the judge's minutes rule says that the baseline already has the absence of a player with less than half of the minutes. `not in the baseline: who plays` would contradict it.
- A code that stands between commas after `other:` is a tick like any other. In `other: set pieces, goals-vs-xg` the text is `set pieces`. Otherwise a reason that the baseline has would be printed as not checked. The review wanted such a line refused. Reading it as a tick gives the same protection without a send-back.
- `check` and `price` refuse a warning with no reason, with an unknown one before `other:`, or with `other:` and neither text nor a code after it. The message names the codes, also when the field is missing altogether.
- **No code:** set pieces, a record after conceding first, goals against shots on target, and the normal gain from playing at home. None of the 37 warnings so far needed one. They go under `other` and are shown as not checked.

## What Python prints

In `priced.md`, one sentence above the warnings, and under each warning its lines. A line that would be empty is left out. The worker's own line stays as it was written.

```text
What follows says whether the baseline allows for a reason. It does not say that the baseline rests on the flagged number.
FRAGILE Scoring | Fulham 2.00 goals against at home from 1.46 xG against, Fulham's goals against likely to fall | small-sample | eight home matches
- in the baseline: goals far from xG
- not in the baseline: a small sample
```

`other` gets a line of its own: `- not checked: <text>`.

- **Why the sentence.** About half of the warnings are on a last-six or a venue figure. `not in the baseline: a small sample` could be read as "the price is too high because of these six matches", and the baseline is fitted on two seasons.
- **The answer has one source.** `golazo/sheet.py` works out which reasons this fit has from the same measures as the list on the sheet, and `golazo sheet` saves them in `baseline.json`. Today that file has the weight of xG and not whether any match in the fit had xG, so `price` could not know.
- **Two reasons can be in the baseline:** `opponents` always, and `goals-vs-xg` when the sheet's list names xG. At an `xg_weight` of 0, or with no xG in the season files, `goals-vs-xg` is printed as not in the baseline. All others are never in it.
- **Shots and shots on target differ.** The fit has shots on target and not shots. Goals against shots on target is on the sheet's list, so it must not be ticked as `shots`. A comment in the code says so, and not `wildcard.md`.
- **Adding `goals-vs-xg`.** Python looks in the second field for `xG` together with `goals`, `scored` or `conceded`. It first takes off the ending, such as `'s goals against likely to fall` or `'s away goals are likely to rise`, because nearly every ending has the word `goals`. Tried on the 37 warnings, this finds the 25 that quote both. `wildcard.md` keeps the worker's own ticks, so what it left out can be counted.
- It gets a `ponytail:` comment: it goes by the words, so `1.33 goals from 1.35 xG` is called a gap although there is none. Upgrade: a field for each figure.
- `fragile` in `priced.json` stays the number of warnings, and not of lines.

## The read

Under The wild card stand the sentence and the warnings, and under each warning its lines from `priced.md`, each as a bullet of its own. Without bullets two lines run together when the read is rendered. The warnings stand in the order of `priced.md`, and the codes are left out.

The judge does not say there in its own words what the baseline allows for. Otherwise the read could carry `not in the baseline: shots` and, beside it, that the baseline already allows for this.

`check` compares the sentence and the lines in that section with those in `priced.md`, in order. One that is left out, added, changed or moved is a fault. Capitals, bullets, quote marks, bold, backticks, typographic marks and a full stop at the end make no difference. Lines in another section of the read do not count. `check` does not see whether the warning above the lines is the right one.

The judge says when a ruling it applied rests on the flagged figure, with the size, as today. New: it also says so when the ruling rests on the reason of the warning, such as the same absence. That is what completes `not in the baseline: who plays`.

## The workers' files

- **`wildcard.md`.** The paragraph that points to the sheet's list and gives the words `the baseline already allows for this` goes. In its place come the codes, and the rule to tick every reason that the line gives. It also says not to write whether the baseline has a reason, because Python prints that. The form and the example get the new field.
- **`judge.md`, the read, section 7.** The three sentences on `the baseline already allows for this` and `apart from` go. In their place: give the flags in the order of `priced.md` and without the codes, copy the sentence and the lines from there, each line as a bullet under its flag, and add no verdict of its own on the baseline. The sentence on applied rulings also covers the reason of a flag.
- **`judge.md`, when the lines are missing.** When `priced.md` has flags and no such line under them, the read says that it is not known whether the baseline allows for them, because the code of this run is older than the workers' files.
- **`judge.md`, the rulings.** No change. A reason on the sheet's list still never makes a flag support for a proposal.
- **`judge.md`, The match.** No change. It sets goals beside xG with no warning to tick (finding 5), so its sentence stays, and the first real run is read for it.
- `advocate.md`, `gatherer.md`, `match-reader.md` and `SKILL.md` do not change.

## The leftovers of issue 15

- **Home and away on the sheet.** The entry says that a side scores about 1.10 times its season figure at home and 0.90 times away. That holds for as many matches at home as away, and the entry will say so.
- **A checkout older than these files.** In the desktop app a worktree can run its own older code with the workers' files of `main`. The older `check` refuses a warning with four fields, which was tried. But its message asks for three, so a worker that obeys gets through, and the older `price` prints no lines. New code cannot mend the older one. So the judge says it in the read, as above.
- **A sheet from older code, priced by this one.** `price` refuses a `baseline.json` without the saved reasons, and says to start a new run. So a run that is open at the merge is finished before it, or started again.

## Old runs

- `golazo gap` still reads an old `baseline.json`, so the missing key is an error in `price` only. `record` and `score` read no warning.
- `check` refuses the warnings of an old folder. That harms nothing: a live run checks an earlier folder only for its two notes files.
- README says what `check` refuses in the committed runs, and that paragraph is brought up to date.

## The test of the ticking, before any code

It decides this change: do workers tick the right reasons while they write? The limits are fixed here and do not change after a run.

**The runs.** The new `wildcard.md` on the three sheets used for issue 15, twice each: six wild cards, by fresh agents on the worker's model and effort. That gave 18 warnings last time. If the owner has made a new run by then, it is used too, twice.

**The sorting.** Two fresh readers work alone. They get each warning with the ticks cut off, the table of codes, and the worker's own rule: every reason that the line gives, in its number or its sentence. They see neither the notes nor the sheet's list. Only what both readers say counts against a worker.

**A fault** is a warning, counted once, with one of these:

- a reason that both readers give is not ticked;
- a reason that neither gives is ticked, and the owner would get an answer, in or not in the baseline, that neither reader's reasons give;
- two or more reasons that neither gives are ticked. Without this a worker that ticks everything would pass.

`goals-vs-xg` is never a fault where Python would add it. One tick too many that changes no answer is written down and not counted.

A line that `check` would refuse is not sorted. It is counted apart, because in a run it costs the send-back.

| | Holds when |
|---|---|
| Faults | at most 2 for 14 to 22 warnings, at most 3 for 23 or more. With fewer than 14 it counts as not tested |
| Refused lines | at most 1 |
| The readers | both give the same reasons for at least three quarters of the warnings. With less, the codes are unclear, and it counts as not passed |
| Enough to go on | at least 8 warnings have a reason that is not in the baseline. With fewer it counts as not tested. Last time there were 13 |

**What it can tell.** A worker that gets one warning in twenty wrong passes 94 times in 100. At one in ten it is 73, at one in five 27, and at three in ten 6. That is for 18 warnings. With 14 it is 97, 84, 45 and 16. So it stops bad ticking and not all middling ticking. This is a calculation, as if the warnings were independent.

**What it hardly tests.** `opponents`, which one of the 18 warnings had last time. `goals-vs-xg`, which Python mostly fills in by itself. And a live run, because all three sheets are from before kickoff. How often Python had to add a tick, and how often `other` was used, are written down with no limit.

**If it does not hold,** or counts as not tested, the work stops before any code, and the owner decides.

**The read, once the code is there.** Three complete judge runs, one for each match, with the new wild cards and the old cases, through `golazo price` and `golazo check`, in scratch folders. `golazo check` first has to pass each wild card. It holds when all of this is so:

- the last `check` has no fault on the sentence and the lines, in all three;
- each block stands under its own warning;
- under The wild card the judge says nowhere in its own words what the baseline allows for;
- an applied ruling that rests on the figure or the reason of a warning is named beside it. Hull v Leeds has such a case when its wild card flags McBurnie again. With no such ruling in any of the three this counts as not tested, and the owner is told before the merge;
- at most 1 applied ruling has its reason on the sheet's list.

If it does not hold, the owner decides before the merge. Both results are added to this page, whichever way they go.

## The result of the ticking test

Run on 2027-01-02, before any code. Six wild cards on the three sheets, sonnet at medium effort, wrote 17 warnings. All four limits hold.

| | Found | Limit |
|---|---|---|
| Faults | 0 of 17 | at most 2 |
| Refused lines | 0 | at most 1 |
| The readers | the same reasons for 17 of 17 | at least 13 |
| Enough to go on | 11 warnings have a reason that is not in the baseline | at least 8 |

- **One tick too many, and no fault.** `Hull City concede 1.00 goals a match against 1.60 xG, and 0.78 against 1.80 over 9 home matches, with Nobel Mendy doubtful ...` has `goals-vs-xg, small-sample, line-up`. Both readers left `small-sample` out, because the line does not argue that nine matches are few. The owner gets `not in the baseline` from `line-up` anyway.
- Python had to add `goals-vs-xg` to none of the 17. `other` was never used. No tick was in a slightly different form.
- **Hardly tested:** `opponents` and `penalties`, with one warning each. **Not tested:** `red-card`, `recent-change`, `shots` and `other`, which no warning gave, and a live run.
- Both readers are the same model, so their agreement shows that the codes are clear to it. It is no proof that an owner would sort the same way.

## The result of the read test

Run on 2027-01-02 at `6a2a6fb`. Three complete judge runs, opus at high effort, one for each match, with the new wild cards and the old cases. `golazo check` passed each wild card before its judge started. It holds.

| | Found |
|---|---|
| `check` has no fault on the sentence and the lines | in all three, and no other fault either |
| Each block stands under its own warning | in all three, nine warnings |
| No words of the judge's own on what the baseline allows for, under The wild card | in all three |
| An applied ruling that rests on a warning is named beside it, with its size | all five of them, in all three |
| Applied rulings with their reason on the sheet's list | 0 of 12, limit 1 |

- **The absence that a warning and a ruling share.** Hull v Leeds had it. Under the warning on McBurnie stands `not in the baseline: who plays, penalties`, and then: `The ruling of -8 on Hull City's rate rests on the same absence.`
- **Who sorted the rulings.** Two fresh readers, each alone, went over the 12 applied rulings for the last two rows, after the controller had written down its own reading. They gave the same answers for all 12: five rest on a warning, and none has its reason on the list. The controller's reading agrees. This step was added after the three reads were seen, and no limit was changed.
- **Two that could be counted otherwise.** Two rulings are on proposals that mix a listed reason with an open one: +2 on Leeds's rate, and +0.5 on Villa's. The judge set the listed part aside in its own words and applied only the open part, so they do not count. Whoever counts them as listed gets 2, over the limit.
- **One loose sentence.** The Hull read names more than the five. Under the warning on Hull's 1.00 goals conceded from 1.60 xG it adds that the ruling of +2 on Leeds's rate rests on the chances Hull allow. That ruling had set the season's chances aside and applied only the last six, so the owner could think that the +2 counts a listed reason again. To watch for in the first real run.
- In The match the judge still says that the baseline allows for the gap between goals and xG, in all three reads, as `judge.md` asks there.
- **Not tested:** a live run, a correction after `check` refuses the lines, a warning with `other`, and a run with lines missing because its code is older.

## Where the code differs from this page

Found while building, after this page was approved. The parts above are left as they were approved, and the main design says what the code does.

- **Goals beside xG.** Python knows every form of goal, score and concede, and not only `scored` and `conceded`: two of the 17 new warnings say `score 1.00 a match` and `concede 0.88 a match`. It also takes off a last clause with no digit, and finds `1.31xG`.
- **`red-card` is printed as `a sending-off in an earlier match`.** In a live run the baseline already has a sending-off of this match, so `not in the baseline: a sending-off` could be false.
- **`wildcard.md`** tells the worker, in a live run, not to flag a number because of the minute or a sending-off in this match. The live baseline has both, and ticked as `recent-change` or `line-up` they would be printed as not in it. The sentence came after the ticking test, whose sheets were all from before kickoff, so nobody has tried it.
- **`check`** says that the lines must stand `each on a line of its own and in this order`. Without that, a judge who joined a line to its warning could not see what to mend.
- **`judge.md`, the rules for the read,** gets one sentence, `Under The wild card do not say it at all.` Those rules ask for `the baseline already allows for this` beside a gap, which section 7 forbids.

## Tests

1. Each code is read, alone and with others, and with capitals, backticks, bold, or a space or nothing for the hyphen. No reason, an unknown one and an empty `other:` are refused, and the message names the codes. The text of `other:` may hold commas, and a code among them is a tick.
2. Each code has a row in a table in the test: the entry of the sheet's list that covers it, or none. A code without a row fails. For each fit that the tests of the list use, the saved reasons are exactly those whose entry is printed. That includes an `xg_weight` of 0, season files with no xG, and xG in last season's file alone.
3. `price` prints the sentence and the lines for a mix of reasons, for one kind alone and for `other`, and leaves the worker's line as it was. With the saved reasons of a fit without xG, `goals-vs-xg` is not in the baseline. With no warnings there is no sentence, and `fragile` counts warnings.
4. Python adds `goals-vs-xg` when goals stand beside xG, also as `scored` or `conceded`. It does not when xG stands alone and only the ending says `goals`.
5. `check` refuses a read with a line left out, added, changed or moved, or with the lines in another section, and takes one with other bullets, bold, capitals or quote marks.
6. `price` refuses a `baseline.json` without the saved reasons, and `gap` still reads it.
7. The codes in `wildcard.md` are exactly those in the code, and the file does not say which of them the baseline has.

In `tests/test_agents.py` the test of the three-field form and `test_the_workers_point_to_the_list_on_the_sheet` hold the old wording for `wildcard.md` and section 7, and `KEYS` in `tests/test_sheet.py` lists the keys of `baseline.json`. They change with it.

## Done when

- The tests pass, and each is shown to fail on the break it is for.
- Both results are on this page.
- `golazo score` still runs over the kept runs.
- The main design has the new format, the rules of section 7 of the read, and an entry under Decided after the draft.
- After the merge, the owner reads the first real run by hand, for the warnings, for finding 5, and for a player's absence that a warning and a ruling share. The issue wanted one such run before this change. There has been none since pull request 17.

## Not in this change

- Codes for rulings (issue 18), team news in fields (issue 19), and reasons on proposals.
- A table in `golazo score` on the reasons.
- Any new factor in the price, or a change to a weight.

## Left to the builder

- The name of the key in `baseline.json`, and where the codes stand in `golazo/`, as long as the sheet's list and the saved reasons come from one place.
- The wording of the errors, of `wildcard.md` and of the clause on the sheet.

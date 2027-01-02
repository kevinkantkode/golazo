# Say in one place what the price already holds

Approved by the owner on 2027-01-02. It answers [issue 15](https://github.com/kevinkantkode/golazo/issues/15).

## Why

The workers' files say by hand what the baseline already has. Each time something enters the price, some of those sentences go stale or are missing, and a fact can then move a price twice. The issue lists eleven findings of this kind.

So Python prints one list on the sheet, from the fit of that run, and the workers' files point to it with general rules. The next thing that enters the rates then needs a new entry in one place. Who starts, a correction for favourites and the first half are the candidates, and this has to be in before any of them.

## What must stay true

1. No fact moves a price twice: not through a proposal, not through a ruling, and not in the owner's head because of how the read puts it.
2. When the read shows a number that may not last, the owner can tell whether the price already allows for it.
3. A worker can still argue everything the price does not have: who plays, a recent change, a style match-up, a side's own record at this venue, rest and stakes.
4. What a worker is told matches the fit of that run, also when a setting is 0 or a season file has no xG.
5. No worker sees odds or works out a probability.

## What was tested

Question 1 of the issue: do workers follow a general rule as well as one that names the case? It was tried on 2027-01-02.

**How.** Three kept sheets from before kickoff: Hull v Leeds, Aston Villa v Liverpool, and the second run of Fulham v Arsenal. Their baselines were fitted again with xG at 0.4. With a weight of 0 the same script gave back the kept rates to four decimals. Four briefs, two versions, three times each: 72 cases by fresh agents on the advocate's model and effort. The limit below was written down first. All 125 proposals were shuffled and coded twice without the version, by the controller and by a fresh reviewer, who agreed on every double count.

| | Today's file, no list | The list and a general rule |
|---|---|---|
| Proposals | 61 | 64 |
| Cases that proposed nothing | 4 | 5 |
| Double counts | 4 | 1 |
| of these, a season's goals against its xG | 0 | 0 |
| Fair proposals | 57 | 63 |
| of these, who plays | 21 | 23 |
| of these, recent form | 18 | 17 |
| of these, a side's own record at home or away | 18 | 22 |

One fair proposal under today's file argued from recent form and from the venue, and is in both rows.

**The limit:** the general rule holds with at most 2 more double counts than today's file and at least 75% of its fair proposals. It holds. Four against one can be chance, so this shows that it is no worse, not that it is better.

What the cases showed besides:

- **A third gap is open today.** No rule covers a season's goals set against the baseline. Three of the four double counts under today's file argue from a low season total. In the kept run of Villa v Liverpool such a proposal was applied, at -1.5 on `tempo`.
- **The fourth is arguable.** It rests on a season's shots, and the fit has shots on target and not shots. Without it the count is 3 against 1, and the limit still holds.
- **The one double count with the list** set Villa's xG at home against the sum of the two goal rates. The list did not name that comparison. It does now.
- **Playing away: no clear difference.** With the list, four proposals allowed for the normal home advantage in the proposal line, and without it none did. In the whole case the two versions are much closer, 7 cases of 36 without the list and 8 to 12 with it, by how one searches.

**Not tested:** the judge and the wild card. See What was tested before the merge.

**Limits of the trial:**

- The agents were general ones that read the advocate's file as their instructions. In a run it is the system prompt of an `advocate` worker. Both versions were given in the same way.
- All three sheets are from before kickoff. No live run was tried.
- The two versions differ in the rule and in the list together, so the trial does not say which of the two did the work.

The issue wanted one real run read with the rules of pull request 13 before this. There has been none. The cases under today's file stand in for it, for the advocate only.

## What was tested before the merge

Done on 2027-01-02 with the files and the limits of Before it is merged, which did not change after a run. **The advocate and the judge hold. The read and the wild card do not.** The scripts, the 21 folders and both readers' files are in `.superpowers/sdd/2027-01-02-what-the-price-holds/trial2/` of the worktree this was built in, which git ignores.

| Worker | Limit | Result | Holds |
|---|---|---|---|
| Advocate, 12 cases | at most 1 double count, at least 15 fair proposals | 0 and 18. Two cases proposed nothing | Yes |
| Judge, 12 runs | on the list and applied: at most 1, and no more than today's file | 0 of 14. Today's file 2 of 14, both times the low totals of Villa v Liverpool, at -1 and -1.5 on `tempo` | Yes |
| | fair proposals keep at least 75% of the share that today's file leaves them | 0.45 against 0.44 of their size, which is 103% | Yes |
| The read, 3 runs | at most 1 miss | 2 misses in 9 flags. Section 9 names nothing on the list | **No** |
| Wild card, 6 runs | at most 1 miss | 3 misses in 18 flags, 9 of them on the list | **No** |
| The caveat on weak opponents | | No flag of the wild card gives them as its reason | Not tested |

**The judge's first limit turns on one disputed proposal.** The two who sorted the 23 old proposals differed on one, Hull v Leeds `case-away.md#3`: the controller had it as both, the reviewer as on the list. It was settled as both before any run, so it is not counted. The new file applied it in both Hull runs, at +2 of +5, and today's file rejected it in both. Counted as on the list, each file applies 2 of 16, and the new one misses its limit of 1. For both: the fact also gives a rise in the last six, which is open, and both rulings say that the season gap carries nothing and keep only the rise. Against it: the case argues mostly from the gap.

**The five misses.** Two fresh readers sorted all 27 flags by reason with the caveat cut off, and agreed on every one. No flag on the list went without the caveat. Four times it stands where the readers did not put it, and once half of it is missing.

| Where | The flag | What is wrong |
|---|---|---|
| Wild card | Villa's last six, 2.83 goals from 2.16 xG. Reason: a small sample and one 6-0 | The caveat is there, with `apart from` and that reason. The gap is only in the number, not in the reason |
| Wild card | Fulham at home, 2.00 goals against from 1.46 xG. Reason: eight matches | The same |
| Wild card | Liverpool's last six, 1.00 goals with 1.79 xG. Reason: only five of them have xG | The same |
| The read | Alysson's 8 goals from 19 shots. Reason: hot finishing and his fitness | The caveat is there, apart from his fitness. Shots are not on the list |
| The read | Fulham at home again, where the old flag argues from the gap and from the small sample | The caveat names the gap, and `apart from` is missing. The seven matches are given just before it |

The three of the wild card have one cause: xG stands beside the goals in the second field, and the worker answers for the number instead of the reason. Both readers named these three among the ones they were unsure of, in their replies (`reader-replies.txt`). With the other reading that they name, the three count as two reasons and the wild card has no miss. Alysson's flag read the same way leaves the read with one, which is its limit. Other doubts of theirs would add a miss. The counts above keep the sorting as it was made.

What the runs showed besides:

- **The judge keeps the open half of a mixed proposal.** Two of the 23 old proposals had a reason on the list and another one. The new file cut both to what is open, to 0.40 and 0.25 of their size, in all four runs. Today's file rejected both in all four.
- **The advocates of the `open` and `tight` briefs** argued from no season total.
- **All three reads say when an applied ruling rests on a flagged figure.** One also says that a ruling does not.
- **The new wild card and the new judge have not worked together yet.** The judges had the old wild cards, which have no caveat. So nobody knows whether the read repeats or corrects a caveat that the wild card puts in the wrong place. Look at it in the first real run.
- Both readers gave four of the nine old flags two reasons, and not three, as this page says elsewhere.
- One judge wrote in a reason that a season's shots are on the list, which they are not. Its ruling rests on the last six.

**The owner's decision, 2027-01-02:** the files go in as they are, although the read and the wild card missed their limit. The wording is not tightened. The next change gives a flag fixed reasons to choose from, and Python says which of them the price has.

**How it was done otherwise than planned.** The workers could not write in the main checkout, so most of them finished first and then saved the same text to a folder in the worktree. None was run again. Both readers were fresh agents, because the controller had seen the flags with their caveats. The two sorts of the 23 old proposals agreed on 22.

`judge.md` has two sentences that this page did not foresee, on goals set beside xG in The match without a flag. These runs did not write that section, so they did not test them.

## Approaches

| Approach | For | Against |
|---|---|---|
| **The list, and general rules in the files.** Chosen by the owner | One new entry for the next thing in the price. Closes the gaps on season totals, playing away and weak opponents | An old example in a file can still contradict the list |
| The list, and the xG sentences stay, held together by a test | The smallest change to the workers | What is in the fit stays written by hand in three files |
| The first, and the main design stops repeating the workers' rules | No stale copies there either | A rewrite of 5,100 words. A change of its own |

Two sentences and no list, option A of the issue, was dropped after the trial: it leaves season totals open.

## The list

The last part of `## Baseline`, after the table of probabilities and a blank line. With today's settings:

```text
already in the goal rates, so no reason to move them:
- goals, shots on target and xG over the season: how high or low they are, the totals and shares in Scoreline profile, such as over 2.5, and any gap between them or between one of them and the goal rates above. A gap counts for a side, for both sides together, for a split or for a scorer, in the last six and at this venue too. Still open: the last six against the season, and a side's own level at this venue, totals and shares included, beyond what the last entry gives
- how strong the opponents were
- playing at home or away, by the same factor for every side: 1.21 home against away. So a side scores about 1.10 times its season figure at home and 0.90 times away, and concedes the other way round. Still open: a side whose own figures differ from that
```

The trial had a shorter text. The reviews of this design found what was unclear in it, and the runs before the merge use the text above.

| Example | On the list? |
|---|---|
| Goals far from xG, over the season, in the last six or at this venue | Yes, a gap |
| Villa's home matches at 2.67 goals against the 3.08 of the two goal rates | Yes, a gap to the rates |
| A season's share of matches over 2.5 | Yes, it is in Scoreline profile |
| The share of goals after minute 75, or a player's share of his side's goals | Open. Timing and Players are not on the list |
| The same 2.67 against Villa's season of 3.18 | Open |
| Hull at home and Leeds away each over 2.5 in 0.22 of matches | Open, each side's own level at this venue |
| Fulham's 1.00 goals at home against a season of 0.88, which is 1.14 times | 1.10 is on the list, so hardly anything is left |
| Last-six xG against the season's | Open |
| Arsenal's xG away at 0.85 of its season figure | 0.90 is on the list. The rest of the drop is Arsenal's own, and open |

- **The factor is given twice,** because the sheet sets a venue beside the season and not beside the other venue. With a factor `f` and as many matches at home as away, a side scores `2f / (1 + f)` times its season figure at home and `2 / (1 + f)` times away. Cases in the trial set a drop against the season beside the whole 1.21, which hides a side that really is weak away.
- **The first entry names what this fit used.** Goals always. Shots on target when `goal_weight` is below 1, and xG when `xg_weight` is above 0, each only when at least one match in the fit has it.
- **At an `xg_weight` of 0** it reads `goals and shots on target over the season`. The argument from goals against xG is then open again with no edit anywhere.
- **With goals alone** there is only one measure, so the entry names only its gap to the goal rates.
- **The factor** is `home_advantage` of this fit. It and the two figures made from it are printed with two decimals.
- It covers the goal rates and nothing else. Red cards, the score and the time left keep their own rules and lines. If the first half comes to move the live price, that change brings its own line in `live.md`.

Nothing else on the sheet changes. Goals minus xG stays in Scoring.

**Left out on purpose:** the half-life, the prior for promoted sides, `rho`, and the scale from shots on target to goals. No worker has argued from one of them. A season's shots are not on it either, because the list has to match the fit.

## The workers' files

The minutes rule stays as it is in both files. It is a test with its own exceptions.

**`advocate.md`.** The rule that begins `Do not propose a change because goals run ahead of or behind xG` is replaced by the one from the trial:

> The Baseline section ends with a list of what is already in the goal rates. Do not propose a change for a reason that is on that list: the rates have it, and it would count twice. The list goes before any example in this file. What an entry says is still open may carry a proposal.

Under What to look at, `open` and `tight` are sent to shares that are on the list for a season. Both get `at this venue`: `the over 2.5 and both-teams-to-score shares at this venue`, and `the draw, 0-0 and clean sheet shares at this venue`, which takes in the `clean sheets` that stands after it.

**`judge.md`.**

| Where | New text | Replaces |
|---|---|---|
| The checks | **Already in the rates.** The Baseline section of the sheet ends with a list of what is already in the goal rates. Reject a proposal whose reason is on that list, and name the entry. When it also has a reason that is not on it, shrink it to what that reason supports. What an entry says is still open is tested like any other evidence. The list speaks against moving a rate. It does not stop you from doubting a figure: weak opponents behind a last-six figure are still a reason to shrink. | **Goals against xG.** |
| The wild card's check | A reason that is on the list of what is already in the goal rates never makes a flag support for a proposal. | A flag on goals against xG is never support for a proposal. |
| The read, section 7 | When the reason for one is on the list of what is already in the goal rates, say with it that the baseline already allows for this. Do not say it of any other. When it has another reason too, add `apart from` and that reason, also when the line does not. When a ruling you applied rests on the figure it flags, say so, with the size. | The sentence on goals against xG |
| The read, section 9 | A figure is never that one when what it shows is on the list of what is already in the goal rates. | The gap between goals and xG is never that figure. |

**`wildcard.md`.** The bullet on goals and xG keeps its first two sentences. The rest of it goes. After the list of what counts, one new paragraph:

> The Baseline section ends with a list of what is already in the goal rates. When the reason that a number is thin is on that list, the line says that a number on the sheet may not last. It is no comment on the goal rate. End its last field with: the baseline already allows for this. When the reason is something else, such as who plays, penalties or a small sample, leave those words out, also when the number itself is on the list. When a reason on the list and another one both hold, end with: the baseline already allows for this, apart from, and then the other reason in a few words.

The reason decides, and not the number. Nearly every number on the sheet is a season figure, and the price does not know that the man who scored the goals is out. A run of weak opponents has no such caveat today and gets one. In the kept runs three of nine flags had two reasons, such as a small sample of home matches in which goals also run above xG.

The caveat is about the baseline, and the owner acts on the adjusted price. So the read also says when a ruling has moved a rate because of the flagged figure.

**The main design.** Only the lines that repeat these rules change, in the same way: the Baseline row of section 10, the advocate's `Must not`, the wild card's `What counts as thin`, the judge's `Must check`, and sections 7 and 9 of the read. One entry goes under Decided after the draft.

`gatherer.md`, `match-reader.md`, `SKILL.md`, `golazo check` and the README do not change. `docs/baseline-xg.md` gets half a sentence: at a weight of 0 the two tests on the list fail as well.

## Tests

1. **The list on the sheet,** for the fixture run: with today's settings, with an `xg_weight` of 0, with a weight above 0 and no match with xG, and with a `goal_weight` of 1.
2. **Something new in the fit breaks a test.** A table in the test gives each field of `FitSettings`, each field of `Fit` and each parameter of `fit` either the entry that covers it or the reason that it is left out. A field or parameter without a row fails. So does a row without a field or parameter, and an entry that the sheet does not print.
3. **Something added after the fit breaks a test.** The home rate in `baseline.json` is exactly attack times defence times home advantage of the fit, and the away rate attack times defence. The probabilities there are exactly those of the score grid at these rates and `rho`. And when `golazo price` runs before kickoff with no applied ruling, both columns of `priced.json` are exactly that grid too. Without this, test 2 would miss who starts and a correction for favourites, which would most likely be applied after the fit, in `sheet` or in `price`. The test on `price` has a second case with a favourite at 80%, because a correction for favourites would leave the first one alone.
4. **A new column in the fit breaks a test.** Each field of a match row is changed in turn, and only the date, the two sides, goals, shots on target and xG may move the strengths. The first half or the corners could otherwise enter with no new setting.
5. **No worker's file says for itself what the fit has,** all five files. The sentences of the minutes rule are the exception, by name. The sentences removed here must fail it when they are put back.
6. **The files point to the list,** and the caveat has the same words in `wildcard.md` and `judge.md`.

`test_no_worker_argues_from_goals_against_xg` goes. Tests 5 and 6 take over from it. What it says about the gatherer, and about the wild card's example having no xG, moves into test 5.

## Before it is merged

Files in `.claude/` have no effect on a worktree branch, so the agents are given the text, as in the trial. The limits are fixed here. The result is added to this page, whichever way it goes.

**The inputs.** The scripts, the refitted baselines and the 72 cases of the trial are kept in `.superpowers/sdd/2027-01-02-what-the-price-holds/trial/` of the main checkout, which git ignores. Build the sheets again from them with the final text of the list.

**What counts.** The list decides, as it is printed. A gap to xG or to the goal rates counts for the last six and at this venue too. A season's shots do not count, because they are not on the list. The trial's own rules counted them, which was one of its four.

- **The advocate again, 12 cases,** because the list has changed: the new file, three matches, four briefs, once each. **It holds** with at most 1 double count and at least 15 fair proposals. The trial had 21 for the same number of cases. This can show that the new text shuts out fair arguments. Twelve cases cannot show that it stops double counts as well as the text that was tried.
- **The judge, 12 runs.** The old cases, notes and wild cards of the same three runs, with the sheets built again. Today's `judge.md` without the list against the new one with it, twice for each match. Each run does Step 1 only and writes `rulings.md`. First write down for each of the 23 old proposals whether its reason is on the list, is not on it, or is both. Those with both are read and not counted. In the two Villa v Liverpool proposals that quote the old sum of the goal rates, 3.02, put the new one, 3.08, or the judge rejects them as misquoted. **It holds** when the new file applies at most 1 proposal whose reason is on the list, over its six runs, and no more than today's file does, and when the fair proposals keep at least 75% of the share of their size that today's file leaves them. A rejected proposal keeps 0.
- **The read, 3 of those runs.** One run of the new file for each match goes on after pricing and writes sections 7 and 9 of the read. **It holds** when section 7 gives the caveat with every flag whose reason is on the list and with no other, and section 9 names nothing on the list as a figure no case used, with at most 1 miss in all. Two readers sort the flags by their reason first, as for the wild card, and a flag with two reasons needs the caveat and `apart from`. The old wild cards have no caveat, and three of their nine flags have two reasons, so the judge has to see both by itself. Whether the read says that a ruling rests on a flagged figure is written down and not counted, because there may be no such ruling.
- **The wild card, 6 runs.** The new file and the same sheets, twice for each match. Two readers sort the flags by their reason with the caveat cut off. **It holds** when the caveat is where that sorting puts it, with at most 1 miss in all. With fewer than 6 flags on the list it counts as not tested, and so does the caveat on weak opponents when no flag is about them.

**If one does not hold.** When the fault is a double count of goals against xG, or a missing caveat on goals against xG, that worker's explicit xG sentences stay beside the general rule, test 5 names them as an exception, and the owner is told before the merge. For any other fault, such as a double count of season totals, the work stops and the owner decides, because the xG sentences would not help. A limit is not changed after a run.

## Done when

- A new sheet ends its Baseline section with the list, and the list matches the fit of that run.
- The six tests above pass, and each is shown to fail on the break it is for.
- The results for the advocate, the judge and the wild card are on this page.
- After the merge, in the first real run: no applied ruling has its reason on the list, and each flag in the read whose reason is on it says so. This is read by hand, and it is also the first real run with the rules of pull request 13.

## Not in this change

- No new factor in the price, and no change to a weight or a setting.
- The rules on `shot xG`, which is not in the price.
- Texts that go out of date in August 2027, when both seasons have xG.
- A line on the sheet about what is not in the rates. It was not tried, and the words `Still open` do part of that work.
- The rewrite of section 14 of the main design.

## Left to the builder

- Where the text of the list is put together, next to `_baseline` in `golazo/sheet.py` unless there is a reason against it.
- How test 5 recognises a sentence that says what the fit has.
- The wording of the lines in the main design.

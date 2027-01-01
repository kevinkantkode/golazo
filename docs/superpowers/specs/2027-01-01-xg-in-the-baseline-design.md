# xG in the baseline

Approved by the owner on 2027-01-01. Made clearer the same day, with nothing decided anew: how a month's own matches are valued, the answers to the issue's questions, findings that had been left out, and the cost to favourites that an independent review found. It answers [issue 8](https://github.com/kevinkantkode/golazo/issues/8) and its comment, apart from what Not in this change names.

## Why

The baseline is fitted on goals and shots on target. It cannot see that a side's chances are better or worse than its results, as with Hull City before Leeds United on 2026-12-29. A wrong rate before kickoff is also wrong at half-time, because the live price starts from it.

The aim is a better price before kickoff and in play. It is not to agree with the market.

## What was measured

The season files have xG from 2026/27 on only. So every match of the five leagues from 2018/19 to 2025/26 was fetched again from ESPN with the side of each shot, and `shot xG`, golazo's own figure from shot positions, was rebuilt for each side. Its constants were fitted only on shots from before the month being priced. Each match day was priced from earlier matches only.

The rule was fixed before any result was seen: choose on 2019/20 to 2023/24, judge once on 2024/25 and 2025/26.

Change in log loss against the fit that ships, with one standard error. Below zero is better.

| xG known for | Matches | Result | Over 2.5 |
|---|---|---|---|
| Both seasons in the fit | chosen on, 8,955 | -0.0014 (0.0006) | -0.0018 (0.0006) |
| Both seasons in the fit | judged on, 3,504 | -0.0024 (0.0009) | -0.0027 (0.0009) |
| The present season only, as in the files today | chosen on, 8,955 | -0.0011 (0.0005) | -0.0021 (0.0004) |
| The present season only, as in the files today | judged on, 3,504 | -0.0016 (0.0007) | -0.0023 (0.0007) |
| The season file's own xG, 2026/27 to 30 December | 764 | -0.0012 (0.0014) | -0.0006 (0.0013) |

All rows use the form that ships, below, with an xG weight of 0.4 and a half-life of 240 days.

- **The gain is small.** On the judged seasons the baseline scores 0.9878 on the result and the closing odds 0.9691. This closes about a tenth of that gap. Hull v Leeds goes from 32.9 / 31.9 / 35.2 to 29.6 / 31.1 / 39.3. The market had 21.1 / 26.3 / 52.6.
- **Favourites come out lower, and they were too low already.** See The cost, below.
- **It helps in every season and not in every league.** With xG in the present season only, the result is better in each of the seven seasons, by 0.0002 to 0.0025. By league over the seven seasons, Germany gains most, -0.0027 (0.0010), England, Spain and France -0.0014 each, and Italy nothing, +0.0004 (0.0008). Italy was also slightly worse on 2026/27 so far. That is within chance, so there is one weight for all.
- **The baseline comes a little nearer to the market.** It is 12 points or more away from it on 5.1% of sides, where it was 5.8%. Issue 11, the warning for such matches, is as useful as before.
- **The issue's reading of Hull is right in direction and small in size.** Sides with ten or more matches, and goals 0.5 a match or more ahead of their xG, were given 50.8% by today's fit, and 49.5% (1.2) of them won. With xG they are given 48.6%. xG helps more by rating all sides better than by correcting that group.
- **xG alone is worse than today's fit** on the result: +0.0037 (0.0016) on the seasons chosen on.
- **No setting without xG beat the one that ships,** so the gain is not from tuning again.
- **Last season's xG matters in autumn.** What it adds to this season's is nearly all in August to October.
- **The long test used `shot xG`, not the season file's figure.** The two have a correlation of 0.91 per side and match. 2026/27 is the only season with both, and there they gain about the same.

- **Two small looks ahead are in it.** In every season up to 2025/26 but 2019/20 the feed left up to 4% of the shots without a position, and the share is counted over the whole season. Counted only up to each month, no mean moves by more than 0.0001. The half-life, the goal weight, the promoted prior and the form of `shot xG` were chosen on seasons that are in this test. The first three are the same on both sides of every comparison, so they do not make the gain. Of the form of `shot xG` only the floor for long shots was tested: without it no mean moves by more than 0.0002.

**The cost: favourites.** xG pulls the sides of a league closer together, and the baseline was already a little timid on favourites. With xG in the present season only, over the seven seasons:

| Sides | n | Said | Won |
|---|---|---|---|
| Put at 60% or more by today's fit, priced by today's fit | 2,876 | 68.8 | 70.9 (0.8) |
| The same sides, priced with xG | 2,876 | 67.6 | 70.9 (0.8) |
| Put at 60% or more with xG | 2,659 | 68.5 | 72.5 (0.9) |

So a favourite shown at 60% or more wins about 4 points more often than the sheet says, where it was 2. From August 2027, when both seasons in the fit should have xG, it is about 4.6: 68.2% said and 72.8% won, on 2,539 sides. This larger figure was measured after the owner had accepted the cost of about 4. The log loss still improves, because the other matches gain more. On 2026/27 with the file's own xG the same sides go from 68.7% to 68.2%, on 173 of them.

A stretch would undo it. Raising the three probabilities of the result to the power 1.08, chosen on the older seasons, gives 69.3% said and 69.5% won on the judged ones. It gains another -0.0006 (0.0005) there, which is not clear of chance. It is a lead for a change of its own and not part of this one. Those two seasons have now been looked at, so it has to be judged on later ones, with xG in both seasons of the fit, as prices should have it from August 2027. The best power is then about 1.11, and its gain is not clear of chance either. One more season cannot settle it. `docs/baseline-xg.md` has the figures and how to go about it.

**How the weight was chosen, in full.** The rule first compared 63 settings of three separate weights. It picked 0.4 goals, 0 shots on target and 0.6 xG at 120 days, which then gained -0.0021 (0.0014) on the result when judged. A near tie, 0.4, 0.2 and 0.4 at 240 days, was named before the judging and gained -0.0024 (0.0008). The form below, with one weight, was tried after that, so its judged figures are not untouched. It gives 0.36, 0.24 and 0.40, within 0.0002 of that near tie. Any weight from 0.3 to 0.5 is as good on the result. 0.4 is not a fine choice and need not be tuned.

**The argument from goals minus xG loses its support.** With today's fit, a side takes 0.048 (0.023) fewer points a match than expected for each goal a match that its goal difference runs ahead of its xG. With xG in the fit it takes 0.039 (0.023) more. So the usual argument, goals ahead of xG and therefore a lower rate, would now move the rate the wrong way, if anything. The sign changes at a weight of about 0.2.

This was measured on season totals, for sides with ten or more matches. In a side's first matches the old slope is weaker and not gone: -0.026 (0.020) after one to four, where it was -0.040. Splits and single scorers were not measured. That the rule covers them too is a judgement: their goals and xG are part of the same totals.

**The issue's open questions.**

| Question | Answer |
|---|---|
| Which weight, and how to choose it without fitting to matches already looked at? | 0.4, chosen on five past seasons and judged on two others |
| Is half a season enough to ship on? | Not needed. Seven seasons of `shot xG` stand in for it |
| Should xG be scaled to goals? | No. It was no better in the issue's test. Goals per xG were 0.97 there, so the level hardly moves |
| Does mixing xG for this season with shots on target for last skew sides with little history, such as promoted ones? | No. Promoted sides with fewer than ten matches were given 23.4% before and 23.6% with xG, and 23.3% (1.4) won. All promoted sides: 24.6%, 24.9% and 23.8% (0.7) |
| Could `shot xG` supply past seasons? | Yes. The feed names the side of every shot back to 2018/19. It only had not been stored |

## Goals

- The fit uses the season file's xG wherever the file has it.
- The weight is a setting, and `golazo backtest` can try another.
- No worker argues from the gap between goals and xG, which is now in the rate.
- The evidence can be run again next season with one command.

## Not in this change

- The first half does not move the live price, and who leads or trails at half-time does not either. The issue's comment measured both, and its order holds: the rate before kickoff first, then the first-half test again on a full season. A live price does change through its starting rates.
- No warning when the price is far from the market. That is issue 11.
- No new half-life, goal weight, promoted prior or `rho` search, and no stretch for favourites.
- `shot xG` prices nothing. `live.md` and its rules stay as they are.
- Old runs are not priced again.

## What would make this a failure

- A worker moves a rate for a reason that is now in it.
- xG disappears from a season file and nobody notices.
- Filling in the past shots changes the `shot xG` constants.

## Approaches

| | What it means | For | Against |
|---|---|---|---|
| **1. The season file's xG where it is there** (chosen by the owner) | One more weight. A match without xG keeps today's blend | Small. A run fetches nothing new. From 2027/28 the files should cover both seasons by themselves | The long evidence is on `shot xG`. Less gain in autumn until then |
| 2. `shot xG` for every match | The shots of two seasons of the league in each run | Exactly what was tested. Does not depend on the file's xG | Hundreds of requests, and the yearly refit would move prices |
| 3. The file's xG, with `shot xG` for last season | A table of last season's figures in the package | A little more in autumn | It is January. By August it should not be needed |

## The fit

For one side of one match:

```text
base     = goal_weight x goals + (1 - goal_weight) x goals_per_sot x shots on target
           (goals alone when the shots on target are missing, as now)
observed = (1 - xg_weight) x base + xg_weight x xG     when the row has xG for both sides
observed = base                                        when it does not
```

- `FitSettings` gains `xg_weight`, a share from 0 to 1, refused outside that as `goal_weight` is. Its default is 0, which is the fit of today to the last digit.
- `golazo/fit_settings.json` gains `"xg_weight": 0.4`. Like the other keys it must be there: a file without it is an error that names it. `tuned_on` and `judged_on` describe the older pair and stay.
- A row with xG for one side only counts as a row without xG. So do the latest matches that `top_up` adds from ESPN, until the season file has them.
- An xG cell in a season file that is not a finite number from 0 up, such as `nan` or `-1`, is read as missing, as impossible odds are.
- xG is not scaled to goals. Scaling was no better in the issue's test.
- `rho`, `goals_per_sot`, `promoted_prior` and the player figures still use actual goals and shots, and do not change.
- The `ponytail:` comment in `fit` that says xG is not used goes. In its place, one on the new limit: the weight was chosen on `shot xG`, one value for all leagues. Its upgrade: choose it again on the season files once two seasons of them have xG.

## What prints it

- **`sheet.md`, first line of Baseline.** It gives the two weights as now, and what xG does:

  ```text
  fitted on goals (0.60) and shots on target (0.40), half-life 240 days; xG has 0.40 of the weight in the 170 of 550 matches that have it: 170 of 170 this season, 0 of 380 last season
  ```

  With a weight of 0 it ends `xG is not used`, as today. With a weight above 0 and no match with xG, it says `in the 0 of 550 matches`. The two seasons are counted apart, because from 2027/28 last season's xG would hide that this season's file has none. That is how a season file that stops giving xG shows itself. The run does not stop.
- **`baseline.json`, `priced.md` and `record.json`.** `fit` gains `xg_weight`, and the Fit section of `priced.md` a line `xG weight: 0.40`. A run folder from before this change has no such key and is read as 0, which is true of it. `check`, `price` and `live` must still work on such a folder.
- **`golazo backtest`.** A new option `--xg-weight W`, and `xg_weight=` after `goal_weight=` in the first line. The last line gains `xg_rows=170/170 xg_rows_before=0/380`: the matches with xG, out of those that the last fit read, for the season itself and for the one before it. They are counted apart for the same reason as on the sheet. In a season before 2026/27 both are 0, and the option then changes nothing, which the figures make plain.

## The workers

Goals and xG of the same matches are now both in the rate. The gap between them is therefore not a reason to move it.

- **`advocate.md`.** The rule that calls goals minus xG `fair material` is replaced: do not propose a change because goals run ahead of or behind xG, for a side, for both sides together, for a split of their matches or for their scorers. Season xG set against the baseline's goal rate is the same argument. The baseline has both. xG by itself is treated as goals are: a last-six or venue figure may still be set against the season's, as recent form is today, under the same checks. `finishing against xG` leaves the `tactics` row, and `goals against xG` leaves the line on the `home` and `away` briefs.
- **`judge.md`.** One new check: reject a proposal whose reason is goals against xG, because the baseline already has it. The example in the wild card check has a case that raises a side's rate for exactly that reason, and calls the flag no reason to shrink it. The new check rejects that case, so the example is replaced by one that rests on something else. The read may name one figure that no case used. The gap between goals and xG may not be that figure, or the read would call unused what is in the rate. A flag on that gap is never support for a proposal.
- **`wildcard.md`.** A `FRAGILE` line on goals far from xG stays allowed. It says that a number on the sheet may not last, and the judge uses it against a proposal that leans on that number. One sentence is added: the baseline already allows for this, so the line is about the number and not about the rate. Such a line ends with those words, and the judge says them with it in the read, because there the owner sees the flag beside the price. Past reads have dropped the reason of a flag. The example of a `FRAGILE` line is one that is not about xG.
- **`gatherer.md`.** It still collects scorers' xG, which the read uses. The reason it gives, that a scorer far from his xG `tells the later workers the most`, goes.
- **The match-reader** does not change.

These rules hold at any point of the season, also for the few matches whose xG is not in the file yet.

`.claude/` on a branch has no effect in a worktree session of the desktop app until it is on `main`. So the workers' new rules can only be tried in a real run after the merge.

## The evidence that is kept

**The shots, in `scripts/shots/`,** one copy, one file a season, 2.5 MB in all with what is there now. They are kept because choosing and checking the weight needs as many seasons as there are, where the refit of `shot xG` needs three. No run reads them. Nothing joined is saved: the script puts shots and results together each time.

- 2018/19 to 2023/24 are added. The French matches of August 2020 and the Italian ones of that month were fetched into the wrong season as well, 26 in all, and so was a Serie A play-off of 2022/23. They are left out of the files they do not belong to, or a row could take the figures of another match between the same clubs. The rest wait in `.cache/issue-8/shots/` in the main checkout, which git ignores, so nothing has to be fetched again.
- 2024/25 and 2025/26 keep their stored shots and only gain the side. Stored and fetched shots come in the same order in every match, with the same kind and position. 18 matches differ in whether a shot is marked as a header, and there the stored mark stays. That leaves the `shot xG` constants as they are, and `test_the_constants_that_ship_come_from_the_shots_that_are_kept` has to pass unchanged.
- One stored match of 2025/26, event 746714, was not in the fetch. It stays as it is, without a side, ids or score.
- 2026/27 already has sides and is left alone. It gains the ids below at the next refit. Fetching it now would add matches and move the constants.
- Each match line of the other seasons gains the two clubs' ESPN ids and the final score, `home`, `away` and `ft` in the fetched files. The join needs all three.
- A shot may have a sixth value, the minute. The fetched files have it, so 2018/19 to 2025/26 have it: the stored shots of 2024/25 and 2025/26 gained it on 2027-01-02, in the same way as the side. Those of 2026/27 have five values. Nothing reads the minute yet. It is kept for the half-time question, now issue 14, and would take an hour to fetch again.
- `scripts/fit_shot_xg.py` must read both lengths, write the ids, the score and the minute when it fetches, and still fit on the last three files only.

**One script, `scripts/backtest_xg.py`.** It prices every match day of the five leagues from earlier matches, for a list of xG weights, and prints the change in log loss against a weight of 0 with its standard error, for the result and over 2.5. It has two sources of xG:

- **`shot xG`**, for the seasons 2019/20 to 2025/26, with 2018/19 as the season before. It prints the seasons chosen on and the seasons judged on, with xG in both seasons of the fit and in the present one only: the first four rows of the table. It also prints the table on favourites, for xG in the present season only and in both, for the change that may follow. It stops when a season has no figure at all.
- **The season file's own xG**, for a season that has it: the fifth row today, and the run to repeat once 2026/27 is over. It prints the favourites too, so that the next choice of a weight sees what it costs.

It uses `model.fit`, `score_grid` and `backtest.log_loss`, and leaves `backtest.run` as it is. Like the measurement, it prices every match, also one with no closing odds. It reads the shots from the repository and the season files through golazo's cache, and needs no new dependency. It aims at a few minutes: one fit takes 8 ms and one refit of the constants half a second.

`shot xG` has to be rebuilt as it was measured, or the figures will not come out the same:

- For each month priced, the constants are fitted on the shots before that month, as `fit_shot_xg.py` does it. Every match of the two seasons is then valued with them, also those played earlier in the same month, and the fit of a match day reads the ones before it. Leaving out the month's own matches weakens every figure. 2018/19 has no season before it, so it could not be valued otherwise.
- A shot without a position, or at `0, 0`, counts as the average value of a miss before that month. `totals` leaves it out, which is right for the refit's own check and not here.
- A match with no shots, or whose shots have no side, has no xG. It is not a match with an xG of 0.
- A row finds its shots by the two clubs. The season files name clubs that have since gone down in their own way, so each name is matched to the ESPN id that shares the most dates and scores with it in that season. In the test this joined all but 11 of the 12,459 matches priced. The script prints how many it joined.

It is run as `python -m scripts.backtest_xg` from the root of the repository, because it uses `fit_shot_xg`. That needs an empty `scripts/__init__.py`, without which `mypy` refuses the folder.

**One page, `docs/baseline-xg.md`.** What was measured, the tables above with the cost to favourites, which figures the script prints again and which were measured once, what was refused and why, how to run it again, what to change when the weight changes, and when: once the 2026/27 season is over, with the season file's own xG.

**`docs/shot-xg.md`** no longer says to delete the oldest file, because the back-test needs it, and it says why. It also gains what the issue's comment found on 743 matches: a first half's `shot xG` says a little about the second half, and mostly that the rate before kickoff was off. Added to the forecast it made it worse, so Python still prices nothing from it. The refit still reads only the last three. Its table of where things are is brought in line, and so are the paragraph that says 2023/24 is no longer kept and the number of matches in a finished season, which was 1,725 to 1,830 before 2023/24.

The issue's own scripts are not saved. They use private functions at an older commit, the issue keeps them, and the new script replaces the one on xG.

## Other documents

- The main design: the data and xG points of section 11, the Baseline row of the sheet table, the `fit` row of `baseline.json`, the `backtest` command, the `tactics` row, what the advocate must not do, the `home` and `away` briefs, what the judge must check, the decision that xG is a fact to argue from, the list of scripts, The gap to the market in section 11, whose figures are of the fit without xG, and the row `The fit ignores xG` under Known simplifications, which becomes the limit named above.
- `README.md`: the `backtest` options and its last line, and in Baseline check a paragraph on xG and the new figures on favourites, because it says today that the baseline does not lean. The table there stays, because the 2025/26 files have no xG and its figures do not move.

## Tests

- A weight of 0, and rows without xG at any weight, give exactly the strengths of today.
- A fit worked by hand with xG in some rows, and a row with xG for one side only.
- The setting: missing, not a number, below 0 and above 1.
- The Baseline line: with xG, with none in the file, and at a weight of 0.
- A run folder from before this change can still be checked and read.
- `backtest` with the option, and its `xg_rows`.
- The stored shots: every match from 2018/19 to 2025/26 but one has sides on all its shots, and the constants' test passes unchanged.
- `backtest_xg`, on a small made-up season: the constants for a month never see a shot from that month or later, and a club under another name is joined.
- A match with no shots, and one whose shots have no side, have no xG in `backtest_xg`, and not 0.
- The workers' files say the new rule, and `fair material` is gone.

## Done when

- The four CI checks pass.
- `scripts/backtest_xg.py` reproduces the first four rows of the table above to within 0.0003. Leaving out the matches fetched into the wrong season moves the first row by up to 0.0002. A larger difference is explained before the merge.
- The Baseline section of a new sheet shows the xG line.
- The pass mark still holds on 2026/27 so far: `golazo backtest` is within 5% of the closing odds on the result in every league.

## Left to the builder

- The names of functions and how the script splits its work between processes.
- The exact words in the workers' files, as long as they say what is above.
- The order of the steps, except that the fit can land with a weight of 0 first.

## My calls, for the owner to check

1. One new setting on top of today's blend, in place of three separate weights.
2. A missing xG does not stop a run. The sheet shows the count.
3. The workers lose the goals-minus-xG argument completely, and do not just get a smaller cap for it.
4. The minute of each shot is kept although nothing uses it yet.
5. xG by itself is still allowed as recent form, as goals are. Only the gap between goals and xG is ruled out. It was measured on season totals, and the rule is wider than that, as said above.
6. The saved script can also run on the season file's own xG, so that next season's check is one command.
7. The cost to favourites, about 4 points, is accepted for now, written down, and left to a change of its own.
8. `golazo score` mixes runs from before and after the change in one table. Each `record.json` has the weight, so they can be told apart later.

# xG in the baseline: what was measured, and how to run it again

Until 2027-01 the baseline was fitted on goals and shots on target only, and those two cannot see that a side's chances are better or worse than its results. The question was whether the season files' xG, mixed into what the fit observes, gives a better price before kickoff. A better price in play follows, because the live price starts from those rates. The aim was not to agree with the market.

**The answer is yes, by a little, with a weight of 0.4.** It is paid for on favourites: they come out lower, and they were too low already. See The cost, below.

The weight is `xg_weight` in `golazo/fit_settings.json`. In a match with xG for both sides it has that share of what the fit observes, and goals and shots on target keep the rest. A match without xG is read as before.

## What was measured

The season files have xG from 2026/27 on only. So every match of the five leagues from 2018/19 to 2025/26 was fetched again from ESPN with the side of each shot, and `shot xG`, golazo's own figure from shot positions, was rebuilt for each side. Its constants were fitted only on shots from before the month being priced. Each match day was priced from earlier matches only.

A shot without a position counts as the average value of a miss before that month. In 2018/19 that is not right for all of them: 287 of the 1,870 such shots were goals. It touches only the prices of 2019/20 with xG in both seasons.

The rule was fixed before any result was seen: choose on 2019/20 to 2023/24, judge once on 2024/25 and 2025/26.

Change in log loss against a weight of 0, with one standard error. Below zero is better. All rows have an xG weight of 0.4 and a half-life of 240 days.

| xG known for | Matches | Result | Over 2.5 |
|---|---|---|---|
| Both seasons in the fit | chosen on, 8,955 | -0.0013 (0.0006) | -0.0020 (0.0006) |
| Both seasons in the fit | judged on, 3,504 | -0.0024 (0.0009) | -0.0028 (0.0009) |
| The present season only, as in the files today | chosen on, 8,955 | -0.0011 (0.0005) | -0.0021 (0.0004) |
| The present season only, as in the files today | judged on, 3,504 | -0.0016 (0.0007) | -0.0023 (0.0007) |
| The season file's own xG, 2026/27 to 30 December | 764 | -0.0012 (0.0014) | -0.0006 (0.0013) |

12,448 of the 12,459 matches priced had a `shot xG`.

- **The gain is small.** On the judged seasons (3,504 matches) the baseline without xG scores 0.9878 on the result and the closing odds 0.9691. This closes about a tenth of that gap. Hull City v Leeds United on 2026-12-29 goes from 32.9 / 31.9 / 35.2 to 29.6 / 31.1 / 39.3. The market had 21.1 / 26.3 / 52.6.
- **On 2026/27 alone it is not clear of chance.** The file's own xG gains less than two standard errors there. The case rests on the seven seasons of `shot xG`.

### Seasons and leagues

With xG in the present season only, the result is better in each of the seven seasons, by 0.0002 to 0.0025. It does not help in every league. By league over the seven seasons, Germany gains most, -0.0027 (0.0010), England, Spain and France -0.0014 each, and Italy nothing, +0.0004 (0.0008). Italy was also slightly worse on 2026/27 so far. That is within chance, so there is one weight for all.

What last season's xG adds to this season's is nearly all in August to October.

`shot xG` and the season file's xG have a correlation of 0.91 per side and match. 2026/27 is the only season with both, and there they gain about the same.

### The distance to the market

The baseline comes a little nearer to the market. It is 12 points or more away from it on 5.1% of sides, where it was 5.8%. The warning for such matches (issue 11) is as useful as before.

### Promoted sides

Mixing xG for this season with shots on target for last does not skew sides with little history. Promoted sides with fewer than ten matches were given 23.4% before and 23.6% with xG, and 23.3% (1.4) won. All promoted sides: 24.6%, 24.9% and 23.8% (0.7).

### Sides whose goals run ahead of their xG

Sides with ten or more matches, and goals 0.5 a match or more ahead of their xG, were given 50.8% by the fit without xG, and 49.5% (1.2) of them won. With xG they are given 48.6%. The gap is small, and xG helps more by rating all sides better than by correcting this group.

## The cost: favourites

xG pulls the sides of a league closer together, and the baseline was already a little timid on favourites. With xG in the present season only, over the seven seasons:

| Sides | n | Said | Won |
|---|---|---|---|
| Put at 60% or more without xG, priced without xG | 2,876 | 68.8 | 70.9 (0.8) |
| The same sides, priced with xG | 2,876 | 67.6 | 70.9 (0.8) |
| Put at 60% or more with xG | 2,659 | 68.5 | 72.5 (0.9) |

**So a favourite shown at 60% or more wins about 4 points more often than the sheet says, where it was 2.** The log loss still improves, because the other matches gain more. That is with xG in the present season only. With xG in both seasons of the fit, as from August 2027, the cost is larger, about 4.6 points:

| Sides, with xG in both seasons | n | Said | Won |
|---|---|---|---|
| Put at 60% or more without xG, priced without xG | 2,876 | 68.8 | 70.9 (0.8) |
| The same sides, priced with xG | 2,876 | 67.0 | 70.9 (0.8) |
| Put at 60% or more with xG | 2,539 | 68.2 | 72.8 (0.9) |

On 2026/27 to 30 December with the file's own xG the same sides go from 68.7% to 68.2%, on 173 of them, and 75.1% (3.3) of them won. The owner accepted the cost of about 4 points for now, and left it to a change of its own. The larger one was measured after that.

**A lead, not proven.** A stretch would undo it. Raising the three probabilities of the result to the power 1.08, chosen on the older seasons, gives 69.3% said and 69.5% won on the judged ones. It gains another -0.0006 (0.0005) there, over 3,504 matches, which is not clear of chance. Those two seasons have now been looked at, so it has to be judged on later ones.

That is with xG in the present season only. With xG in both seasons, as prices should have it from August 2027, the best power is about 1.11. It gives 69.4% said and 69.1% won on the judged seasons, and gains -0.0009 (0.0007) there, which is not clear of chance either. Either power is known to about 0.03, and with xG in both seasons 1.11 beats 1.08 by only 0.00005 (0.0002) on the judged seasons. So which of the two hardly matters. Whether to correct at all is the question.

**To judge it on 2026/27:**

- No command applies a power. Add 2026/27 to `shots` as below, and raise the result's probabilities in `priced[weight, True]`, which are those with xG in both seasons, to the power, and divide them by their sum. Compare with the same prices before that, not with a weight of 0. That is on `shot xG`. `file 2026` has xG in one season only.
- One season cannot settle it. The gain to look for is about 0.0009, and its error on 1,752 matches is about 0.0011. 2026/27 can speak against a correction and hardly prove one.

## How the weight was chosen

The rule first compared 63 settings of three separate weights. It picked 0.4 goals, 0 shots on target and 0.6 xG at 120 days, which then gained -0.0021 (0.0014) on the result when judged. A near tie, 0.4, 0.2 and 0.4 at 240 days, was named before the judging and gained -0.0024 (0.0008).

The form that ships, with one xG weight on top of the blend of goals and shots on target, was tried after that. **So its judged figures are not untouched.** At 0.4 it gives 0.36 goals, 0.24 shots on target and 0.40 xG, within 0.0002 of that near tie.

Any weight from 0.3 to 0.5 is as good on the result. 0.4 is not a fine choice and need not be tuned.

## Why goals minus xG is no longer an argument

Without xG in the fit, a side takes 0.048 (0.023) fewer points a match than expected for each goal a match that its goal difference runs ahead of its xG. With xG in the fit it takes 0.039 (0.023) more. So the usual argument, goals ahead of xG and therefore a lower rate, would now move the rate the wrong way, if anything. The sign changes at a weight of about 0.2.

This was measured on season totals, for sides with ten or more matches. In a side's first matches the old slope is weaker and not gone: -0.026 (0.020) after one to four, where it was -0.040. Splits and single scorers were not measured. That the workers' rule covers them too is a judgement: their goals and xG are part of the same totals.

## Limits

- The long test is on `shot xG`, and the price uses the season file's xG. The only season with both, 2026/27, has 764 matches so far.
- One weight and no scaling for five leagues, one of which gains nothing.
- The judged figures of the form that ships are not untouched, as above.
- The standard errors count each match as independent.
- In every season up to 2025/26 except 2019/20, the judged ones included, the feed left up to 4.2% of the shots without a position. In the fit of the `shot xG` constants, the placed shots of the same kind stand in for them, by a share that is counted over the whole season. So a month's constants are weighted with a little knowledge of the rest of that season. It is how it was measured. With the share counted only up to each month, every mean of the first four rows moved by at most 0.0001.
- Other settings were chosen on seasons inside the test: the half-life and the goal weight on 2024/25, the promoted prior on seasons up to 2024/25, and the form of `shot xG` with its floor for long shots on 2024/25 and 2025/26. The first three are the same on both sides of each comparison, so they do not make the gain. The form of `shot xG` is on the xG side only. With the floor at 0 every mean of the first four rows stays within 0.0002. The rest of the form was not tested.

## What was refused

| Idea | Why not |
|---|---|
| Three separate weights, for goals, shots on target and xG | One weight on top of the blend of goals and shots on target is one new setting, and comes within 0.0002 of the near tie |
| `shot xG` for every match, in place of the file's | Hundreds of requests in each run, and the yearly refit of `shot xG` would move prices |
| Filling in last season with `shot xG` | A little more in autumn. From 2027/28 the files should cover both seasons by themselves |
| Scaling xG to goals | No better in the test of issue 8. Goals per xG were 0.97 there, so the level hardly moves |
| xG alone | Worse than the fit without it on the result: +0.0037 (0.0016) on the seasons chosen on |
| Tuning the other settings again instead | No other setting without xG beat 240 days and a goal weight of 0.6 |

## How to run it again

**When:** once the 2026/27 season is over, and again when two seasons of the files have xG. In the repository, from its root, in the virtual environment that Install in `README.md` describes:

```bash
python -m scripts.backtest_xg file 2026 0.2 0.3 0.4 0.5 0.6
```

It prints, for each weight, the change against a weight of 0 on the same matches, how many matches of each league had xG, and the three lines on favourites, as `shots` does. Read those lines too before you set a weight. A league without xG adds matches that cannot change, so the figure looks smaller than it is. The errors are against 0, not between two weights. Do not move the weight for a difference far smaller than them.

**`file 2026` has xG in one season of the fit only,** because the files of 2025/26 have none. Prices should have it in both from August 2027. So take from `file 2026` whether the files' own xG does as well as `shot xG`, and take the weight and its cost on favourites from the lines of `shots` with xG in both seasons, once 2026/27 is added to it as below. Give it the same weights:

```bash
python -m scripts.backtest_xg shots 0.2 0.3 0.4 0.5 0.6
```

Over the seven seasons 0.4 is at or level with the best weight on the result in both cases, so the choice hardly depends on this. On over 2.5, with xG in the present season only, 0.5 is better by 0.0003 (0.0001). With xG in both seasons that is gone.

Once 2027/28 is over, `file 2027` reads 2026/27 as the season before, and both seasons of the fit then have xG.

The long test runs with:

```bash
python -m scripts.backtest_xg shots 0.4
```

With one weight it takes under a minute on ten cores. The first time, it fetches the season files from 2018/19 to 2025/26 into golazo's cache. Its seasons are fixed. To add 2026/27, first fetch its shots again:

```bash
python scripts/fit_shot_xg.py fetch 2026
```

The 743 matches stored for it have no clubs and no score until then, so they get no figure and the weight looks weaker than it is. Then change `SEASONS` and `GROUPS` in the script. Nearly every row priced must have a figure, and the first line `shots` prints gives the count. It stops when a whole season has none, and not when only a part lacks them. The fetch also adds matches, which moves the `shot xG` constants, so finish the refit in `docs/shot-xg.md` before `pytest` passes again.

Its figures do not depend on the constants in `golazo/shotxg.py`, which it fits again for each month. They do move with the form of `shot xG`, with `PENALTY`, and with the half-life, goal weight and promoted prior in `golazo/fit_settings.json`.

### When the weight changes

- `xg_weight` in `golazo/fit_settings.json`.
- `test_the_baseline_says_what_the_fit_uses` in `tests/test_sheet.py`, the only test that fails. At a weight of 0 the two tests on the sheet's list fail as well, `test_the_baseline_ends_with_what_the_rates_hold` and `test_everything_in_the_fit_is_on_the_list_or_left_out_for_a_reason`.
- `README.md`, Baseline check, in two places.
- The main design, `docs/superpowers/specs/2026-12-28-golazo-design.md`, section 11, in two places.
- The answer at the top of this page, and The cost.
- `WEIGHT` and the module docstring in `scripts/backtest_xg.py`.

### Which figures the script prints again

- `shots` prints the first four rows of the first table, the count of matches with a `shot xG`, and both tables on favourites.
- `file 2026` prints the fifth row and the favourites of 2026/27. The file grows, so on a later day it has more matches.
- Goals per xG of 0.97 comes from the test of issue 8. The correlation of 0.91 comes from the refit of `shot xG` on 2026-12-29, in `docs/shot-xg.md`.
- **All other figures on this page were measured once, on 2027-01-01, with scripts that were not kept.** That covers the gap to the closing odds, Hull v Leeds, the seasons and leagues, that last season's xG adds nearly all it adds in August to October, the market, promoted sides, sides ahead of their xG, the stretch, 0.5 against 0.4 on over 2.5, the choice among 63 settings, the two slopes, xG alone, and the two checks under Limits on the share and the floor.

## Where things are

| What | Where |
|---|---|
| The weight | `xg_weight` in `golazo/fit_settings.json` |
| Where the fit mixes it in | `fit` in `golazo/model.py` |
| The back-test, and its tests | `scripts/backtest_xg.py`, `tests/test_backtest_xg.py` |
| The shots it reads | `scripts/shots/`. `docs/shot-xg.md` describes them |
| The design | `docs/superpowers/specs/2027-01-01-xg-in-the-baseline-design.md` |

# Shot xG in a live run

Short design, for the owner's approval. Date: 2026-12-29. Revised the same day after an independent review, and again when the owner had the figure refitted on all five leagues and on past seasons.

## Why

At half-time or in play, the owner wants to tell a level score with chances from a level score without. `live.md` shows shots and shots on target only. The feed has no usable ready-made xG: it gives it for one shooter per team. No free outside source has it live.

The feed does carry where each shot was taken. From that, Python can work out a figure of its own, with no web search.

## What was measured

This section is the first measurement, with a fit on England alone. The fit that is shipped is in The refit, below.

On the 160 Premier League matches of 2026/27 in the season file. The feed's commentary has 4,445 shots for them, of which 34 are penalties, and 18 own goals. Every one of those plays has a position.

Each figure below is counted from the feed, per side and match, and set against the season file's match xG. The miss is the average gap in goals, after the figure is rescaled so that its total equals the season file's.

| Counted from the feed | Correlation | Average miss, goals |
|---|---|---|
| Shot positions | 0.90 | 0.27 |
| Shots | 0.68 | 0.48 |
| Shots on target | 0.61 | 0.57 |

- Each match was valued by a fit that had not seen it.
- Without rescaling, the shot-position figure misses by 0.28. Its total runs 11% below the season file's, because it is fitted to goals scored. It is not rescaled in `live.md`.
- In the other four leagues, over the last 60 matches of each (59 for Spain), the correlation was 0.92 in Spain, 0.92 in Germany, 0.88 in Italy and 0.90 in France. The total ran 15%, 17%, 11% and 16% below the season file's. No shot other than a penalty lacked a position. Penalties were not checked.
- Positions run towards the goal attacked, for both sides and in both halves.
- Nothing from the first half predicted the second half in these matches. The correlations with a side's second-half goals were 0.01 for this figure and 0.07 each for shots, shots on target and goals, each give or take 0.11. 160 matches cannot settle that question.

What has been seen while a match was live is thin: one match from another league, with 14 shots, all in the first half and all with a position.

Not known:

- Whether a position can arrive later than its play.
- How the feed shows a goal that the video referee cancels.
- A second-half shot, a Premier League shot or a penalty in a match still in play.

## The refit

The figure was refitted on the five leagues and on the present season and the two before it, 102,292 shots with a position that were not penalties, with older matches counting for less. `docs/shot-xg.md` has how that form was chosen, what was refused, and how to refit it, which has to be done once a season. The script is `scripts/fit_shot_xg.py`. `golazo` does not use it.

On 2026/27 the refit has a correlation of 0.91 with the season file's xG per side and match, and misses by 0.28 goals. The first fit missed by 0.32 over the same matches. The total runs from 1% below the season file's, in England, to 8% below it, in France.

## Goals

- `live.md` shows, for each side, a `shot xG` figure for each 15-minute band so far, and its total.
- The workers can quote it.
- A reader can never take it for the xG on the sheet.

## Not in this change

- Python does not use the figure in pricing. It can move a price in one way only: an `in-play` proposal that cites it and that the judge accepts, within the caps that exist. That route is open to the shot counts today.
- No test of whether it predicts the rest of a match. That is a later back-test over more matches.
- No figure for the last 15 minutes, and no list of single chances.
- No change to the sheet, `live.json`, `priced.md` or `record.json`.

## What would make this a failure

- A worker or the owner reads the figure as the season file's xG.
- The figure is too low because a shot was left out and nothing said so.
- A band prints `0.00` when its shots are only unknown.

## What the owner sees

In `live.md`, under By period. Each side gains one column, and two lines are added under the table:

```text
| minutes | Fulham shots | Fulham on target | Fulham shot xG | Fulham corners | Arsenal shots | Arsenal on target | Arsenal shot xG | Arsenal corners |
|---|---|---|---|---|---|---|---|---|
| 0-15 | 2 | 1 | 0.11 | 0 | 4 | 2 | 0.62 | 3 |
| 16-30 | 1 | 0 | 0.03 | 1 | 3 | 1 | 0.48 | 1 |
| 31-45+ | 0 | 0 | 0.00 | 0 | 2 | 1 | 0.19 | 2 |

counted from the commentary, which can arrive late, so these counts can run below Totals
shot xG so far: Fulham: 0.14, Arsenal: 1.29
shot xG is golazo's own figure, from where each shot in the commentary was taken and whether it was a header, with a penalty at 0.78. A shot the commentary does not have yet is not in it. It is not the xG in the sheet's Scoring section, which is the season file's, and it has run 1 to 8% below that one, by league
```

The existing line about the commentary stays word for word, because the match-reader's prompt quotes it.

## Rules

The numbers in this section are those of 2026-12-29. `golazo/shotxg.py` is the authority, and a refit does not change them here.

- **Which plays.** The plays the shot count uses, and every penalty, scored or not. An own goal has no value.
- **A penalty** is worth 0.78, with or without a position. That is the usual published rate. Of the 1,297 penalties of the same seasons 77.0% were scored, which is within what chance allows.
- **Any other shot** is worth `1 / (1 + exp(-z))`, with `z = -8.6119 - 0.2195 x metres + 3.2898 x angle + 3.0705 x ln(metres + 1)`. A header adds `1.7725 - 0.2570 x metres - 1.1292 x angle` to `z`. A shot with the foot is worth at least 0.025, which is about the share scored from 30 metres or more.
  - `metres` is the distance from the shot to the centre of the goal, in the frame below.
  - `angle` is the angle, in radians, that the two posts make at the shot, in the same frame.
  - A shot is a header when the play's text has the word `header`.
- **The frame.** The feed gives a position as `x` and `y`, each from 0 to 100: `x` along the pitch towards the goal attacked, and `y` across it. They are read as if the pitch were 105 by 68 metres with a goal 7.32 metres wide. The feed's scale is not even: its penalty spot is at `x` 88.5, which is 12.1 metres in this frame and not 11. So `metres` is a fitted measure and not a true distance. The constants were fitted in this frame and hold only in it.
- **A shot with no value.** A shot that is not a penalty and has no position has no value. A position on the scale of earlier seasons, with `x` and `y` both 1 or less, is no position: nobody shoots from there on today's scale, and a feed that went back to the old one would give every shot a value near zero.
  - A band shows the sum of the values of the side's shots in it.
  - When the side has shots in the band and none has a value, the band shows `N/A`. A band with no shot shows `0.00`.
  - The side's total follows the same rules over all its shots so far.
  - One more line names the side and the number: `shot xG leaves out 1 shot by Fulham that the feed gave no position for`.
- **The total** is the sum before rounding, so it can differ by a few hundredths from the sum of the bands as printed.
- **Where the constants come from.** A logistic fit, by `scripts/fit_shot_xg.py` on `scripts/shots/`. They carry a `# ponytail:` comment with this, the ceiling and the upgrade.
- **Ceiling.** The figure knows nothing of defenders, the goalkeeper or the kind of chance. A direct free kick is valued as a shot in open play from the same spot. The commentary's words `direct free kick` are not used, because the feed writes them only on a miss, so a fit learns from them that a free kick never scores.
- **Upgrade.** Refit once a season (`docs/shot-xg.md`), and back-test whether a half-time figure improves the price of the second half.

Values for the tests, at the feed's own `x` and `y`:

| `x` | `y` | Shot | Value |
|---|---|---|---|
| 88.5 | 50 | Foot. The feed's penalty spot, in open play | 0.193 |
| 88.5 | 50 | Header | 0.031 |
| 94.2 | 50 | Foot. The feed's six-yard line | 0.408 |
| 94.2 | 50 | Header | 0.200 |
| 83.0 | 50 | Foot. The feed's edge of the box | 0.101 |
| 90.0 | 30 | Foot, to one side | 0.069 |
| 90.0 | 70 | Foot, the same distance to the other side | 0.069 |
| 97.0 | 36 | Foot, from a tight angle | 0.070 |

## One correction that comes with it

The shot count in By period leaves out a penalty that is not scored. The feed's team totals count it: a saved penalty is a shot on target, and one that misses or hits the woodwork is a shot. Five of the 160 matches had one. In each, the tool's count for that side was one shot below the feed's team total, and in the three with a saved penalty it was also at least one shot on target below.

The play types are `penalty---saved`, `penalty---missed` and `penalty---hit-woodwork`. The main design lists them as not yet seen in play. They have now been seen in finished matches.

The count is corrected here, because a penalty worth 0.78 in one column and no shot in the next would contradict itself.

## What the workers are told

- **One fact.** Shots, shots on target and shot xG are the same shots, measured three ways. For the same period, or for periods that overlap, they are one fact and one reason. This goes in the advocate's prompt and the judge's, beside the rules they have for it.
- **Not the sheet's xG.** No worker subtracts shot xG from the sheet's xG, compares the two, or sets this match's goals against shot xG as a sign of what comes next. This goes in all four prompts. The judge rejects a proposal whose fact does one of these.
- **`N/A`.** In the shot xG column and in the total it means that the feed gave no position, not that there were no chances. The match-reader and the judge are told so, and neither writes none or zero for it. Both are also told to pass on the line that begins `shot xG leaves out`. The match-reader says how many shots it counts, and the judge says it once, where the read gives that side's figure. The advocate does not argue few chances from such a figure or from `N/A`, and the judge rejects a proposal that does.
- **match-reader.** In Chances by period, quote shot xG beside the counts, with its name, and give the total. `live.md` has no shot xG for the last 15 minutes, and the reader does not work one out.
- **advocate.** An `in-play` proposal may rest on what the shots show, as it may today.
- **judge.** In the read, give each side's total under State now, by its name and with the minute of `live.md`. Not under Headline, where `golazo check` holds every figure to `priced.md`.
- **wildcard.** A `FRAGILE` line still rests on a number of the sheet, and the route's rule does not change.

## Open, for the owner

The review recommended a stricter rule: no proposal rests on shot xG alone, and the judge rejects one that does.

This design does not take it. Shot counts alone can carry an `in-play` proposal today, and the tool's own tests run one on nine shots. A rule that bars one of the three measures and leaves the other two would make no sense.

The consistent stricter rule is wider: no `in-play` proposal rests only on what the shots show, by any of the three measures, and it needs a second fact of another kind, such as a substitution. That would change what the workers may do today. The measurement above gives some reason for it, and cannot settle it.

## Approaches

| Approach | Trade-off | Verdict |
|---|---|---|
| Print the figure as a fact | Small. Python prices nothing from it. A worker can cite it, as it can cite the shot counts | Picked by the owner |
| Print it, and let Python move the price with it | Needs a back-test over about 850 matches first. In 160 matches it predicted nothing | Later, only if the fact proves useful to read |
| Buy live xG | From about EUR 199 a month, and a second source to depend on | No |
| Have a worker search the web in a live run | Slow, and the sites that carry live xG refuse a plain request | No |
| Use the commentary's zone words and not the positions | Coarser, and the positions are there | No |

## Where it is built

On the branch `kevin-claude/recursing-chatelet-51379c`, from `ef7012a`. That commit was the end of `kevin-claude/deferred-items-8aecc5`, which has since been merged to `main`.

`main` had moved on since, and was merged into this branch on 2026-12-29 (`a532dad`).

## Left to the builder

- Where the value function lives, and its name.
- The order of the note lines, and the exact wording of the prompts.
- The tests, in the repo's style: the values in the table above, the band sums from the half-time fixture, a penalty of each type, an own goal, a band whose shots have no position, a band where some have, and the prompts' new sentences.
- The tests that pin By period today and will change: `test_band_counts`, `test_a_scored_penalty_is_a_shot_on_target_and_an_own_goal_is_not`, `test_the_bands_reached_so_far` and `test_a_play_ahead_of_the_clock_is_still_shown`. Several tests build a play from five values in order, so a new field needs a default.
- The lines of the main design and the README that describe `golazo live`, the feed's findings, the workers and the known simplifications.

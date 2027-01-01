# A warning when our price is far from the market's: design

**Date:** 2027-01-01
**Status:** approved by the owner on 2027-01-01, and built the same day. The code and the design of 2026-12-28 are the authority where they differ
**Issue:** kevinkantkode/golazo#11
**Changes:** the design of 2026-12-28, in its sections 2, 3, 6, 9, 15, 17, 20 and 26

## Why

When our price is far from the market's, we are usually the ones who are wrong, and a run says nothing about it. For Hull City v Leeds United on 2026-12-29 the owner found the gap only by looking up the odds.

Issue 11 has the evidence over 12,459 matches. Where the market had a side 12 or more points above the baseline, the baseline gave it 43.2%, the market 58.3%, and 61.9% won.

## Goals

- Every finished `/match` run tells the owner how far our price is from the market's, and warns from 12 points.
- `golazo score` lists the matches with the largest gaps, so that the teams we keep misjudging show up.

## Not in this change

- Moving our price towards the market, or saying why there is a gap.
- A warning sign that needs no odds. It needs its own research, and issue 8 covers the xG side.
- Over 2.5 and both teams to score. Only the result is compared.

## What would make this a failure even if it runs

- A worker sees the odds or the gap, or either is written into a run folder.
- A finished run is lost or held up because the odds could not be read.
- No odds looks the same as no gap.

## What was measured

On 2027-01-01, from ESPN's match summary. The scripts were not kept.

- **The prices outlast kickoff.** Every match looked at had them: upcoming, in play and finished. One match in play, at 3-1 in minute 89, still had its closing price, with the live odds marked `OFF`. Only that one was seen in play.
- **One bookmaker is enough.** Over 22 finished matches, its price for a side differed from football-data's average closing odds by 0.5 points on average and 1.6 at most, with the margin removed.
- **12 points would have flagged one of the four matches recorded so far.** The largest baseline gap on either side was 18.8 for Hull v Leeds, 10.0 for Everton v Manchester City, 7.1 for Fulham v Arsenal and 4.7 for Aston Villa v Liverpool.

## Approaches

| | What happens | Why, or why not |
|---|---|---|
| **A. A command of its own** | `/match` runs `golazo gap` last, after the commit. It writes nothing | **Chosen by the owner.** The odds cannot reach the run folder, and the owner can run it again near kickoff |
| B. Inside `golazo record` | `record` prints the gap as it saves the run | No new command. But `record` works offline and once per run, and would lose both |
| C. Only in `golazo score` | The gaps are listed after the results are in | Too late to warn |

The owner also chose that the run shows the gap by itself. A command that only the owner starts would miss the next Hull v Leeds.

## The design

### `golazo gap RUN_DIR`

It reads the run folder, fetches the odds, prints one line to stdout, and writes no file.

```text
GAP WARNING Leeds United: market 54.0%, baseline 35.2% (18.8 points), adjusted 38.7% (15.3 points)
GAP Liverpool: market 37.5%, baseline 32.8% (4.7 points), adjusted 33.0% (4.5 points)
GAP N/A: ESPN has no usable odds for this match
```

- **Only after the run is recorded.** Without `record.json` it refuses and exits 1. By then the judge has finished.
- **The odds.** The first entry of `pickcenter` with all three prices, in American odds: `homeTeamOdds.moneyLine`, `drawOdds.moneyLine` and `awayTeamOdds.moneyLine`. A positive price `a` is `1 + a/100` in decimal, a negative one `1 + 100/|a|`. A price that is missing, not a number, or between -100 and 100 makes the set unusable. `devig` takes the margin out.
- **Our prices.** The baseline is worked out from the full-match rates and `rho` in `baseline.json`. The adjusted price is the one in `record.json`.
- **The side shown** is the one, home or away, with the largest gap on either of our prices.
- **The warning** comes when that gap is 12.0 points or more, as printed. The constant carries a `# ponytail:` comment: one threshold for every league and every time before kickoff, measured on closing odds. Its upgrade is a threshold measured on prices from hours before.
- **Live runs compare the baseline only.** The line leaves out the adjusted price, because the judge's live rulings answer to the match in play.
- **Exit codes.** 0 for the three lines above. 1 for a feed that cannot be read, with the reason on stderr.

### Which market price it is

The price is the market's at the moment the command runs, or its last one before kickoff once the match has started. What it knows about the line-ups depends on that moment. Our baseline never uses them, so it is the same with or without a team sheet.

| Run | The market's price | So the gap can include |
|---|---|---|
| `pre-expected` | Usually before the team sheets | Nothing about the confirmed line-ups |
| `pre-confirmed` | After the team sheets | The line-ups. The adjusted price may have them too |
| `half-time`, `live-<minute>` | The last one before kickoff, after the team sheets | The line-ups. The baseline does not have them |

### `/match`

- A last step in Finish, after the commit and the push: run `golazo gap <run>`, and give the owner its line word for word with the rest of the result.
- If the command fails, the dispatcher passes on the message. The run stands. This is a second exception to "any other `golazo` command exits with an error: the run ends".
- It runs on `main` too, where the commit is skipped.
- The dispatcher may not pass the line, or anything from it, to a worker. This matters when a live run follows in the same session.

### `golazo score`

A new section, `Largest gaps`, after By state. It needs no new data: each record has our prices, and the season files have the closing odds. Runs already recorded are included.

- One row per match, from its last run opened before kickoff. Live runs are left out, because their recorded prices describe the rest of the match.
- The ten largest gaps, largest first, by the same rule for the side and the size as `golazo gap`. No threshold, so the table is useful while there are few records.
- The columns are the league, the date, the match, the side, the baseline, adjusted and closing chances of that side, the score, and `closer`: `ours` or `market`, whichever gave the actual result the higher chance. `ours` is the adjusted price. Equal chances print `tie`.
- A row whose prices are from before the close says so, as By state does.
- Matches without usable odds are left out. The `No closing odds` section already counts them.

### Keeping the odds from the workers

- `espn.summary` still strips every betting key. One new function in `golazo/data/espn.py` reads the three prices, and a layering test holds that only the `gap` command uses it.
- Nothing is stored in the run folder, so a later run of the same match has nothing to find.
- **What is not enforced:** the judge may run any `golazo` command without asking, so only its instructions stop it from running `gap` on an earlier run. The same is true of `score` today.

### Rules and documents that change

- `CLAUDE.md`, and sections 2, 3, 17 and 26 of the design of 2026-12-28: odds are read by `score`, `backtest` and `gap`. `gap` runs only once the run is recorded. No worker sees any of the three.
- Section 6 of that design: what the feed keeps in play and after the match. Section 9: the command. Section 15: the last step. Section 20: the single threshold.
- `README.md`: the command, the new section of the score report, and the lines that say odds are never read in a run.

## Tests

- The odds: positive and negative prices, an unusable price, a missing block, and a second entry used when the first is incomplete.
- The line: a gap of 12.0 warns and 11.9 does not, the adjusted price alone can trigger it, either side can be the one shown, and a live run has no adjusted price.
- The command refuses an unrecorded run, and leaves the run folder exactly as it was.
- The score table: one row per match from the latest run before kickoff, no live runs, the order, the limit of ten, and who was closer.
- The skill: `gap` comes after `record` and the commit, and its failure does not end the run.

## Left to the builder

The module's layout, the wording of errors, and the exact column order of the score table.

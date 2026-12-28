# golazo

A research run on one football match, from Claude Code. Python fetches the data, prints every number and prices every market, and subagents gather the team news, argue how far the numbers should move, and write the read. It covers the top five European leagues, before kickoff, at half-time or in play.

It gives you a read of the match. It does not advise a bet, and the betting decisions are yours.

## Install

Python 3.11 or later.

```bash
pip install -e ".[dev]"
```

## Run

In a Claude Code session opened in this repository:

```text
/match <home> v <away>
```

Add `--date YYYY-MM-DD` to pick a later meeting of the two teams. You do not say when in the match you are: the state is taken from the fixture. It is `pre-expected` before the team sheets are out, `pre-confirmed` once they are, then `half-time` or `live-<minute>`. A match that is finished or postponed is refused with its status.

A live run does no web search. It uses the notes from the latest earlier run of the same match. With no earlier run, its workers have the sheet and the live files only, so a run before kickoff is worth having.

A run stops to ask you for permission. `.claude/settings.json` allows the `golazo` command and the web tools without asking, and nothing else. In Claude Code's default permission mode:

- The first time each worker writes a file, you are asked. You can approve file edits for the rest of the session at the first prompt. To remove these prompts for good, add the rule `Edit(/runs/**)` to the `allow` list in `.claude/settings.json`. It follows the Claude Code documentation, where `Edit` rules cover every tool that writes files, but it has not been tried here.
- You are asked before the commit and the push at the end.

A finished run is committed on the current branch, its own folder only, and pushed. On `main`, or with no branch checked out, it is left uncommitted.

## Commands

The skill runs these, except `price`, which the judge runs, and `score` and `backtest`, which are yours.

| Command | What it does |
|---|---|
| `golazo open HOME AWAY [--date YYYY-MM-DD]` | Finds the fixture, creates the run folder, writes `match.json` and prints the folder's path |
| `golazo sheet RUN_DIR` | Writes the fact sheet and the baseline. Refused once the run is priced |
| `golazo live RUN_DIR` | Writes the state of a match at half-time or in play, once per run |
| `golazo check RUN_DIR` | Checks the workers' files against their formats, and the score, the minute and the most likely result they repeat against the run's own files. Prints `OK`, or every bad line |
| `golazo price RUN_DIR` | Checks the rulings, applies them and prices every market, once per run. In a live run it fetches the match again, prices the rest of it from that minute and score, and writes a `CHANGED` line for each difference from `live.md` in the score, the players sent off and the substitutions |
| `golazo record RUN_DIR` | Writes `record.json` for a run that has been priced and read |
| `golazo score` | Compares every recorded run with the results and prints a report |
| `golazo backtest LEAGUE SEASON [--half-life DAYS] [--goal-weight W]` | Scores the baseline on a past season against the closing odds. `SEASON` is the year it starts in |

A command that fails prints the reason to stderr and exits 1. A usage error exits 2. A value that cannot be had is `N/A`, never zero.

## The run folder

```text
runs/<league>/<YYYY-MM-DD>-<home>-v-<away>/<HHMMSS>-<state>/
```

The date is the kickoff date and the time is when the run was opened, both in UTC. All runs of one match share the match folder. An older run is never overwritten.

| File | Written by | Read by | First line |
|---|---|---|---|
| `match.json` | `open` | Every command that takes a run folder, and the skill | |
| `sheet.md` | `sheet` | Every worker | `SHEET` |
| `baseline.json` | `sheet` | `live`, `price` | |
| `live.md` | `live` | `match-reader`, advocates, `wildcard`, `judge` | `LIVE` |
| `live.json` | `live` | `price` | |
| `notes-home.md`, `notes-away.md` | `gatherer` | Advocates, `wildcard`, `judge`, and `match-reader` in a later live run | `NOTES` |
| `match-so-far.md` | `match-reader` | Advocates, `wildcard`, `judge` | `SOFAR` |
| `case-home.md`, `case-away.md`, `case-open.md`, `case-tight.md` | `advocate` | `judge`, `price` | `CASE` |
| `wildcard.md` | `wildcard` | `judge`, `price` | `WILDCARD` |
| `rulings.md` | `judge` | `price`, and `judge` in a later live run | |
| `priced.md` | `price` | `judge` | `PRICED` |
| `priced.json` | `price` | `record` | |
| `read.md` | `judge` | You | |
| `record.json` | `record` | `score` | |

A run before kickoff has no `live.md`, `live.json` or `match-so-far.md`.

## Scoring

`golazo score` reads every `record.json` and the season files, and writes nothing. Its figures are log loss, so lower is better. It prints three tables, and a fourth when a run had to be left out of a comparison:

- **By state**: for each state, the log loss of the baseline, of the adjusted numbers and, before kickoff, of the closing odds, for the result, over 2.5 and both teams to score. Adjusted below baseline means the workers' adjustments helped. There are no closing odds for both teams to score.
- **No closing odds**: runs left out of a market's row in the table above because the season file has no usable prices for the match. It is printed only when there are some.
- **Wild card**: runs where the wild card flagged a fragile number against runs where it did not, with how often the most likely result failed and how often the model expected it to.
- **Pending**: recorded matches that are not in a season file yet.

`n` counts runs, not matches, so a match priced more than once can appear more than once in a row. In the Wild card table, read `failed` against `expected` within a row, not `adjusted` across the two rows: the rows mix runs from different stages of a match, and a late live run has a low log loss whether or not it was flagged.

A few dozen records are noise. A season of regular use gives a few hundred, which is enough to see a large effect and not a small one.

## Baseline check

The goal-rate fit uses a half-life of 240 days and a goal weight of 0.6. The pair was chosen on 2024/25, as the lowest average result log loss over the five leagues out of 16 pairs. The prior for promoted teams comes from seasons up to 2024/25. It was computed after the pair was chosen, so the choice was made with an interim prior of 0.85 and 1.15. With the final prior, 0.773 and 1.274, a half-life of 120 days and a goal weight of 0.4 is ahead by 0.0002, so the choice between the two is close to a tie. The table is `golazo backtest` on 2025/26 with 240 days, 0.6 and the final prior.

The figures are log loss, so lower is better. `closing` is the bookmakers' average closing odds with the margin removed. `base_rates` gives every match the league's own shares for that season. `gap` is how much worse the baseline is than the closing odds. The mark is a result gap of at most 5% in every league, and all five are within it.

| League | Market | `closing` | `baseline` | `base_rates` | `gap` |
|---|---|---|---|---|---|
| `eng.1` | result | 1.0118 | 1.0287 | 1.0793 | +1.7% |
| `esp.1` | result | 0.9650 | 0.9802 | 1.0464 | +1.6% |
| `ger.1` | result | 0.9510 | 0.9736 | 1.0704 | +2.4% |
| `ita.1` | result | 0.9784 | 0.9933 | 1.0851 | +1.5% |
| `fra.1` | result | 0.9755 | 0.9977 | 1.0616 | +2.3% |
| `eng.1` | over 2.5 | 0.6836 | 0.6990 | 0.6881 | +2.3% |
| `esp.1` | over 2.5 | 0.6717 | 0.6820 | 0.6931 | +1.5% |
| `ger.1` | over 2.5 | 0.6374 | 0.6562 | 0.6550 | +2.9% |
| `ita.1` | over 2.5 | 0.6996 | 0.7045 | 0.6896 | +0.7% |
| `fra.1` | over 2.5 | 0.6649 | 0.6898 | 0.6918 | +3.7% |

Over 2.5 has no mark. There the baseline is worse than the base rates in `eng.1`, `ger.1` and `ita.1`: on that season it did no better than the league's average, which the base rates know in hindsight.

## Data sources

- **ESPN's site feed**: fixtures, team sheets, events, squads and the table. It is undocumented and can change without notice, so only the modules in `golazo/data/` read it. A missing field is an error that names it. In play, one match was watched, on 2026-12-28, up to minute 48. Its status names were `STATUS_FIRST_HALF` (`STATUS_IN_PROGRESS` in two early captures), `STATUS_HALFTIME` and `STATUS_SECOND_HALF`. `displayClock` was present throughout, frozen at `45'+2'` during the interval, and a `halftime` key event marked the interval. No substitution or red card happened while it was watched, so how the feed shows them in play has not been seen.
- **football-data.co.uk**: season files with results, shots, corners and closing odds. The odds are read only by `score` and `backtest`, never in a run.

Neither needs a key. The `gatherer` finds team news by web search. A request that fails for a reason that can pass, such as a dropped connection, is tried three times.

Responses that can no longer change are kept in `.cache/golazo` under the folder the command runs in, which is not committed. Set the environment variable `GOLAZO_CACHE` to keep them in another folder.

## More

The design, with the model, the pricing, the workers and the known simplifications, is in `docs/superpowers/specs/2026-12-28-golazo-design.md`.

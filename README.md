# golazo

A research run on one football match, from Claude Code. Python fetches the data, prints every number and prices every market, and subagents gather the team news, argue how far the numbers should move, and write the read. It covers the top five European leagues, before kickoff, at half-time or in play.

It gives you a read of the match. It does not advise a bet, and the betting decisions are yours.

## Install

Once per machine, not once per clone or worktree. You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which also finds or downloads a Python 3.11 or later. From the root of this repository:

```bash
mkdir -p ~/.local/bin && cp scripts/golazo ~/.local/bin/golazo
```

Then `golazo --version` should print a version. The first call in a checkout, or after a dependency changes, takes a few seconds and can need the network.

`scripts/golazo` is a small launcher. Each call runs the code of the checkout or git worktree you are in, so an edit or another branch needs no new install. `pip install -e` ties the command to one folder instead: installed from the main checkout, it would run that checkout's code in every worktree, without a warning.

**`command not found: golazo`**: the launcher is not copied yet, or `~/.local/bin` is not on your `PATH`. For the second, add `export PATH="$HOME/.local/bin:$PATH"` to your shell's profile (`~/.zshrc` for zsh) and restart the terminal and Claude Code. If you change `scripts/golazo`, copy it again.

To work on the code you also need `pytest`, `ruff` and `mypy`. Install them in a virtual environment, one for each worktree:

```bash
uv venv && . .venv/bin/activate && uv pip install -e ".[dev]"
```

While that environment is active, `golazo` is that worktree's own copy in every folder, not the launcher. Run `deactivate` before you go to another worktree or start Claude Code.

## Run

In a Claude Code session opened in this repository:

```text
/match <home> v <away>
```

Add `--date YYYY-MM-DD`, in that form only, to pick a later meeting of the two teams. You do not say when in the match you are: the state is taken from the fixture. It is `pre-expected` before the team sheets are out, `pre-confirmed` once they are, then `half-time` or `live-<minute>`. A match that is finished, postponed, delayed or suspended is refused with its status. A delayed or suspended one can be opened after the restart.

A live run does no web search. It uses the notes from the latest earlier run of the same match. With no earlier run, its workers have the sheet and the live files only, so a run before kickoff is worth having. Right after a sending-off or a substitution the feed can contradict itself: `golazo live` and `golazo price` then read it again, for up to 40 seconds, before they end the run.

In a live run `live.md` gives each side a `shot xG` by 15-minute band and in total. It is golazo's own figure, from the shot positions in the feed, and not the season file's xG. `price` works out no price from it. It can move a price only through an `in-play` proposal that cites it and that the judge accepts. It has to be refitted once a season, which `docs/shot-xg.md` describes.

A run stops to ask you for permission only at its end. `.claude/settings.json` allows the `golazo` command, the web tools and writing files under `runs/` without asking, and nothing else. In Claude Code's default permission mode you are asked before the commit and the push. The rule for `runs/` is `Edit(/runs/**)`. It follows the Claude Code documentation, where `Edit` rules cover every tool that writes files, and it has not been through a real run yet.

A hook in `.claude/settings.json` holds each worker's file writes to its own files. Before every Write or Edit it runs `.claude/hooks/write_guard.py`, which refuses a worker's write to anything but the file names that worker writes, in a folder under `runs/` of the folder the session works in. It does not see what a shell command writes: the judge is the one worker with a shell, and there only `golazo` runs without asking.

Sessions that work on the code are not held, but the hook runs for them too. It needs `python3`. When the script or `python3` is missing, every session in this repository is refused its file writes, not only a worker, until that is put right. With `python3` missing that takes Claude Code 2.1.295 or later; an older one lets the write through.

In the Claude desktop app, a session in a git worktree takes its settings, its hooks and its workers' definitions from the main checkout, not from the worktree. A change to any of them holds in such a session only once the main checkout has it. The hook follows the Claude Code documentation and the script has its own tests, but it has not yet been seen to refuse a write in a real session: the one session it was tried in was in a worktree, and no hook ran there.

A finished run is committed on the current branch, its own folder only, and pushed. On `main`, or with no branch checked out, it is left uncommitted.

## Commands

The skill runs these, except `price`, which the judge runs, and `score` and `backtest`, which are yours. The judge runs `check` too, on its own read.

| Command | What it does |
|---|---|
| `golazo open HOME AWAY [--date YYYY-MM-DD]` | Finds the fixture, creates the run folder, writes `match.json` and prints the folder's path. A `note:` line says so when you typed the away side first |
| `golazo sheet RUN_DIR` | Writes the fact sheet and the baseline. Refused once the folder has a file that rests on them: a worker's file, `live.md`, `rulings.md` or `priced.md` |
| `golazo live RUN_DIR` | Writes the state of a match at half-time or in play, once per run |
| `golazo check RUN_DIR` | Checks the workers' files against their formats, and the score, the minute, the substitutions and the most likely result they repeat against the run's own files. In `read.md` it tests the headings, that the prices in the Headline and the branch table are those of `priced.md`, that the lines on the baseline under The wild card are those of `priced.md`, and before kickoff how many figures it has: at most 4 in a paragraph and 60 in all, team news and the schedule not counted. Prints `OK checked` and the files it read, or `OK no worker file in the folder yet, so nothing was checked`, or every bad line |
| `golazo price RUN_DIR` | Checks the rulings, applies them and prices every market, once per run. Under each `FRAGILE` line it prints which of its reasons the baseline allows for. It refuses a run whose `baseline.json` an older golazo wrote without them, and a new run is then needed. A run opened before kickoff and priced after it gets a `PRICED_LATE` line. In a live run it fetches the match again, prices the rest of it from that minute and score, and writes a `CHANGED` line for each difference from `live.md` in the score, the players sent off and the substitutions |
| `golazo record RUN_DIR` | Writes `record.json` for a run that has been priced and read |
| `golazo gap RUN_DIR` | Prints one line: how far a recorded run's price is from the market's, for the side, home or away, where the gap is largest. It is a `GAP WARNING` from 12 points. In a live run only the baseline is compared, with the last price before kickoff. `GAP N/A` means that ESPN has no usable odds for the match. Refused until the run is recorded. It writes nothing, so you can run it again near kickoff, when the prices have settled |
| `golazo score` | Compares every recorded run with the results and prints a report |
| `golazo backtest LEAGUE SEASON [--half-life DAYS] [--goal-weight W] [--xg-weight W]` | Scores the baseline on a past season against the closing odds. `SEASON` is the year it starts in, from 2019 on: the season files before that do not have the odds columns it reads. The last line, `fits=98 rho_at_bound=20 xg_rows=170/170 xg_rows_before=0/380`, has the number of match days fitted, how many of those fits had the low-score correction at the end of its search range, and how many of the matches behind the last fit have xG, in the season itself and in the one before it |

A command that fails prints the reason to stderr, writes no file and exits 1. A usage error, such as a date in another form, exits 2. A value that cannot be had is `N/A`, never zero.

## The run folder

```text
runs/<league>/<YYYY-MM-DD>-<home>-v-<away>/<HHMMSS>-<state>/
```

The date is the kickoff date and the time is when the run was opened, both in UTC. All runs of one match share the match folder. An older run is never overwritten.

| File | Written by | Read by | First line |
|---|---|---|---|
| `match.json` | `open` | Every command that takes a run folder, and the skill | |
| `sheet.md` | `sheet` | Every worker | `SHEET` |
| `baseline.json` | `sheet` | `live`, `check`, `price`, `gap` | |
| `live.md` | `live` | `match-reader`, advocates, `wildcard`, `judge` | `LIVE` |
| `live.json` | `live` | `check`, `price` | |
| `notes-home.md`, `notes-away.md` | `gatherer` | `check`, advocates, `wildcard`, `judge`, and `match-reader` in a later live run | `NOTES` |
| `match-so-far.md` | `match-reader` | `check`, advocates, `wildcard`, `judge` | `SOFAR` |
| `case-home.md`, `case-away.md`, `case-open.md`, `case-tight.md` | `advocate` | `check`, `judge`, `price` | `CASE` |
| `wildcard.md` | `wildcard` | `check`, `judge`, `price` | `WILDCARD` |
| `rulings.md` | `judge` | `price`, and `judge` in a later live run | |
| `priced.md` | `price` | `judge`, `check`, and the skill for its first lines | `PRICED` |
| `priced.json` | `price` | `record` | |
| `read.md` | `judge` | `check`, and you | |
| `record.json` | `record` | `gap`, `score` | |

A run before kickoff has no `live.md`, `live.json` or `match-so-far.md`.

`golazo check` refuses all seven committed runs, which are kept as they were. Their `FRAGILE` lines have no field for the reasons, so each one is refused, and that is all it refuses in the two runs of Everton v Manchester City and the two of Hull City v Leeds United. The other three runs were made before `check` read `read.md`. It also refuses the read of `runs/eng.1/2026-12-30-aston-villa-v-liverpool/071740-pre-expected` for its figures, and the reads of the two runs of Fulham v Arsenal for their headings. The first of those two, `runs/eng.1/2026-12-30-fulham-v-arsenal/060211-pre-expected`, is also from before `check` tested the source of a proposal: two lines of its `case-tight.md` cite `sheet: Arsenal`.

## Scoring

`golazo score` reads every `record.json` and the season files, and writes nothing. Its figures are log loss, so lower is better, except in Largest gaps. It prints four tables, and a fifth when a run had to be left out of a comparison:

- **By state**: for each state, the log loss of the baseline, of the adjusted numbers and, before kickoff, of the closing odds, for the result, over 2.5 and both teams to score. Adjusted below baseline means the workers' adjustments helped. There are no closing odds for both teams to score. `(earlier prices for 1 of 2)` after the last figure means that the season file had no closing prices for that many of the runs, and that average prices from before the close stand in for them.
- **No closing odds**: runs left out of a market's row in the table above because the season file has no usable prices for the match. It is printed only when there are some.
- **Largest gaps**: the ten matches where our price was furthest from the closing odds, largest first. Each match has one row, from its last run before kickoff, for the side where the gap was largest: the chance of that side winning in the baseline, in the adjusted numbers and in the closing odds, in percent. `closer` says who gave the actual result the higher chance, `ours` (the adjusted numbers) or `market`. `(earlier prices)` after it means that the season file had no closing prices for the match.
- **Wild card**: runs where the wild card flagged a fragile number against runs where it did not, with how often the most likely result failed and how often the model expected it to.
- **Pending**: recorded matches that are not in a season file yet, with the days since kickoff (`N/A` before it). A match moved by more than a day after its run is not recognised in the season file and stays here.

Outside Largest gaps, `n` counts runs, not matches, so a match priced more than once can appear more than once in a row. In the Wild card table, read `failed` against `expected` within a row, not `adjusted` across the two rows: the rows mix runs from different stages of a match, and a late live run has a low log loss whether or not it was flagged.

A few dozen records are noise. A season of regular use gives a few hundred, which is enough to see a large effect and not a small one.

## Baseline check

The goal-rate fit uses a half-life of 240 days and a goal weight of 0.6. The pair was chosen on 2024/25, as the lowest average result log loss over the five leagues out of 16 pairs. The prior for promoted teams comes from seasons up to 2024/25. It was computed after the pair was chosen, so the choice was made with an interim prior of 0.85 and 1.15. With the final prior, 0.773 and 1.274, a half-life of 120 days and a goal weight of 0.4 is ahead by 0.0002, so the choice between the two is close to a tie. A new tuning should compute the prior first, with `model.promoted_prior`, and write it into `golazo/fit_settings.json` before it compares the pairs. The table is `golazo backtest` on 2025/26 with 240 days, 0.6 and the final prior.

xG has 0.4 of the weight in a match whose season file has it, which the files do from 2026/27 on. The weight was chosen and judged on golazo's own `shot xG` over seven seasons, as `docs/baseline-xg.md` describes. The table below is on 2025/26, whose files have no xG, so its figures are the same at any xG weight.

The figures are log loss, so lower is better. `closing` is the bookmakers' average closing odds with the margin removed. When some matches had only prices from before the close, `golazo backtest` prints how many after that figure. `base_rates` gives every match the league's own shares for that season. `gap` is how much worse the baseline is than the closing odds. The mark is a result gap of at most 5% in every league, and all five are within it.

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

Without xG, the baseline is behind the closing odds because it knows less, not because it leans. Over 12,459 matches from 2019/20 to 2025/26, the favourites that the baseline itself puts at 60% or more won 70.9% of the time, against the 68.8% it gave them. Only the band from 60 to 70% is low, by 3.5 points, and no setting corrects it. Who starts explains about 7% of the gap, and only once a team sheet is out. The figures are in the design, section 11, under The gap to the market. With xG, the sides it puts at 60% or more won 72.5% against the 68.5% it gave them, on `shot xG` over the same seven seasons, so it now leans about 4 points low on favourites. That is with xG in the present season only. Once both seasons have it, from August 2027, it is about 4.6. `docs/baseline-xg.md` has the figures.

## Data sources

- **ESPN's site feed**: fixtures, team sheets, events, squads and the table. It is undocumented and can change without notice, so only the modules in `golazo/data/` read it. A missing field is an error that names it, except a position. A player's position is then unknown, and a shot that is not a penalty then has no value in `shot xG`. In play, one match was watched, on 2026-12-28, up to minute 48. Its status names were `STATUS_FIRST_HALF` (`STATUS_IN_PROGRESS` in two early captures), `STATUS_HALFTIME` and `STATUS_SECOND_HALF`. `displayClock` was present throughout, frozen at `45'+2'` during the interval, and a `halftime` key event marked the interval. No substitution or red card happened while it was watched, so how the feed shows them in play has not been seen. A match also carries one bookmaker's odds. Only `gap` reads them, after the read is written.
- **football-data.co.uk**: season files with results, shots, corners and closing odds. The odds are read only by `score` and `backtest`, never in a run. The tool turns to the new season on 1 July, and until football-data publishes that season's file `sheet` stops and says so. After promotions a run stops with `season file team '<name>' has no mapping`, because the new clubs are not in `golazo/names/`. Then run `python scripts/build_names.py LEAGUE` from the repository once for each league, and compare the result with git before you keep it, because the script overwrites the aliases written by hand.

Neither needs a key. The `gatherer` finds team news by web search. A request that fails for a reason that can pass, such as a dropped connection, is tried three times.

Responses that can no longer change are kept as fetched, betting odds included, in `.cache/golazo` under the folder the command runs in, which is not committed. No worker is given that path. Set the environment variable `GOLAZO_CACHE` to keep them in another folder.

## More

The design, with the model, the pricing, the workers and the known simplifications, is in `docs/superpowers/specs/2026-12-28-golazo-design.md`.

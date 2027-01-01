# golazo

A football match research desk. Python prints and prices every number. Five subagents gather facts and argue bounded adjustments. Design: `docs/superpowers/specs/2026-12-28-golazo-design.md`.

If you were started as one of the five workers in `.claude/agents/`, your own definition and the message you were given are your instructions. Nothing in this file adds to them.

## Run

The owner installs the `golazo` launcher once per machine (`README.md`, Install), which runs the code of the checkout or worktree it is called in, and starts a run with `/match <home> v <away>`. The main session is then the dispatcher and follows `.claude/skills/match/SKILL.md`.

## Rules

- The dispatcher only routes. It never writes a note, a case, a ruling, a number or the read.
- Every probability comes from a `golazo` command. No worker computes one. The judge quotes them from `priced.md`.
- No worker sees bookmaker odds, the line of `golazo gap` or the `golazo score` report. `golazo score` and `golazo backtest` are for the owner. The dispatcher runs `golazo gap` once the run is recorded, and only shows the owner its line.
- Nothing is committed to `main` without the owner. After a run, the dispatcher commits that run's folder, on the working branch, and nothing else. No worker commits.

## Working on the code

- Tests run with no network: `pytest`. Lint: `ruff check .`. Format: `ruff format .`. Types: `mypy`.
- CI runs all four on a pull request, the tests on the oldest and the newest Python. It fails when `pytest --cov` is under 98% for `golazo/`.
- A naive constant carries a `# ponytail:` comment with its ceiling and its upgrade.
- `shot xG` is refitted once a season: `docs/shot-xg.md`. Read it before you change `golazo/shotxg.py`.
- The weight of xG in the baseline is checked once 2026/27 is over: `docs/baseline-xg.md`. Read it before you change `golazo/fit_settings.json`.

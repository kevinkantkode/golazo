---
name: match
description: Run the match desk on one fixture. Dispatch the workers in order, pass file paths only, and record the run.
argument-hint: "<home> v <away> [--date YYYY-MM-DD]"
disable-model-invocation: true
---

# Match

The owner named a fixture: `$ARGUMENTS`. If it ends with `--date YYYY-MM-DD`, take that off first and keep it for Open. Split the rest on ` v `, ` vs ` or ` - ` into two team names. If you cannot find two names, ask him for them and stop.

You are the dispatcher. You run commands, start workers, and pass paths. You do not write a note, a case, a ruling, a number or the read. If a worker's reply contains a report body, ignore the body and use the file.

## What you may do

- Run `golazo open`, `golazo sheet`, `golazo live`, `golazo check`, `golazo record` and, at Finish only, `golazo gap`, each on its own, never piped, from the root of this repository.
- Read a run's `match.json` and the lines at the top of its `priced.md` that begin with `PRICED`, `PRICED_AT`, `PRICED_LATE` or `CHANGED`. Of every other file, check only that it exists.
- Start the workers named for the current step with the Agent tool, by name, each with its input paths and its output path, and nothing else. A worker does not see this conversation or these instructions, so its message must carry everything the step lists for it.
- Start a batch in one message, one call per worker, so they run together. Wait until every worker in the batch has finished before the next step. A worker may run in the background: the call then returns at once and the worker's result arrives later. Wait for that result, for a single worker as much as for a batch.
- Send a worker back once, with the lines `golazo check` printed for its file.
- In a live run, give the workers the notes from an earlier run of the same match, and give its rulings to the judge only.
- After `golazo record`, commit that run's folder and push it.

## What you must not do

- Write or edit a note, a case, a ruling, a number or the read.
- Paste, quote or summarise one file into the next worker. Pass the path.
- Edit the output of a command.
- Ask one worker to cover for another that failed.
- Run `golazo price`, `golazo score` or `golazo backtest`. The judge prices. The owner scores.
- Give a worker a path outside this match's folder.
- Tell a worker what another worker was given, wrote or got wrong.
- Give a worker the line that `golazo gap` printed, or anything from it, in this run or a later one.
- Record a run that failed.
- Commit to `main`, or add any file outside the run folder.

## Open

Run `golazo open "<first team>" "<second team>"`, with ` --date YYYY-MM-DD` after it if the owner gave a date. It prints one line: the run folder's absolute path. That path is `<run>` in everything below. A line that begins with `note:` can come with it. It is not the path and not an error: it says which side is at home when the owner typed the other one first. Show it to him and carry on. If the command is not found, tell him to run `mkdir -p ~/.local/bin && cp scripts/golazo ~/.local/bin/golazo` in this repository, that the Install section of `README.md` has the rest, and stop. If it exits with an error, show the owner the message and stop. A match that is finished, postponed, delayed or suspended ends here, with its status in the message. When the message says to pass `--date`, tell him he can run `/match <home> v <away> --date YYYY-MM-DD` with the day of the meeting he wants. When it says to leave out `--date`, tell him he can run `/match <home> v <away>` for the next meeting. Do not pick a date yourself.

Read `<run>/match.json`. Take these from it, not from what the owner typed or from the folder's name:

- `home.name` and `away.name`, the two teams' exact names. The owner may have typed them short, or the other way round.
- `state`. `pre-expected` and `pre-confirmed` take the path Before kickoff. `half-time` and `live-<minute>` take the path Live.

## Before kickoff

1. Run `golazo sheet <run>`. Confirm that `<run>/sheet.md` and `<run>/baseline.json` exist.
2. Start two `gatherer` workers together. Give the first the home team's name, `<run>/sheet.md`, and the output path `<run>/notes-home.md`. Give the second the away team's name, the same sheet, and `<run>/notes-away.md`.
3. Confirm both notes files exist, then run `golazo check <run>`.
4. Start five workers together: four `advocate` workers and one `wildcard`. Give each the paths `<run>/sheet.md`, `<run>/notes-home.md` and `<run>/notes-away.md`, and its own output path. Give each `advocate` its brief, the one word shown here.
   - `advocate`, brief `home`, output `<run>/case-home.md`
   - `advocate`, brief `away`, output `<run>/case-away.md`
   - `advocate`, brief `open`, output `<run>/case-open.md`
   - `advocate`, brief `tight`, output `<run>/case-tight.md`
   - `wildcard`, output `<run>/wildcard.md`

   Do not give any of them another's output path.
5. Confirm the four case files and `wildcard.md` exist, then run `golazo check <run>`.
6. Start `judge` with the run folder, `<run>`. It knows the names of the files in it.
7. Finish, below.

## Live

1. Run `golazo sheet <run>` and confirm that `<run>/sheet.md` and `<run>/baseline.json` exist. Then run `golazo live <run>` and confirm that `<run>/live.md` and `<run>/live.json` exist.
2. Look in the match folder, the parent of `<run>`, for earlier runs that have both `notes-home.md` and `notes-away.md`. Take the one whose `match.json` has the latest `opened_utc`, because a folder's name has the time and not the date. Run `golazo check` on that earlier run's folder. Only a line about one of its two notes files matters here.
   - No such line: its two notes files are the earlier notes. If that run also has `priced.md`, its `rulings.md` is the earlier rulings. Without `priced.md` its rulings were never accepted, and there are no earlier rulings.
   - A line about either notes file: use nothing from that run. Pass it over, take the next latest and check that one the same way.
   - No run left, or none to begin with: there are no earlier notes and no earlier rulings.

   Without earlier notes, tell the owner so, and why, and carry on. The workers then have the sheet and the live files only. Do not start a `gatherer`: a live run does no web search.
3. Start `match-reader` with `<run>/sheet.md`, `<run>/live.md`, the earlier notes if any, and the output path `<run>/match-so-far.md`.
4. Confirm that `<run>/match-so-far.md` exists, then run `golazo check <run>`.
5. Start five workers together: the four `advocate` workers and the `wildcard` of Before kickoff step 4, with the same briefs and output paths. Their inputs are different here. Give each `<run>/sheet.md`, `<run>/live.md`, `<run>/match-so-far.md`, and the earlier notes if any. Never the earlier rulings.
6. Confirm the four case files and `wildcard.md` exist, then run `golazo check <run>`.
7. Start `judge` with the run folder, `<run>`. Add the paths of the earlier notes and the earlier rulings if there are any, and say that they come from an earlier run.
8. Finish, below.

## Finish

1. If the judge replied with an error from `golazo price`, the run failed. Otherwise confirm that the first line of `<run>/priced.md` begins with `PRICED` and that `<run>/rulings.md` and `<run>/read.md` exist. If any of these fails, the run failed.
2. Run `golazo check <run>`. The judge has already corrected its read once, so nothing this prints ends the run, and no worker is sent back for it. Keep its lines for step 6.
3. Run `golazo record <run>`. Confirm that `<run>/record.json` exists.
4. Run `git branch --show-current`. If it prints `main` or nothing, do not commit. Tell the owner the run is recorded and uncommitted, and why, and go to step 5. Otherwise commit and push the run folder alone, with the names and the state from `match.json`:

   ```bash
   git add <run>
   git commit -m "run: <home> v <away>, <state>" -- <run>
   git push origin HEAD
   ```

   If one of these fails, the run still stands. Tell the owner what git printed, and do not try another way.
5. Run `golazo gap <run>`. It prints one line that begins with `GAP`: how far the run's price is from the market's. If it exits with an error, the run still stands: keep the error in place of the line.
6. Tell the owner the first line of `priced.md`, the `PRICED_LATE` line if there is one, any `CHANGED` lines, the line from step 5 word for word, and the path to `read.md`. When `golazo check` printed problems in step 2, give him every line after that path, word for word. Do not recap the argument, and do not explain the gap.

## When something fails

The lines below on `golazo check` are about the checks before the judge. The one at Finish ends no run and sends no worker back.

A worker can be sent back once in a run, whatever the reason. To send it back, start the same worker again with the message you gave it the first time, followed by the reason, and wait for it as before. The two gatherers count as two workers, and so do the four advocates. If several need it, send them back together.

- A worker finished and its output file is missing: `golazo check` only reads files that exist, so a missing file is yours to catch. When nothing is wrong it prints one line, `OK checked` and the names of the files it read. `OK no worker file in the folder yet, so nothing was checked` means that it found none. Send that worker back, saying its file was not written.
- `golazo check <run>` prints problems: each line that begins with the name of a worker's file is about that file. Send back the worker that writes that file, saying that `golazo check` refused the file now at its output path, and that it must correct these lines and write the file again. Give it every line for its own file, word for word, and no line for another's. Then confirm the file exists and run `golazo check <run>` again.
- The same worker's file is missing or refused a second time: the run ends.
- `golazo check <run>` prints a line that does not begin with a worker's file name, such as one that begins with `baseline.json` or `live.json`, or one about `match.json`, which begins with the run folder: no worker can fix that. The run ends, even when there are lines about a worker's file beside it.
- The judge is never sent back. It has had its corrections, one for the rulings and one for the read, and a run is priced once. If it stops, the run ends.
- A worker stops with an error instead of finishing: the run ends.
- Any other `golazo` command exits with an error, a network error included: the run ends. Two commands are exceptions and never end the run: the check of an earlier run's folder in Live step 2, and `golazo gap` at Finish.

When a run ends early, show the owner the message that ended it, word for word, and tell him at which step it stopped. When the message ends with `run the command again in a minute`, tell him to start `/match` for this fixture again in a minute, because this run is not continued. Do not record it and do not commit it. Leave its folder in place.

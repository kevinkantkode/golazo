import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from golazo import formats, live, sheet
from golazo.data.espn import TRY_AGAIN
from golazo.errors import GolazoError
from golazo.formats import (
    CASE_FILES,
    CHANGE_LABELS,
    FRAGILE_SECTIONS,
    KIND_CAPS,
    LIVE_SOURCES,
    NET_CAPS,
    SOURCES,
)
from golazo.teamstats import MIN_CORNER_MATCHES

ROOT = Path(__file__).parent.parent
AGENTS = ROOT / ".claude" / "agents"
EXPECTED = {
    "gatherer": ("Read, Write, WebSearch, WebFetch", "sonnet", "medium"),
    "match-reader": ("Read, Write", "sonnet", "medium"),
    "advocate": ("Read, Write", "sonnet", "medium"),
    "wildcard": ("Read, Write", "sonnet", "medium"),
    "judge": ("Read, Write, Edit, Bash", "opus", "high"),
}
GUARD = ROOT / ".claude" / "hooks" / "write_guard.py"
# CI also runs these tests with a 3.9 here, the oldest python3 that the hook may find.
GUARD_PYTHON = os.environ.get("GUARD_PYTHON", sys.executable)
RUN = ROOT / "runs" / "eng.1" / "2026-12-30-fulham-v-arsenal" / "064142-pre-expected"
# The files each worker writes. The skill gives a worker its output path, and the guard knows only the names.
WRITES = {
    "gatherer": ("notes-home.md", "notes-away.md"),
    "match-reader": ("match-so-far.md",),
    "advocate": tuple(CASE_FILES.values()),
    "wildcard": ("wildcard.md",),
    "judge": ("rulings.md", "read.md"),
}


def frontmatter(name):
    text = (AGENTS / f"{name}.md").read_text()
    assert text.startswith("---\n")
    head, body = text[4:].split("\n---\n", 1)
    return dict(line.split(": ", 1) for line in head.splitlines()), body


@pytest.mark.parametrize("name", EXPECTED)
def test_frontmatter(name):
    fields, body = frontmatter(name)
    tools, model, effort = EXPECTED[name]
    assert fields["name"] == name
    assert (fields["tools"], fields["model"], fields["effort"]) == (tools, model, effort)
    assert len(fields["description"]) > 40 and len(body) > 800


def test_only_the_judge_can_run_a_command_and_nobody_can_start_a_worker():
    for name in EXPECTED:
        tools = frontmatter(name)[0]["tools"].split(", ")
        assert ("Bash" in tools) == (name == "judge")
        assert "Agent" not in tools and "Task" not in tools


def test_only_the_gatherer_can_search():
    for name in EXPECTED:
        assert ("WebSearch" in frontmatter(name)[0]["tools"]) == (name == "gatherer")


def test_the_four_writers_are_matched():
    advocate, wildcard = frontmatter("advocate")[0], frontmatter("wildcard")[0]
    assert (advocate["model"], advocate["effort"]) == (wildcard["model"], wildcard["effort"])


def test_the_prompts_carry_the_values_the_parsers_use():
    body = {name: frontmatter(name)[1] for name in EXPECTED}
    kinds = re.findall(r"^\| `([\w-]+)` \| (\d+) \|", body["advocate"], re.MULTILINE)
    assert {kind: float(cap) for kind, cap in kinds} == KIND_CAPS
    assert ", ".join(f"`{kind}` {cap:g}" for kind, cap in KIND_CAPS.items()) + "." in body["judge"]
    home, away, tempo = (f"{NET_CAPS[target]:g} percent" for target in ("home_rate", "away_rate", "tempo"))
    assert home == away
    assert f"on `home_rate` or `away_rate` may not exceed {home}, and on `tempo` {tempo}." in body["judge"]
    assert tuple(re.findall(r"^\| `([\w-]+)` \|", body["match-reader"], re.MULTILINE)) == CHANGE_LABELS
    assert f"is one of: {', '.join(FRAGILE_SECTIONS)}." in body["wildcard"]


def test_the_advocate_is_told_the_sources_check_accepts():
    advocate, judge = frontmatter("advocate")[1], frontmatter("judge")[1]
    [bullet] = re.findall(r"^- `<source>` is (.+)$", advocate, re.MULTILINE)
    sections = [source.removeprefix("sheet: ") for source in SOURCES if source.startswith("sheet: ")]
    assert f"is one of: {', '.join(sections)}." in bullet
    before, in_play = (re.findall(r"`([\w-]+\.md)`", part) for part in bullet.split("in a live run"))
    assert before == [source for source in SOURCES if not source.startswith("sheet: ")]
    assert before + in_play == [source for source in LIVE_SOURCES if not source.startswith("sheet: ")]
    # Both sides of the rule on a second file have to read the same, or the judge rejects a good fact.
    [shared] = re.findall(r"^- (A proposal's source is .+)$", advocate, re.MULTILINE)
    assert shared in judge


def test_the_gatherer_is_told_which_topics_check_requires():
    [sentence] = re.findall(r"[^.]*\brefuses\b[^.]*\.", frontmatter("gatherer")[1])
    assert tuple(re.findall(r"`([a-z-]+)`", sentence)) == formats.NOTE_TOPICS
    assert "`FACT` or `QUIET` line" in sentence


def test_the_workers_are_told_what_check_holds_their_lines_to():
    gatherer, reader, wildcard, judge = (
        frontmatter(name)[1] for name in ("gatherer", "match-reader", "wildcard", "judge")
    )
    rise, fall, either = formats.DIRECTIONS
    assert (
        f"The field must end with one of these three: `{rise}`, `{fall}` or `{either}`."
        " `golazo check` refuses any other ending."
    ) in wildcard
    # A flag with no direction does not reach the judge any more.
    assert "gives no direction" not in judge
    assert "A fact whose statement begins with the opponent's name does not count for this" in gatherer
    assert "begin the statement with the opponent's name" in gatherer
    # check knows the opponent only by the name in match.json, which the sheet's heading repeats.
    assert (
        "Give that name exactly as the sheet has it in the opponent's own `##` heading, and do not shorten it"
        in gatherer
    )
    form = "FRAGILE <sheet section> | <the number>, <which way it is likely to move> | <reasons> | <why it is thin>"
    assert form in wildcard
    # The match-reader quotes the lines that live.py prints under this heading, and check compares the two.
    assert f"one `CHANGE` line for each line under `{live.SUBSTITUTIONS}` in `live.md`" in reader
    assert "`golazo check` holds the copy to `live.md` letter by letter" in reader
    # With no substitution live.md prints this word under the heading, and it is no line to quote.
    assert "When it says `none`, write no `CHANGE` line." in reader
    assert "CHANGE <the substitution's line in live.md, word for word> | <label> | <one sentence>" in reader


def test_a_doubt_is_settled_by_the_same_rule_before_and_after_the_team_sheet():
    # One condition, said from both ends. Before the team sheet a player is back when no note of the same
    # day or later says otherwise, so after it only a later fact clears a non-starter. Facts carry a date
    # and no time: a doubt and an all-clear of one day stay a doubt, and a doubt who does not start is out.
    judge = frontmatter("judge")[1]
    assert "or doubtful for it, and no later `confirmed` fact says that he is available." in judge
    assert "and no note of the same day or later says otherwise, he is back, and neither out nor a doubt." in judge


def test_the_advocate_is_told_that_every_case_needs_a_kill_line(tmp_path):
    advocate = frontmatter("advocate")[1]
    assert "`golazo check` refuses a case with no `KILL` line, or with two." in advocate
    [form] = re.findall(r"^KILL \| .+$", advocate, re.MULTILINE)
    for kills, refused in (("", True), (f"{form}\n", False), (f"{form}\n{form}\n", True)):
        path = tmp_path / "case-home.md"
        path.write_text(f"CASE home 1\nPROPOSE NONE\n\nThe case is thin.\n\n{kills}")
        errors: list[GolazoError] = []
        formats._read_case(path, errors)
        assert bool(errors) == refused, kills


def test_the_read_comes_in_the_order_the_owner_needs_it():
    step = frontmatter("judge")[1].split("\n## Step 3: Write the read\n")[1]
    assert re.findall(r"^\d\. \*\*(.+?)\.\*\*", step, re.MULTILINE) == [
        "Title",
        "State now",
        "Headline",
        "How it plays out",
        "The match",
        "Scorers and corners",
        "The wild card",
        "What would change this read",
        "What the numbers do with that",
    ]
    assert "**The match** is the longest section of the read." in step
    assert (
        "one sentence for each ruling you applied, one for the rejections together,"
        " one for the players who are not in the numbers, at most one for a figure no case used, and nothing else."
    ) in step
    assert "When `priced.md` has no Corners section, say that neither side is flagged for corners." in step


def test_the_judge_is_told_what_check_holds_the_read_to():
    step = frontmatter("judge")[1].split("\n## Step 3: Write the read\n")[1].split("\n## Step 4: Check the read\n")[0]
    assert f"{', '.join(f'`## {name}`' for name in formats.READ_SECTIONS)}. In a live run" in step
    assert f"In a live run `## {formats.LIVE_SECTION}` comes before `## {formats.READ_SECTIONS[0]}`." in step
    *topics, last = (f"`### {name}`" for name in formats.MATCH_TOPICS)
    assert f"{', '.join(topics)} and {last}. Leave the last one out" in step
    assert f"two or three, and never more than {formats.COUNT_WORDS[formats.PARAGRAPH_FIGURES]}." in step
    first, second, third = formats.COUNTED_TOPICS
    assert f"{first}, {second} and {third} have at most {formats.READ_FIGURES} figures between them." in step
    # What check does with a list and with a heading of the judge's own, or a read by the rules is refused.
    assert "A paragraph is the lines between two blank lines, its bullets included." in step
    assert (
        "Leave the last one out when you have nothing to write under it. Begin no other line there with `### `." in step
    )
    # The form it is told to write a record in is the one that counts as one figure.
    [record] = re.findall(r"a record written as `(.+?)`", step)
    assert formats.figures(record) == [record]


def test_the_judge_checks_its_read_and_corrects_it_once():
    body = frontmatter("judge")[1]
    check = body.split("\n## Step 4: Check the read\n")[1]
    assert "You work in four steps" in body and "\ngolazo check <run folder>\n" in check
    assert "That is your one correction" in check and "Do not touch `rulings.md`" in check
    assert "whatever the second run prints, change nothing more, and reply as below." in check
    # A correction is new prose, and not every line of check's is about too many figures.
    assert "The rules of Step 3 hold for every sentence you change" in check
    assert "Replace a wrong price with the one in `priced.md`." in check
    assert "You run no command but `golazo price` and `golazo check`." in check


def test_the_judge_names_the_sheet_lines_as_the_sheet_prints_them():
    judge = frontmatter("judge")[1]
    sheet = (ROOT / "golazo" / "sheet.py").read_text()
    for label in (
        "league runs",
        "last eleven",
        "eleven before that",
        "changes between them",
        "roster goals",
        "on the roster with no minutes in the window",
        "league rank",
        "sent off",
        "opponent sent off",
        "still to be played before this match",
    ):
        assert f"`{label}`" in judge and f'"{label}' in sheet, label
    # The advocates and the wild card are sent to two of them, and the gatherer to a column.
    for name in ("advocate", "wildcard"):
        body = frontmatter(name)[1]
        assert "`league rank`" in body and "the `sent off` or the `opponent sent off` line in Game state" in body
    assert "`season goals` column" in frontmatter("gatherer")[1] and '"season goals",' in sheet


def test_the_workers_know_what_the_sheet_prints_when_it_cannot_tell():
    advocate, wildcard, judge = (frontmatter(name)[1] for name in ("advocate", "wildcard", "judge"))
    sheet = (ROOT / "golazo" / "sheet.py").read_text()
    unknown = "not available (no line-up in the window)"
    assert f'return "{unknown}"' in sheet and 'f"MISSING {shares(' in sheet and 'f"NEW {shares(' in sheet
    for worker in (advocate, judge):
        assert f"`{unknown}`" in worker and "Players table has no rows" in worker
    assert "matches have a line-up)" in sheet and "`(8 of its 10 matches have a line-up)`" in judge
    assert "league matches with corner figures)" in sheet and 'f"flag: {flag}"' in sheet
    assert f"`flag: N/A (fewer than {MIN_CORNER_MATCHES} league matches with corner figures)`" in judge
    # A card on the bench is on the sent off lines too.
    assert "the feed does not say whether a carded player was on the pitch" in sheet
    for worker in (advocate, wildcard, judge):
        assert "was a man short" in worker
    assert 'f"{team.venue} only"' in sheet and "`home only`" in advocate and "`away only`" in advocate


def test_the_workers_name_the_live_labels_as_the_code_prints_them():
    reader, wildcard, judge = (frontmatter(name)[1] for name in ("match-reader", "wildcard", "judge"))
    live_source, price_source = ((ROOT / "golazo" / f"{name}.py").read_text() for name in ("live", "price"))
    for worker, heading in ((reader, "Last 15 minutes"), (wildcard, "Baseline from here")):
        assert f"`{heading}`" in worker and f'"{heading}": ' in live_source, heading
    for printed in (live.NO_COMMENTARY, live.UNKNOWN):
        assert f"`{printed}`" in reader, printed
    assert f"`{live.LATE_COMMENTARY}`" in reader
    assert f"`{live.GOALS_LEFT}`" in judge
    for name in ("match-reader", "advocate", "wildcard", "judge"):
        assert f"`{live.ADDED_TIME}`" in frontmatter(name)[1], name
        assert f"`{live.FIRST_HALF_ADDED_TIME}`" in frontmatter(name)[1], name
    # One quantity, one name: the workers read it in live.md and the judge in priced.md.
    assert 'f"{GOALS_LEFT}: home ' in live_source and "_rates(match, GOALS_LEFT, " in price_source
    for heading in ("Rates", "Next goal", "Corners", "Branches"):
        assert f"{heading} section" in judge and f'"{heading}": ' in price_source, heading
    for start, printed in (("PRICED_AT", "{"), ("PRICED_LATE", "the kickoff time, {"), ("CHANGED", "{")):
        assert f"`{start}` line" in judge and f'f"{start} {printed}' in price_source, start
    for change in ("no longer sent off", "substitution no longer listed"):
        assert f"`CHANGED {change}: <team> " in judge and f'f"{change}: {{' in live_source, change
    assert (
        "`CHANGED score <home>-<away> to <home>-<away>`" in judge
        and 'f"score {old[0]}-{old[1]} to {new[0]}-{new[1]}"' in live_source
    )


def test_the_workers_are_told_what_shot_xg_is_and_what_it_is_not():
    prompts = {name: frontmatter(name)[1] for name in ("match-reader", "advocate", "wildcard", "judge")}
    for name, prompt in prompts.items():
        assert f"`{live.SHOT_XG}`" in prompt, name
        assert "It is not the xG on the sheet." in prompt, name
        short = "the goals in this match against it"
        assert short in prompt, name
        assert prompt.count(short) == prompt.count(f"{short} as a sign of what comes next"), name
    for name in ("advocate", "judge"):
        assert "are the same shots, measured three ways" in prompts[name], name
        assert "for periods that overlap" in prompts[name], name
    assert "An `in-play` proposal may rest on them." in prompts["advocate"]
    assert "Reject a proposal whose fact compares the two" in prompts["judge"]
    assert f"`{live.SHOT_XG} so far`" in prompts["match-reader"]
    assert "Do not work one out." in prompts["match-reader"]
    for name in ("match-reader", "judge"):
        assert "the feed gave no position for the shots" in prompts[name], name
    for name in ("match-reader", "advocate", "judge"):
        assert f"`{live.SHOT_XG} leaves out`" in prompts[name], name
    assert "argues few chances from a figure" in prompts["judge"]
    # The read gives it under State now, where check does not hold a figure to priced.md.
    (state_now,) = (line for line in prompts["judge"].splitlines() if "**State now.**" in line)
    assert f"`{live.SHOT_XG} so far`" in state_now and "not under Headline" in state_now
    assert "with the minute on the first line of that file" in state_now
    assert f"the `{live.SHOT_XG} so far` that State now has" in prompts["judge"]
    assert f"A `{live.SHOT_XG}` under Headline or in the branch table is not a price: take it out" in prompts["judge"]
    penalty = "A penalty that is not scored is a shot, and a saved one is on target. An own goal is not a shot."
    assert penalty in prompts["match-reader"]
    assert "Do not write a `FRAGILE` line on it" in prompts["wildcard"]


def test_the_judge_checks_which_result_the_wild_cards_figure_is_for():
    [item] = re.findall(r"^\d\. \*\*The wild card\.\*\* (.+)$", frontmatter("judge")[1], re.MULTILINE)
    price_source = (ROOT / "golazo" / "price.py").read_text()
    for row in ("Home win", "Draw", "Away win", "Most likely result fails"):
        assert f"`{row}`" in item and f'("{row}", ' in price_source, row
    assert "`CHANGED score`" in item and "first line of `wildcard.md`" in item


def test_settings_allow_the_command_the_web_tools_and_writing_under_runs_and_guard_every_write():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    guard_hook = {
        "type": "command",
        "command": 'python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/write_guard.py',
        # A guard that cannot run refuses the write. Left out, Claude Code lets the write through.
        "onFailure": "block",
    }
    assert settings == {
        "permissions": {"allow": ["Bash(golazo *)", "WebSearch", "WebFetch", "Edit(/runs/**)"]},
        "hooks": {"PreToolUse": [{"matcher": "Write|Edit", "hooks": [guard_hook]}]},
    }
    # The hook's python3 can be the system's, which is older than the one the package needs.
    ast.parse(GUARD.read_text(), feature_version=(3, 9))


def run_guard(raw, **env):
    """The hook as Claude Code runs it: the tool call on stdin, and exit 2 with a reason to refuse it."""
    done = subprocess.run([GUARD_PYTHON, str(GUARD)], input=raw, capture_output=True, env={**os.environ, **env})
    return done.returncode, done.stderr.decode()


def guard(agent_type, file_path, cwd=ROOT):
    call = {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": file_path}}
    if agent_type:
        call["agent_type"] = agent_type
    if cwd:
        call["cwd"] = cwd
    return run_guard(json.dumps(call, default=str).encode())


def test_the_guard_lets_each_worker_write_its_own_files():
    assert set(WRITES) == set(EXPECTED)
    written = sorted(name for names in WRITES.values() for name in names)
    assert written == sorted([*formats.WORKER_FILES, "rulings.md"])
    for worker, names in WRITES.items():
        for name in names:
            assert guard(worker, RUN / name) == (0, ""), (worker, name)


@pytest.mark.parametrize(
    "worker, path",
    [
        # Another worker's file, and the files Python writes.
        ("gatherer", RUN / "case-home.md"),
        ("advocate", RUN / "wildcard.md"),
        ("wildcard", RUN / "sheet.md"),
        ("match-reader", RUN / "live.json"),
        ("judge", RUN / "priced.md"),
        # Its own file name, outside the run folders.
        ("wildcard", ROOT / "golazo" / "wildcard.md"),
        ("gatherer", ROOT / "runs" / ".." / "notes-home.md"),
        ("judge", ROOT / ".claude" / "agents" / "judge.md"),
        ("gatherer", ROOT / ".claude" / "settings.json"),
    ],
)
def test_the_guard_refuses_a_worker_any_other_file(worker, path):
    code, said = guard(worker, path)
    assert code == 2
    assert said == (
        f"golazo: a {worker} writes only {' or '.join(WRITES[worker])},"
        f" in a run folder under {ROOT / 'runs'}. Refused: {path}\n"
    )


@pytest.mark.parametrize("file_path", [None, ["read.md"], 7])
def test_the_guard_refuses_a_worker_a_call_it_cannot_read(file_path):
    code, said = guard("judge", file_path)
    assert code == 2 and said.startswith("golazo: a judge writes only rulings.md or read.md,")


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"not json",
        b"[1]",
        b"\xff\xfe\xfa",
        b'{"agent_type": "judge", "cwd": "/tmp", "tool_input": null}',
        pytest.param(b"[" * 200_000 + b"]" * 200_000, id="nested too deep"),
    ],
)
def test_the_guard_refuses_what_it_cannot_read_with_the_status_that_refuses(raw):
    # Any other failing status lets the write through on a Claude Code that does not know onFailure.
    code, said = run_guard(raw)
    assert code == 2 and said.startswith("golazo: ") and "Traceback" not in said


def test_the_guard_reads_the_call_whatever_the_locale():
    call = {"cwd": str(ROOT), "tool_input": {"file_path": str(ROOT / "README.md"), "content": "João"}}
    assert run_guard(json.dumps(call, ensure_ascii=False).encode(), PYTHONIOENCODING="ascii") == (0, "")


def test_the_guard_follows_links(tmp_path):
    real = tmp_path / "real"
    (real / "elsewhere" / "eng.1").mkdir(parents=True)
    # The owner may keep the run folders somewhere else.
    (real / "runs").symlink_to(real / "elsewhere")
    assert guard("gatherer", real / "runs" / "eng.1" / "notes-home.md", cwd=real) == (0, "")
    # The session's folder may itself be reached through a link.
    (tmp_path / "linked").symlink_to(real)
    linked = tmp_path / "linked"
    assert guard("gatherer", linked / "runs" / "eng.1" / "notes-home.md", cwd=linked) == (0, "")
    # A link inside the run folders does not lead a worker out of them, as a file or as a folder.
    (real / "outside.md").write_text("")
    (real / "runs" / "eng.1" / "notes-away.md").symlink_to(real / "outside.md")
    assert guard("gatherer", real / "runs" / "eng.1" / "notes-away.md", cwd=real)[0] == 2
    (real / "runs" / "eng.1" / "out").symlink_to(tmp_path)
    assert guard("gatherer", real / "runs" / "eng.1" / "out" / "notes-home.md", cwd=real)[0] == 2
    # Nor does a link that leads back to itself, which Python 3.9 raises on.
    (real / "runs" / "eng.1" / "a").symlink_to(real / "runs" / "eng.1" / "b")
    (real / "runs" / "eng.1" / "b").symlink_to(real / "runs" / "eng.1" / "a")
    code, said = guard("gatherer", real / "runs" / "eng.1" / "a" / "notes-home.md", cwd=real)
    assert code == 2 and "Traceback" not in said


def test_the_guard_finds_the_run_folders_where_the_session_works(tmp_path):
    # In the desktop app a worktree session runs the hook from the main checkout, and `golazo open`
    # makes the run folder in the worktree. Only the call's cwd says where that is.
    there = tmp_path / "runs" / "eng.1" / "a-v-b" / "120000-pre-expected" / "notes-home.md"
    # A worker writes into the folder that `golazo open` made, and into no other.
    assert guard("gatherer", there, cwd=tmp_path)[0] == 2
    there.parent.mkdir(parents=True)
    assert guard("gatherer", there, cwd=tmp_path) == (0, "")
    code, said = guard("gatherer", RUN / "notes-home.md", cwd=tmp_path)
    assert code == 2 and f"in a run folder under {tmp_path.resolve() / 'runs'}. " in said
    # Without it nobody knows where the run folders are, and a worker writes nothing.
    assert guard("gatherer", RUN / "notes-home.md", cwd=None)[0] == 2
    assert guard("gatherer", RUN / "notes-home.md", cwd=["x"])[0] == 2


@pytest.mark.parametrize("agent_type", [None, "Explore", "general-purpose"])
def test_the_guard_holds_only_the_workers(agent_type):
    # The same settings serve the sessions that work on the code.
    assert guard(agent_type, ROOT / "golazo" / "formats.py") == (0, "")


def test_skill_frontmatter():
    text = (ROOT / ".claude" / "skills" / "match" / "SKILL.md").read_text()
    head = text[4:].split("\n---\n", 1)[0]
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    assert fields["name"] == "match"
    assert fields["disable-model-invocation"] == "true"
    assert "$ARGUMENTS" in text
    for name in EXPECTED:
        assert f"`{name}`" in text
    assert '\nRun `golazo open "<first team>" "<second team>"`, with ` --date YYYY-MM-DD` after it if' in text
    assert "golazo price" not in text.split("## What you must not do")[0]


def test_the_skill_names_every_worker_file_as_check_does():
    # `check` skips a file it does not find, so a misspelled output path would go unchecked.
    text = (ROOT / ".claude" / "skills" / "match" / "SKILL.md").read_text()
    for brief, file in CASE_FILES.items():
        assert f"brief `{brief}`, output `<run>/{file}`" in text
    assert "output path `<run>/notes-home.md`" in text
    assert "the same sheet, and `<run>/notes-away.md`" in text
    assert "output path `<run>/match-so-far.md`" in text
    assert "`wildcard`, output `<run>/wildcard.md`" in text


def test_the_skill_runs_every_command_on_both_paths():
    text = (ROOT / ".claude" / "skills" / "match" / "SKILL.md").read_text()
    before, rest = text.split("\n## Before kickoff\n")[1].split("\n## Live\n")
    in_play, finish = rest.split("\n## Finish\n")
    for path in (before, in_play):
        assert "Run `golazo sheet <run>`" in path
        assert path.count("then run `golazo check <run>`") == 2
    assert "run `golazo live <run>`" in in_play
    # What is left wrong in the read reaches the owner, and a priced run is not lost for it.
    assert finish.index("Run `golazo check <run>`") < finish.index("Run `golazo record <run>`")
    assert "nothing this prints ends the run, and no worker is sent back for it." in finish
    assert "The one at Finish ends no run and sends no worker back." in finish
    assert (
        "When `golazo check` printed problems in step 2, give him every line after that path, word for word." in finish
    )


def test_the_skill_describes_what_the_commands_print():
    text = (ROOT / ".claude" / "skills" / "match" / "SKILL.md").read_text()
    cli_source, price_source = ((ROOT / "golazo" / f"{name}.py").read_text() for name in ("cli", "price"))
    allowed = next(line for line in text.splitlines() if line.startswith("- Read a run's `match.json`"))
    for start in ("PRICED", "PRICED_AT", "PRICED_LATE", "CHANGED"):
        assert f"`{start}`" in allowed and f'f"{start} ' in price_source, start
    assert "the `PRICED_LATE` line if there is one" in text.split("\n## Finish\n")[1]
    assert "`OK checked`" in text and 'f"OK checked {' in cli_source
    none_there = "OK no worker file in the folder yet, so nothing was checked"
    assert f"`{none_there}`" in text and f'"{none_there}"' in cli_source
    assert "`note:`" in text and 'f"note: {' in cli_source
    failing = text.split("\n## When something fails\n")[1]
    assert "begins with `baseline.json` or `live.json`" in failing and f"ends with `{TRY_AGAIN}`" in failing


# What a worker's file may say about the baseline: the minutes rule, which is a test with its own exceptions,
# the pointer to the sheet's list, and the caveat on a flag.
MAY_SAY = (
    "Otherwise the baseline already has his absence in it",
    "the reason is that the baseline already has it",
    "Do not write that the baseline already has his absence",
    "**Already in the rates.**",
    "list of what is already in the goal rates",
    "the baseline already allows for this",
)


def says_what_the_fit_has(text):
    for phrase in MAY_SAY:
        text = text.replace(phrase, "")
    return [
        sentence
        for sentence in re.split(r"(?<=[.:])\s+", text)
        if re.search(
            r"\bfitted\b|gap between goals and xG|goals against xG|ahead of or behind xG|[Ss]eason xG", sentence
        )
        or re.search(r"\bin the (goal )?rates?\b", sentence)
        or re.search(r"a venue (xG )?figure\b.*\bset against the season's", sentence)
        or (
            re.search(r"[Bb]aseline|\brates?\b", sentence)
            and re.search(r"\balready (in|has|have|allows?|includes?|contains?|counts?|knows?)\b", sentence)
        )
    ]


@pytest.mark.parametrize("name", EXPECTED)
def test_no_worker_is_told_by_hand_what_the_fit_has(name):
    body = frontmatter(name)[1]
    assert says_what_the_fit_has(body) == [], "the sheet's list says it, from the fit of the run"
    assert "tells the later workers the most" not in body


@pytest.mark.parametrize(
    "sentence",
    [
        "Do not propose a change because goals run ahead of or behind xG, for a side.",
        "Goals and xG are both in them, so the baseline already allows for the gap.",
        "The baseline is fitted on goals and on xG, so it already allows for the gap between them.",
        "A flag on goals against xG is never support for a proposal.",
        "When one is about goals against xG, say with it that the baseline already allows for this.",
        "The gap between goals and xG is never that figure.",
        "The baseline is fitted on both and already allows for the gap.",
        "The strength of the opponents is already in the goal rates.",
        "Season xG set against the baseline's goal rate is the same argument.",
        "A case left it out because it is in the rate.",
        "xG by itself is treated as goals are: a last-six or a venue figure may be set against the season's, as recent form.",
        "A last-six or a venue xG figure set against the season's is recent form, and is tested as goals are.",
        "The baseline already includes who starts.",
        "The goal rates already contain the strength of the opponents.",
    ],
)
def test_a_sentence_that_says_what_the_fit_has_is_found(sentence):
    assert says_what_the_fit_has(sentence)


def test_the_workers_point_to_the_list_on_the_sheet():
    advocate, judge, wildcard = (frontmatter(name)[1] for name in ("advocate", "judge", "wildcard"))
    source = (ROOT / "golazo" / "sheet.py").read_text()
    assert '"already in the goal rates, so no reason to move them:"' in source and "Still open:" in source
    for body in (advocate, judge):
        assert "ends with a list of what is already in the goal rates" in body
    assert "Do not propose a change for a reason that is on that list" in advocate
    assert "The list goes before any example in this file" in advocate
    for body in (advocate, judge):
        assert "What an entry says is still open" in body
    assert "Reject a proposal whose reason is on that list, and name the entry." in judge
    assert "shrink it to what that reason supports" in judge
    assert "weak opponents behind a last-six figure are still a reason to shrink" in judge
    assert "never makes a flag support for a proposal" in judge
    # The match shows such a gap without a flag.
    assert (
        "say with it, once for the figures that share it, that the baseline already allows for this. Name the gap when you say it, and do not say it of any other."
        in judge
    )
    # There the lines of priced.md say it.
    assert "and do not say it of any other. Under The wild card do not say it at all." in judge
    # A season's shares are on the list, so the two briefs on tempo look at this venue.
    assert (
        "both-teams-to-score shares at this venue" in advocate
        and "the draw, 0-0 and clean sheet shares at this venue, the Game state records" in advocate
    )
    (example,) = re.findall(r"`(FRAGILE Scoring \|[^`]*)`", wildcard)
    assert "xG" not in example


def test_the_wild_card_is_told_the_reasons_check_accepts():
    wildcard = frontmatter("wildcard")[1]
    assert re.findall(r"^\| `([^`]+)` \|", wildcard, re.MULTILINE) == [*sheet.REASONS, "other: <text>"]
    assert "Tick every reason that the line gives, in its number or in its sentence." in wildcard
    assert "Do not write whether the baseline allows for a reason. Python works that out." in wildcard
    # The live baseline has both, and no code says so.
    assert "do not flag a number because of the minute or a sending-off in this match." in wildcard
    # Python says it, from the fit of the run.
    assert "the baseline already allows for this" not in wildcard
    assert "already in the goal rates" not in wildcard


def test_the_judge_copies_what_python_said_of_each_flag():
    [item] = re.findall(r"^\d\. \*\*The wild card\.\*\* (.+)$", frontmatter("judge")[1], re.MULTILINE)
    assert f"`{formats.REASON_NOTE.split(' whether')[0]}`" in item
    for start in formats.REASON_STARTS:
        assert f"`{start.removesuffix(': ')}`" in item
    assert "each as a bullet of its own" in item
    assert "Give them in the order of `priced.md` and leave their codes out." in item
    assert "do not say in your own words what the baseline allows for" in item
    assert "or on its reason, such as the same absence, say so, with the size" in item
    assert "the code of this run is older than the workers' files" in item
    assert "already allows for this" not in item and "apart from" not in item


def test_the_skill_ends_with_the_gap_and_keeps_it_from_the_workers():
    text = (ROOT / ".claude" / "skills" / "match" / "SKILL.md").read_text()
    before, finish = text.split("\n## Finish\n")
    steps = (
        "Run `golazo record <run>`",
        "git push origin HEAD",
        "Run `golazo gap <run>`",
        "Tell the owner the first line",
    )
    places = [finish.index(step) for step in steps]
    assert places == sorted(places)
    assert "Run `golazo gap" not in before
    assert (
        "- Give a worker the line that `golazo gap` printed, or anything from it, in this run or a later one." in before
    )
    assert "If it exits with an error, the run still stands" in finish
    assert "any `CHANGED` lines, the line from step 5 word for word, and the path to `read.md`" in finish
    # A push that fails must not stop the run before the gap.
    assert "If one of these fails, the run still stands." in finish
    assert (
        "never end the run: the check of an earlier run's folder in Live step 2, and `golazo gap` at Finish." in finish
    )
    # On main the commit is skipped and the gap is not. The lines of check are kept for the step that shows them.
    assert "and go to step 5. Otherwise commit" in finish and "Keep its lines for step 6." in finish
    assert 'f"GAP ' in (ROOT / "golazo" / "gap.py").read_text()

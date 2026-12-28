import json
import re
from pathlib import Path

import pytest

from golazo import formats, live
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
    "judge": ("Read, Write, Bash", "opus", "high"),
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
    assert "Give that name exactly as the sheet has it in the opponent's own `##` heading, and do not shorten it" in gatherer
    assert "FRAGILE <sheet section> | <the number>, <which way it is likely to move> | <why it is thin>" in wildcard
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
    assert "`CHANGED score <home>-<away> to <home>-<away>`" in judge and 'f"score {old[0]}-{old[1]} to {new[0]}-{new[1]}"' in live_source


def test_the_judge_checks_which_result_the_wild_cards_figure_is_for():
    [item] = re.findall(r"^\d\. \*\*The wild card\.\*\* (.+)$", frontmatter("judge")[1], re.MULTILINE)
    price_source = (ROOT / "golazo" / "price.py").read_text()
    for row in ("Home win", "Draw", "Away win", "Most likely result fails"):
        assert f"`{row}`" in item and f'("{row}", ' in price_source, row
    assert "`CHANGED score`" in item and "first line of `wildcard.md`" in item


def test_settings_allow_the_command_and_the_web_tools():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    assert settings == {"permissions": {"allow": ["Bash(golazo *)", "WebSearch", "WebFetch"]}}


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
    assert "Run `golazo record <run>`" in finish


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

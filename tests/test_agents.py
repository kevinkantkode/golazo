import re
from pathlib import Path

import pytest

from golazo.formats import CHANGE_LABELS, FRAGILE_SECTIONS, KIND_CAPS, NET_CAPS

AGENTS = Path(__file__).parent.parent / ".claude" / "agents"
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

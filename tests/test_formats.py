import json
from pathlib import Path

import pytest

from golazo import cli, formats, live, rundir, sheet
from golazo.errors import GolazoError
from golazo.sheet import REASONS
from tests.factory import (
    BASELINE,
    LIVE_READ,
    NO_CASES,
    NOTHING_FOUND,
    READ,
    eleven,
    make_side,
    make_summary,
    under,
    write_run,
)

CASE = """CASE home 401878735
PROPOSE away_rate -6 lineup | first-choice striker out, 82% of minutes | sheet: Eleven
PROPOSE home_rate +5 context | lifted by the derby win | notes-home.md

The argument, in prose.

KILL | the striker starts
"""


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return path


def parse_notes(path):
    """As check_run reads the file, but a bad line is raised."""
    return formats._strict(formats._read_notes, path)


def parse_sofar(path):
    return formats._strict(formats._read_sofar, path)


def case_error(tmp_path, text):
    with pytest.raises(GolazoError) as err:
        formats.parse_case(write(tmp_path, "case-home.md", text))
    return str(err.value)


def test_parse_case(tmp_path):
    case = formats.parse_case(write(tmp_path, "case-home.md", CASE))
    assert (case.brief, case.event_id, case.kill) == ("home", "401878735", "the striker starts")
    first, second = case.proposals
    assert first == formats.Proposal(
        "case-home.md", 1, 2, "away_rate", -6.0, "lineup", "first-choice striker out, 82% of minutes", "sheet: Eleven"
    )
    assert (second.index, second.line, second.target, second.size, second.kind) == (2, 3, "home_rate", 5.0, "context")


def test_a_thin_case(tmp_path):
    case = formats.parse_case(
        write(tmp_path, "case-open.md", "CASE open 401878735\nPROPOSE NONE\n\nThin.\n\nKILL | x\n")
    )
    assert case.proposals == () and case.kill == "x"


def test_line_endings_and_trailing_spaces_are_tolerated(tmp_path):
    text = CASE.replace("\n", "  \r\n")
    assert len(formats.parse_case(write(tmp_path, "case-home.md", text)).proposals) == 2


def test_one_decimal_is_allowed(tmp_path):
    text = "CASE tight 1\nPROPOSE tempo -2.5 tactics | a | sheet: Style\nKILL | x\n"
    assert formats.parse_case(write(tmp_path, "case-tight.md", text)).proposals[0].size == -2.5


@pytest.mark.parametrize(
    "line, reason",
    [
        ("PROPOSE away_rate 6 lineup | a | sheet: Style", "size"),
        ("PROPOSE away_rate -0 lineup | a | sheet: Style", "size"),
        ("PROPOSE away_rate -6.25 lineup | a | sheet: Style", "size"),
        ("PROPOSE goals -6 lineup | a | sheet: Style", "target"),
        ("PROPOSE away_rate -6 vibes | a | sheet: Style", "kind"),
        ("PROPOSE away_rate -6 lineup | a", "three fields"),
        ("PROPOSE away_rate -6 lineup | a | sheet: Style | c", "three fields"),
    ],
)
def test_bad_proposal_lines(tmp_path, line, reason):
    message = case_error(tmp_path, f"CASE home 1\n{line}\n")
    assert message.startswith("case-home.md:2: ") and reason in message


def test_structural_errors(tmp_path):
    assert case_error(tmp_path, "PROPOSE NONE\n").startswith("case-home.md:1: ")
    assert "brief" in case_error(tmp_path, "CASE sideways 1\nPROPOSE NONE\n")
    four = "CASE home 1\n" + "PROPOSE away_rate -1 lineup | a | sheet: Style\n" * 4
    assert case_error(tmp_path, four).startswith("case-home.md:5: ")
    assert "PROPOSE NONE" in case_error(
        tmp_path, "CASE home 1\nPROPOSE NONE\nPROPOSE away_rate -1 lineup | a | sheet: Style\n"
    )
    assert "no PROPOSE" in case_error(tmp_path, "CASE home 1\n\nJust prose.\n")


@pytest.mark.parametrize(
    "brief, target, size, kind, live, expected",
    [
        ("home", "home_rate", 5, "tactics", False, None),
        ("home", "away_rate", -5, "lineup", False, None),
        ("home", "home_rate", -5, "tactics", False, "home may not propose home_rate down"),
        ("home", "tempo", 5, "tactics", False, "home may not propose tempo up"),
        ("away", "home_rate", -5, "lineup", False, None),
        ("open", "tempo", 3, "tactics", False, None),
        ("tight", "tempo", 3, "tactics", False, "tight may not propose tempo up"),
        ("tight", "tempo", -3, "in-play", False, "in-play is allowed only in a live run"),
        ("tight", "tempo", -3, "in-play", True, None),
    ],
)
def test_legal(brief, target, size, kind, live, expected):
    proposal = formats.Proposal("case.md", 1, 2, target, float(size), kind, "a", "b")
    assert formats.legal(proposal, brief, live=live) == expected


def test_parse_rulings(tmp_path):
    text = (
        "# a comment\n\n"
        "RULING accept away_rate -6 lineup | 82% of minutes | case-home.md#1\n"
        "RULING shrink tempo -3 tactics | small sample | case-tight.md#1\n"
    )
    first, second = formats.parse_rulings(write(tmp_path, "rulings.md", text))
    assert first == formats.Ruling(3, "accept", "away_rate", -6.0, "lineup", "82% of minutes", "case-home.md", 1)
    assert (second.line, second.verdict, second.case, second.index) == (4, "shrink", "case-tight.md", 1)
    assert formats.parse_rulings(write(tmp_path, "rulings.md", "")) == ()


@pytest.mark.parametrize(
    "line",
    [
        "RULING maybe away_rate -6 lineup | a | case-home.md#1",
        "RULING accept away_rate -6 lineup | a | case-home.md",
        "RULING accept away_rate -6 lineup | a | case-home.md#0",
        "RULING accept away_rate -6 lineup | a",
        "The home case is stronger.",
    ],
)
def test_bad_ruling_lines(tmp_path, line):
    with pytest.raises(GolazoError, match=r"^rulings\.md:1: "):
        formats.parse_rulings(write(tmp_path, "rulings.md", line + "\n"))


def test_every_bad_ruling_line_is_reported(tmp_path):
    text = (
        "RULING maybe away_rate -6 lineup | a | case-home.md#1\n"
        "RULING accept tempo -5 tactics | a | case-tight.md#1\n"
        "The home case is stronger.\n"
    )
    with pytest.raises(GolazoError) as err:
        formats.parse_rulings(write(tmp_path, "rulings.md", text))
    first, second = str(err.value).split("\n")
    assert first.startswith("rulings.md:1: unknown verdict 'maybe'")
    assert second.startswith("rulings.md:3: expected three fields")


def test_parse_notes(tmp_path):
    text = (
        "NOTES Crystal Palace 401878735\n"
        "FACT availability confirmed | Eddie Nketiah out, hamstring | Club site, https://example.test/a | 2026-12-26\n"
        "FACT selection reported | expected eleven: A, B, C | Paper, https://example.test/b | 2026-12-27\n"
        "QUIET manager | no change this season\n"
        "QUIET player-xg | no open page has it\n"
    )
    notes = parse_notes(write(tmp_path, "notes-home.md", text))
    assert (notes.team, notes.event_id) == ("Crystal Palace", "401878735")
    assert notes.facts[0] == formats.Fact(
        "availability", "confirmed", "Eddie Nketiah out, hamstring", "Club site, https://example.test/a", "2026-12-26"
    )
    assert notes.quiet == (("manager", "no change this season"), ("player-xg", "no open page has it"))


@pytest.mark.parametrize(
    "line",
    [
        "FACT mood confirmed | a | b | c",
        "FACT availability rumoured | a | b | c",
        "FACT availability confirmed | a | b",
        "QUIET mood | nothing",
        "They look confident.",
    ],
)
def test_bad_notes_lines(tmp_path, line):
    with pytest.raises(GolazoError, match=r"^notes-home\.md:2: "):
        parse_notes(write(tmp_path, "notes-home.md", f"NOTES Arsenal 1\n{line}\n"))


def test_parse_sofar(tmp_path):
    text = (
        "SOFAR 401878735 60 0-0\n"
        "CHANGE 56' Arsenal: Jurriën Timber (D) for Ben White (RB) | forced | Booked at 48', withdrawn.\n\n"
        "Chances by period\nArsenal had three shots on target before the interval.\n"
    )
    sofar = parse_sofar(write(tmp_path, "match-so-far.md", text))
    assert (sofar.event_id, sofar.minute, sofar.home_goals, sofar.away_goals) == ("401878735", 60, 0, 0)
    assert sofar.changes == (
        formats.Change(2, "56' Arsenal: Jurriën Timber (D) for Ben White (RB)", "forced", "Booked at 48', withdrawn."),
    )
    with pytest.raises(GolazoError, match=r"^match-so-far\.md:2: .*label"):
        parse_sofar(write(tmp_path, "match-so-far.md", "SOFAR 1 60 0-0\nCHANGE 56' Arsenal: a for b | brave | c\n"))


def test_parse_wildcard(tmp_path):
    text = (
        "WILDCARD 401878735 against away\n"
        "FRAGILE Scoring | goals minus xG -3.87 against, Arsenal's goals against likely to rise"
        " | small-sample | conceding far fewer than the chances allowed\n"
        "ROUTE\nPalace sit deep and score from a set piece.\n"
    )
    wild = formats.parse_wildcard(write(tmp_path, "wildcard.md", text))
    assert (wild.event_id, wild.against) == ("401878735", "away")
    assert wild.fragile == (
        formats.Fragile(
            "Scoring",
            "goals minus xG -3.87 against, Arsenal's goals against likely to rise",
            ("small-sample",),
            None,
            "conceding far fewer than the chances allowed",
        ),
    )
    assert wild.route == "Palace sit deep and score from a set piece."


@pytest.mark.parametrize(
    "text, reason",
    [
        ("WILDCARD 1 against nobody\nROUTE\nText.\n", "against"),
        ("WILDCARD 1 against away\nFRAGILE Vibes | a | small-sample | b\nROUTE\nText.\n", "section"),
        (
            "WILDCARD 1 against away\n"
            + "FRAGILE Scoring | a, could go either way | small-sample | b\n" * 4
            + "ROUTE\nText.\n",
            "three",
        ),
        ("WILDCARD 1 against away\nFRAGILE Scoring | a, could go either way | small-sample | b\n", "ROUTE"),
        ("WILDCARD 1 against away\nROUTE\n", "route"),
        ("WILDCARD 1 against away\nROUTE\n" + "word " * 251, "250"),
    ],
)
def test_bad_wildcard(tmp_path, text, reason):
    with pytest.raises(GolazoError, match=reason):
        formats.parse_wildcard(write(tmp_path, "wildcard.md", text))


@pytest.mark.parametrize("direction", ["likely to rise", "likely to fall", "could go either way"])
def test_a_fragile_line_ends_its_second_field_with_a_direction(tmp_path, direction):
    text = "WILDCARD 1 against away\nFRAGILE Scoring | {} | small-sample | b\nROUTE\nText.\n"
    figure = f"Arsenal 0.88 goals, Arsenal's goals {direction}"
    [flag] = formats.parse_wildcard(write(tmp_path, "wildcard.md", text.format(figure))).fragile
    assert (flag.section, flag.number, flag.why) == ("Scoring", figure, "b")
    for without in (
        "Arsenal 0.88 goals",
        f"{direction}, Arsenal 0.88 goals",
        "Arsenal's goals likely to drop",
        f"un{direction}",
    ):
        with pytest.raises(GolazoError) as err:
            formats.parse_wildcard(write(tmp_path, "wildcard.md", text.format(without)))
        assert str(err.value) == (
            "wildcard.md:2: the second field must end with 'likely to rise', 'likely to fall'"
            f" or 'could go either way', got {without!r}"
        )
    # A worker sent back for another fault in the line is shown a form that passes.
    with pytest.raises(GolazoError) as err:
        formats.parse_wildcard(write(tmp_path, "wildcard.md", text.format("a").replace(" | b", "")))
    assert str(err.value) == (
        "wildcard.md:2: expected four fields separated by ' | ', got 3: 'FRAGILE <section> | <number>, <direction>"
        " | <one or more of: goals-vs-xg, opponents, small-sample, line-up, penalties, red-card, recent-change,"
        " shots, other: <text>> | <why>'"
    )


def ticks(tmp_path, reasons, number="a, likely to fall"):
    text = f"WILDCARD 1 against away\nFRAGILE Scoring | {number} | {reasons} | b\nROUTE\nText.\n"
    [flag] = formats.parse_wildcard(write(tmp_path, "wildcard.md", text)).fragile
    return flag


def test_each_reason_is_read_alone_and_with_others(tmp_path):
    for code in REASONS:
        assert ticks(tmp_path, code).reasons == (code,) and ticks(tmp_path, code).other is None
    found = ticks(tmp_path, "line-up, small-sample, line-up, other: one big score, at home")
    assert (found.reasons, found.other) == (("small-sample", "line-up"), "one big score, at home")


@pytest.mark.parametrize("text", ["goals-vs-xG", "`goals-vs-xg`", "**goals-vs-xg**", "Goals vs xG", "goals_vs_xg,"])
def test_small_slips_in_a_code_are_read(tmp_path, text):
    assert ticks(tmp_path, text).reasons == ("goals-vs-xg",)
    assert ticks(tmp_path, "lineup").reasons == ("line-up",)


@pytest.mark.parametrize(
    "text", ["Other: set pieces", "**other:** set pieces", "`other`: set pieces", "**other: set pieces**, **"]
)
def test_small_slips_in_other_are_read(tmp_path, text):
    found = ticks(tmp_path, text)
    assert (found.reasons, found.other) == ((), "set pieces")


def test_a_code_after_other_is_a_tick(tmp_path):
    found = ticks(tmp_path, "other: set pieces, goals-vs-xg")
    assert (found.reasons, found.other) == (("goals-vs-xg",), "set pieces")
    found = ticks(tmp_path, "other: penalties")
    assert (found.reasons, found.other) == (("penalties",), None)
    found = ticks(tmp_path, "other:, goals-vs-xg")
    assert (found.reasons, found.other) == (("goals-vs-xg",), None)


@pytest.mark.parametrize(
    "text",
    [
        "luck",
        "small-sample, luck",
        "small-sample; line-up",
        "other",
        "other:",
        "small-sample, other:",
        ",",
        "other: **",
    ],
)
def test_a_warning_without_a_known_reason_is_refused(tmp_path, text):
    with pytest.raises(GolazoError) as err:
        ticks(tmp_path, text)
    assert str(err.value) == (
        f"wildcard.md:2: the third field must have one or more of: {', '.join(REASONS)}, other: <text>; got {text!r}"
    )


@pytest.mark.parametrize(
    ("number", "beside"),
    [
        ("Fulham 2.00 goals against at home from 1.46 xG against, Fulham's goals against likely to fall", True),
        ("Hull City conceded 17 from 27.24 xG against, Hull City's goals against likely to rise", True),
        ("Everton have scored 18 from 22.28 xG, could go either way", True),
        ("Fulham 1.46 xG against, with 2.00 goals against likely to fall", True),
        ("Arsenal 1.72 xG against in the last six and 1.12 before, Arsenal's goals against likely to rise", False),
        ("Wolves 1.72 xG in the last six and 1.12 before, Wolves\u2019 goals likely to fall", False),
        ("Aston Villa 2.83 goals a match over the last six, Aston Villa's goals likely to fall", False),
        ("Arsenal 1.72 xG against in the last six, Arsenal's away goals against likely to rise", False),
        ("Arsenal 1.72 xG in the last six, Arsenal's goals are likely to fall", False),
        ("Fulham 1 goal from 4.1 xG, Fulham's goals likely to rise", True),
        (
            "Arsenal concede 0.88 a match against 1.12 xG over the season, 0.89 against 1.25 away,"
            " Arsenal's goals against likely to rise",
            True,
        ),
        ("Fulham score 1.00 a match at home against 1.69 xG, Fulham's goals likely to rise", True),
        ("Everton 1.06 goals from 1.31xG, Everton's goals likely to rise", True),
        ("Arsenal 1.72 xG, Arsenal goals likely to fall", False),
        ("Arsenal 1.72 xG, Arsenal's goals at home likely to fall", False),
    ],
)
def test_goals_beside_xg_is_found_without_the_ending(number, beside):
    assert formats.goals_beside_xg(number) is beside


def run_folder(tmp_path, state="pre-confirmed"):
    match = {
        "event_id": "401878735",
        "league": "eng.1",
        "home": {"id": "384", "name": "Crystal Palace"},
        "away": {"id": "359", "name": "Arsenal"},
        "kickoff_utc": "2026-12-27T19:00:00+00:00",
        "venue": "Selhurst Park",
        "state": state,
        "opened_utc": "2026-12-27T17:55:00+00:00",
    }
    (tmp_path / "match.json").write_text(json.dumps(match))
    (tmp_path / "baseline.json").write_text(json.dumps(BASELINE))
    if state.startswith("live-"):
        write_state(tmp_path, int(state[5:]), (0, 0))
    write(tmp_path, "case-home.md", CASE)
    return tmp_path


def write_state(run, minute, score):
    state = {
        "minute": minute,
        "home_goals": score[0],
        "away_goals": score[1],
        "reds": [0, 0],
        "sent_off": [],
        "substitutions": [],
        "on_pitch": {"home": [], "away": []},
    }
    (run / "live.json").write_text(json.dumps(state))
    substitute(run)


def substitute(run, *lines):
    """Write live.md with these lines under Substitutions, as the live command prints them."""
    made = "\n".join(lines) or "none"
    head = "LIVE 401878735 60 0-0\n\n## Events\n\nnone\n\n"
    (run / "live.md").write_text(f"{head}## Substitutions\n\n{made}\n\n## On the pitch\n\nnone\n")


def test_check_passes_a_good_folder(tmp_path, capsys):
    run = run_folder(tmp_path)
    assert formats.check_run(run) == []
    assert cli.main(["check", str(run)]) == 0
    assert capsys.readouterr().out == "OK checked case-home.md\n"
    write(run, "notes-away.md", f"NOTES Arsenal 401878735\n{NOTHING_FOUND}")
    write(run, "wildcard.md", "WILDCARD 401878735 against away\nROUTE\nText.\n")
    # Another command's file is not one of the workers' files that are read here.
    write(run, "rulings.md", "")
    assert cli.main(["check", str(run)]) == 0
    assert capsys.readouterr().out == "OK checked notes-away.md, case-home.md, wildcard.md\n"


def test_check_says_that_there_was_nothing_to_check(tmp_path, capsys):
    run = run_folder(tmp_path)
    (run / "case-home.md").unlink()
    assert cli.main(["check", str(run)]) == 0
    assert capsys.readouterr().out == "OK no worker file in the folder yet, so nothing was checked\n"


def test_check_reports_every_problem(tmp_path, capsys):
    run = run_folder(tmp_path)
    write(run, "case-tight.md", "CASE tight 401878735\nPROPOSE tempo +3 tactics | a | sheet: Style\n")
    write(run, "case-open.md", "CASE away 401878735\nPROPOSE NONE\n")
    write(run, "case-away.md", "CASE away 999\nPROPOSE NONE\n")
    write(run, "wildcard.md", "WILDCARD 401878735 against away\n")
    problems = formats.check_run(run)
    assert "case-tight.md:2: tight may not propose tempo up" in problems
    assert "case-open.md:1: brief 'away' does not belong in case-open.md" in problems
    assert "case-away.md:1: event id 999 is not this match (401878735)" in problems
    assert any(p.startswith("wildcard.md:") and "ROUTE" in p for p in problems)
    assert cli.main(["check", str(run)]) == 1
    assert "case-tight.md:2" in capsys.readouterr().err


def test_check_knows_a_live_run(tmp_path):
    run = run_folder(tmp_path, state="half-time")
    write(run, "case-tight.md", "CASE tight 401878735\nPROPOSE tempo -3 in-play | a | live.md\nKILL | x\n")
    assert formats.check_run(run) == []


GOOD_LINE = "PROPOSE away_rate -6 lineup | a | sheet: Style"


@pytest.mark.parametrize("size", ["+5%", "-5.", "+ 5", "5.0", "+0.0", "\u22126", "+\u0665", "-6\u00a0"])
def test_a_size_in_any_other_form_is_refused(tmp_path, size):
    message = case_error(tmp_path, f"CASE home 1\nPROPOSE home_rate {size} lineup | a | sheet: Style\n")
    assert message.startswith("case-home.md:2: ")


def test_a_size_over_its_cap_is_left_to_the_judge(tmp_path):
    text = "CASE home 1\nPROPOSE away_rate -15.0 lineup | a | sheet: Style\nKILL | x\n"
    [proposal] = formats.parse_case(write(tmp_path, "case-home.md", text)).proposals
    assert proposal.size == -15.0
    assert formats.legal(proposal, "home", live=False) is None


@pytest.mark.parametrize(
    "line",
    [
        "propose away_rate -6 lineup | a | sheet: Style",
        "- PROPOSE away_rate -6 lineup | a | sheet: Style",
        "  PROPOSE away_rate -6 lineup | a | sheet: Style",
        "1. Propose away_rate -6 lineup | a | sheet: Style",
        "**PROPOSE** away_rate -6 lineup | a | sheet: Style",
        "PROPOSE: away_rate -6 lineup | a | sheet: Style",
        "PROPOSE  away_rate -6 lineup | a | sheet: Style",
        "PROPOSE away_rate -6 lineup |  | sheet: Style",
        "PROPOSE away_rate -6 lineup | a |",
        "PROPOSE away_rate -6 lineup\t|\ta\t|\tsheet: Style",
        "PROPOSE NONE",
        "CASE home 1",
        "KILL",
        "KILL | a | b",
        "KILL: the striker starts",
        "Kill | the striker starts",
        "__KILL__ | the striker starts",
        "a) PROPOSE home_rate +5 context | x | sheet: Style",
        "Proposal 2: PROPOSE home_rate +5 context | x | sheet: Style",
        "I PROPOSE home_rate +5 context | x | sheet: Style",
        "PROPOSED home_rate +5 context | x | sheet: Style",
        "PROPOSAL home_rate +5 context | x | sheet: Style",
        "PROPOSE1 home_rate +5 context | x | sheet: Style",
        "home_rate +5 context | x | sheet: Style",
        "Home_Rate +5 context | x | sheet: Style",
        "propose home_rate +5 context",
        "Propose home_rate +5 context - x - y",
        "Proposal 2: home_rate +5 context - x - y",
        "PROPOSED home_rate +5 context",
        "Propose `tempo` \u22125 tactics",
        "My KILL | the striker starts",
        "The CASE home 1 | again",
    ],
)
def test_a_near_miss_is_an_error_and_not_prose(tmp_path, line):
    message = case_error(tmp_path, f"CASE home 1\n{GOOD_LINE}\n\n{line}\n")
    assert message.startswith("case-home.md:4: ")


def test_ordinary_prose_may_start_with_a_keyword(tmp_path):
    prose = (
        "Case closed.\nProposed sizes are small.\nKill the tempo and Palace win.\n"
        "The home_rate +5 rests on his minutes.\nI propose nothing else.\n"
        "Proposed temporary changes of shape.\nProposing tempo down is fair.\n"
        "Proposals: temporarily, Palace sit deep.\nProposed tempo cuts are small.\n"
        "**Proposal.** Tempo goes down because both sides sit deep.\n"
    )
    case = formats.parse_case(write(tmp_path, "case-home.md", f"CASE home 1\n{GOOD_LINE}\n{prose}KILL | x\n"))
    assert len(case.proposals) == 1 and case.kill == "x"
    sofar = parse_sofar(write(tmp_path, "match-so-far.md", "SOFAR 1 60 0-0\nChange of shape at 56'.\n"))
    assert sofar.changes == ()


@pytest.mark.parametrize(
    "line",
    [
        "a) propose homerate +5 context | x | sheet: Style",
        "My kill | x",
        "| a | table |",
        "|---|---|",
        "# Home | away",
        "a) PROPOSE home_rate +5 context|x|y",
        "Shots: 5 |",
    ],
)
def test_a_bar_is_refused_in_the_prose_of_a_case(tmp_path, line):
    message = case_error(tmp_path, f"CASE home 1\n{GOOD_LINE}\n\n{line}\n")
    assert message == (
        "case-home.md:4: a line with '|' must start with PROPOSE or KILL in capitals;"
        f" write prose without it (no tables), got {line!r}"
    )


@pytest.mark.parametrize(
    "line", ["56 Arsenal | a | forced | b", "At 56': change 56 Arsenal | a | forced | b", "| Band | Shots |"]
)
def test_a_bar_is_refused_in_the_prose_of_the_match_so_far(tmp_path, line):
    with pytest.raises(GolazoError, match=r"^match-so-far\.md:2: a line with '\|' must start with CHANGE "):
        parse_sofar(write(tmp_path, "match-so-far.md", f"SOFAR 1 60 0-0\n{line}\n"))


@pytest.mark.parametrize("body, line", [("ROUTE\nText.\n| a | table |\n", 4), ("| a | table |\nText.\n", 2)])
def test_a_bar_is_refused_in_the_prose_of_the_wildcard(tmp_path, body, line):
    with pytest.raises(GolazoError, match=rf"^wildcard\.md:{line}: .*no tables"):
        formats.parse_wildcard(write(tmp_path, "wildcard.md", f"WILDCARD 1 against away\n{body}"))


def test_a_proposal_with_neither_its_keyword_nor_a_bar_reads_as_prose(tmp_path):
    # The known limit: nothing sets this line apart from an argument about a rate.
    text = f"CASE home 1\n{GOOD_LINE}\nhome_rate +5 context - x - y\nKILL | x\n"
    assert len(formats.parse_case(write(tmp_path, "case-home.md", text)).proposals) == 1


def test_a_machine_line_may_quote_a_target_or_another_keyword(tmp_path):
    text = "CASE home 1\nPROPOSE away_rate -6 lineup | a KILL | sheet: Style\nKILL | the home_rate case, and what I PROPOSE, falls\n"
    case = formats.parse_case(write(tmp_path, "case-home.md", text))
    assert case.proposals[0].fact == "a KILL" and case.kill == "the home_rate case, and what I PROPOSE, falls"
    text = "WILDCARD 1 against away\nFRAGILE Scoring | a, likely to fall | small-sample | no ROUTE back\nText.\n"
    with pytest.raises(GolazoError, match=r"^wildcard\.md:3: no ROUTE line"):
        formats.parse_wildcard(write(tmp_path, "wildcard.md", text))


# Lines as live.md prints them under Substitutions, two of them in one minute for one side.
TIMBER = "56' Arsenal: Jurriën Timber (D) for Ben White (RB)"
HINCAPIE = "56' Arsenal: Piero Hincapié (D) for Riccardo Calafiori (LB)"
LARSEN = "67' Crystal Palace: Jørgen Strand Larsen (unknown) for Eddie Nketiah (F)"

HEADS = {
    formats.parse_case: "CASE home 1\nPROPOSE NONE\n",
    parse_notes: "NOTES Arsenal 1\nQUIET other | a\n",
    parse_sofar: "SOFAR 1 60 0-0\nCHANGE 56' Arsenal: a for b | forced | c\n",
    formats.parse_wildcard: "WILDCARD 1 against away\nFRAGILE Scoring | a, likely to rise | small-sample | b\n",
    formats.parse_rulings: "# a comment\n# another\n",
}


@pytest.mark.parametrize(
    "parse, line",
    [
        (formats.parse_case, "PROPOSE home_rate +5 context | x | sheet: Style"),
        (formats.parse_case, "KILL | x"),
        (parse_notes, "FACT availability confirmed | a | b | 2026-12-26"),
        (parse_notes, "QUIET other | x"),
        (parse_sofar, "CHANGE 56' Arsenal: a for b | forced | c"),
        (formats.parse_wildcard, "FRAGILE Scoring | a, likely to rise | small-sample | b"),
        (formats.parse_rulings, "RULING accept away_rate -6 lineup | r | case-home.md#1"),
    ],
)
def test_an_empty_field_anywhere_is_an_error(tmp_path, parse, line):
    head = "CASE home 1\n\n" if line.startswith("PROPOSE") else HEADS[parse]
    tail = {formats.parse_wildcard: "ROUTE\nText.\n", parse_notes: NOTHING_FOUND}.get(parse, "")
    tail = "KILL | x\n" if line.startswith("PROPOSE") else tail
    parse(write(tmp_path, "file.md", f"{head}{line}\n{tail}"))
    parts = line.split(" | ")
    bad = [f"{line} |", f"{line} | "]
    for at in range(1, len(parts)):
        bad.append(" | ".join(parts[:at]) + " | | " + " | ".join(parts[at:]))
        bad.append(" | ".join([*parts[:at], "", *parts[at + 1 :]]))
    for text in bad:
        with pytest.raises(GolazoError, match=r"^file\.md:3: "):
            parse(write(tmp_path, "file.md", f"{head}{text}\n{tail}"))


def test_a_bar_inside_a_field_is_not_a_separator(tmp_path):
    text = "CASE home 1\nPROPOSE home_rate +5 context | x|y | sheet: Style\nKILL | x\n"
    assert formats.parse_case(write(tmp_path, "case-home.md", text)).proposals[0].fact == "x|y"


@pytest.mark.parametrize(
    "parse, line",
    [
        (parse_notes, "a) FACT availability confirmed | a | b | 2026-12-26"),
        (parse_notes, "Topic: QUIET other | x"),
        (parse_sofar, "At 56': CHANGE 56' Arsenal: a for b | forced | c"),
        (parse_sofar, "CHANGED 56' Arsenal: a for b | forced | c"),
        (parse_sofar, "Now SOFAR 1 60 | 0-0"),
        (formats.parse_wildcard, "a) FRAGILE Scoring | a | b"),
        (formats.parse_wildcard, "The ROUTE | is this"),
        (formats.parse_wildcard, "A WILDCARD 1 | against away"),
        (formats.parse_rulings, "a) RULING accept away_rate -6 lineup | r | case-home.md#1"),
    ],
)
def test_a_keyword_in_the_middle_of_a_line_with_a_bar_is_an_error(tmp_path, parse, line):
    with pytest.raises(GolazoError, match=r"^file\.md:3: "):
        parse(write(tmp_path, "file.md", f"{HEADS[parse]}{line}\nROUTE\nText.\n"))
    if parse is formats.parse_wildcard:
        with pytest.raises(GolazoError, match=r"^file\.md:4: "):
            parse(write(tmp_path, "file.md", f"{HEADS[parse]}ROUTE\n{line}\nText.\n"))


@pytest.mark.parametrize("minute", ["56'", "45+2", "Arsenal"])
def test_a_bad_minute_on_the_first_line_is_named(tmp_path, minute):
    with pytest.raises(GolazoError, match=r"^match-so-far\.md:1: .*whole number"):
        parse_sofar(write(tmp_path, "match-so-far.md", f"SOFAR 1 {minute} 0-0\n"))


def test_a_second_kill_line(tmp_path):
    message = case_error(tmp_path, f"CASE home 1\n{GOOD_LINE}\nKILL | a\nKILL | b\n")
    assert message == "case-home.md:4: a second KILL line"


@pytest.mark.parametrize("parse", [formats.parse_case, parse_notes, parse_sofar, formats.parse_wildcard])
@pytest.mark.parametrize("text", ["", " \n\r\n", "# a comment\n"])
def test_a_file_without_its_first_line(tmp_path, parse, text):
    with pytest.raises(GolazoError, match=r"^file\.md:1: .*'[A-Z]+ <"):
        parse(write(tmp_path, "file.md", text))


def test_blank_lines_before_the_first_line_are_counted(tmp_path):
    assert case_error(tmp_path, "\n\nCASE home 1\nPROPOSE NONE\nPROPOSE NONE\n").startswith("case-home.md:5: ")


def test_a_byte_order_mark_and_bytes_that_are_not_utf8(tmp_path):
    path = tmp_path / "case-home.md"
    path.write_bytes(b"\xef\xbb\xbf" + CASE.encode())
    with pytest.raises(GolazoError, match=r"^case-home\.md:1: .*ufeff"):
        formats.parse_case(path)
    path.write_bytes(b"CASE home 1\r\nPROPOSE NONE\r\ncaf\xe9\r\n")
    with pytest.raises(GolazoError, match=r"^case-home\.md:3: not UTF-8 text$"):
        formats.parse_case(path)


@pytest.mark.parametrize(
    "line",
    [
        "ruling accept away_rate -6 lineup | a | case-home.md#1",
        "RULING Accept away_rate -6 lineup | a | case-home.md#1",
        "RULING accept away_rate 6 lineup | a | case-home.md#1",
        "RULING accept goals -6 lineup | a | case-home.md#1",
        "RULING accept away_rate -6 vibes | a | case-home.md#1",
        "RULING accept away_rate -6 lineup | a | b | case-home.md#1",
        "RULING accept away_rate -6 lineup | a | notes-home.md#1",
        "RULING accept away_rate -6 lineup | a | case-home.md#01",
        "\ufeff# no proposals",
    ],
)
def test_more_bad_ruling_lines(tmp_path, line):
    with pytest.raises(GolazoError, match=r"^rulings\.md:2: "):
        formats.parse_rulings(write(tmp_path, "rulings.md", f"# a comment\n{line}\n"))


@pytest.mark.parametrize(
    "line",
    [
        "fact availability confirmed | a | b | 2026-12-26",
        "FACT availability confirmed | a | b | 26 December",
        "FACT availability confirmed | a | b | 20261226",
        "FACT availability confirmed | a | b | c | 2026-12-26",
        "FACT availability confirmed |  | b | 2026-12-26",
        "QUIET manager",
        "QUIET manager | a | b",
        "NOTES Arsenal 1",
    ],
)
def test_more_bad_notes_lines(tmp_path, line):
    with pytest.raises(GolazoError, match=r"^notes-home\.md:2: "):
        parse_notes(write(tmp_path, "notes-home.md", f"NOTES Arsenal 1\n{line}\n"))


@pytest.mark.parametrize(
    "line",
    # The four fields of the form before this one, too few, an empty one, the keyword in small letters.
    [
        "CHANGE 56 Arsenal | a | forced | b",
        "CHANGE 56' Arsenal: a for b | forced",
        "CHANGE | forced | b",
        "CHANGE 56' Arsenal: a for b | brave | c",
        "change 56' Arsenal: a for b | forced | c",
        "SOFAR 1 60 0-0",
        f"CHANGE {'9' * 5000} | forced",
    ],
)
def test_bad_change_lines(tmp_path, line):
    with pytest.raises(GolazoError, match=r"^match-so-far\.md:2: "):
        parse_sofar(write(tmp_path, "match-so-far.md", f"SOFAR 1 60 0-0\n{line}\n"))


@pytest.mark.parametrize(
    "body, line",
    [
        ("Some prose.\nROUTE\nText.\n", 2),
        ("FRAGILE Scoring | a | small-sample | b | c\nROUTE\nText.\n", 2),
        ("ROUTE\nText.\nROUTE\nMore.\n", 4),
        ("ROUTE\nText.\nFRAGILE Scoring | a | small-sample | b\n", 4),
        ("## ROUTE\nText.\n", 2),
    ],
)
def test_the_wildcard_marker_lines(tmp_path, body, line):
    with pytest.raises(GolazoError, match=rf"^wildcard\.md:{line}: "):
        formats.parse_wildcard(write(tmp_path, "wildcard.md", f"WILDCARD 1 against away\n{body}"))


def test_a_route_of_250_words_over_several_lines(tmp_path):
    text = "WILDCARD 1 against draw\nROUTE\n\n" + ("word " * 125 + "\n") * 2
    assert formats.parse_wildcard(write(tmp_path, "wildcard.md", text)).route == " ".join(["word"] * 250)


def test_check_reads_the_notes_and_the_match_so_far(tmp_path):
    run = run_folder(tmp_path, state="live-60")
    write(run, "notes-home.md", f"NOTES Crystal Palace 1\n{NOTHING_FOUND}")
    write(run, "notes-away.md", f"NOTES Arsenal 401878735\nProse.\n{NOTHING_FOUND}")
    write(run, "match-so-far.md", "SOFAR 2 60 0-0\n")
    (run / "wildcard.md").mkdir()
    first, second, third, fourth = formats.check_run(run)
    assert first == "notes-home.md:1: event id 1 is not this match (401878735)"
    assert second.startswith("notes-away.md:2: ")
    assert third == "match-so-far.md:1: event id 2 is not this match (401878735)"
    assert fourth.startswith("wildcard.md: cannot read the file")


def test_check_outside_a_run_folder(tmp_path, capsys):
    assert cli.main(["check", str(tmp_path)]) == 1
    assert "no match.json" in capsys.readouterr().err


def test_check_lists_every_bad_line_of_a_file(tmp_path, capsys):
    run = run_folder(tmp_path)
    write(
        run,
        "case-home.md",
        "CASE home 401878735\nPROPOSE away_rate 6 lineup | a | sheet: Style\n"
        "PROPOSE goals -6 lineup | a | sheet: Style\nPROPOSE away_rate +6 lineup | a | sheet: Style\n\nKILL: x\n",
    )
    problems = formats.check_run(run)
    assert [p.split(" ")[0] for p in problems] == [f"case-home.md:{n}:" for n in (2, 3, 6, 4)]
    assert "size" in problems[0] and "target" in problems[1]
    assert problems[3] == "case-home.md:4: home may not propose away_rate up"
    assert cli.main(["check", str(run)]) == 1
    assert capsys.readouterr().err.splitlines() == problems
    with pytest.raises(GolazoError, match=r"^case-home\.md:2: "):
        formats.parse_case(run / "case-home.md")


def test_check_lists_the_bad_lines_of_every_file(tmp_path):
    run = run_folder(tmp_path)
    write(run, "notes-home.md", f"NOTES Crystal Palace 401878735\nProse.\n{NOTHING_FOUND}")
    write(run, "wildcard.md", "WILDCARD 401878735 against away\nFRAGILE Vibes | a | small-sample | b\nROUTE\nText.\n")
    first, second = formats.check_run(run)
    assert first.startswith("notes-home.md:2: ") and second.startswith("wildcard.md:2: ")


@pytest.mark.parametrize(
    "name, text, lines",
    [
        # A bad first line does not hide the lines under it, nor itself when it is a machine line.
        ("case-home.md", "CASE home\nPROPOSE away_rate 6 lineup | a | sheet: Style\nKILL | x\n", [1, 2]),
        (
            "case-home.md",
            "PROPOSE away_rate 6 lineup | a | sheet: Style\nPROPOSE home_rate -6 lineup | a | sheet: Style\nKILL | x\n",
            [1, 1, 2],
        ),
        ("case-home.md", "# Home\nCASE home 401878735\nPROPOSE NONE\nKILL | x\n", [1, 2]),
        ("case-home.md", "CASE sideways 999\nPROPOSE NONE\nKILL | x\n", [1, 1]),
        # A malformed PROPOSE still counts as one: no "no PROPOSE line" beside it, and it has a place in the limit.
        ("case-home.md", "CASE home 401878735\npropose away_rate -6 lineup | a | sheet: Style\nKILL | x\n", [2]),
        (
            "case-home.md",
            "CASE home 401878735\nPROPOSE x\n" + "PROPOSE away_rate -1 lineup | a | sheet: Style\n" * 3 + "KILL | x\n",
            [2, 5],
        ),
        ("case-home.md", "CASE home 401878735\n\nProse.\nKILL\n", [4, 1]),
        ("case-home.md", "", [1]),
        ("notes-away.md", f"NOTES Arsenal 401878735\nFACT mood confirmed | a | b | c\nProse.\n{NOTHING_FOUND}", [2, 3]),
        # A malformed line still covers its topic: no "no FACT and no QUIET line for manager" beside it.
        ("notes-away.md", "NOTES Arsenal 401878735\n" + NOTHING_FOUND.replace(" | nothing found", ""), [2, 3, 4, 5]),
        ("match-so-far.md", f"SOFAR 401878735 60\nCHANGE {TIMBER} | brave | b\nCHANGE {LARSEN} | a\n", [1, 2, 3]),
        ("wildcard.md", "WILDCARD 401878735 against away\nProse.\nFRAGILE x\nROUTE\nText.\nROUTE\n", [2, 3, 6]),
        # Without a ROUTE line the prose is the route: one error, not one for each line of it.
        ("wildcard.md", "WILDCARD 401878735 against away\nFRAGILE x\nText.\nMore text.\n", [2, 4]),
        ("wildcard.md", "WILDCARD 401878735 against away\n## ROUTE\nText.\nMore text.\n", [2]),
    ],
)
def test_check_lists_each_bad_line_once(tmp_path, name, text, lines):
    live_file = name == "match-so-far.md"
    run = run_folder(tmp_path, state="live-60" if live_file else "pre-confirmed")
    if live_file:
        # Its CHANGE lines are held to the substitutions, whatever its first line is.
        substitute(run, TIMBER, LARSEN)
    write(run, name, text)
    assert [p.split(" ")[0] for p in formats.check_run(run)] == [f"{name}:{n}:" for n in lines]


TOPICS = ["availability", "selection", "manager", "player-xg"]


def no_line_for(topic):
    return (
        f"notes-home.md:1: no FACT and no QUIET line for {topic}:"
        " add a FACT line, or a QUIET line when nothing was found"
    )


@pytest.mark.parametrize("state", ["pre-expected", "live-60"])
@pytest.mark.parametrize("topic", TOPICS)
def test_notes_that_leave_out_a_topic_are_refused(tmp_path, topic, state):
    run = run_folder(tmp_path, state=state)
    head = "NOTES Crystal Palace 401878735\n"
    left_out = NOTHING_FOUND.replace(f"QUIET {topic} | nothing found\n", "")
    write(run, "notes-home.md", head + left_out)
    assert formats.check_run(run) == [no_line_for(topic)]
    with pytest.raises(GolazoError) as err:
        parse_notes(run / "notes-home.md")
    assert str(err.value) == no_line_for(topic)
    for line in (f"FACT {topic} reported | a | b | 2026-12-26", f"QUIET {topic} | nothing found"):
        write(run, "notes-home.md", f"{head}{left_out}{line}\n")
        assert formats.check_run(run) == []


def test_notes_that_say_nothing_are_refused_for_each_topic(tmp_path):
    run = run_folder(tmp_path)
    for body in ("", "QUIET other | a\n"):
        write(run, "notes-home.md", f"NOTES Crystal Palace 401878735\n{body}")
        assert formats.check_run(run) == [no_line_for(topic) for topic in TOPICS]


def test_a_fact_about_the_opponent_does_not_cover_its_topic(tmp_path):
    run = run_folder(tmp_path)
    rest = NOTHING_FOUND.replace("QUIET availability | nothing found\n", "")

    def problems(statement):
        fact = f"FACT availability reported | {statement} | b | 2026-12-26\n"
        write(run, "notes-home.md", f"NOTES Crystal Palace 401878735\n{rest}{fact}")
        return formats.check_run(run)

    for statement in ("Arsenal: Bukayo Saka out, thigh", "Arsenal's Bukayo Saka out", "Arsenal expected eleven: a"):
        assert problems(statement) == [
            "notes-home.md:1: no FACT and no QUIET line for availability about this team"
            " (a statement that begins with 'Arsenal' is about the opponent):"
            " add a FACT line, or a QUIET line when nothing was found"
        ]
    # However the line is spaced: the parser takes these two as facts.
    theirs = problems("Arsenal: Bukayo Saka out, thigh")
    for line in (
        "FACT availability reported  | Arsenal: a | b | 2026-12-26",
        "FACT availability reported |  Arsenal: a | b | 2026-12-26",
    ):
        write(run, "notes-home.md", f"NOTES Crystal Palace 401878735\n{rest}{line}\n")
        assert formats.check_run(run) == theirs
    # A refused line about the opponent leaves the topic open as well, and the worker hears of both at once.
    write(
        run,
        "notes-home.md",
        f"NOTES Crystal Palace 401878735\n{rest}- FACT availability reported | Arsenal: a | b | 2026-12-26\n",
    )
    bullet, open_topic = formats.check_run(run)
    assert bullet.startswith("notes-home.md:5: expected a FACT or a QUIET line") and [open_topic] == theirs
    # Named later in the statement, or as the start of a longer word, it is this team's own fact.
    for statement in ("Daniel Muñoz out, booked against Arsenal", "Arsenalov out, knee"):
        assert problems(statement) == []
    # The away side's opponent is the home side.
    write(run, "notes-home.md", f"NOTES Crystal Palace 401878735\n{NOTHING_FOUND}")
    theirs = "FACT availability reported | Crystal Palace: a | b | 2026-12-26\n"
    write(run, "notes-away.md", f"NOTES Arsenal 401878735\n{rest}{theirs}")
    [problem] = formats.check_run(run)
    assert problem.startswith("notes-away.md:1: no FACT and no QUIET line for availability about this team (")


def live_folder(tmp_path):
    """Minute 60, 0-2, as the live command leaves it."""
    run = write_run(tmp_path, state="live-60", cases=NO_CASES, wildcard=None)
    state = {
        "minute": 60,
        "home_goals": 0,
        "away_goals": 2,
        "reds": [0, 1],
        "sent_off": [],
        "substitutions": [],
        "on_pitch": {"home": [], "away": []},
    }
    (run / "live.json").write_text(json.dumps(state))
    substitute(run)
    return run


@pytest.mark.parametrize("said", ["12 5-0", "60 2-0", "61 0-2"])
def test_check_holds_the_match_so_far_to_the_live_state(tmp_path, said):
    run = live_folder(tmp_path)
    write(run, "match-so-far.md", f"SOFAR 401878735 {said}\n")
    assert formats.check_run(run) == [
        f"match-so-far.md:1: minute and score {said}, expected 60 0-2, as on the first line of live.md"
    ]
    write(run, "match-so-far.md", "SOFAR 401878735 60 0-2\n")
    assert formats.check_run(run) == []


def test_check_holds_each_change_line_to_a_substitution_in_live_md(tmp_path):
    run = live_folder(tmp_path)
    substitute(run, TIMBER, HINCAPIE, LARSEN)
    change = "CHANGE {} | forced | b\n".format
    whole = change(TIMBER) + change(HINCAPIE) + change(LARSEN)
    word_for_word = (
        "match-so-far.md:{}: the first field must be a line under Substitutions in live.md, word for word, got {!r}"
    ).format

    def problems(body, first="SOFAR 401878735 60 0-2"):
        write(run, "match-so-far.md", f"{first}\n{body}")
        return formats.check_run(run)

    assert problems(whole) == []
    assert problems(change(LARSEN) + change(HINCAPIE) + change(TIMBER)) == []
    # What can hardly be seen makes no difference: how an accent is put together, a run of spaces,
    # and a typographic mark for the plain one after the minute.
    assert "é" in whole and problems(whole.replace("é", "e\u0301").replace("Timber (D)", "Timber  (D)")) == []
    assert problems(whole.replace("56'", "56\u2019").replace("67'", "67\u2032")) == []
    # A substitution left out.
    assert problems(change(TIMBER) + change(LARSEN)) == [f"match-so-far.md:1: no CHANGE line for {HINCAPIE}"]
    # A slip in the copy is one mistake. Its line says what live.md has: here the minute lost its mark,
    # a position was guessed, and a name was shortened.
    for at, right in ((2, TIMBER), (3, HINCAPIE), (4, LARSEN)):
        for slip in (
            right.replace("'", "", 1),
            right.replace("(unknown)", "(F)").replace("(D)", "(CB)"),
            right.replace("Jurriën ", "").replace("Piero ", "").replace("Jørgen Strand ", ""),
        ):
            assert slip != right
            assert problems(whole.replace(right, slip)) == [
                word_for_word(at, slip) + f"; without a CHANGE line: {right}"
            ]
    # An invented one, and one quoted twice with another left out.
    invented = "59' Arsenal: A (F) for B (F)"
    assert problems(whole + change(invented)) == [word_for_word(5, invented)]
    assert problems(change(TIMBER) * 2 + change(LARSEN)) == [
        f"match-so-far.md:3: a second CHANGE line for {TIMBER!r}; without a CHANGE line: {HINCAPIE}"
    ]
    # Two on one line: the line is refused, and both are without one.
    both = f"{TIMBER} and {HINCAPIE}"
    assert problems(change(both) + change(LARSEN)) == [
        word_for_word(2, both),
        f"match-so-far.md:1: no CHANGE line for {TIMBER}; {HINCAPIE} (1 CHANGE line refused above may be among them)",
    ]
    # A line refused for its label still stands for the substitution it quotes: one problem, not two.
    brave = change(LARSEN).replace("forced", "brave")
    [label] = problems(change(TIMBER) + change(HINCAPIE) + brave)
    assert label.startswith("match-so-far.md:4: unknown label 'brave'")
    # The worker has one correction, so a substitution left out is named beside any other problem.
    assert problems(change(TIMBER) + brave) == [
        label.replace(":4:", ":3:"),
        f"match-so-far.md:1: no CHANGE line for {HINCAPIE}",
    ]
    # Nor does a bad label hide what its own line quotes: a line quoted twice, and an invented one.
    again = change(TIMBER).replace("forced", "brave")
    assert problems(change(TIMBER) + again + change(LARSEN)) == [
        label.replace(":4:", ":3:"),
        f"match-so-far.md:3: a second CHANGE line for {TIMBER!r}; without a CHANGE line: {HINCAPIE}",
    ]
    assert problems(whole + change(invented).replace("forced", "brave")) == [
        label.replace(":4:", ":5:"),
        word_for_word(5, invented),
    ]
    # A line in the form before this one is refused for its form, and may be the one that looks left out.
    [form] = problems(change(TIMBER) + change(HINCAPIE) + "CHANGE 67 Crystal Palace | a | forced | b\n")
    assert form.startswith("match-so-far.md:4: expected three fields")
    table, left_out = problems(change(TIMBER) + change(LARSEN) + "\n| a | table |\n")
    assert table.startswith("match-so-far.md:5: a line with '|' must start with CHANGE")
    assert left_out == f"match-so-far.md:1: no CHANGE line for {HINCAPIE}"
    first, left_out = problems(change(TIMBER) + change(LARSEN), first="SOFAR 401878735 60' 0-2")
    assert first.startswith("match-so-far.md:1: the first line must be")
    assert left_out == f"match-so-far.md:1: no CHANGE line for {HINCAPIE}"
    # A line that lost its keyword, or has it in another form, stands for the substitution in it.
    for start in ("", "Change ", "- CHANGE ", "- "):
        [one] = problems(change(TIMBER) + change(HINCAPIE) + f"{start}{LARSEN} | forced | b\n")
        assert one.startswith("match-so-far.md:4: "), start
    # An event copied from live.md with a bar is prose gone wrong, and no substitution.
    for event in ("- 52' Arsenal | shot on target\n", "- 67' Crystal Palace | corner\n"):
        [bar] = problems(whole + "\nLast 15 minutes.\n" + event)
        assert bar.startswith("match-so-far.md:7: a line with '|' must start with CHANGE"), event


def test_check_wants_no_change_line_when_live_md_has_no_substitution(tmp_path):
    run = live_folder(tmp_path)
    assert "\n## Substitutions\n\nnone\n" in (run / "live.md").read_text()
    write(run, "match-so-far.md", "SOFAR 401878735 60 0-2\n\nChances by period.\n")
    assert formats.check_run(run) == []
    # `none` is a line under the heading too, and a worker may take it for one to quote.
    write(run, "match-so-far.md", "SOFAR 401878735 60 0-2\nCHANGE none | like-for-like | b\n")
    assert formats.check_run(run) == [
        "match-so-far.md:2: live.md has no substitutions, so there must be no CHANGE line"
    ]


def test_check_names_a_live_md_it_cannot_use(tmp_path):
    run = live_folder(tmp_path)
    write(run, "match-so-far.md", "SOFAR 401878735 60 0-2\n")
    assert formats.check_run(run) == []
    (run / "live.md").write_bytes(b"LIVE \xff\n")
    [problem] = formats.check_run(run)
    assert problem.startswith("live.md cannot be read: ") and problem.endswith(f"; {NEW_RUN}")
    (run / "live.md").write_text("LIVE 401878735 60 0-2\n\n## Events\n\nnone\n")
    assert formats.check_run(run) == [f"live.md is not as golazo live writes it (no Substitutions section); {NEW_RUN}"]
    (run / "live.md").unlink()
    assert formats.check_run(run) == [f"live.md is missing; {NEW_RUN}"]


@pytest.mark.parametrize("against", ["home", "draw"])
def test_check_holds_the_wild_card_to_the_likeliest_result(tmp_path, against):
    run = write_run(tmp_path, cases=NO_CASES, wildcard=f"WILDCARD 401878735 against {against}\nROUTE\nText.\n")
    assert formats.check_run(run) == [
        f"wildcard.md:1: against {against}, expected against away, the most likely result in the sheet's baseline"
    ]


NEW_RUN = "open a new run with golazo open"


def test_check_names_the_file_a_comparison_needs(tmp_path, capsys):
    run = write_run(tmp_path, cases=NO_CASES)
    (run / "baseline.json").unlink()
    assert formats.check_run(run) == [f"baseline.json is missing; {NEW_RUN}"]
    assert cli.main(["check", str(run)]) == 1
    assert capsys.readouterr() == ("", f"baseline.json is missing; {NEW_RUN}\n")
    # No comparison, no need of it.
    (run / "wildcard.md").unlink()
    assert formats.check_run(run) == []


def test_check_names_a_missing_live_json_once(tmp_path):
    run = write_run(tmp_path, state="live-60", cases=NO_CASES)
    write(run, "match-so-far.md", "SOFAR 401878735 60 0-0\n")
    assert formats.check_run(run) == [f"live.json is missing; {NEW_RUN}"]


@pytest.mark.parametrize("file, damage", [("live.json", {"reds": None}), ("baseline.json", {"rho": None})])
def test_a_problem_with_a_file_of_the_run_begins_with_its_name(tmp_path, file, damage):
    run = live_folder(tmp_path)
    write(run, "wildcard.md", "WILDCARD 401878735 against away\nROUTE\nText.\n")
    (run / file).write_text(json.dumps(json.loads((run / file).read_text()) | damage))
    [problem] = formats.check_run(run)
    assert problem.startswith(f"{file} is not as golazo ") and NEW_RUN in problem


def test_in_a_live_run_the_likeliest_result_is_the_one_in_live_md(tmp_path, monkeypatch):
    # Arsenal were the favourites before kickoff. Palace lead at minute 75.
    run = write_run(tmp_path, state="live-75", cases=NO_CASES)
    ahead = make_summary(state="in", clock=(75, 0), home=make_side("384", "Crystal Palace", eleven("h"), goals=1))
    monkeypatch.setattr("golazo.live.espn.summary", lambda league, event_id, cache=False: ahead)
    live.build_live(run)
    assert "most likely final result: home" in (run / "live.md").read_text()
    assert formats.check_run(run) == [
        "wildcard.md:1: against away, expected against home, the most likely final result in live.md"
    ]
    write(run, "wildcard.md", "WILDCARD 401878735 against home\nROUTE\nText.\n")
    assert formats.check_run(run) == []


def test_check_names_a_baseline_it_cannot_use(tmp_path):
    run = write_run(tmp_path, cases=NO_CASES, baseline={"event_id": "7"})
    [problem] = formats.check_run(run)
    assert "baseline.json is for match 7" in problem


def test_check_holds_the_notes_to_their_team(tmp_path):
    run = run_folder(tmp_path)
    write(run, "notes-home.md", f"NOTES Arsenal 401878735\n{NOTHING_FOUND}")
    write(run, "notes-away.md", f"NOTES arsenal 401878735\n{NOTHING_FOUND}")
    assert formats.check_run(run) == [
        "notes-home.md:1: team 'Arsenal' is not the home team (Crystal Palace)",
        "notes-away.md:1: team 'arsenal' is not the away team (Arsenal)",
    ]
    write(run, "notes-home.md", f"NOTES Crystal Palace 401878735\n{NOTHING_FOUND}")
    write(run, "notes-away.md", f"NOTES Arsenal 401878735\n{NOTHING_FOUND}")
    assert formats.check_run(run) == []


SECTION_SOURCES = [f"sheet: {name}" for name in ("Match", "Baseline", *sheet.SECTIONS)]
NOTES = ["notes-home.md", "notes-away.md"]
LIVE_FILES = ["live.md", "match-so-far.md"]


def case_citing(run, source):
    return write(run, "case-home.md", f"CASE home 401878735\nPROPOSE home_rate +5 tactics | a | {source}\nKILL | x\n")


def unknown_source(source, files):
    return f"case-home.md:2: unknown source {source!r}, expected one of: {', '.join([*SECTION_SOURCES, *files])}"


# The folder has none of the cited files: in a live run the notes are in an earlier run's folder.
@pytest.mark.parametrize(
    "state, sources",
    [
        ("pre-expected", [*SECTION_SOURCES, *NOTES]),
        ("pre-confirmed", NOTES),
        ("half-time", [*SECTION_SOURCES, *NOTES, *LIVE_FILES]),
        ("live-60", [*NOTES, *LIVE_FILES]),
    ],
)
def test_the_sources_a_proposal_may_cite(tmp_path, state, sources):
    run = run_folder(tmp_path, state=state)
    for source in sources:
        case_citing(run, source)
        assert formats.check_run(run) == []


@pytest.mark.parametrize("state, files", [("pre-expected", NOTES), ("live-60", [*NOTES, *LIVE_FILES])])
@pytest.mark.parametrize(
    "source",
    [
        "sheet: Arsenal",
        "sheet: scoring",
        "sheet:Scoring",
        "sheet: Scoring, Timing",
        "Scoring",
        "sheet.md",
        "b",
        "case-away.md",
        "../notes-home.md",
        "notes-home.md, sheet: Players",
    ],
)
def test_a_proposal_may_cite_nothing_else(tmp_path, source, state, files):
    run = run_folder(tmp_path, state=state)
    case_citing(run, source)
    assert formats.check_run(run) == [unknown_source(source, files)]


@pytest.mark.parametrize("name", LIVE_FILES)
def test_the_live_files_are_refused_before_kickoff(tmp_path, name):
    run = run_folder(tmp_path)
    path = case_citing(run, name)
    # Its being there changes nothing: the run's state decides.
    write(run, "live.md", "LIVE\n")
    assert formats.check_run(run) == [unknown_source(name, NOTES)]
    with pytest.raises(GolazoError) as err:
        formats.parse_case(path)
    assert str(err.value) == unknown_source(name, NOTES)
    assert formats.parse_case(path, live=True).proposals[0].source == name


@pytest.mark.parametrize("proposal", ["PROPOSE NONE", GOOD_LINE])
def test_a_case_without_a_kill_line_is_refused(tmp_path, proposal):
    text = f"CASE home 401878735\n{proposal}\n\nProse.\n"
    wanted = "case-home.md:1: no KILL line, a case ends with 'KILL | <the fact that would kill it>'"
    assert case_error(tmp_path, text) == wanted
    assert formats.check_run(run_folder(tmp_path)) == []
    write(tmp_path, "case-home.md", text)
    assert formats.check_run(tmp_path) == [wanted]


def test_every_file_that_rests_on_the_sheet_is_named():
    assert set(rundir.AFTER_SHEET) == {"live.md", "rulings.md", *formats.WORKER_FILES}


@pytest.mark.parametrize(
    "text, counted",
    [
        ("0.44 of them, in 13 matches", ["0.44", "13"]),
        ("It ended 2-1.", ["2-1"]),
        ("a 4-2-3-1", ["4-2-3-1"]),
        ("an xG of 1.69-1.44", ["1.69-1.44"]),
        ("won 6, drawn 3, lost 0", ["won 6, drawn 3, lost 0"]),
        ("Won 6, drawn 3 and lost 0.", ["Won 6, drawn 3 and lost 0"]),
        ("Liverpool 7, 2 and 0", ["7", "2", "0"]),
        ("over 2.5, and after minute 75", ["2.5", "75"]),
        ("**2.83** a match (0.29), and a goal difference of -12", ["2.83", "0.29", "-12"]),
        ("on 2027-01-02", []),
        ("in 0-15, 31-45+ and 76-90+", []),
        ("the 5th, the 77th minute, Starting11, a 13-match run", []),
        ("fifth, with three", []),
        # A dash that an editor or a model sets in place of the hyphen.
        ("2\u20131, and in 76\u201390+", ["2-1"]),
    ],
)
def test_what_counts_as_a_figure(text, counted):
    assert formats.figures(text) == counted


STAND, SCORES = formats.COUNTED_TOPICS[:2]


def read_faults(tmp_path, read, *, state="pre-confirmed", fragile=""):
    """What check says of read.md, in a run with nothing else wrong."""
    run = run_folder(tmp_path, state=state)
    # A ruling's reason has whole numbers in it, and they are no prices.
    write(run, "priced.md", f"| Home win | 39.9 | 40.1 |\n\n40 of 41 matches\n\n## Fragile\n\n{fragile}")
    write(run, "read.md", read)
    return formats.check_run(run)


def test_check_passes_a_read_and_names_it(tmp_path, capsys):
    assert read_faults(tmp_path, READ) == []
    assert cli.main(["check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "OK checked case-home.md, read.md\n"
    # A contrast in style is not always there.
    assert read_faults(tmp_path, READ.replace("### Style\n", "")) == []
    assert read_faults(tmp_path, LIVE_READ, state="live-60") == []


@pytest.mark.parametrize(
    "read, state, starts",
    [
        (READ.replace("# Crystal", "Crystal", 1), "pre-confirmed", ["read.md:1: the first line"]),
        ("", "pre-confirmed", ["read.md:1: the first line", "read.md:1: the ## headings"]),
        (READ.replace("## The wild card\n", ""), "pre-confirmed", ["read.md:1: the ## headings"]),
        (READ.replace("## Headline", "## The headline"), "pre-confirmed", ["read.md:1: the ## headings"]),
        # State now is for a live run, and a live run has it.
        (LIVE_READ, "pre-confirmed", ["read.md:1: the ## headings"]),
        (READ, "live-60", ["read.md:1: the ## headings"]),
        (READ.replace("### What is around this match\n", ""), "pre-confirmed", ["read.md:7: the ### headings"]),
        # A topic in bold is no heading, and nothing under it would be counted.
        (READ.replace("### How each", "**How each"), "pre-confirmed", ["read.md:7: the ### headings"]),
        (READ.replace("\n", "  \r\n"), "pre-confirmed", []),
    ],
)
def test_the_headings_of_a_read(tmp_path, read, state, starts):
    faults = read_faults(tmp_path, read, state=state)
    assert len(faults) == len(starts) and all(map(str.startswith, faults, starts)), faults


def test_a_paragraph_of_a_counted_topic_has_at_most_four_figures(tmp_path):
    assert read_faults(tmp_path, under(STAND, "1, 2, 3 and 4.\n\n5, 6, 7 and 8.")) == []
    for topic in formats.COUNTED_TOPICS:
        # Bullets belong to the paragraph they stand in.
        read = under(topic, "Level.\n\nThe point:\n- 1.10 and 2-1\n- won 6, drawn 3, lost 0, then 13 and 7")
        line = read[: read.index("The point:")].count("\n") + 1
        assert read_faults(tmp_path, read) == [
            f"read.md:{line}: 5 figures in one paragraph, at most 4: 1.10; 2-1; won 6, drawn 3, lost 0; 13; 7"
        ]


def test_the_marker_of_a_numbered_list_is_not_a_figure(tmp_path):
    assert read_faults(tmp_path, under(STAND, "The point:\n1. Won 13.\n2) Lost 7.\n  3. Level at 2-1, with 5.")) == []


def test_team_news_and_the_schedule_are_not_counted(tmp_path):
    crowded = "1, 2, 3, 4, 5 and 6."
    for topic in set(formats.MATCH_TOPICS) - set(formats.COUNTED_TOPICS):
        assert read_faults(tmp_path, under(topic, crowded)) == []


def test_the_counted_topics_have_at_most_sixty_figures_together(tmp_path):
    fours = "\n\n".join(["1, 2, 3 and 4."] * 15)
    assert read_faults(tmp_path, under(STAND, fours)) == []
    [fault] = read_faults(tmp_path, under(SCORES, "One more: 5.", under(STAND, fours)))
    assert fault == f"read.md:13: 61 figures in {', '.join(formats.COUNTED_TOPICS)} together, at most 60"


def test_the_figures_of_a_live_read_are_not_counted(tmp_path):
    crowded = "At 58' and 1-0: 9 shots to 4, 3 on target to 1, 5 corners to 2, 61 to 39."
    assert read_faults(tmp_path, under(SCORES, crowded, LIVE_READ), state="live-60") == []


def test_a_name_with_a_number_in_it_is_not_a_figure(tmp_path):
    # Whatever the match's league, because Schedule has the European matches too.
    text = "Schalke 04 beat 1. FC Union Berlin 2-0, SC Paderborn 07 3-1 and Schalke 04 are on 30 from 17."
    assert read_faults(tmp_path, under(STAND, text)) == []


@pytest.mark.parametrize(
    "heading, text, wrong",
    [
        ("Headline", "| Home win | 40.1 | (39.9) |\n\nPalace 40.1%.", []),
        ("Headline", "| Home win | 40.2 | (39.9) |", ["40.2"]),
        # Rounded: priced.md prints no price without a decimal.
        ("Headline", "Palace win about 40% of the time.", ["40"]),
        ("Headline", "Palace win 45 percent of the time, Arsenal 30 per cent.", ["45", "30"]),
        # The % can stand in the head of the table, and the cells have the number alone.
        ("Headline", "| Home win | 41 | (38) |\n| Draw | 25 (27) |", ["41", "38", "25", "27"]),
        ("Headline", "40.2 here, 40.2 there and 7.5.", ["40.2", "7.5"]),
        ("How it plays out", "| first goal | 41.0 |", ["41.0"]),
        ("How it plays out", "| 0-0 at 60 | 40.1 | 14 |", ["14"]),
        # A model puts the favourite in bold, and Markdown needs no bar at the ends of a row.
        ("Headline", "| Home win | **41** | (**38**) |\n\nPalace win **45**% of the time.", ["41", "38", "45"]),
        ("Headline", "Home win | 41 | 38", ["41", "38"]),
        ("How it plays out", "  | first goal | 41.0 |\nno goals | 6.5 | 14", ["41.0", "6.5", "14"]),
        # A count in a sentence is no price.
        ("Headline", "Three are out for Palace (2) and Arsenal (1).", []),
        # The script may quote the sheet, as with a share from Timing.
        ("How it plays out", "They score 0.26 of their goals late.", []),
        ("The wild card", "It fails 12.3 of the time.", []),
    ],
)
def test_the_prices_of_a_read_are_those_of_priced_md(tmp_path, heading, text, wrong):
    faults = read_faults(tmp_path, under(heading, text))
    assert [fault.split(": ", 1)[1] for fault in faults] == [
        f"{figure} is not a figure of priced.md" for figure in wrong
    ]
    live_read = under(heading, text, LIVE_READ)
    assert len(read_faults(tmp_path, live_read, state="live-60")) == len(wrong)


def test_check_needs_priced_md_beside_a_read(tmp_path):
    run = run_folder(tmp_path)
    write(run, "read.md", READ)
    [problem] = formats.check_run(run)
    assert problem.startswith("priced.md: cannot read the file")


def test_check_counts_the_third_real_read_as_the_design_does():
    runs = Path(__file__).parent.parent / "runs" / "eng.1"
    third = runs / "2026-12-30-aston-villa-v-liverpool" / "071740-pre-expected"
    said = [line for line in formats.check_run(third) if line.startswith("read.md:")]
    assert [line.split(" figures")[0] for line in said] == [
        "read.md:68: 8",
        "read.md:70: 8",
        "read.md:72: 8",
        "read.md:78: 6",
        "read.md:86: 7",
        "read.md:90: 6",
        "read.md:92: 6",
        "read.md:66: 70",
    ]
    second = runs / "2026-12-30-fulham-v-arsenal" / "064142-pre-expected"
    assert [line[:12] for line in formats.check_run(second) if line.startswith("read.md:")] == [
        "read.md:1: t",
        "read.md:25: ",
    ]


SAID = (
    f"{formats.REASON_NOTE}\n"
    "FRAGILE Scoring | a | small-sample | b\n- in the baseline: goals far from xG\n- not in the baseline: a small sample\n"
    "FRAGILE Scoring | c | small-sample | d\n- not in the baseline: a small sample\n"
)
COPIED = (
    f"The route.\n\n{formats.REASON_NOTE}\n\n"
    "- One flag.\n  - in the baseline: goals far from xG\n  - not in the baseline: a small sample\n"
    "- Another flag.\n  - not in the baseline: a small sample"
)
LAST = "\n- Another flag.\n  - not in the baseline: a small sample"


@pytest.mark.parametrize("read, state", [(READ, "pre-confirmed"), (LIVE_READ, "live-60")])
def test_check_passes_a_read_with_the_lines_of_priced_md(tmp_path, read, state):
    assert read_faults(tmp_path, under("The wild card", COPIED, read), state=state, fragile=SAID) == []


@pytest.mark.parametrize(
    "text",
    [
        COPIED.replace("  - in", "* **In").replace("baseline: goals", "baseline:** goals"),
        COPIED.replace("  - ", "> "),
        COPIED.replace("  - ", "  1. "),
        COPIED.replace("  - ", ""),
        COPIED.replace(formats.REASON_NOTE, f'"{formats.REASON_NOTE}"').replace("far from xG", "far from xG."),
    ],
)
def test_check_takes_the_lines_in_another_dress(tmp_path, text):
    assert read_faults(tmp_path, under("The wild card", text), fragile=SAID) == []


@pytest.mark.parametrize(
    "text",
    [
        "The route.",
        COPIED.replace(formats.REASON_NOTE, ""),
        COPIED.replace(LAST, "\n- Another flag."),
        COPIED.replace("- in the baseline: goals", "- not in the baseline: goals"),
        COPIED.replace("a small sample", "a small sample of matches", 1),
        COPIED + "\n  - not checked: set pieces",
        COPIED.replace("  - in the baseline: goals far from xG\n", "") + "\n  - in the baseline: goals far from xG",
    ],
)
def test_check_refuses_a_read_that_changes_what_python_said_of_a_warning(tmp_path, text):
    [fault] = read_faults(tmp_path, under("The wild card", text), fragile=SAID)
    line = READ.splitlines().index("## The wild card") + 1
    assert fault.startswith(
        f"read.md:{line}: The wild card must have these lines of priced.md, each on a line of its own and in this order: "
    )


def test_check_looks_for_the_lines_under_the_wild_card_only(tmp_path):
    [fault] = read_faults(tmp_path, under("What would change this read", COPIED), fragile=SAID)
    assert fault.endswith("; got: none")
    # A read without that heading has a fault already.
    [fault] = read_faults(tmp_path, READ.replace("## The wild card\n", ""), fragile=SAID)
    assert fault.startswith("read.md:1: the ## headings")


def test_check_compares_the_lines_in_a_live_read_too(tmp_path):
    text = under("The wild card", "The route.", LIVE_READ)
    [fault] = read_faults(tmp_path, text, state="live-60", fragile=SAID)
    assert fault.endswith("; got: none")


def test_check_asks_an_older_read_for_no_lines(tmp_path):
    assert read_faults(tmp_path, READ, fragile="FRAGILE Scoring | a | b\n") == []


def test_check_takes_typographic_marks_inside_a_line(tmp_path):
    line = 'not checked: a "new" set-piece keeper - the wind... and Hull\'s pitch'
    printed = f"{formats.REASON_NOTE}\nFRAGILE Scoring | a | other | b\n- {line}\n"
    typed = "not checked: a \u201cnew\u201d set\u2011piece keeper \u2013 the wind\u2026 and Hull\u2019s pitch"
    copied = f"{formats.REASON_NOTE}\n\n- One flag.\n  - {typed}"
    assert read_faults(tmp_path, under("The wild card", copied), fragile=printed) == []

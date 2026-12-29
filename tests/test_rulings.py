import pytest

from golazo import formats, rulings
from golazo.errors import GolazoError
from golazo.formats import Case, Proposal, Ruling
from tests.factory import CASES as CASE_TEXTS
from tests.factory import THIN, write_run


def proposal(file, index, target, size, kind="lineup"):
    return Proposal(file, index, index + 1, target, float(size), kind, "fact", "sheet: Eleven")


def ruling(line, verdict, target, size, kind, ref):
    file, index = ref.split("#")
    return Ruling(line, verdict, target, float(size), kind, "reason", file, int(index))


CASES = {
    "case-home.md": Case(
        "home",
        "1",
        (proposal("case-home.md", 1, "away_rate", -6), proposal("case-home.md", 2, "home_rate", 5, "context")),
        None,
    ),
    "case-away.md": Case("away", "1", (), None),
    "case-open.md": Case("open", "1", (), None),
    "case-tight.md": Case("tight", "1", (proposal("case-tight.md", 1, "tempo", -5, "tactics"),), None),
}
GOOD = [
    ruling(1, "accept", "away_rate", -6, "lineup", "case-home.md#1"),
    ruling(2, "reject", "home_rate", 5, "context", "case-home.md#2"),
    ruling(3, "accept", "tempo", -5, "tactics", "case-tight.md#1"),
]


def swap(index, new):
    return [new if i == index else r for i, r in enumerate(GOOD)]


def test_the_worked_example():
    applied = rulings.validate(CASES, GOOD, live=False)
    assert (applied.home_factor, applied.away_factor, applied.tempo_factor) == pytest.approx((1.0, 0.94, 0.95))
    assert applied.rulings == tuple(GOOD)
    assert rulings.adjusted_rates(0.95, 1.70, applied) == pytest.approx((0.9025, 1.5181), abs=1e-4)


def test_a_shrink_applies_the_smaller_size():
    given = swap(2, ruling(3, "shrink", "tempo", -3, "tactics", "case-tight.md#1"))
    assert rulings.validate(CASES, given, live=False).tempo_factor == pytest.approx(0.97)


def test_no_proposals_and_no_rulings():
    empty = {name: Case(case.brief, "1", (), None) for name, case in CASES.items()}
    applied = rulings.validate(empty, [], live=False)
    assert (applied.home_factor, applied.away_factor, applied.tempo_factor) == (1.0, 1.0, 1.0)


@pytest.mark.parametrize(
    "given, message",
    [
        (
            GOOD + [ruling(4, "accept", "tempo", 3, "tactics", "case-open.md#1")],
            "rulings.md:4: no such proposal case-open.md#1",
        ),
        (
            swap(0, ruling(1, "accept", "home_rate", -6, "lineup", "case-home.md#1")),
            "rulings.md:1: does not match the target and kind of case-home.md#1",
        ),
        (
            swap(0, ruling(1, "accept", "away_rate", -6, "tactics", "case-home.md#1")),
            "rulings.md:1: does not match the target and kind of case-home.md#1",
        ),
        (GOOD[:2], "rulings.md: no ruling for case-tight.md#1"),
        (
            GOOD + [ruling(4, "reject", "tempo", -5, "tactics", "case-tight.md#1")],
            "rulings.md:4: a second ruling for case-tight.md#1",
        ),
        (
            swap(0, ruling(1, "accept", "away_rate", -5, "lineup", "case-home.md#1")),
            "rulings.md:1: accept must repeat the proposed size",
        ),
        (
            swap(0, ruling(1, "shrink", "away_rate", -6, "lineup", "case-home.md#1")),
            "rulings.md:1: shrink must be smaller than the proposal and keep its sign",
        ),
        (
            swap(0, ruling(1, "shrink", "away_rate", -7, "lineup", "case-home.md#1")),
            "rulings.md:1: shrink must be smaller than the proposal and keep its sign",
        ),
        (
            swap(0, ruling(1, "shrink", "away_rate", 3, "lineup", "case-home.md#1")),
            "rulings.md:1: shrink must be smaller than the proposal and keep its sign",
        ),
        (
            swap(1, ruling(2, "reject", "home_rate", 4, "context", "case-home.md#2")),
            "rulings.md:2: reject must repeat the proposed size",
        ),
        (
            swap(1, ruling(2, "accept", "home_rate", 5, "context", "case-home.md#2")),
            "rulings.md:2: over the context cap of 4",
        ),
    ],
)
def test_validation_failures(given, message):
    with pytest.raises(GolazoError) as err:
        rulings.validate(CASES, given, live=False)
    assert str(err.value) == message


def test_an_over_cap_proposal_can_be_shrunk_to_the_cap():
    cases = {**CASES, "case-home.md": Case("home", "1", (proposal("case-home.md", 1, "away_rate", -15),), None)}
    given = [ruling(1, "shrink", "away_rate", -12, "lineup", "case-home.md#1"), GOOD[2]]
    assert rulings.validate(cases, given, live=False).away_factor == pytest.approx(0.88)


def test_an_illegal_proposal_must_be_rejected():
    wrong_way = proposal("case-home.md", 1, "home_rate", -5, "tactics")
    cases = {**CASES, "case-home.md": Case("home", "1", (wrong_way,), None)}
    accepted = [ruling(1, "accept", "home_rate", -5, "tactics", "case-home.md#1"), GOOD[2]]
    with pytest.raises(GolazoError) as err:
        rulings.validate(cases, accepted, live=False)
    assert str(err.value) == "rulings.md:1: case-home.md#1 must be rejected: home may not propose home_rate down"
    rejected = [ruling(1, "reject", "home_rate", -5, "tactics", "case-home.md#1"), GOOD[2]]
    assert rulings.validate(cases, rejected, live=False).home_factor == 1.0


def test_in_play_needs_a_live_run():
    in_play = proposal("case-tight.md", 1, "tempo", -5, "in-play")
    cases = {**CASES, "case-tight.md": Case("tight", "1", (in_play,), None)}
    given = GOOD[:2] + [ruling(3, "accept", "tempo", -5, "in-play", "case-tight.md#1")]
    with pytest.raises(GolazoError, match="must be rejected: in-play is allowed only in a live run"):
        rulings.validate(cases, given, live=False)
    assert rulings.validate(cases, given, live=True).tempo_factor == pytest.approx(0.95)


def test_the_net_cap():
    two = (proposal("case-home.md", 1, "away_rate", -12), proposal("case-home.md", 2, "away_rate", -12))
    cases = {**CASES, "case-home.md": Case("home", "1", two, None)}
    given = [
        ruling(1, "accept", "away_rate", -12, "lineup", "case-home.md#1"),
        ruling(2, "accept", "away_rate", -12, "lineup", "case-home.md#2"),
        GOOD[2],
    ]
    with pytest.raises(GolazoError) as err:
        rulings.validate(cases, given, live=False)
    assert str(err.value) == "rulings.md: net move on away_rate is -22.56%, over the cap of 20"


def test_a_move_exactly_at_the_net_cap_is_allowed():
    ten = proposal("case-open.md", 1, "tempo", 10, "in-play")
    cases = {**CASES, "case-open.md": Case("open", "1", (ten,), None), "case-tight.md": Case("tight", "1", (), None)}
    given = GOOD[:2] + [ruling(3, "accept", "tempo", 10, "in-play", "case-open.md#1")]
    assert rulings.validate(cases, given, live=True).tempo_factor == pytest.approx(1.10)


def test_load_reads_the_folder(tmp_path):
    applied = rulings.load(write_run(tmp_path), live=False)
    assert (applied.away_factor, applied.tempo_factor) == pytest.approx((0.94, 0.95))
    (tmp_path / "case-open.md").unlink()
    with pytest.raises(GolazoError, match="case-open.md"):
        rulings.load(tmp_path, live=False)


def test_every_violation_is_listed_in_rule_order():
    given = [
        ruling(1, "accept", "tempo", 3, "tactics", "case-open.md#1"),
        ruling(2, "accept", "home_rate", 4, "lineup", "case-home.md#2"),
        ruling(4, "accept", "home_rate", 5, "context", "case-home.md#2"),
    ]
    with pytest.raises(GolazoError) as err:
        rulings.validate(CASES, given, live=False)
    assert str(err.value).split("\n") == [
        "rulings.md:1: no such proposal case-open.md#1",
        "rulings.md:2: does not match the target and kind of case-home.md#2",
        "rulings.md:2: accept must repeat the proposed size",
        "rulings.md:4: a second ruling for case-home.md#2",
        "rulings.md:4: over the context cap of 4",
        "rulings.md: no ruling for case-home.md#1",
        "rulings.md: no ruling for case-tight.md#1",
    ]


def test_the_net_counts_an_over_cap_ruling_but_not_one_that_cannot_stand():
    home = (proposal("case-home.md", 1, "away_rate", -15), proposal("case-home.md", 2, "away_rate", -10))
    away = (proposal("case-away.md", 1, "away_rate", -11),)
    cases = {**CASES, "case-home.md": Case("home", "1", home, None), "case-away.md": Case("away", "1", away, None)}
    given = [
        ruling(1, "accept", "away_rate", -15, "lineup", "case-home.md#1"),
        ruling(2, "accept", "away_rate", -10, "lineup", "case-home.md#2"),
        ruling(3, "accept", "away_rate", -10, "lineup", "case-home.md#2"),
        ruling(4, "accept", "away_rate", -11, "lineup", "case-away.md#1"),
        GOOD[2],
    ]
    with pytest.raises(GolazoError) as err:
        rulings.validate(cases, given, live=False)
    assert str(err.value).split("\n") == [
        "rulings.md:1: over the lineup cap of 12",
        "rulings.md:3: a second ruling for case-home.md#2",
        "rulings.md:4: case-away.md#1 must be rejected: away may not propose away_rate down",
        "rulings.md: net move on away_rate is -23.5%, over the cap of 20",  # 0.85 x 0.90
    ]


def test_a_hair_over_the_net_cap_is_refused():
    def judge(second):
        two = (proposal("case-home.md", 1, "away_rate", -12), proposal("case-home.md", 2, "away_rate", second))
        cases = {**CASES, "case-home.md": Case("home", "1", two, None)}
        return rulings.validate(
            cases,
            [
                ruling(1, "accept", "away_rate", -12, "lineup", "case-home.md#1"),
                ruling(2, "accept", "away_rate", second, "lineup", "case-home.md#2"),
                GOOD[2],
            ],
            live=False,
        )

    assert judge(-9.0).away_factor == pytest.approx(0.8008)
    with pytest.raises(GolazoError, match="net move on away_rate is -20.008%, over the cap of 20"):
        judge(-9.1)  # 0.88 x 0.909 = 0.79992


def test_a_move_just_over_the_net_cap_does_not_print_as_the_cap():
    down = tuple(proposal("case-home.md", n, "away_rate", size) for n, size in enumerate((-11.6, -9.5, -0.5), start=1))
    up = proposal("case-away.md", 1, "away_rate", 0.5)
    cases = {**CASES, "case-home.md": Case("home", "1", down, None), "case-away.md": Case("away", "1", (up,), None)}
    given = [
        ruling(n, "accept", p.target, p.size, p.kind, f"{p.case}#{p.index}") for n, p in enumerate((*down, up), start=1)
    ]
    with pytest.raises(GolazoError) as err:
        rulings.validate(cases, [*given, GOOD[2]], live=False)
    assert str(err.value) == "rulings.md: net move on away_rate is -20.00000005%, over the cap of 20"


@pytest.mark.parametrize(
    "text, message",
    [
        (THIN.format(brief="away"), "case-home.md:1: brief 'away' does not belong in case-home.md"),
        (
            CASE_TEXTS["case-home.md"].replace("401878735", "1"),
            "case-home.md:1: event id 1 is not this match (401878735)",
        ),
    ],
)
def test_load_holds_a_case_file_to_its_brief_and_match(tmp_path, text, message):
    run = write_run(tmp_path, cases={"case-home.md": text})
    with pytest.raises(GolazoError) as err:
        rulings.load(run, live=False)
    assert str(err.value) == message
    assert message in formats.check_run(run)


def test_load_refuses_a_source_that_check_refuses(tmp_path):
    text = CASE_TEXTS["case-tight.md"].replace("sheet: Scoreline profile", "sheet: Arsenal")
    run = write_run(tmp_path, cases={"case-tight.md": text})
    with pytest.raises(
        GolazoError, match="^case-tight.md:2: unknown source 'sheet: Arsenal', expected one of: "
    ) as err:
        rulings.load(run, live=False)
    assert formats.check_run(run) == [str(err.value)]


def test_load_takes_the_live_files_as_sources_in_a_live_run(tmp_path):
    text = CASE_TEXTS["case-tight.md"].replace("sheet: Scoreline profile", "live.md")
    run = write_run(tmp_path, state="half-time", cases={"case-tight.md": text})
    assert rulings.load(run, live=True).tempo_factor == pytest.approx(0.95)
    with pytest.raises(GolazoError, match="unknown source 'live.md'"):
        rulings.load(run, live=False)


def test_load_needs_the_rulings(tmp_path):
    with pytest.raises(GolazoError) as err:
        rulings.load(write_run(tmp_path, rulings=None), live=False)
    assert str(err.value) == f"{tmp_path}: rulings.md is missing"


def test_load_reports_malformed_lines_with_the_faults_of_the_others(tmp_path):
    text = (
        "RULING accept away_rate -6 | no kind | case-home.md#1\n"
        "RULING accept home_rate +5 context | over its cap | case-home.md#2\n"
        "RULING acept tempo -5 tactics | a typo | case-tight.md#1\n"
    )
    with pytest.raises(GolazoError) as err:
        rulings.load(write_run(tmp_path, rulings=text), live=False)
    first, second, third, fourth = str(err.value).split("\n")
    assert first.startswith("rulings.md:1: expected 'RULING ")
    assert second.startswith("rulings.md:3: unknown verdict 'acept'")
    assert third == "rulings.md:2: over the context cap of 4"
    assert fourth == (
        "rulings.md: not checked while a line is malformed: that every proposal has a ruling, and the net caps"
    )

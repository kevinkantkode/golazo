import re
from pathlib import Path

PACKAGE = Path(__file__).parent.parent / "golazo"


def test_only_the_data_package_imports_requests():
    offenders = [
        str(path.relative_to(PACKAGE))
        for path in PACKAGE.rglob("*.py")
        if "data" not in path.relative_to(PACKAGE).parts
        and re.search(r"^\s*(import|from)\s+requests\b", path.read_text(), re.M)
    ]
    assert offenders == []


def test_only_backtest_and_record_read_odds():
    offenders = [
        path.name
        for path in PACKAGE.rglob("*.py")
        if path.name not in ("history.py", "backtest.py", "record.py") and "load_odds" in path.read_text()
    ]
    assert offenders == []


def test_only_the_gap_command_reads_the_odds_of_a_match():
    # Not history._result_odds, which reads the season file.
    users = sorted(path.name for path in PACKAGE.rglob("*.py") if re.search(r"(?<!_)result_odds\b", path.read_text()))
    assert users == ["espn.py", "gap.py"]

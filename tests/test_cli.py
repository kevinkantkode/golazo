import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from golazo import backtest, cli


def test_version(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == "golazo 0.1.0"


@pytest.mark.parametrize("args", [[], ["sheet"], ["nonsense"]])
def test_a_usage_error_exits_2(args, capsys):
    try:
        code = cli.main(args)
    except SystemExit as stop:
        code = stop.code
    assert code == 2
    assert "usage" in capsys.readouterr().err.lower()


@pytest.mark.parametrize("args", [["open", "arsenal", "fulham"], ["score"]])
def test_a_working_directory_that_is_gone_is_an_error(args, monkeypatch, capsys):
    def gone():
        raise FileNotFoundError("no working directory")

    monkeypatch.setattr(Path, "cwd", gone)
    assert cli.main(args) == 1
    assert capsys.readouterr().err == (
        "the current folder cannot be used: no working directory; go to the golazo repository and try again\n"
    )


def test_the_backtest_uses_the_utc_date(monkeypatch, capsys):
    seen: list[date] = []

    def report(league, season, half_life, goal_weight, xg_weight, *, today):
        seen.append(today)
        return ""

    monkeypatch.setattr(backtest, "season_report", report)
    assert cli.main(["backtest", "eng.1", "2025"]) == 0
    assert seen == [datetime.now(UTC).date()]


def test_the_module_runs_the_command(tmp_path):
    ran = subprocess.run(
        [sys.executable, "-m", "golazo.cli", "check", str(tmp_path)], capture_output=True, text=True, check=False
    )
    assert (ran.returncode, ran.stdout) == (1, "") and "no match.json" in ran.stderr

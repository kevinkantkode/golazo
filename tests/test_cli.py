import pytest

from golazo import cli


def test_version(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == "golazo 0.1.0"


def test_no_command_exits_1(capsys):
    assert cli.main([]) == 1
    assert "usage" in capsys.readouterr().err.lower()

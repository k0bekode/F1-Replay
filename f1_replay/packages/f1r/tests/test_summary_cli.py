"""f1r.info() and the f1r command line."""

from __future__ import annotations

import pytest

import f1r
from f1r.__main__ import main


@pytest.fixture
def saved(tmp_path, sample_document):
    return f1r.write_document(sample_document, tmp_path / "t.f1r")


def test_info_summary(saved):
    text = f1r.info(saved)
    assert "t.f1r" in text and "f1r.v2" in text
    assert "2026 Round 3 Test Grand Prix" in text
    assert "s0  qualifying  2 drivers  10.0 s" in text
    assert "s1  race  1 driver  10.0 s" in text


def test_cli_info(saved, capsys):
    assert main(["info", str(saved)]) == 0
    assert "Test Grand Prix" in capsys.readouterr().out


def test_cli_verify_ok(saved, capsys):
    assert main(["verify", str(saved)]) == 0 and "OK" in capsys.readouterr().out


def test_cli_verify_bad_file(tmp_path, capsys):
    bad = tmp_path / "bad.f1r"
    bad.write_bytes(b"not a zip")
    assert main(["verify", str(bad)]) == 1
    assert "not a valid ZIP" in capsys.readouterr().err


def test_cli_missing_file(tmp_path, capsys):
    assert main(["info", str(tmp_path / "nope.f1r")]) == 1
    assert "nope.f1r" in capsys.readouterr().err


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    assert stop.value.code == 0 and f1r.__version__ in capsys.readouterr().out

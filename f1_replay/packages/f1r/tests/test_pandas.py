"""Optional pandas export."""

from __future__ import annotations

import sys

import pytest

from f1r import Driver, Session

pd = pytest.importorskip("pandas")


def test_driver_frame_has_gaps_for_missing(sample_document):
    df = Driver(sample_document.sessions[0].drivers[0]).to_pandas()
    assert len(df) == 5
    assert pd.isna(df["speed_kmh"][3]) and df["speed_kmh"][4] == 250.0
    assert df["gear"].dtype == "Int64" and pd.isna(df["gear"][3]) and df["gear"][4] == 7
    assert df["brake_applied"].dtype == "boolean" and bool(df["brake_applied"][1]) is True
    assert df["timestamp"].tolist() == [0.0, 1.0, 2.0, 3.0, 4.0]


def test_session_frame_stacks_drivers(sample_document):
    df = Session(sample_document.sessions[0]).to_pandas()
    assert df.columns[0] == "driver" and set(df["driver"]) == {"VER"}  # DNS has 0 rows


def test_driver_with_no_samples_gives_empty_frame(sample_document):
    assert len(Driver(sample_document.sessions[0].drivers[1]).to_pandas()) == 0


def test_missing_pandas_message(monkeypatch, sample_document):
    monkeypatch.setitem(sys.modules, "pandas", None)
    with pytest.raises(ImportError, match=r"f1r\[pandas\]"):
        Driver(sample_document.sessions[0].drivers[0]).to_pandas()

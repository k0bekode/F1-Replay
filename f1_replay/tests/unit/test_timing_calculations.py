"""Unit tests for gap_calculation and interval_calculation modules."""

from __future__ import annotations

from f1_replay.timing.gap_calculation import calculate_gap_to_leader
from f1_replay.timing.interval_calculation import calculate_interval


def test_calculate_gap_to_leader_normal_cases() -> None:
    assert calculate_gap_to_leader(None, None, driver_gap_seconds=0.0) == "Leader"
    assert calculate_gap_to_leader(None, None, driver_gap_seconds=7.863) == "+7.863"
    assert calculate_gap_to_leader(107.863, 100.0) == "+7.863"
    assert calculate_gap_to_leader(100.0, 100.0) == "Leader"


def test_calculate_gap_to_leader_edge_and_boundary_cases() -> None:
    assert calculate_gap_to_leader(None, 100.0) == "--"
    assert calculate_gap_to_leader(100.0, None) == "--"
    assert calculate_gap_to_leader(95.0, 100.0) == "Leader"


def test_calculate_interval_normal_cases() -> None:
    assert calculate_interval(1, 100.0, 100.0) == "Leader"
    assert calculate_interval(2, None, None, interval_seconds=0.450) == "+0.450"
    assert calculate_interval(2, 105.450, 105.000) == "+0.450"


def test_calculate_interval_edge_and_boundary_cases() -> None:
    assert calculate_interval(2, None, 105.000) == "--"
    assert calculate_interval(2, 105.000, None) == "--"
    assert calculate_interval(2, 100.000, 105.000) == "+0.000"
    assert calculate_interval(2, None, None, interval_seconds=0.0) == "+0.000"

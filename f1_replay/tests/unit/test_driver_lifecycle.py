"""Unit tests for driver_lifecycle state machine and badge resolution."""

from __future__ import annotations

from dataclasses import replace

from f1_replay.models.race_timing import DriverStatusEvent, PitVisit
from f1_replay.models.replay_loading import DriverReplaySample, DriverReplaySeries
from f1_replay.timing.driver_lifecycle import (
    DriverLifecycleState,
    compute_fastest_lap_driver_code,
    determine_driver_lifecycle,
    resolve_outside_statuses,
)


def _make_driver(
    driver_code: str,
    timestamps: list[float],
    lap_times: list[float | None] | None = None,
) -> DriverReplaySeries:
    samples = []
    for idx, ts in enumerate(timestamps):
        lap_time = lap_times[idx] if lap_times and idx < len(lap_times) else None
        samples.append(
            DriverReplaySample(
                timestamp=ts,
                x_coordinate=0.0,
                y_coordinate=0.0,
                speed_kmh=200.0,
                lap_number=1,
                race_position=1,
                last_lap_time_seconds=lap_time,
            )
        )
    return DriverReplaySeries(
        driver_code=driver_code,
        driver_name="Test Driver",
        team_name="Ferrari",
        team_colour="#FF0000",
        samples=tuple(samples),
    )


def test_determine_driver_lifecycle_active() -> None:
    driver = _make_driver("VER", [10.0, 20.0, 30.0, 3600.0])
    sample = driver.samples[0]
    state = determine_driver_lifecycle(driver, sample, 10.0, 3600.0)
    assert state is DriverLifecycleState.ACTIVE


def test_determine_driver_lifecycle_pitting() -> None:
    driver = _make_driver("VER", [10.0, 20.0, 3600.0])
    driver = replace(driver, pit_visits=(PitVisit(1, 10.0, 30.0),))
    pit_sample = DriverReplaySample(
        timestamp=10.0,
        x_coordinate=0.0,
        y_coordinate=0.0,
        speed_kmh=10.0,
        lap_number=1,
        race_position=2,
    )
    state = determine_driver_lifecycle(driver, pit_sample, 10.0, 3600.0)
    assert state is DriverLifecycleState.PITTING


def test_determine_driver_lifecycle_retired() -> None:
    # Only the timestamped retirement event establishes retirement.
    driver = _make_driver("HAM", [10.0, 20.0, 500.0])
    driver = replace(driver, status_events=(DriverStatusEvent(510.0, "retired"),))
    sample = driver.samples[-1]
    # At t=550.0, ham is retired
    state = determine_driver_lifecycle(driver, sample, 550.0, 3600.0)
    assert state is DriverLifecycleState.RETIRED


def test_retired_driver_never_pitting() -> None:
    driver = _make_driver("HAM", [10.0, 20.0, 500.0])
    driver = replace(driver, status_events=(DriverStatusEvent(510.0, "retired"),))
    # Low speed sample at retirement point
    pit_sample = DriverReplaySample(
        timestamp=500.0,
        x_coordinate=0.0,
        y_coordinate=0.0,
        speed_kmh=0.0,
        lap_number=1,
        race_position=5,
    )
    state = determine_driver_lifecycle(driver, pit_sample, 550.0, 3600.0)
    assert state is DriverLifecycleState.RETIRED
    badges = resolve_outside_statuses(state, "HAM", "VER")
    assert badges == ()


def test_compute_fastest_lap_driver_code() -> None:
    d1 = _make_driver("VER", [100.0], [80.5])
    d2 = _make_driver("NOR", [100.0], [79.2])
    fastest = compute_fastest_lap_driver_code((d1, d2), 150.0)
    assert fastest == "NOR"

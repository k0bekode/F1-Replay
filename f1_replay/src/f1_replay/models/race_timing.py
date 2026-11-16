"""Recorded race events, in seconds from the shared race start (not wall time)."""

from dataclasses import dataclass
from math import isfinite


# 
# - driver_lifecycle.py ("from f1_replay.models.race_timing import FastestLapEvent, PitTimer")
# - page_controller.py ("from f1_replay.models.race_timing import PitTimer")
# - race_timing.py ("from f1_replay.models.race_timing import (")
# - replay_loading.py ("from f1_replay.models.race_timing import (")
# - replay_repository.py ("from f1_replay.models.race_timing import (")
# - replay_session_loader.py ("from f1_replay.models.race_timing import (")


def _time(value: float | None) -> None:
    if value is not None and (not isfinite(value) or value < 0):
        raise ValueError("race timestamps must be finite and non-negative")


@dataclass(frozen=True, slots=True)
class LapCompletion:
    lap_number: int
    timestamp: float
    position: int | None = None
    lap_time_seconds: float | None = None
    counts_for_fastest: bool = True
    sector_1_seconds: float | None = None
    sector_2_seconds: float | None = None
    sector_3_seconds: float | None = None
    counts_for_sector_records: bool = True
    sector_1_timestamp: float | None = None
    sector_2_timestamp: float | None = None
    sector_3_timestamp: float | None = None

    def __post_init__(self) -> None:
        _time(self.timestamp)
        _time(self.sector_1_timestamp)
        _time(self.sector_2_timestamp)
        _time(self.sector_3_timestamp)
        if self.lap_number < 1:
            raise ValueError("completed lap number must be positive")


@dataclass(frozen=True, slots=True)
class TyreCompoundUpdate:
    """Recorded compound from this instant; None explicitly means unknown."""

    timestamp: float
    compound: str | None
    source: str = "lap timing"

    def __post_init__(self) -> None:
        _time(self.timestamp)
        if self.compound not in {None, "SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"}:
            raise ValueError("unsupported tyre compound")


@dataclass(frozen=True, slots=True)
class FastestLapEvent:
    timestamp: float
    driver_code: str
    lap_number: int
    lap_time_seconds: float


@dataclass(frozen=True, slots=True)
class DriverTimingUpdate:
    """Snapshot of fields already received at timestamp; never backfilled."""

    timestamp: float
    position: int | None = None
    gap_to_leader: str | None = None
    interval_to_ahead: str | None = None
    completed_laps: int | None = None
    leader_number: str | None = None
    ahead_number: str | None = None
    position_timestamp: float = 0.0


@dataclass(frozen=True, slots=True)
class DriverStatusEvent:
    timestamp: float
    status: str
    source: str = "timing feed"

    def __post_init__(self) -> None:
        _time(self.timestamp)
        if self.status not in {"racing", "stopped", "retired", "finished", "dns"}:
            raise ValueError("unsupported recorded driver status")


@dataclass(frozen=True, slots=True)
class PitVisit:
    """One lane visit, not stationary service time. Missing boundaries stay None."""

    visit_id: int
    entry_timestamp: float | None
    exit_timestamp: float | None = None
    entry_lap: int | None = None
    exit_lap: int | None = None
    source: str = "lap timing"
    active_from: float = 0.0
    # End of reliable evidence for an unclosed visit (e.g. terminal event/end).
    observed_until: float | None = None

    def __post_init__(self) -> None:
        for value in (
            self.entry_timestamp,
            self.exit_timestamp,
            self.active_from,
            self.observed_until,
        ):
            _time(value)
        if self.visit_id < 1:
            raise ValueError("visit_id must be positive")
        if (
            self.entry_timestamp is not None
            and self.exit_timestamp is not None
            and self.exit_timestamp < self.entry_timestamp
        ):
            raise ValueError("pit exit cannot precede entry")

    @property
    def duration_seconds(self) -> float | None:
        if self.entry_timestamp is None or self.exit_timestamp is None:
            return None
        return self.exit_timestamp - self.entry_timestamp


@dataclass(frozen=True, slots=True)
class PitTimer:
    label: str = ""
    elapsed_seconds: float | None = None
    visit_id: int | None = None
    entry_timestamp: float | None = None
    exit_timestamp: float | None = None
    duration_seconds: float | None = None

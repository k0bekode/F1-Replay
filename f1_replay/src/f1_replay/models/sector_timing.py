"""Shared, UI-independent live sector timing presentation contract."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite


# 
# - driver_view.py ("from f1_replay.models.sector_timing import DriverSectorFrame")
# - driver_view_adapter.py ("from f1_replay.models.sector_timing import DriverSectorFrame")
# - live_sector_timing.py ("from f1_replay.models.sector_timing import (")
# - page_controller.py ("from f1_replay.models.sector_timing import DriverSectorFrame")
# - replay_page.py ("from f1_replay.models.sector_timing import DriverSectorFrame")
# - sector_progress_pills.py ("from f1_replay.models.sector_timing import DriverSectorFrame, SectorPerformance")
# - sector_times_card.py ("from f1_replay.models.sector_timing import DriverSectorFrame, SectorPerformance")


class SectorPerformance(str, Enum):
    NOT_SET = "not_set"
    SESSION_BEST = "session_best"
    PERSONAL_BEST = "personal_best"
    MATCHED = "matched"
    SLOWER = "slower"
    INVALID = "invalid"


@dataclass(frozen=True, slots=True)
class SectorProgressFrame:
    number: int
    progress: float = 0.0
    elapsed_seconds: float | None = None
    official_time_seconds: float | None = None
    delta_seconds: float | None = None
    performance: SectorPerformance = SectorPerformance.NOT_SET
    active: bool = False
    completed: bool = False
    completion_token: str = ""

    def __post_init__(self) -> None:
        if self.number not in (1, 2, 3):
            raise ValueError("sector number must be 1, 2, or 3")
        if not isfinite(self.progress) or not 0.0 <= self.progress <= 1.0:
            raise ValueError("sector progress must be finite and between 0 and 1")
        for value in (self.elapsed_seconds, self.official_time_seconds):
            if value is not None and (not isfinite(value) or value < 0):
                raise ValueError("sector times must be finite and non-negative")


@dataclass(frozen=True, slots=True)
class DriverSectorFrame:
    sectors: tuple[SectorProgressFrame, SectorProgressFrame, SectorProgressFrame]
    current_sector: int | None = None
    lap_number: int | None = None
    current_lap_elapsed_seconds: float | None = None
    latest_completion_token: str = ""
    latest_completed_sector: int | None = None
    latest_completed_time_seconds: float | None = None
    latest_completed_performance: SectorPerformance = SectorPerformance.NOT_SET

    @classmethod
    def empty(cls) -> "DriverSectorFrame":
        return cls(tuple(SectorProgressFrame(i) for i in (1, 2, 3)))

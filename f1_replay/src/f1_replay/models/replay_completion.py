"""Immutable contracts for replay transitions and results."""

from __future__ import annotations

from dataclasses import dataclass


# 
# - classification_table.py ("from f1_replay.models.replay_completion import ReplayResultFrame")
# - podium.py ("from f1_replay.models.replay_completion import ReplayResultFrame, ResultEntry")
# - replay_results.py ("from f1_replay.models.replay_completion import ReplayResultFrame")
# - replay_transition.py ("from f1_replay.models.replay_completion import ReplayTransitionFrame")
# - result_builder.py ("from f1_replay.models.replay_completion import (")
# - result_statistics.py ("from f1_replay.models.replay_completion import ReplayResultFrame")


Colour = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class ReplaySessionSummaryFrame:
    event_name: str
    circuit_name: str
    session_name: str
    season: int
    scheduled_time_text: str
    total_laps: int | None
    weather_text: str
    track_points: tuple[tuple[float, float], ...] = ()


@dataclass(frozen=True, slots=True)
class ResultEntry:
    position: int
    driver_number: str
    driver_code: str
    driver_name: str
    team_name: str
    team_colour: Colour
    completed_laps: int
    full_time_seconds: float | None
    status: str = ""
    fastest_lap: bool = False


@dataclass(frozen=True, slots=True)
class ReplayStatistics:
    fastest_lap_seconds: float | None = None
    fastest_lap_driver: str = ""
    fastest_lap_team: str = ""
    fastest_pit_seconds: float | None = None
    fastest_pit_team: str = ""
    total_laps: int | None = None
    race_time_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class ReplayResultFrame:
    title: str
    event_name: str
    session_name: str
    entries: tuple[ResultEntry, ...]
    statistics: ReplayStatistics
    qualifying: bool = False

    def __post_init__(self) -> None:
        if not self.entries:
            raise ValueError("a replay result needs at least one classified driver")


@dataclass(frozen=True, slots=True)
class ReplayTransitionFrame:
    completed: ReplayResultFrame
    next_session: ReplaySessionSummaryFrame

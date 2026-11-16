"""Immutable presentation records consumed by the race replay UI."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite

from f1_replay.models.sector_timing import DriverSectorFrame
from f1_replay.track.circuit_geometry import CircuitGeometry


# 
# - controls.py ("from f1_replay.models.replay_page import ReplayControlsFrame")
# - data_source.py ("from f1_replay.models.replay_page import TimingTowerFrame")
# - demo_timing_source.py ("from f1_replay.models.replay_page import TimingTowerFrame, TimingTowerRowFrame")
# - driver_status_manager.py ("from f1_replay.models.replay_page import DriverBadgeKind")
# - driver_view.py ("from f1_replay.models.replay_page import (")
# - driver_view.py ("from f1_replay.models.replay_page import SelectedDriverFrame")
# - page_controller.py ("from f1_replay.models.replay_page import (")
# - qualifying_timeline.py ("from f1_replay.models.replay_page import ReplayControlsFrame")
# - qualifying_timing_tower.py ("from f1_replay.models.replay_page import TimingTowerRowFrame")
# - race_flag_presentation.py ("from f1_replay.models.replay_page import (")
# - race_state_timeline.py ("from f1_replay.models.replay_page import RaceFlagState")
# - replay_footer.py ("from f1_replay.models.replay_page import ReplayControlsFrame")
# - replay_pause_context.py ("from f1_replay.models.replay_page import RaceReplayPageFrame")
# - selected_driver_summary.py ("from f1_replay.models.replay_page import SelectedDriverFrame")
# - session_information.py ("from f1_replay.models.replay_page import SessionInformationFrame")
# - timing_tower.py ("from f1_replay.models.replay_page import (")
# - timing_tower_driver_badge.py ("from f1_replay.models.replay_page import DriverBadgeKind")
# - timing_tower_mode.py ("from f1_replay.models.replay_page import TimingTowerRowFrame")
# - timing_tower_position_changes.py ("from f1_replay.models.replay_page import PositionMovementDirection")
# - timing_tower_position_marker.py ("from f1_replay.models.replay_page import (")
# - timing_tower_race_status.py ("from f1_replay.models.replay_page import RaceFlagPresentationFrame, RaceFlagState")
# - track_viewport.py ("from f1_replay.models.replay_page import (")


Colour = tuple[int, int, int]
Point = tuple[float, float]


def _require_non_empty(value: str, field_name: str) -> None:
    if not value.strip():
        raise ValueError(f"{field_name} must not be empty")


def _optional_non_negative(value: float | None, field_name: str) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field_name} must be numeric and not Boolean")
    if not isfinite(float(value)) or value < 0:
        raise ValueError(f"{field_name} must be finite and at least 0")


class RaceFlagState(str, Enum):
    """Global circuit condition reconstructed at one replay timestamp."""

    GREEN = "green"
    YELLOW = "yellow"
    SAFETY_CAR = "safety_car"
    VIRTUAL_SAFETY_CAR = "virtual_safety_car"
    VSC_ENDING = "vsc_ending"
    RED_FLAG = "red_flag"
    CHEQUERED = "chequered"


class DriverBadgeKind(str, Enum):
    """Independent timing-tower status badge for one driver."""

    OUT = "out"
    PENALTY = "penalty"
    INVESTIGATION = "investigation"
    PIT = "pit"
    FINISHED = "finished"
    FASTEST_LAP = "fastest_lap"
    STOPPED = "stopped"
    NO_DATA = "no_data"


class PositionMovementDirection(str, Enum):
    UP = "up"
    DOWN = "down"


@dataclass(frozen=True)
class RaceFlagPresentationFrame:
    """Border-only flag styling shared by tower, circuit and status panel."""

    state: RaceFlagState = RaceFlagState.GREEN
    label: str = ""
    circuit_border_colour: Colour = (235, 235, 235)
    tower_border_colour: Colour = (220, 224, 230)
    circuit_flashing: bool = False
    tower_flashing: bool = False
    show_status_panel: bool = False
    sector: int | None = None
    final_lap: bool = False
    final_lap_flashing: bool = False

    def __post_init__(self) -> None:
        if self.sector is not None and self.sector < 1:
            raise ValueError("sector must be positive")
        if self.show_status_panel:
            _require_non_empty(self.label, "label")


@dataclass(frozen=True)
class TimingTowerRowFrame:
    position: int
    driver_code: str
    team_name: str
    team_colour: Colour
    interval_text: str = ""
    tyre_text: str = ""
    status_text: str = ""
    display_position: str | None = None
    outside_statuses: tuple[str, ...] = ()
    sector_statuses: tuple[str, ...] = ()
    timing_lap: int | None = None
    timing_source: str = ""
    pit_timer_text: str = ""
    position_estimated: bool = False
    fastest_lap_time_text: str = ""
    driver_badge: DriverBadgeKind | None = None
    driver_badges: tuple[DriverBadgeKind, ...] = ()
    driver_badge_reason: str = ""
    previous_position: int | None = None
    movement_direction: PositionMovementDirection | None = None
    movement_progress: float = 1.0
    sector_timing: DriverSectorFrame = DriverSectorFrame.empty()

    def __post_init__(self) -> None:
        if self.position < 1:
            raise ValueError("position must be at least 1")
        _require_non_empty(self.driver_code, "driver_code")
        _require_non_empty(self.team_name, "team_name")
        if self.display_position is not None:
            _require_non_empty(self.display_position, "display_position")
        if len(self.outside_statuses) > 2:
            raise ValueError("a timing tower row supports at most two outside statuses")
        if len(self.driver_badges) > 2:
            raise ValueError("a timing tower row supports at most two driver badges")
        if len(self.sector_statuses) not in (0, 3):
            raise ValueError(
                "sector_statuses must be empty or contain exactly three sectors"
            )
        if self.previous_position is not None and self.previous_position < 1:
            raise ValueError("previous_position must be at least 1")
        if not 0 <= self.movement_progress <= 1:
            raise ValueError("movement_progress must be between 0 and 1")


@dataclass(frozen=True)
class TimingTowerFrame:
    rows: tuple[TimingTowerRowFrame, ...]
    current_lap: int | None
    total_laps: int | None
    timing_label: str = "INTERVAL"
    selected_driver_code: str | None = None
    session_mode: str = "race"
    qualifying_part: str | None = None
    qualifying_time_remaining_seconds: float | None = None
    race_flag: RaceFlagPresentationFrame = RaceFlagPresentationFrame()

    def __post_init__(self) -> None:
        if not self.rows:
            raise ValueError("timing tower must contain at least one driver")
        if self.current_lap is not None and self.current_lap < 1:
            raise ValueError("current_lap must be at least 1")
        if self.total_laps is not None and self.total_laps < 1:
            raise ValueError("total_laps must be at least 1")
        _require_non_empty(self.timing_label, "timing_label")
        mode = self.session_mode.strip().casefold()
        if mode not in {"race", "sprint", "qualifying"}:
            raise ValueError("session_mode must be race, sprint, or qualifying")
        if mode == "qualifying":
            if self.qualifying_part is None:
                raise ValueError("qualifying_part is required in qualifying mode")
            part = self.qualifying_part.strip().upper()
            if part not in {"Q1", "Q2", "Q3"}:
                raise ValueError("qualifying_part must be Q1, Q2, or Q3")
            _optional_non_negative(
                self.qualifying_time_remaining_seconds,
                "qualifying_time_remaining_seconds",
            )


@dataclass(frozen=True)
class SelectedDriverFrame:
    position: int | None
    driver_code: str
    driver_name: str
    team_name: str
    team_colour: Colour
    driver_number: str = ""
    current_lap: int | None = None
    total_laps: int | None = None
    best_lap_seconds: float | None = None
    current_lap_seconds: float | None = None
    speed_kmh: float | None = None
    tyre_compound: str = ""
    x_coordinate: float | None = None
    y_coordinate: float | None = None
    status_text: str = ""
    pit_timer_text: str = ""
    position_estimated: bool = False
    qualifying_phase: str = ""
    qualifying_time_remaining_seconds: float | None = None
    qualifying_gap_to_p1_seconds: float | None = None

    def __post_init__(self) -> None:
        _require_non_empty(self.driver_code, "driver_code")
        _require_non_empty(self.driver_name, "driver_name")
        _require_non_empty(self.team_name, "team_name")
        if self.position is not None and self.position < 1:
            raise ValueError("position must be at least 1")
        if self.current_lap is not None and self.current_lap < 1:
            raise ValueError("current_lap must be at least 1")
        if self.total_laps is not None and self.total_laps < 1:
            raise ValueError("total_laps must be at least 1")
        _optional_non_negative(self.best_lap_seconds, "best_lap_seconds")
        _optional_non_negative(self.current_lap_seconds, "current_lap_seconds")
        _optional_non_negative(self.speed_kmh, "speed_kmh")
        _optional_non_negative(
            self.qualifying_time_remaining_seconds,
            "qualifying_time_remaining_seconds",
        )
        _optional_non_negative(
            self.qualifying_gap_to_p1_seconds,
            "qualifying_gap_to_p1_seconds",
        )
        if self.tyre_compound not in {
            "",
            "SOFT",
            "MEDIUM",
            "HARD",
            "INTERMEDIATE",
            "WET",
        }:
            raise ValueError("unsupported selected-driver tyre compound")


@dataclass(frozen=True)
class TrackMarkerFrame:
    driver_code: str
    x_coordinate: float
    y_coordinate: float
    colour: Colour
    manually_selected: bool = False

    def __post_init__(self) -> None:
        _require_non_empty(self.driver_code, "driver_code")
        for value, name in (
            (self.x_coordinate, "x_coordinate"),
            (self.y_coordinate, "y_coordinate"),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be numeric and not Boolean")
            if not isfinite(float(value)):
                raise ValueError(f"{name} must be finite")


@dataclass(frozen=True)
class PitLaneDriverFrame:
    driver_code: str
    colour: Colour
    elapsed_seconds: float | None = None
    manually_selected: bool = False

    def __post_init__(self) -> None:
        _require_non_empty(self.driver_code, "driver_code")
        _optional_non_negative(self.elapsed_seconds, "elapsed_seconds")


@dataclass(frozen=True)
class TrackViewportFrame:
    track_points: tuple[Point, ...]
    markers: tuple[TrackMarkerFrame, ...]
    unavailable_reason: str | None = None
    circuit_geometry: CircuitGeometry | None = None
    pit_lane_drivers: tuple[PitLaneDriverFrame, ...] = ()
    race_flag: RaceFlagPresentationFrame = RaceFlagPresentationFrame()

    def __post_init__(self) -> None:
        if not self.track_points and not self.unavailable_reason:
            raise ValueError("track viewport needs points or an unavailable reason")


@dataclass(frozen=True)
class SessionInformationFrame:
    race_name: str
    circuit_name: str
    session_type: str
    date_time_text: str
    country_name: str
    air_temperature_c: float | None = None
    track_temperature_c: float | None = None
    humidity_percent: float | None = None
    wind_speed_kmh: float | None = None
    replay_speed: float = 1.0
    is_playing: bool = False
    sector_1_seconds: float | None = None
    sector_2_seconds: float | None = None
    sector_3_seconds: float | None = None
    sector_1_driver_code: str = ""
    sector_2_driver_code: str = ""
    sector_3_driver_code: str = ""
    best_lap_seconds: float | None = None
    best_lap_driver_code: str = ""
    sector_1_driver_colour: Colour = (185, 177, 174)
    sector_2_driver_colour: Colour = (185, 177, 174)
    sector_3_driver_colour: Colour = (185, 177, 174)
    best_lap_driver_colour: Colour = (185, 177, 174)

    def __post_init__(self) -> None:
        for value, name in (
            (self.race_name, "race_name"),
            (self.circuit_name, "circuit_name"),
            (self.session_type, "session_type"),
            (self.date_time_text, "date_time_text"),
            (self.country_name, "country_name"),
        ):
            _require_non_empty(value, name)
        _optional_non_negative(self.humidity_percent, "humidity_percent")
        _optional_non_negative(self.wind_speed_kmh, "wind_speed_kmh")
        if self.replay_speed not in (0.5, 1.0, 2.0, 4.0):
            raise ValueError("replay_speed must be 0.5, 1, 2, or 4")
        for value, name in (
            (self.sector_1_seconds, "sector_1_seconds"),
            (self.sector_2_seconds, "sector_2_seconds"),
            (self.sector_3_seconds, "sector_3_seconds"),
            (self.best_lap_seconds, "best_lap_seconds"),
        ):
            _optional_non_negative(value, name)
        for code, name in (
            (self.sector_1_driver_code, "sector_1_driver_code"),
            (self.sector_2_driver_code, "sector_2_driver_code"),
            (self.sector_3_driver_code, "sector_3_driver_code"),
            (self.best_lap_driver_code, "best_lap_driver_code"),
        ):
            if code and not code.strip():
                raise ValueError(f"{name} must be empty or contain a driver code")


@dataclass(frozen=True)
class ReplayControlsFrame:
    current_timestamp: float
    duration_seconds: float
    playback_speed: float
    is_playing: bool
    timeline_sections: tuple[tuple[float, float], ...] = ()

    def __post_init__(self) -> None:
        _optional_non_negative(self.current_timestamp, "current_timestamp")
        _optional_non_negative(self.duration_seconds, "duration_seconds")
        if self.current_timestamp > self.duration_seconds:
            raise ValueError("current_timestamp cannot exceed duration_seconds")
        if self.playback_speed not in (0.5, 1.0, 2.0, 4.0):
            raise ValueError("playback_speed must be 0.5, 1, 2, or 4")
        previous_end = -1.0
        for start, end in self.timeline_sections:
            if start < 0 or end < start or end > self.duration_seconds:
                raise ValueError("timeline sections must be inside replay duration")
            if start < previous_end:
                raise ValueError("timeline sections must not overlap")
            previous_end = end


@dataclass(frozen=True)
class RaceReplayPageFrame:
    timing_tower: TimingTowerFrame
    selected_driver: SelectedDriverFrame
    track: TrackViewportFrame
    session_information: SessionInformationFrame
    controls: ReplayControlsFrame

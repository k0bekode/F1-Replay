"""Immutable display contract for the production Driver View.

The contract deliberately represents unavailable telemetry with ``None``.  UI
components must render a placeholder in that case rather than synthesising data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from f1_replay.models.replay_page import (
    RaceFlagState,
    SelectedDriverFrame,
    TrackViewportFrame,
)
from f1_replay.models.sector_timing import DriverSectorFrame


# 
# - car_stage.py ("from f1_replay.models.driver_view import DriverIdentity")
# - driver_focus_controller.py ("from f1_replay.models.driver_view import RivalSide")
# - driver_view_adapter.py ("from f1_replay.models.driver_view import (")
# - last_lap_card.py ("from f1_replay.models.driver_view import SessionState")
# - replay_footer.py ("from f1_replay.models.driver_view import DriverViewFrame")
# - replay_pause_context.py ("from f1_replay.models.driver_view import DriverViewFrame")
# - rival_panel.py ("from f1_replay.models.driver_view import (")
# - session_details.py ("from f1_replay.models.driver_view import SessionState")
# - session_rail.py ("from f1_replay.models.driver_view import DriverContextKind, SessionState, TyreState")
# - speed_card.py ("from f1_replay.models.driver_view import DriverTelemetry")
# - telemetry_rail.py ("from f1_replay.models.driver_view import DriverTelemetry, SessionState")
# - trend_graph.py ("from f1_replay.models.driver_view import DriverViewFrame")
# - tyre_compound_card.py ("from f1_replay.models.driver_view import TyreState")
# - tyre_life_panel.py ("from f1_replay.models.driver_view import TyreState")
# - weather_panel.py ("from f1_replay.models.driver_view import SessionState")


@dataclass(frozen=True, slots=True)
class DriverIdentity:
    code: str
    name: str
    team: str
    position: int | None = None
    team_colour: tuple[int, int, int] = (45, 146, 255)
    number: str = ""
    car_image: Path | None = None
    team_logo: Path | None = None
    car_model: Path | None = None


@dataclass(frozen=True, slots=True)
class DriverTelemetry:
    throttle_percent: float | None = None
    brake_percent: float | None = None
    brake_active: bool | None = None
    speed_kmh: float | None = None
    rpm: int | None = None
    gear: str | int | None = None
    drs_open: bool | None = None
    aero_label: str = "DRS"


@dataclass(frozen=True, slots=True)
class TyreState:
    compound: str | None = None
    tyre_laps: int | None = None
    front_left_laps: int | None = None
    front_right_laps: int | None = None
    rear_left_laps: int | None = None
    rear_right_laps: int | None = None
    stint_number: int | None = None
    age_is_estimated: bool = False
    wheel_images: tuple[Path | None, Path | None, Path | None, Path | None] = (
        None,
        None,
        None,
        None,
    )


class RivalSide(str, Enum):
    AHEAD = "ahead"
    BEHIND = "behind"


class DriverContextKind(str, Enum):
    RIVAL = "rival"
    PIT_IN = "pit_in"
    PIT_OUT = "pit_out"
    STATUS = "status"


class PitTimingClass(str, Enum):
    RUNNING = "running"
    SESSION_BEST = "session_best"
    PERSONAL_BEST = "personal_best"
    MATCHED_BEST = "matched_best"
    SLOWER = "slower"


class SectorTimingClass(str, Enum):
    NOT_SET = "not_set"
    SESSION_BEST = "session_best"
    PERSONAL_BEST = "personal_best"
    MATCHED_BEST = "matched_best"
    SLOWER = "slower"
    INVALID = "invalid"


@dataclass(frozen=True, slots=True)
class SectorTimingState:
    number: int
    time_seconds: float | None = None
    delta_seconds: float | None = None
    timing_class: SectorTimingClass = SectorTimingClass.NOT_SET
    current: bool = False


@dataclass(frozen=True, slots=True)
class QualifyingState:
    enabled: bool = False
    phase: str = ""
    time_remaining_seconds: float | None = None
    position: int | None = None
    cutoff_position: int | None = None
    cutoff_margin_seconds: float | None = None
    attempt_state: str = ""
    traffic_relevant: bool = False
    sectors: tuple[SectorTimingState, ...] = ()
    periods: tuple[tuple[float, float], ...] = ()


@dataclass(frozen=True, slots=True)
class DriverContextState:
    kind: DriverContextKind = DriverContextKind.RIVAL
    timer_seconds: float | None = None
    phase_elapsed_seconds: float = 0.0
    timing_class: PitTimingClass = PitTimingClass.RUNNING
    timing_label: str = ""
    primary_status: str = ""
    secondary_status: str = ""
    last_position: int | None = None


@dataclass(frozen=True, slots=True)
class RivalState:
    code: str | None = None
    side: RivalSide = RivalSide.BEHIND
    gap_seconds: float | None = None
    team_colour: tuple[int, int, int] = (185, 177, 174)
    focused: bool = False
    number: str | None = None
    team_name: str | None = None
    gap_trend: str = "stable"
    transition_label: str | None = None
    attempt_state: str = ""


@dataclass(frozen=True, slots=True)
class SessionState:
    race_name: str = "Unavailable"
    circuit_name: str = "Unavailable"
    date_time: str = "Unavailable"
    current_lap: int | None = None
    total_laps: int | None = None
    best_lap: str | None = None
    current_lap_time: str | None = None
    last_lap: str | None = None
    last_lap_delta: str | None = None
    last_lap_is_fastest: bool = False
    last_lap_is_personal_best: bool = False
    car_behind_code: str | None = None
    car_behind_gap: str | None = None
    air_temperature_c: float | None = None
    track_temperature_c: float | None = None
    humidity_percent: float | None = None
    wind_speed_kmh: float | None = None
    session_type: str = "Unavailable"
    race_flag: RaceFlagState = RaceFlagState.GREEN
    race_flag_label: str = "GREEN FLAG"
    pit_status: str = "ON TRACK"
    rival: RivalState = field(default_factory=RivalState)
    driver_context: DriverContextState = field(default_factory=DriverContextState)
    qualifying: QualifyingState = field(default_factory=QualifyingState)
    sector_timing: DriverSectorFrame = field(default_factory=DriverSectorFrame.empty)


@dataclass(frozen=True, slots=True)
class DriverNotification:
    title: str
    detail: str = ""
    colour: tuple[int, int, int] = (255, 204, 0)
    icon: Path | None = None


@dataclass(frozen=True, slots=True)
class DriverTrendPoint:
    timestamp: float = 0.0
    speed_kmh: float | None = None
    throttle_percent: float | None = None
    brake_active: bool | None = None
    gear: int | None = None
    lap_number: int | None = None
    drs_open: bool | None = None


@dataclass(frozen=True, slots=True)
class DriverViewFrame:
    identity: DriverIdentity
    telemetry: DriverTelemetry = field(default_factory=DriverTelemetry)
    tyre: TyreState = field(default_factory=TyreState)
    session: SessionState = field(default_factory=SessionState)
    notification: DriverNotification | None = None
    trend: tuple[DriverTrendPoint, ...] = ()
    comparison_identity: DriverIdentity | None = None
    comparison_trend: tuple[DriverTrendPoint, ...] = ()
    trend_lap_start: float = 0.0
    trend_lap_markers: tuple[tuple[float, int], ...] = ()
    trend_pit_markers: tuple[float, ...] = ()
    elapsed_seconds: float = 0.0
    duration_seconds: float = 0.0
    playback_speed: float = 1.0
    playing: bool = False
    track_image: Path | None = None
    track: TrackViewportFrame | None = None
    season: int | None = None
    header: SelectedDriverFrame | None = None

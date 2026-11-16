"""Typed state exchanged by the replay loader, controller, and UI."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal
from uuid import UUID, uuid4

from f1_replay.models.race_timing import (
    DriverStatusEvent,
    DriverTimingUpdate,
    LapCompletion,
    PitVisit,
    TyreCompoundUpdate,
)
from f1_replay.models.replay_session import ReplaySession, WeekendReplayPlan
from f1_replay.models.session_identity import SessionKey
from f1_replay.track.circuit_geometry import CircuitGeometry


# 
# - __init__.py ("from f1_replay.models.replay_loading import (")
# - app.py ("from f1_replay.models.replay_loading import ReplayLoadOutcome, ReplayRequest")
# - commit_gate.py ("from f1_replay.models.replay_loading import ReplayLoadError")
# - database_first_replay_loader.py ("from f1_replay.models.replay_loading import (")
# - driver_lifecycle.py ("from f1_replay.models.replay_loading import DriverReplaySample, DriverReplaySeries")
# - driver_status_manager.py ("from f1_replay.models.replay_loading import (")
# - driver_view_adapter.py ("from f1_replay.models.replay_loading import DriverReplaySample, DriverReplaySeries")
# - live_sector_timing.py ("from f1_replay.models.replay_loading import (")
# - load_controller.py ("from f1_replay.models.replay_loading import (")
# - loading_words.py ("from f1_replay.models.replay_loading import ReplayLoadPresentation")
# - page_controller.py ("from f1_replay.models.replay_loading import (")
# - race_replay.py ("from f1_replay.models.replay_loading import LoadedWeekendReplay")
# - race_state_timeline.py ("from f1_replay.models.replay_loading import LoadedReplaySession")
# - replay_loading.py ("from f1_replay.models.replay_loading import (")
# - replay_ready.py ("from f1_replay.models.replay_loading import LoadedWeekendReplay")
# - replay_repository.py ("from f1_replay.models.replay_loading import (")
# - replay_session_loader.py ("from f1_replay.models.replay_loading import (")
# - request_replay_loader.py ("from f1_replay.models.replay_loading import ReplayLoadError, ReplayRequest")
# - result_artifact.py ("from f1_replay.models.replay_loading import LoadedWeekendReplay")
# - result_builder.py ("from f1_replay.models.replay_loading import LoadedWeekendReplay")
# - start_positions.py ("from f1_replay.models.replay_loading import DriverReplaySample, DriverReplaySeries")


class ReplayLoadStage(str, Enum):
    """Stable internal milestones for one replay-loading operation."""

    FINDING = "finding"
    LOADING = "loading"
    WRAP_COMPOSITION = "wrap_composition"
    PROCESSING = "processing"

    @classmethod
    def ordered(cls) -> tuple[ReplayLoadStage, ...]:
        return (
            cls.FINDING,
            cls.LOADING,
            cls.WRAP_COMPOSITION,
            cls.PROCESSING,
        )


class ReplayLoadStageState(str, Enum):
    """Visual state of one loading milestone."""

    PENDING = "pending"
    ACTIVE = "active"
    COMPLETE = "complete"
    FAILED = "failed"


class ReplayLoadOutcome(str, Enum):
    """Overall result of a loading operation."""

    IDLE = "idle"
    LOADING = "loading"
    READY = "ready"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class ReplayLoadPresentation:
    """Four playful labels chosen once for one loading attempt."""

    finding_label: str
    loading_label: str
    composition_label: str
    processing_label: str

    def label_for(self, stage: ReplayLoadStage) -> str:
        return {
            ReplayLoadStage.FINDING: self.finding_label,
            ReplayLoadStage.LOADING: self.loading_label,
            ReplayLoadStage.WRAP_COMPOSITION: self.composition_label,
            ReplayLoadStage.PROCESSING: self.processing_label,
        }[ReplayLoadStage(stage)]


@dataclass(frozen=True, slots=True)
class ReplayLoadProgress:
    """One milestone update emitted by the background loader."""

    stage: ReplayLoadStage
    state: ReplayLoadStageState
    detail: str = ""


@dataclass(frozen=True, slots=True)
class DriverReplaySample:
    """One framework-independent driver sample prepared for future views."""

    timestamp: float
    x_coordinate: float | None = None
    y_coordinate: float | None = None
    speed_kmh: float | None = None
    rpm: int | None = None
    gear: int | None = None
    throttle_percent: float | None = None
    brake_applied: bool | None = None
    drs: int | None = None
    lap_number: int | None = None
    race_position: int | None = None
    last_lap_time_seconds: float | None = None
    position_estimated: bool = False


@dataclass(frozen=True, slots=True)
class DriverReplaySeries:
    """Normalised samples and identity data for one driver."""

    driver_code: str
    driver_name: str
    team_name: str
    team_colour: str | None
    samples: tuple[DriverReplaySample, ...]
    grid_position: int | None = None
    driver_number: str = ""
    timing_updates: tuple[DriverTimingUpdate, ...] = ()
    lap_completions: tuple[LapCompletion, ...] = ()
    pit_visits: tuple[PitVisit, ...] = ()
    status_events: tuple[DriverStatusEvent, ...] = ()
    pit_lane_start: bool = False
    did_not_start: bool = False
    tyre_updates: tuple[TyreCompoundUpdate, ...] = ()


@dataclass(frozen=True, slots=True)
class WeatherReplaySample:
    """One weather observation aligned to the replay session clock."""

    timestamp: float
    air_temperature_c: float | None = None
    track_temperature_c: float | None = None
    humidity_percent: float | None = None
    wind_speed_kmh: float | None = None


@dataclass(frozen=True, slots=True)
class RaceControlReplayEvent:
    """One plain race-control message aligned to the replay session clock."""

    timestamp: float
    category: str
    message: str
    flag: str = ""
    scope: str = ""
    sector: int | None = None


@dataclass(frozen=True, slots=True)
class TrackStatusReplayEvent:
    """One FastF1 track-status transition aligned to the replay clock."""

    timestamp: float
    status: str
    message: str = ""


@dataclass(frozen=True, slots=True)
class SessionStatusReplayEvent:
    """One session lifecycle transition aligned to the replay clock."""

    timestamp: float
    status: str


@dataclass(frozen=True, slots=True)
class LoadedReplaySession:
    """Plain immutable session data; no pandas or FastF1 objects escape."""

    scheduled_session: ReplaySession
    event_name: str
    drivers: tuple[DriverReplaySeries, ...]
    duration_seconds: float
    lap_count: int | None
    available_data: tuple[str, ...]
    circuit_name: str = "Not available"
    country_name: str = "Not available"
    weather_samples: tuple[WeatherReplaySample, ...] = ()
    race_control_events: tuple[RaceControlReplayEvent, ...] = ()
    track_status_events: tuple[TrackStatusReplayEvent, ...] = ()
    session_status_events: tuple[SessionStatusReplayEvent, ...] = ()
    circuit_geometry: CircuitGeometry | None = None
    circuit_unavailable_reason: str | None = None
    timing_warnings: tuple[str, ...] = ()
    session_origin_seconds: float = 0.0
    storage_session_id: int | None = None
    storage_fingerprint: str | None = None
    overlay_revision: int = 0
    resume_position: float = 0.0
    resume_driver_code: str | None = None
    resume_speed: float = 1.0

    @property
    def sample_count(self) -> int:
        return sum(len(driver.samples) for driver in self.drivers)


@dataclass(frozen=True, slots=True)
class LoadedWeekendReplay:
    """The complete ordered result for a selected weekend replay plan."""

    plan: WeekendReplayPlan
    sessions: tuple[LoadedReplaySession, ...]
    storage_warnings: tuple[str, ...] = ()
    def __post_init__(self) -> None:
        if not self.sessions:
            raise ValueError("a loaded weekend replay needs at least one session")
        if len(self.sessions) != len(self.plan.sessions):
            raise ValueError("loaded sessions must match the replay plan")
        if any(
            loaded.scheduled_session.session_type is not scheduled.session_type
            or loaded.scheduled_session.session_number != scheduled.session_number
            for loaded, scheduled in zip(
                self.sessions, self.plan.sessions, strict=True
            )
        ):
            raise ValueError("loaded session identities must match the replay plan")


@dataclass(frozen=True, slots=True)
class SessionLoadDecision:
    """The explicit user choice for acquiring a single session."""

    key: SessionKey
    source: Literal["local", "online", "prefer_local"]
    save_intent: bool

    def __post_init__(self) -> None:
        if self.source not in ("local", "online", "prefer_local"):
            raise ValueError("Unknown replay source policy")
        if type(self.save_intent) is not bool:
            raise ValueError("save_intent must be a boolean")


@dataclass(frozen=True, slots=True)
class ReplayRequest:
    """An immutable loading configuration with per-session source and save intents."""

    request_id: UUID
    plan: WeekendReplayPlan
    decisions: tuple[SessionLoadDecision, ...]

    def __post_init__(self) -> None:
        expected = tuple(s.get_session_key("fastf1", self.plan.season,
                         self.plan.round_number) for s in self.plan.sessions)
        if tuple(d.key for d in self.decisions) != expected or len(set(expected)) != len(expected):
            raise ValueError("Replay decisions must match every planned session exactly once, in order")
        if self.plan.saved_only and any(d.source != "local" for d in self.decisions):
            raise ValueError("Saved-only requests must use local sessions")
        if self.plan.refresh_requested and any(d.source != "online" for d in self.decisions):
            raise ValueError("Refresh requests must use the online source")

    @classmethod
    def from_plan(cls, plan: WeekendReplayPlan) -> ReplayRequest:
        """Translate UI intent without doing database work on the UI thread.

        prefer_local explicitly permits fetching a cache miss; local never does.
        Saving remains a separate permission, not a consequence of fetching.
        """
        source = "local" if plan.saved_only else "online" if plan.refresh_requested else "prefer_local"
        return cls(uuid4(), plan, tuple(
            SessionLoadDecision(s.get_session_key("fastf1", plan.season, plan.round_number),
                                source, plan.save_requested and not plan.saved_only)
            for s in plan.sessions
        ))


@dataclass(frozen=True, slots=True)
class ReplayLoadSnapshot:
    """Immutable UI snapshot produced by the asynchronous controller."""

    operation_id: int
    outcome: ReplayLoadOutcome
    presentation: ReplayLoadPresentation
    stage_states: tuple[tuple[ReplayLoadStage, ReplayLoadStageState], ...]
    detail: str = ""
    failure_reason: str | None = None
    loaded_replay: LoadedWeekendReplay | None = None

    def state_for(self, stage: ReplayLoadStage) -> ReplayLoadStageState:
        for candidate, state in self.stage_states:
            if candidate is ReplayLoadStage(stage):
                return state
        raise ValueError(f"No state was provided for {stage.value}")


class ReplayLoadError(RuntimeError):
    """A loader failure with a message safe to show in the application."""

    def __init__(self, user_message: str, *, detail: str | None = None) -> None:
        super().__init__(detail or user_message)
        self.user_message = user_message
        self.detail = detail or user_message

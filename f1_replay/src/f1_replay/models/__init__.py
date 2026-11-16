"""Data structures for races, drivers, circuits, replay samples, and state."""

from f1_replay.models.circuit import Circuit
from f1_replay.models.driver import Driver
from f1_replay.models.generated_track_sample import GeneratedTrackSample
from f1_replay.models.race import Race
from f1_replay.models.race_entry import RaceEntry
from f1_replay.models.race_event import RaceEvent
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    ReplayLoadError,
    ReplayLoadOutcome,
    ReplayLoadPresentation,
    ReplayLoadProgress,
    ReplayLoadSnapshot,
    ReplayLoadStage,
    ReplayLoadStageState,
)
from f1_replay.models.replay_sample import ReplaySample
from f1_replay.models.replay_session import (
    ReplayOptionAvailability,
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayAvailability,
    WeekendReplayPlan,
)
from f1_replay.models.replay_state import ReplayState
from f1_replay.models.track_control_point import TrackControlPoint
from f1_replay.models.weather_condition import WeatherCondition


# 
# - track_generator.py ("from f1_replay.models import Circuit, GeneratedTrackSample, TrackControlPoint")
# - track_json.py ("from f1_replay.models import GeneratedTrackSample")


__all__ = [
    "Circuit",
    "Driver",
    "DriverReplaySample",
    "DriverReplaySeries",
    "GeneratedTrackSample",
    "LoadedReplaySession",
    "LoadedWeekendReplay",
    "Race",
    "RaceEntry",
    "RaceEvent",
    "ReplayLoadError",
    "ReplayLoadOutcome",
    "ReplayLoadPresentation",
    "ReplayLoadProgress",
    "ReplayLoadSnapshot",
    "ReplayLoadStage",
    "ReplayLoadStageState",
    "ReplayOptionAvailability",
    "ReplaySample",
    "ReplayScope",
    "ReplaySession",
    "ReplaySessionType",
    "ReplayState",
    "TrackControlPoint",
    "WeatherCondition",
    "WeekendReplayAvailability",
    "WeekendReplayPlan",
]

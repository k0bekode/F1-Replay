"""A fully populated weekend replay for f1r.v2 adapter tests (synthetic values)."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np

from f1_replay.models.race_timing import (
    DriverStatusEvent,
    DriverTimingUpdate,
    LapCompletion,
    PitVisit,
    TyreCompoundUpdate,
)
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    RaceControlReplayEvent,
    SessionStatusReplayEvent,
    TrackStatusReplayEvent,
    WeatherReplaySample,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.track.circuit_geometry import CircuitCorner, CircuitGeometry


def full_geometry() -> CircuitGeometry:
    pts = np.array([[0.0, 0.0], [100.0, 0.0], [100.0, 50.0], [0.0, 50.0], [-10.0, 25.0]])
    return CircuitGeometry(
        source_points=tuple((float(x), float(y)) for x, y in pts),
        track_width=12.5,
        rotation_degrees=33.0,
        rotation_origin=(50.0, 25.0),
        centre_line=pts + 1.0,
        left_edge=pts + 2.0,
        right_edge=pts - 2.0,
        tangent_vectors=np.ones_like(pts) * 0.5,
        normal_vectors=np.ones_like(pts) * -0.5,
        cumulative_distances=np.array([0.0, 100.0, 150.0, 250.0, 280.0]),
        corners=(CircuitCorner("1", np.array([100.0, 0.0])),
                 CircuitCorner("2", np.array([0.0, 50.0]))),
    )


def _ver_samples() -> tuple[DriverReplaySample, ...]:
    return (
        DriverReplaySample(0.0, 10.0, 20.0, speed_kmh=0.0, rpm=0, gear=0, throttle_percent=0.0,
                           brake_applied=False, drs=0, lap_number=1, race_position=1),
        DriverReplaySample(0.5, None, None, speed_kmh=None, rpm=None, gear=None,
                           throttle_percent=None, brake_applied=None, drs=None,
                           lap_number=None, race_position=None, position_estimated=True),
        DriverReplaySample(1.25, 30.5, 40.25, speed_kmh=187.333, rpm=11234, gear=6,
                           throttle_percent=99.5, brake_applied=True, drs=12, lap_number=2,
                           race_position=2, last_lap_time_seconds=91.234),
    )


def _session(session_type: ReplaySessionType, number: int) -> LoadedReplaySession:
    scheduled = ReplaySession(session_type, number, datetime(2026, 7, 4, 15, 0, tzinfo=UTC))
    ver = DriverReplaySeries(
        driver_code="VER", driver_name="Max Verstappen", team_name="Red Bull",
        team_colour="#3671C6", samples=_ver_samples(), grid_position=None, driver_number="1",
        timing_updates=(DriverTimingUpdate(1.0, 2, "+1 LAP", "+0.4", 1, "44", "44", 0.75),),
        lap_completions=(LapCompletion(1, 1.2, 2, 91.234, False, 30.1, None, 31.0, True,
                                       0.4, None, 1.2),),
        pit_visits=(PitVisit(1, 0.6, None, 1, None, "lap timing", 0.55, 1.1),),
        status_events=(DriverStatusEvent(1.25, "racing", "timing feed"),),
        pit_lane_start=True, did_not_start=False,
        tyre_updates=(TyreCompoundUpdate(0.0, "SOFT", "lap timing"),
                      TyreCompoundUpdate(0.6, None, "inferred")),
    )
    dns = DriverReplaySeries(
        driver_code="DNS", driver_name="Never Started", team_name="Nobody", team_colour=None,
        samples=(), grid_position=5, driver_number="99", did_not_start=True,
        status_events=(DriverStatusEvent(0.0, "dns"),),
    )
    return LoadedReplaySession(
        scheduled_session=scheduled,
        event_name="British Grand Prix",
        drivers=(ver, dns),
        duration_seconds=1.25,
        lap_count=2,
        available_data=("position", "telemetry", "messages", "weather"),
        circuit_name="Silverstone",
        country_name="United Kingdom",
        weather_samples=(WeatherReplaySample(0.0, 21.5, 35.0, 40.0, 7.2),
                         WeatherReplaySample(0.0, None, None, None, None),
                         WeatherReplaySample(1.0, 22.0, None, 41.0, 0.0)),
        race_control_events=(RaceControlReplayEvent(0.5, "Flag", "YELLOW IN SECTOR 2",
                                                     "YELLOW", "Sector", 2),
                             RaceControlReplayEvent(0.5, "Other", "INCIDENT NOTED")),
        track_status_events=(TrackStatusReplayEvent(0.5, "2", "Yellow"),),
        session_status_events=(SessionStatusReplayEvent(0.0, "Started"),),
        circuit_geometry=full_geometry(),
        circuit_unavailable_reason=None,
        timing_warnings=("sector 2 missing for lap 1",),
        session_origin_seconds=3601.25,
        storage_session_id=17,
        storage_fingerprint="abc123",
        overlay_revision=4,
        resume_position=0.9,
        resume_driver_code="VER",
        resume_speed=2.0,
    )


def full_weekend() -> LoadedWeekendReplay:
    quali = _session(ReplaySessionType.QUALIFYING, 1)
    race = _session(ReplaySessionType.RACE, 1)
    plan = WeekendReplayPlan(2026, 12, "British Grand Prix", ReplayScope.FULL,
                             (quali.scheduled_session, race.scheduled_session))
    return LoadedWeekendReplay(plan, (quali, race), storage_warnings=("saved partially",))

"""Build replay transition and result data from loaded replay records."""

from __future__ import annotations

from datetime import UTC

from f1_replay.models.replay_completion import (
    ReplayResultFrame,
    ReplaySessionSummaryFrame,
    ReplayStatistics,
    ReplayTransitionFrame,
    ResultEntry,
)
from f1_replay.models.replay_loading import LoadedWeekendReplay
from f1_replay.models.replay_session import ReplaySessionType
from f1_replay.timing.driver_numbers import driver_number_for


def build_session_summary(
    replay: LoadedWeekendReplay,
    session_index: int,
) -> ReplaySessionSummaryFrame:
    session = replay.sessions[session_index]
    scheduled = session.scheduled_session.scheduled_start
    weather = session.weather_samples[0] if session.weather_samples else None
    weather_text = "WEATHER UNAVAILABLE"
    if weather is not None and weather.air_temperature_c is not None:
        weather_text = f"AIR {weather.air_temperature_c:.0f}°C"
    return ReplaySessionSummaryFrame(
        event_name=session.event_name,
        circuit_name=session.circuit_name,
        session_name=session.scheduled_session.display_name,
        season=replay.plan.season,
        scheduled_time_text=(
            scheduled.astimezone(UTC).strftime("%d %b · %H:%M UTC")
            if scheduled is not None
            else "START TIME UNAVAILABLE"
        ),
        total_laps=session.lap_count,
        weather_text=weather_text,
        track_points=(
            session.circuit_geometry.source_points
            if session.circuit_geometry is not None
            else ()
        ),
    )


def build_replay_result(
    replay: LoadedWeekendReplay,
    session_index: int,
) -> ReplayResultFrame:
    session = replay.sessions[session_index]
    session_type = replay.plan.sessions[session_index].session_type
    qualifying = session_type is ReplaySessionType.QUALIFYING
    raw = [
        _entry_data(replay, session, driver, qualifying)
        for driver in session.drivers
    ]
    raw.sort(key=lambda item: item[0])
    fastest_lap = min(
        (
            lap.lap_time_seconds,
            driver.driver_code,
            driver.team_name,
        )
        for driver in session.drivers
        for lap in driver.lap_completions
        if lap.counts_for_fastest and lap.lap_time_seconds is not None
    ) if any(
        lap.counts_for_fastest and lap.lap_time_seconds is not None
        for driver in session.drivers
        for lap in driver.lap_completions
    ) else None
    entries = tuple(
        ResultEntry(
            position=index,
            driver_number=data[0],
            driver_code=data[1],
            driver_name=data[2],
            team_name=data[3],
            team_colour=data[4],
            completed_laps=data[5],
            full_time_seconds=data[6],
            status=data[7],
            fastest_lap=bool(fastest_lap and data[1] == fastest_lap[1]),
        )
        for index, (_key, *data) in enumerate(raw, 1)
    )
    pit = min(
        (
            visit.duration_seconds,
            driver.team_name,
        )
        for driver in session.drivers
        for visit in driver.pit_visits
        if visit.duration_seconds is not None
    ) if any(
        visit.duration_seconds is not None
        for driver in session.drivers
        for visit in driver.pit_visits
    ) else None
    winner_time = entries[0].full_time_seconds if entries else None
    session_name = session.scheduled_session.display_name
    return ReplayResultFrame(
        title=(
            "QUALIFYING RESULT"
            if qualifying
            else "SPRINT RESULT"
            if session_type is ReplaySessionType.SPRINT
            else "RACE RESULT"
        ),
        event_name=session.event_name,
        session_name=session_name,
        entries=entries,
        statistics=ReplayStatistics(
            fastest_lap_seconds=fastest_lap[0] if fastest_lap else None,
            fastest_lap_driver=fastest_lap[1] if fastest_lap else "",
            fastest_lap_team=fastest_lap[2] if fastest_lap else "",
            fastest_pit_seconds=pit[0] if pit and not qualifying else None,
            fastest_pit_team=pit[1] if pit and not qualifying else "",
            total_laps=session.lap_count if not qualifying else None,
            race_time_seconds=winner_time if not qualifying else None,
        ),
        qualifying=qualifying,
    )


def build_replay_transition(replay, completed_index: int) -> ReplayTransitionFrame:
    if completed_index < 0 or completed_index + 1 >= len(replay.sessions):
        raise ValueError("a replay transition requires a following session")
    return ReplayTransitionFrame(
        build_replay_result(replay, completed_index),
        build_session_summary(replay, completed_index + 1),
    )


def _entry_data(replay, session, driver, qualifying):
    laps = tuple(driver.lap_completions)
    completed_laps = max((lap.lap_number for lap in laps), default=0)
    final_update = driver.timing_updates[-1] if driver.timing_updates else None
    final_lap = laps[-1] if laps else None
    status_event = driver.status_events[-1] if driver.status_events else None
    status = ""
    if driver.did_not_start or (status_event and status_event.status == "dns"):
        status = "DNS"
    elif status_event and status_event.status in {"retired", "stopped"}:
        status = "DNF"
    if qualifying:
        best = min(
            (
                lap.lap_time_seconds
                for lap in laps
                if lap.counts_for_fastest and lap.lap_time_seconds is not None
            ),
            default=None,
        )
        key = (best is None, best or float("inf"), driver.driver_code)
        full_time = best
    else:
        recorded_position = (
            final_update.position
            if final_update is not None and final_update.position is not None
            else final_lap.position
            if final_lap is not None and final_lap.position is not None
            else 999
        )
        key = (status == "DNS", recorded_position, -completed_laps, driver.driver_code)
        full_time = None if status else (final_lap.timestamp if final_lap else None)
    return (
        key,
        driver_number_for(
            replay.plan.season,
            driver.driver_name,
            driver.team_name,
            driver.driver_number,
        ),
        driver.driver_code,
        driver.driver_name,
        driver.team_name or "Team unavailable",
        _team_colour(driver.team_colour),
        completed_laps,
        full_time,
        status,
    )


def _team_colour(value: str | None) -> tuple[int, int, int]:
    if value:
        clean = value.strip().lstrip("#")
        if len(clean) == 6:
            try:
                return tuple(int(clean[index : index + 2], 16) for index in (0, 2, 4))
            except ValueError:
                pass
    return (185, 177, 174)

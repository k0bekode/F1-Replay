"""Adapt the shared replay controller into the detailed Driver View contract."""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import replace
from pathlib import Path

from f1_replay.models.driver_view import (
    DriverContextKind,
    DriverContextState,
    DriverIdentity,
    DriverTelemetry,
    DriverTrendPoint,
    DriverViewFrame,
    PitTimingClass,
    QualifyingState,
    RivalSide,
    RivalState,
    SectorTimingClass,
    SectorTimingState,
    SessionState,
    TyreState,
)
from f1_replay.models.replay_loading import DriverReplaySample, DriverReplaySeries
from f1_replay.models.sector_timing import DriverSectorFrame
from f1_replay.replay.driver_focus_controller import (
    DriverFocusController,
    RivalCandidate,
)
from f1_replay.replay.page_controller import ReplayPageController
from f1_replay.timing.driver_lifecycle import (
    DriverLifecycleState,
    determine_driver_lifecycle,
)
from f1_replay.timing.driver_numbers import driver_number_for
from f1_replay.timing.race_timing import format_race_time, latest
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.car_models import car_model_for


# 
# - app.py ("from f1_replay.replay.driver_view_adapter import build_driver_view_frame")


def build_driver_view_frame(
    controller: ReplayPageController,
    focus: DriverFocusController | None = None,
) -> DriverViewFrame:
    """Build one truthful, seek-safe snapshot from the shared replay clock."""
    page = controller.frame()
    selected = page.selected_driver
    timestamp = controller.state.current_timestamp
    series = next(
        d for d in controller.session.drivers if d.driver_code == selected.driver_code
    )
    sample = controller.sample_for_driver(selected.driver_code)
    tyre = _tyre_state(series, timestamp)
    ahead, behind = _adjacent_rivals(controller, selected.driver_code, page)
    focus_controller = focus or DriverFocusController()
    chosen, focused = focus_controller.choose(
        selected.driver_code, timestamp, ahead, behind
    )
    gap_trend, transition_label = focus_controller.presentation(chosen, timestamp)
    chosen_series = (
        None
        if chosen is None
        else next(
            (
                driver
                for driver in controller.session.drivers
                if driver.driver_code == chosen.code
            ),
            None,
        )
    )
    qualifying = _qualifying_state(
        controller,
        page,
        series,
        sample,
        chosen,
        timestamp,
    )
    race_flag = page.track.race_flag
    pit_timer = controller.pit_timer_for_driver(selected.driver_code)
    lifecycle = determine_driver_lifecycle(
        series,
        sample,
        timestamp,
        controller.session.duration_seconds,
    )
    laps = tuple(lap for lap in series.lap_completions if lap.timestamp <= timestamp)
    best_lap = min(
        (lap.lap_time_seconds for lap in laps if lap.lap_time_seconds is not None),
        default=None,
    )
    last_lap = laps[-1].lap_time_seconds if laps else None
    previous_lap = laps[-2].lap_time_seconds if len(laps) > 1 else None
    lap_start = laps[-1].timestamp if laps else 0.0
    current_lap_time = max(0.0, timestamp - lap_start)
    track = replace(
        page.track,
        markers=tuple(
            replace(
                marker, manually_selected=marker.driver_code == selected.driver_code
            )
            for marker in page.track.markers
        ),
    )
    season = controller.replay.plan.season
    leader_row = next(
        (row for row in page.timing_tower.rows if row.position == 1),
        page.timing_tower.rows[0],
    )
    leader_series = next(
        driver
        for driver in controller.session.drivers
        if driver.driver_code == leader_row.driver_code
    )
    show_leader_comparison = leader_series.driver_code != selected.driver_code
    leader_sample = (
        controller.sample_for_driver(leader_series.driver_code)
        if show_leader_comparison
        else None
    )
    return DriverViewFrame(
        identity=DriverIdentity(
            selected.driver_code,
            selected.driver_name,
            selected.team_name,
            selected.position,
            selected.team_colour,
            selected.driver_number,
            car_model=car_model_for(selected.team_name, season),
        ),
        telemetry=DriverTelemetry(
            throttle_percent=(
                _normalise_throttle(sample.throttle_percent) if sample else None
            ),
            brake_percent=None,
            brake_active=sample.brake_applied if sample else None,
            speed_kmh=sample.speed_kmh if sample else None,
            rpm=sample.rpm if sample else None,
            gear=sample.gear if sample else None,
            drs_open=(
                sample.drs >= 10
                if season <= 2025 and sample and sample.drs is not None
                else None
            ),
            aero_label="DRS" if season <= 2025 else "AERO DATA",
        ),
        tyre=tyre,
        session=SessionState(
            race_name=page.session_information.race_name,
            circuit_name=page.session_information.circuit_name,
            date_time=page.session_information.date_time_text,
            session_type=page.session_information.session_type,
            current_lap=selected.current_lap,
            total_laps=selected.total_laps,
            best_lap=_lap_time(best_lap),
            current_lap_time=_lap_time(current_lap_time),
            last_lap=_lap_time(last_lap),
            last_lap_delta=(
                None
                if last_lap is None or previous_lap is None
                else _lap_delta(last_lap - previous_lap)
            ),
            last_lap_is_fastest=(
                last_lap is not None
                and page.session_information.best_lap_seconds is not None
                and page.session_information.best_lap_driver_code
                == selected.driver_code
                and abs(last_lap - page.session_information.best_lap_seconds) < 0.001
            ),
            last_lap_is_personal_best=(
                last_lap is not None
                and best_lap is not None
                and abs(last_lap - best_lap) < 0.001
            ),
            air_temperature_c=page.session_information.air_temperature_c,
            track_temperature_c=page.session_information.track_temperature_c,
            humidity_percent=page.session_information.humidity_percent,
            wind_speed_kmh=page.session_information.wind_speed_kmh,
            race_flag=race_flag.state,
            race_flag_label=race_flag.label
            or race_flag.state.value.replace("_", " ").upper(),
            pit_status=pit_timer.label or "ON TRACK",
            rival=RivalState(
                code=None if chosen is None else chosen.code,
                side=RivalSide.BEHIND if chosen is None else chosen.side,
                gap_seconds=None if chosen is None else chosen.gap_seconds,
                team_colour=(185, 177, 174) if chosen is None else chosen.team_colour,
                focused=focused,
                number=(
                    None
                    if chosen_series is None
                    else driver_number_for(
                        season,
                        chosen_series.driver_name,
                        chosen_series.team_name,
                        chosen_series.driver_number,
                    )
                ),
                team_name=None if chosen_series is None else chosen_series.team_name,
                gap_trend=gap_trend,
                transition_label=transition_label,
                attempt_state=(
                    ""
                    if chosen_series is None or not controller.is_qualifying_session
                    else _qualifying_attempt_state(
                        controller,
                        chosen_series,
                        controller.sample_for_driver(chosen_series.driver_code),
                        timestamp,
                    )
                ),
            ),
            driver_context=_driver_context(
                controller,
                series,
                pit_timer,
                lifecycle,
                selected.position,
                timestamp,
            ),
            qualifying=qualifying,
            sector_timing=(
                controller.sector_timing_for_driver(selected.driver_code)
                if controller.is_qualifying_session
                else DriverSectorFrame.empty()
            ),
        ),
        trend=_cached_trend(controller, series, timestamp, season, sample),
        comparison_identity=(
            DriverIdentity(
                leader_series.driver_code,
                leader_series.driver_name,
                leader_series.team_name,
                1,
                leader_row.team_colour,
                driver_number_for(
                    season,
                    leader_series.driver_name,
                    leader_series.team_name,
                    leader_series.driver_number,
                ),
            )
            if show_leader_comparison
            else None
        ),
        comparison_trend=(
            _cached_trend(
                controller, leader_series, timestamp, season, leader_sample
            )
            if show_leader_comparison
            else ()
        ),
        trend_lap_start=lap_start,
        trend_lap_markers=tuple((lap.timestamp, lap.lap_number) for lap in laps),
        trend_pit_markers=tuple(
            visit.entry_timestamp
            for visit in series.pit_visits
            if visit.entry_timestamp is not None and visit.entry_timestamp <= timestamp
        ),
        elapsed_seconds=timestamp,
        duration_seconds=controller.session.duration_seconds,
        playback_speed=controller.state.current_speed,
        playing=controller.state.is_playing,
        track=track,
        season=season,
        header=selected,
    )


def _adjacent_rivals(controller, selected_code, page):
    rows = page.timing_tower.rows
    index = next(i for i, row in enumerate(rows) if row.driver_code == selected_code)
    series_by_code = {d.driver_code: d for d in controller.session.drivers}
    selected = series_by_code[selected_code]
    timestamp = controller.state.current_timestamp

    def candidate(row, side):
        if row is None:
            return None
        rival = series_by_code[row.driver_code]
        gap_driver, reference = (
            (selected, rival) if side is RivalSide.AHEAD else (rival, selected)
        )
        return RivalCandidate(
            row.driver_code,
            side,
            _interval_seconds(gap_driver, reference, timestamp),
            row.team_colour,
        )

    ahead_row = rows[index - 1] if index > 0 else None
    behind_row = rows[index + 1] if index + 1 < len(rows) else None
    return candidate(ahead_row, RivalSide.AHEAD), candidate(
        behind_row, RivalSide.BEHIND
    )


def _interval_seconds(driver, reference, timestamp: float) -> float | None:
    update = latest(driver.timing_updates, timestamp)
    if update is not None and (
        update.ahead_number is None or update.ahead_number == reference.driver_number
    ):
        parsed = _parse_gap(update.interval_to_ahead)
        if parsed is not None:
            return parsed
    lap = latest(driver.lap_completions, timestamp)
    if lap is None:
        return None
    other = next(
        (
            item
            for item in reference.lap_completions
            if item.lap_number == lap.lap_number
        ),
        None,
    )
    if other is None or other.timestamp > timestamp:
        return None
    return abs(lap.timestamp - other.timestamp)


def _parse_gap(raw: str | None) -> float | None:
    if not raw:
        return None
    clean = raw.strip().upper().replace(" ", "")
    if "LAP" in clean:
        return None
    try:
        if ":" in clean:
            parts = clean.removeprefix("+").split(":")
            return sum(float(part) * 60**i for i, part in enumerate(reversed(parts)))
        value = float(re.sub(r"^[+]", "", clean))
        return value if value >= 0 else None
    except ValueError:
        return None


def _tyre_state(driver: DriverReplaySeries, timestamp: float) -> TyreState:
    update = latest(driver.tyre_updates, timestamp)
    compound = update.compound if update else None
    visits = [
        v
        for v in driver.pit_visits
        if v.exit_timestamp is not None and v.exit_timestamp <= timestamp
    ]
    fitted_at = visits[-1].exit_timestamp if visits else 0.0
    age = sum(
        1 for lap in driver.lap_completions if fitted_at < lap.timestamp <= timestamp
    )
    return TyreState(
        compound=compound,
        tyre_laps=age,
        front_left_laps=age,
        front_right_laps=age,
        rear_left_laps=age,
        rear_right_laps=age,
        stint_number=len(visits) + 1,
        age_is_estimated=not bool(visits),
        wheel_images=_wheel_images(compound),
    )


def _wheel_images(compound: str | None):
    folder = {"WET": "full wet"}.get(compound or "", (compound or "").casefold())
    if not folder:
        return (None, None, None, None)
    paths = []
    for wheel in ("FL", "FR", "RL", "RR"):
        try:
            paths.append(
                resolve_asset(
                    Path("tyres") / "tyre life" / folder / f"{wheel} - {folder}.png"
                )
            )
        except FileNotFoundError:
            paths.append(None)
    return tuple(paths)


def _trend(
    samples: tuple[DriverReplaySample, ...],
    timestamp: float,
    season: int | None = None,
    live_sample: DriverReplaySample | None = None,
) -> tuple[DriverTrendPoint, ...]:
    timestamps = tuple(sample.timestamp for sample in samples)
    window = samples[: bisect_right(timestamps, timestamp)]
    window = _extrema_preserving_samples(window, 2_400)
    points = tuple(
        DriverTrendPoint(
            s.timestamp,
            s.speed_kmh,
            _normalise_throttle(s.throttle_percent),
            s.brake_applied,
            s.gear,
            s.lap_number,
            s.drs >= 10
            if season is not None and season <= 2025 and s.drs is not None
            else None,
        )
        for s in window
    )
    if live_sample is None:
        return points
    live_point = DriverTrendPoint(
        timestamp=timestamp,
        speed_kmh=live_sample.speed_kmh,
        throttle_percent=_normalise_throttle(live_sample.throttle_percent),
        brake_active=live_sample.brake_applied,
        gear=live_sample.gear,
        lap_number=live_sample.lap_number,
        drs_open=(
            live_sample.drs >= 10
            if season is not None and season <= 2025 and live_sample.drs is not None
            else None
        ),
    )
    if points and abs(points[-1].timestamp - timestamp) <= 1e-9:
        return (*points[:-1], live_point)
    return (*points, live_point)


def _cached_trend(
    controller: ReplayPageController,
    driver: DriverReplaySeries,
    timestamp: float,
    season: int | None,
    live_sample: DriverReplaySample | None,
) -> tuple[DriverTrendPoint, ...]:
    """Reuse a prepared full-session graph series across replay frames."""

    key = (driver.driver_code, season)
    cached = controller._driver_view_trend_cache.get(key)
    if cached is None or cached[0] is not driver.samples:
        reduced = _extrema_preserving_samples(driver.samples, 2_400)
        prepared = tuple(_trend_point(sample, season) for sample in reduced)
        cached = (
            driver.samples,
            tuple(point.timestamp for point in prepared),
            prepared,
        )
        controller._driver_view_trend_cache[key] = cached
    _samples, timestamps, prepared = cached
    points = prepared[: bisect_right(timestamps, timestamp)]
    if live_sample is None:
        return points
    live_point = _trend_point(live_sample, season, timestamp=timestamp)
    if points and abs(points[-1].timestamp - timestamp) <= 1e-9:
        return (*points[:-1], live_point)
    return (*points, live_point)


def _trend_point(
    sample: DriverReplaySample,
    season: int | None,
    *,
    timestamp: float | None = None,
) -> DriverTrendPoint:
    return DriverTrendPoint(
        sample.timestamp if timestamp is None else timestamp,
        sample.speed_kmh,
        _normalise_throttle(sample.throttle_percent),
        sample.brake_applied,
        sample.gear,
        sample.lap_number,
        sample.drs >= 10
        if season is not None and season <= 2025 and sample.drs is not None
        else None,
    )


def _normalise_throttle(value: float | None) -> float | None:
    if value is None:
        return None
    return max(0.0, min(float(value), 100.0))


def _qualifying_state(controller, page, driver, sample, chosen, timestamp):
    tower = page.timing_tower
    if not controller.is_qualifying_session:
        return QualifyingState()
    phase = (tower.qualifying_part or "Q1").upper()
    rows = tower.rows
    position = page.selected_driver.position
    cutoff = None
    if phase == "Q1":
        cutoff = max(1, len(rows) - 5)
    elif phase == "Q2":
        cutoff = min(10, len(rows))
    valid_bests = sorted(
        value
        for candidate in controller.session.drivers
        if (value := controller._qualifying_best_lap(candidate, timestamp)) is not None
    )
    selected_best = controller._qualifying_best_lap(driver, timestamp)
    cutoff_best = (
        valid_bests[cutoff - 1]
        if cutoff is not None and len(valid_bests) >= cutoff
        else None
    )
    margin = (
        None
        if selected_best is None or cutoff_best is None
        else cutoff_best - selected_best
    )
    return QualifyingState(
        enabled=True,
        phase=phase,
        time_remaining_seconds=tower.qualifying_time_remaining_seconds,
        position=position,
        cutoff_position=cutoff,
        cutoff_margin_seconds=margin,
        attempt_state=_qualifying_attempt_state(controller, driver, sample, timestamp),
        traffic_relevant=bool(
            chosen is not None
            and chosen.gap_seconds is not None
            and chosen.gap_seconds <= 3.0
        ),
        sectors=_qualifying_sectors(controller, driver, sample, timestamp),
        periods=controller.qualifying_periods(),
    )


def _qualifying_sectors(controller, driver, sample, timestamp):
    statuses = controller._qualifying_sector_statuses(driver, sample, timestamp)
    lap = (
        None
        if sample is None or sample.lap_number is None
        else next(
            (
                candidate
                for candidate in driver.lap_completions
                if candidate.lap_number == sample.lap_number
            ),
            None,
        )
    )
    states = []
    completed_count = 0
    for index, status in enumerate(statuses):
        value = None if lap is None else controller._sector_value(lap, index)
        crossing = (
            float("inf") if lap is None else controller._sector_crossing(lap, index)
        )
        if crossing > timestamp:
            value = None
        else:
            completed_count += value is not None
        previous = []
        if lap is not None and value is not None:
            previous = [
                (controller._sector_crossing(candidate, index), candidate_value)
                for candidate in driver.lap_completions
                if candidate is not lap
                and candidate.counts_for_sector_records
                and controller._sector_crossing(candidate, index) < crossing
                and (candidate_value := controller._sector_value(candidate, index))
                is not None
            ]
        previous_value = max(previous, default=(0.0, None), key=lambda item: item[0])[1]
        delta = (
            None if value is None or previous_value is None else value - previous_value
        )
        timing_class = {
            "PURPLE": SectorTimingClass.SESSION_BEST,
            "GREEN": SectorTimingClass.PERSONAL_BEST,
            "WHITE": SectorTimingClass.MATCHED_BEST,
            "YELLOW": SectorTimingClass.SLOWER,
            "RED": SectorTimingClass.INVALID,
        }.get(status, SectorTimingClass.NOT_SET)
        states.append(
            SectorTimingState(
                number=index + 1,
                time_seconds=value,
                delta_seconds=delta,
                timing_class=timing_class,
                current=False,
            )
        )
    if completed_count < 3:
        states[completed_count] = replace(states[completed_count], current=True)
    return tuple(states)


def _qualifying_attempt_state(controller, driver, sample, timestamp):
    pit = controller.pit_timer_for_driver(driver.driver_code)
    if pit.label == "IN PIT":
        return "PIT"
    statuses = controller._qualifying_sector_statuses(driver, sample, timestamp)
    if any(status != "NOT_SET" for status in statuses):
        return "FLYING LAP"
    latest_exit = max(
        (
            visit.exit_timestamp
            for visit in driver.pit_visits
            if visit.exit_timestamp is not None and visit.exit_timestamp <= timestamp
        ),
        default=None,
    )
    if latest_exit is not None and timestamp - latest_exit <= 120:
        return "OUT LAP"
    return "PREPARING LAP"


def _driver_context(
    controller: ReplayPageController,
    driver: DriverReplaySeries,
    pit_timer,
    lifecycle: DriverLifecycleState,
    position: int | None,
    timestamp: float,
) -> DriverContextState:
    if pit_timer.label == "IN PIT":
        return DriverContextState(
            kind=DriverContextKind.PIT_IN,
            timer_seconds=pit_timer.elapsed_seconds,
            timing_class=PitTimingClass.RUNNING,
            timing_label="CURRENT VISIT",
        )
    if pit_timer.label == "OUT PIT":
        timing_class, timing_label = _pit_timing_result(
            controller.session.drivers,
            driver,
            pit_timer.visit_id,
            timestamp,
        )
        return DriverContextState(
            kind=DriverContextKind.PIT_OUT,
            timer_seconds=pit_timer.duration_seconds,
            phase_elapsed_seconds=pit_timer.elapsed_seconds or 0.0,
            timing_class=timing_class,
            timing_label=timing_label,
        )

    status = {
        DriverLifecycleState.RETIRED: ("OUT", "RETIRED"),
        DriverLifecycleState.DNS: ("OUT", "DNS"),
        DriverLifecycleState.STOPPED: ("STOPPED", "RECORDED STATUS"),
        DriverLifecycleState.UNKNOWN: ("NO DATA", "TELEMETRY UNAVAILABLE"),
        DriverLifecycleState.FINISHED: ("FINISHED", "CLASSIFIED"),
    }.get(lifecycle)
    if status is not None:
        return DriverContextState(
            kind=DriverContextKind.STATUS,
            primary_status=status[0],
            secondary_status=status[1],
            last_position=position,
        )
    return DriverContextState()


def _pit_timing_result(drivers, selected, visit_id, timestamp):
    completed = [
        (driver, visit)
        for driver in drivers
        for visit in driver.pit_visits
        if visit.exit_timestamp is not None
        and visit.exit_timestamp <= timestamp
        and visit.duration_seconds is not None
    ]
    current = next(
        (
            visit
            for driver, visit in completed
            if driver.driver_code == selected.driver_code and visit.visit_id == visit_id
        ),
        None,
    )
    if current is None or current.duration_seconds is None:
        return PitTimingClass.RUNNING, "COMPLETED VISIT"
    duration = current.duration_seconds
    session_best = min(visit.duration_seconds for _driver, visit in completed)
    if abs(duration - session_best) <= 0.001:
        return PitTimingClass.SESSION_BEST, "SESSION BEST"
    previous = [
        visit.duration_seconds
        for driver, visit in completed
        if driver.driver_code == selected.driver_code
        and visit.visit_id != current.visit_id
        and visit.exit_timestamp <= current.exit_timestamp
    ]
    if not previous or duration < min(previous) - 0.001:
        return PitTimingClass.PERSONAL_BEST, "PERSONAL BEST"
    if abs(duration - min(previous)) <= 0.001:
        return PitTimingClass.MATCHED_BEST, "MATCHED BEST"
    return PitTimingClass.SLOWER, "SLOWER"


def _extrema_preserving_samples(samples, maximum_points):
    """Compress long histories while retaining speed/throttle extrema and brakes."""

    if len(samples) <= maximum_points:
        return samples
    bucket_count = max(1, (maximum_points - 2) // 8)
    selected: set[int] = {0, len(samples) - 1}
    for bucket in range(bucket_count):
        start = bucket * len(samples) // bucket_count
        stop = min(len(samples), (bucket + 1) * len(samples) // bucket_count)
        if stop <= start:
            continue
        indices = range(start, stop)
        selected.update((start, stop - 1))
        for field in ("speed_kmh", "throttle_percent"):
            available = [
                index for index in indices if getattr(samples[index], field) is not None
            ]
            if available:
                selected.add(
                    min(available, key=lambda index: getattr(samples[index], field))
                )
                selected.add(
                    max(available, key=lambda index: getattr(samples[index], field))
                )
        braking = [index for index in indices if samples[index].brake_applied]
        if braking:
            selected.update((braking[0], braking[-1]))
    return tuple(samples[index] for index in sorted(selected))


def _lap_time(seconds: float | None) -> str | None:
    return None if seconds is None else format_race_time(seconds).removeprefix("00:")


def _lap_delta(difference: float) -> str:
    return "0.000" if abs(difference) < 0.0005 else f"{difference:+.3f}"

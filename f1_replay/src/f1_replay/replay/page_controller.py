"""Replay-page state and presentation assembly, independent of Pygame."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import replace
from datetime import timedelta
from math import isfinite
from collections import deque

from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    WeatherReplaySample,
)
from f1_replay.models.replay_page import (
    DriverBadgeKind,
    PitLaneDriverFrame,
    RaceFlagState,
    RaceReplayPageFrame,
    ReplayControlsFrame,
    SelectedDriverFrame,
    SessionInformationFrame,
    TimingTowerFrame,
    TimingTowerRowFrame,
    TrackMarkerFrame,
    TrackViewportFrame,
)
from f1_replay.models.replay_session import ReplaySessionType
from f1_replay.models.replay_state import ReplayState
from f1_replay.models.sector_timing import DriverSectorFrame
from f1_replay.replay.driver_status_manager import DriverStatusManager
from f1_replay.replay.race_flag_presentation import race_flag_presentation
from f1_replay.replay.race_state_timeline import RaceStateSnapshot, RaceStateTimeline
from f1_replay.replay.sectors import LiveSectorTimingService
from f1_replay.replay.start_positions import estimate_opening_position, initialise_grid
from f1_replay.replay.timing_tower_position_changes import (
    TimingTowerPositionChanges,
)
from f1_replay.timing.driver_lifecycle import (
    DriverLifecycleState,
    determine_driver_lifecycle,
    fastest_lap_events,
    pit_timer_at,
    resolve_outside_statuses,
)
from f1_replay.timing.driver_numbers import driver_number_for
from f1_replay.timing.race_timing import (
    RaceTimingIndex,
    format_pit_time,
    latest,
)


# 
# - driver_view_adapter.py ("from f1_replay.replay.page_controller import ReplayPageController")
# - race_replay.py ("from f1_replay.replay.page_controller import ReplayPageController")


class ReplayPageController:
    """Own playback/selection state and build one consistent UI frame."""

    FASTEST_LAP_DISPLAY_SECONDS = 1.5

    def __init__(self, replay: LoadedWeekendReplay) -> None:
        self.replay = replay
        self.session_index = 0
        self.state = ReplayState()
        self._timing_mode = "LEADER"
        self._manual_driver_code: str | None = None
        self._auto_driver_code: str | None = None
        self._auto_focus_elapsed = 0.0
        self._auto_focus_interval = 10.0
        self._focus_queue: deque[str] = deque()
        self._previous_positions: dict[str, int] = {}
        self._previous_leader_code: str | None = None
        self._timestamps: dict[str, tuple[float, ...]] = {}
        self._track_points: tuple[tuple[float, float], ...] = ()
        self._weather_timestamps: tuple[float, ...] = ()
        self._sector_record_timestamps: tuple[float, ...] = ()
        self._sector_record_snapshots: tuple[
            tuple[tuple[float | None, str], ...], ...
        ] = ()
        self._driver_view_trend_cache: dict[tuple[str, int | None], object] = {}
        self._position_changes = TimingTowerPositionChanges()
        self.pending_session_transition = False
        self.replay_complete = False
        self._prepare_session()
        if replay.plan.resume_requested:
            self.seek_relative(self.session.resume_position)
            if self.session.resume_speed in (0.5,1.0,2.0,4.0):
                self.state.current_speed = self.session.resume_speed
            if self.session.resume_driver_code in self._timestamps:
                self.select_driver(self.session.resume_driver_code)

    @property
    def session(self) -> LoadedReplaySession:
        return self.replay.sessions[self.session_index]

    @property
    def session_type(self) -> ReplaySessionType:
        """Return the canonical type for the active playlist entry."""

        return self.replay.plan.sessions[self.session_index].session_type

    @property
    def is_qualifying_session(self) -> bool:
        return self.session_type is ReplaySessionType.QUALIFYING

    @property
    def manual_driver_code(self) -> str | None:
        return self._manual_driver_code

    def update(self, elapsed_seconds: float) -> None:
        if elapsed_seconds < 0:
            raise ValueError("elapsed_seconds must be at least 0")
        self._fastest_lap_remaining = max(
            0.0, self._fastest_lap_remaining - elapsed_seconds
        )
        if not self._fastest_lap_remaining:
            self._fastest_lap_flash = None
        if not self.state.is_playing:
            return
        self._position_changes.update(elapsed_seconds)
        previous_timestamp = self.state.current_timestamp
        remaining = elapsed_seconds * self.state.current_speed
        while self.state.is_playing:
            until_session_end = max(
                0.0,
                self.session.duration_seconds - self.state.current_timestamp,
            )
            if remaining < until_session_end:
                self.state.current_timestamp += remaining
                break

            remaining -= until_session_end
            self.state.current_timestamp = self.session.duration_seconds
            self.state.is_playing = False
            if self.session_index + 1 < len(self.replay.sessions):
                self.pending_session_transition = True
            else:
                self.replay_complete = True
            break
        event = latest(self._fastest_lap_events, self.state.current_timestamp)
        if event is not None and event.timestamp > previous_timestamp:
            # Display time is real elapsed UI time, so 4x playback does not
            # reduce the readable flash to a quarter of its duration.
            age = (
                self.state.current_timestamp - event.timestamp
            ) / self.state.current_speed
            self._fastest_lap_remaining = max(
                0.0, self.FASTEST_LAP_DISPLAY_SECONDS - age
            )
            self._fastest_lap_flash = event if self._fastest_lap_remaining else None
        self._update_auto_focus(elapsed_seconds)

    def toggle_timing_mode(self) -> str:
        if self.session_type is ReplaySessionType.QUALIFYING:
            return self._timing_mode
        modes = ("LEADER", "INTERVAL", "TIME")
        self._timing_mode = modes[(modes.index(self._timing_mode) + 1) % len(modes)]
        return self._timing_mode

    def toggle_playback(self) -> None:
        if self.state.is_playing:
            self.pause()
        else:
            self.play()

    def play(self) -> None:
        if self.pending_session_transition:
            return
        if self.state.current_timestamp >= self.session.duration_seconds:
            self.state.current_timestamp = 0.0
            self.replay_complete = False
            self._clear_fastest_lap_flash()
        self.state.is_playing = True

    def pause(self) -> None:
        self.state.is_playing = False

    def reset(self) -> None:
        self.state.current_timestamp = 0.0
        self.state.is_playing = False
        self.pending_session_transition = False
        self.replay_complete = False
        self._clear_fastest_lap_flash()
        self._reset_auto_focus()
        self._reset_position_changes()

    def restart_replay(self) -> None:
        """Return a weekend replay to its first loaded session."""
        self.session_index = 0
        self.state.current_timestamp = 0.0
        self.state.current_lap_number = 1
        self.state.is_playing = False
        self.pending_session_transition = False
        self.replay_complete = False
        self._prepare_session()
        if (
            self._manual_driver_code is not None
            and self._manual_driver_code not in self._timestamps
        ):
            self.clear_driver_selection()

    def advance_session(self) -> None:
        """Advance a completed playlist item after the transition UI confirms."""
        if not self.pending_session_transition:
            raise ValueError("there is no pending replay session transition")
        self.session_index += 1
        self.state.current_timestamp = 0.0
        self.state.current_lap_number = 1
        self.state.is_playing = False
        self.pending_session_transition = False
        self.replay_complete = False
        self._prepare_session()
        if (
            self._manual_driver_code is not None
            and self._manual_driver_code not in self._timestamps
        ):
            self.clear_driver_selection()

    def seek_relative(self, seconds: float) -> None:
        self.state.current_timestamp = min(
            self.session.duration_seconds,
            max(0.0, self.state.current_timestamp + seconds),
        )
        self._reset_auto_focus()
        self._clear_fastest_lap_flash()
        self._reset_position_changes()
        event = latest(self._fastest_lap_events, self.state.current_timestamp)
        if event is not None:
            age = self.state.current_timestamp - event.timestamp
            if age < self.FASTEST_LAP_DISPLAY_SECONDS:
                self._fastest_lap_flash = event
                self._fastest_lap_remaining = self.FASTEST_LAP_DISPLAY_SECONDS - age

    def _clear_fastest_lap_flash(self) -> None:
        self._fastest_lap_flash = None
        self._fastest_lap_remaining = 0.0

    def set_speed(self, speed: float) -> None:
        if speed not in (0.5, 1.0, 2.0, 4.0):
            raise ValueError("speed must be 0.5, 1, 2, or 4")
        self.state.current_speed = speed

    def select_driver(self, driver_code: str) -> None:
        codes = {driver.driver_code for driver in self.session.drivers}
        if driver_code not in codes:
            raise ValueError(f"unknown driver code: {driver_code}")
        if self._manual_driver_code == driver_code:
            self.clear_driver_selection()
            return
        self._manual_driver_code = driver_code
        self.state.selected_driver_id = driver_code

    def lock_driver_selection(self, driver_code: str) -> None:
        """Pin a driver without the toggle-off behaviour used by replay clicks."""
        codes = {driver.driver_code for driver in self.session.drivers}
        if driver_code not in codes:
            raise ValueError(f"unknown driver code: {driver_code}")
        self._manual_driver_code = driver_code
        self.state.selected_driver_id = driver_code

    def clear_driver_selection(self) -> None:
        self._manual_driver_code = None
        self.state.selected_driver_id = None

    def sample_for_driver(
        self,
        driver_code: str,
        timestamp: float | None = None,
    ) -> DriverReplaySample | None:
        """Return the normalised sample used by alternate replay views."""
        driver = next(
            (
                candidate
                for candidate in self.session.drivers
                if candidate.driver_code == driver_code
            ),
            None,
        )
        if driver is None:
            raise ValueError(f"unknown driver code: {driver_code}")
        sample = self._sample_at(
            driver,
            self.state.current_timestamp if timestamp is None else timestamp,
        )
        if sample is None or sample.throttle_percent is None:
            return sample
        throttle = max(0.0, min(float(sample.throttle_percent), 100.0))
        return (
            sample
            if throttle == sample.throttle_percent
            else replace(sample, throttle_percent=throttle)
        )

    def frame(self) -> RaceReplayPageFrame:
        is_qualifying = self.is_qualifying_session
        qualifying_bests = (
            {
                driver.driver_code: self._qualifying_best_lap(
                    driver, self.state.current_timestamp
                )
                for driver in self.session.drivers
            }
            if is_qualifying
            else {}
        )
        race_snapshot = self._race_state_timeline.at(self.state.current_timestamp)
        # Classification remains fixed at the suspension point, but physical
        # telemetry must continue so cars can drive slowly back to the pits.
        data_timestamp = (
            race_snapshot.started_at
            if race_snapshot.state is RaceFlagState.RED_FLAG
            else self.state.current_timestamp
        )
        sampled = tuple(
            (driver, self._sample_at(driver, self.state.current_timestamp))
            for driver in self.session.drivers
        )
        sector_frames = (
            {
                driver.driver_code: self._sector_timing.frame(
                    driver.driver_code, sample, self.state.current_timestamp
                )
                for driver, sample in sampled
            }
            if is_qualifying
            else {
                driver.driver_code: DriverSectorFrame.empty()
                for driver, _sample in sampled
            }
        )

        def _sort_key(item):
            driver, sample = item
            if is_qualifying:
                best = qualifying_bests[driver.driver_code]
                return (best is None, best or float("inf"), driver.driver_code)
            pos = self._timing_index.position(driver, sample, data_timestamp)
            # Keep the recorded classification, including retired drivers. Do
            # not reorder based on telemetry disappearance or physical XY.
            timing = latest(driver.timing_updates, data_timestamp)
            position_time = timing.position_timestamp if timing else 0.0
            return (
                driver.did_not_start,
                pos or 999,
                -position_time,
                driver.driver_code,
            )

        ordered = sorted(sampled, key=_sort_key)
        lifecycle_by_code = {
            driver.driver_code: determine_driver_lifecycle(
                driver,
                sample,
                self.state.current_timestamp,
                self.session.duration_seconds,
            )
            for driver, sample in sampled
        }
        leader = ordered[0][0]
        valid_codes = {driver.driver_code for driver, _ in sampled}
        if self._auto_driver_code not in valid_codes:
            self._auto_driver_code = leader.driver_code
        selected_code = (
            self._manual_driver_code or self._auto_driver_code or leader.driver_code
        )
        selected_driver, selected_sample = next(
            item for item in sampled if item[0].driver_code == selected_code
        )
        selected_tyre = latest(
            selected_driver.tyre_updates, self.state.current_timestamp
        )
        selected_laps = tuple(
            lap
            for lap in selected_driver.lap_completions
            if lap.timestamp <= self.state.current_timestamp
        )
        selected_best_lap = (
            qualifying_bests.get(selected_driver.driver_code)
            if is_qualifying
            else min(
                (
                    lap.lap_time_seconds
                    for lap in selected_laps
                    if lap.lap_time_seconds is not None and lap.counts_for_fastest
                ),
                default=None,
            )
        )
        selected_lap_started_at = selected_laps[-1].timestamp if selected_laps else 0.0
        current_lap = selected_sample.lap_number if selected_sample else None
        self.state.current_lap_number = current_lap or 1

        leader_sample = ordered[0][1] if ordered else None
        current_fastest_lap = latest(
            self._fastest_lap_events, self.state.current_timestamp
        )
        fastest_lap_driver = (
            current_fastest_lap.driver_code if current_fastest_lap else None
        )
        positions = {
            driver.driver_code: index
            for index, (driver, _sample) in enumerate(ordered, start=1)
        }
        eligible = {
            code
            for code, lifecycle in lifecycle_by_code.items()
            if lifecycle is DriverLifecycleState.ACTIVE
        }
        if race_snapshot.state is RaceFlagState.RED_FLAG:
            self._position_changes.reset(positions, set())
            movements = {}
        else:
            movements = self._position_changes.observe(positions, eligible)
        driver_statuses = {
            driver.driver_code: self._driver_status_manager.at(
                driver,
                lifecycle_by_code[driver.driver_code],
                self.state.current_timestamp,
                fastest_lap=driver.driver_code == fastest_lap_driver,
            )
            for driver, _sample in ordered
        }
        rows = tuple(
            self._build_tower_row_frame(
                index,
                driver,
                sample,
                leader,
                ordered[index - 2][0] if index > 1 else None,
                is_qualifying,
                fastest_lap_driver,
                driver_statuses[driver.driver_code],
                movements.get(driver.driver_code),
                self.state.current_timestamp,
                qualifying_bests.get(driver.driver_code),
                qualifying_bests.get(leader.driver_code),
                sector_frames[driver.driver_code],
            )
            for index, (driver, sample) in enumerate(ordered, start=1)
        )
        final_lap_started_at = (
            None if is_qualifying else self._final_lap_started_at(leader)
        )
        final_lap = final_lap_started_at is not None
        chequered_started_at = (
            None if is_qualifying else self._chequered_started_at(leader)
        )
        if chequered_started_at is not None:
            race_snapshot = RaceStateSnapshot(
                RaceFlagState.CHEQUERED, chequered_started_at
            )
        race_flag = race_flag_presentation(
            race_snapshot,
            self.state.current_timestamp,
            final_lap=final_lap,
            final_lap_started_at=final_lap_started_at,
        )
        # Physical pit-lane presence must use live replay time even while a red
        # flag freezes the official classification at the suspension instant.
        # This removes the circuit dot as soon as the recorded pit entry occurs.
        pit_timers = {
            driver.driver_code: pit_timer_at(driver, self.state.current_timestamp)
            for driver, _sample in sampled
        }
        in_pit_codes = {
            code
            for code, timer in pit_timers.items()
            if timer.label == "IN PIT"
            and lifecycle_by_code[code] is DriverLifecycleState.PITTING
        }
        markers = tuple(
            TrackMarkerFrame(
                driver_code=driver.driver_code,
                x_coordinate=sample.x_coordinate,
                y_coordinate=sample.y_coordinate,
                colour=_team_colour(driver.team_colour),
                manually_selected=driver.driver_code == self._manual_driver_code,
            )
            for driver, sample in sampled
            if sample is not None
            and sample.x_coordinate is not None
            and sample.y_coordinate is not None
            and not driver.did_not_start
            and driver.driver_code not in in_pit_codes
            and lifecycle_by_code[driver.driver_code]
            not in {DriverLifecycleState.PITTING, DriverLifecycleState.RETIRED}
        )
        pit_lane_drivers = tuple(
            PitLaneDriverFrame(
                driver_code=driver.driver_code,
                colour=_team_colour(driver.team_colour),
                elapsed_seconds=pit_timers[driver.driver_code].elapsed_seconds,
                manually_selected=driver.driver_code == self._manual_driver_code,
            )
            for driver, _sample in ordered
            if driver.driver_code in in_pit_codes
        )
        if self._track_points:
            track = TrackViewportFrame(
                self._track_points,
                markers,
                circuit_geometry=self.session.circuit_geometry,
                pit_lane_drivers=pit_lane_drivers,
                race_flag=race_flag,
            )
        else:
            track = TrackViewportFrame(
                (),
                markers,
                self.session.circuit_unavailable_reason
                or "Circuit reference lap is unavailable for this session.",
                pit_lane_drivers=pit_lane_drivers,
                race_flag=race_flag,
            )

        schedule = self.session.scheduled_session
        weather = self._weather_at(self.state.current_timestamp)
        sector_records = self._sector_records_at(self.state.current_timestamp)
        fastest_lap = latest(self._fastest_lap_events, self.state.current_timestamp)
        date_time = (
            (
                schedule.scheduled_start
                + timedelta(seconds=self.state.current_timestamp)
            ).strftime("%d %b %Y · %H:%M")
            if schedule.scheduled_start
            else ("Unavailable")
        )
        qualifying_phase, qualifying_remaining = (
            self._qualifying_phase_at(self.state.current_timestamp)
            if is_qualifying
            else ("", None)
        )
        selected_qualifying_best = qualifying_bests.get(selected_driver.driver_code)
        leader_qualifying_best = qualifying_bests.get(leader.driver_code)
        return RaceReplayPageFrame(
            timing_tower=TimingTowerFrame(
                rows=rows,
                current_lap=leader_sample.lap_number if leader_sample else None,
                total_laps=self.session.lap_count,
                timing_label=(
                    "LAP TIME"
                    if is_qualifying
                    else "GAP"
                    if self._timing_mode == "LEADER"
                    else self._timing_mode
                ),
                selected_driver_code=self._manual_driver_code,
                session_mode=self.session_type.value,
                qualifying_part=qualifying_phase if is_qualifying else None,
                qualifying_time_remaining_seconds=qualifying_remaining,
                race_flag=race_flag,
            ),
            selected_driver=SelectedDriverFrame(
                position=next(
                    index
                    for index, (driver, _) in enumerate(ordered, 1)
                    if driver.driver_code == selected_code
                ),
                driver_code=selected_driver.driver_code,
                driver_name=selected_driver.driver_name,
                team_name=selected_driver.team_name or "Team unavailable",
                team_colour=_team_colour(selected_driver.team_colour),
                driver_number=driver_number_for(
                    self.replay.plan.season,
                    selected_driver.driver_name,
                    selected_driver.team_name,
                    selected_driver.driver_number,
                ),
                current_lap=current_lap,
                total_laps=self.session.lap_count,
                best_lap_seconds=selected_best_lap,
                current_lap_seconds=max(
                    0.0, self.state.current_timestamp - selected_lap_started_at
                ),
                speed_kmh=selected_sample.speed_kmh if selected_sample else None,
                tyre_compound=(
                    selected_tyre.compound
                    if selected_tyre
                    and selected_tyre.compound
                    and not selected_driver.did_not_start
                    else ""
                ),
                x_coordinate=(
                    selected_sample.x_coordinate if selected_sample else None
                ),
                y_coordinate=(
                    selected_sample.y_coordinate if selected_sample else None
                ),
                status_text=self._selected_driver_status_text(
                    selected_driver, selected_sample
                ),
                # Pit timers remain available through pit_timer_for_driver()
                # for the future extended driver view, not this summary.
                pit_timer_text="",
                position_estimated=bool(
                    selected_sample and selected_sample.position_estimated
                ),
                qualifying_phase=qualifying_phase,
                qualifying_time_remaining_seconds=qualifying_remaining,
                qualifying_gap_to_p1_seconds=(
                    selected_qualifying_best - leader_qualifying_best
                    if selected_qualifying_best is not None
                    and leader_qualifying_best is not None
                    else None
                ),
            ),
            track=track,
            session_information=SessionInformationFrame(
                race_name=self.session.event_name,
                circuit_name=self.session.circuit_name,
                session_type=self.session_type.value.title(),
                date_time_text=date_time,
                country_name=self.session.country_name,
                air_temperature_c=(
                    weather.air_temperature_c if weather is not None else None
                ),
                track_temperature_c=(
                    weather.track_temperature_c if weather is not None else None
                ),
                humidity_percent=(
                    weather.humidity_percent if weather is not None else None
                ),
                wind_speed_kmh=(
                    weather.wind_speed_kmh if weather is not None else None
                ),
                replay_speed=self.state.current_speed,
                is_playing=self.state.is_playing,
                sector_1_seconds=sector_records[0][0],
                sector_2_seconds=sector_records[1][0],
                sector_3_seconds=sector_records[2][0],
                sector_1_driver_code=sector_records[0][1],
                sector_2_driver_code=sector_records[1][1],
                sector_3_driver_code=sector_records[2][1],
                best_lap_seconds=(
                    fastest_lap.lap_time_seconds if fastest_lap is not None else None
                ),
                best_lap_driver_code=(
                    fastest_lap.driver_code if fastest_lap is not None else ""
                ),
                sector_1_driver_colour=self._driver_colour(sector_records[0][1]),
                sector_2_driver_colour=self._driver_colour(sector_records[1][1]),
                sector_3_driver_colour=self._driver_colour(sector_records[2][1]),
                best_lap_driver_colour=self._driver_colour(
                    fastest_lap.driver_code if fastest_lap is not None else ""
                ),
            ),
            controls=ReplayControlsFrame(
                current_timestamp=self.state.current_timestamp,
                duration_seconds=self.session.duration_seconds,
                playback_speed=self.state.current_speed,
                is_playing=self.state.is_playing,
                timeline_sections=(
                    self.qualifying_periods() if is_qualifying else ()
                ),
            ),
        )

    def qualifying_periods(self) -> tuple[tuple[float, float], ...]:
        """Expose real phase bounds to both shared replay-control surfaces."""
        if not self.is_qualifying_session:
            return ()
        return tuple(
            (
                max(0.0, min(self.session.duration_seconds, start)),
                max(0.0, min(self.session.duration_seconds, end)),
            )
            for start, end in self._qualifying_periods()
        )

    def _prepare_session(self) -> None:
        if not self.session.drivers:
            raise ValueError("a replay page needs at least one driver")
        self._timing_index = RaceTimingIndex(self.session.drivers)
        self._race_state_timeline = RaceStateTimeline(self.session)
        self._driver_status_manager = DriverStatusManager(self.session)
        self._sector_timing = LiveSectorTimingService(self.session)
        self._driver_view_trend_cache.clear()
        self._fastest_lap_events = fastest_lap_events(self.session.drivers)
        self._clear_fastest_lap_flash()
        self._prepared_drivers = {
            driver.driver_code: driver
            for driver in initialise_grid(
                self.session.drivers, self.session.circuit_geometry
            )
        }
        self._timestamps = {
            driver.driver_code: tuple(sample.timestamp for sample in driver.samples)
            for driver in self._prepared_drivers.values()
        }
        self._weather_timestamps = tuple(
            sample.timestamp for sample in self.session.weather_samples
        )
        self._prepare_sector_records()
        self._auto_driver_code = None
        self._auto_focus_elapsed = 0.0
        self._focus_queue.clear()
        self._previous_positions = self._positions_at(self.state.current_timestamp)
        self._previous_leader_code = _leader_code(self._previous_positions)
        active_codes = {
            code
            for code, driver in self._prepared_drivers.items()
            if determine_driver_lifecycle(
                driver,
                self._sample_at(driver, self.state.current_timestamp),
                self.state.current_timestamp,
                self.session.duration_seconds,
            )
            is DriverLifecycleState.ACTIVE
        }
        self._position_changes.reset(self._previous_positions, active_codes)
        geometry = self.session.circuit_geometry
        self._track_points = geometry.source_points if geometry is not None else ()

    def _positions_at(self, timestamp: float) -> dict[str, int]:
        positions = {}
        for driver in self.session.drivers:
            position = self._timing_index.position(
                driver, self._sample_at(driver, timestamp), timestamp
            )
            if position is not None:
                positions[driver.driver_code] = position
        return positions

    def _reset_auto_focus(self) -> None:
        self._auto_driver_code = None
        self._auto_focus_elapsed = 0.0
        self._focus_queue.clear()
        self._previous_positions = self._positions_at(self.state.current_timestamp)
        self._previous_leader_code = _leader_code(self._previous_positions)

    def _reset_position_changes(self) -> None:
        positions = self._positions_at(self.state.current_timestamp)
        active_codes = {
            driver.driver_code
            for driver in self.session.drivers
            if determine_driver_lifecycle(
                driver,
                self._sample_at(driver, self.state.current_timestamp),
                self.state.current_timestamp,
                self.session.duration_seconds,
            )
            is DriverLifecycleState.ACTIVE
        }
        self._position_changes.reset(positions, active_codes)

    def _final_lap_started_at(self, leader: DriverReplaySeries) -> float | None:
        total = self.session.lap_count
        if total is None:
            return None
        if total <= 1:
            return 0.0
        crossing = next(
            (
                lap
                for lap in reversed(leader.lap_completions)
                if lap.lap_number == total - 1
                and lap.timestamp <= self.state.current_timestamp
            ),
            None,
        )
        return crossing.timestamp if crossing is not None else None

    def _chequered_started_at(self, leader: DriverReplaySeries) -> float | None:
        total = self.session.lap_count
        if total is None:
            return None
        crossing = next(
            (
                lap
                for lap in reversed(leader.lap_completions)
                if lap.lap_number >= total
                and lap.timestamp <= self.state.current_timestamp
            ),
            None,
        )
        return crossing.timestamp if crossing is not None else None

    def _update_auto_focus(self, elapsed_seconds: float) -> None:
        current_positions = self._positions_at(self.state.current_timestamp)
        current_leader = _leader_code(current_positions)
        self._previous_leader_code = current_leader
        if self._manual_driver_code is not None:
            self._previous_positions = current_positions
            return
        gainers = sorted(
            (
                (self._previous_positions[code] - position, code)
                for code, position in current_positions.items()
                if code in self._previous_positions
                and self._previous_positions[code] > position
            ),
            reverse=True,
        )
        for _, gainer in gainers:
            previous = self._previous_positions[gainer]
            current = current_positions[gainer]
            loser = next(
                (
                    code
                    for code, position in current_positions.items()
                    if code != gainer
                    and self._previous_positions.get(code) == current
                    and position == previous
                ),
                None,
            )
            for code in (gainer, loser):
                if code and code not in self._focus_queue:
                    self._focus_queue.append(code)
        self._previous_positions = current_positions
        self._auto_focus_elapsed += elapsed_seconds
        if self._auto_focus_elapsed < self._auto_focus_interval:
            return
        self._auto_focus_elapsed %= self._auto_focus_interval
        if self._focus_queue:
            self._auto_driver_code = self._focus_queue.popleft()
            return
        ordered = [
            code
            for code, _ in sorted(current_positions.items(), key=lambda item: item[1])
        ][:5]
        if not ordered:
            return
        if self._auto_driver_code in ordered:
            index = (ordered.index(self._auto_driver_code) + 1) % len(ordered)
            self._auto_driver_code = ordered[index]
        else:
            self._auto_driver_code = ordered[0]

    def _weather_at(self, timestamp: float) -> WeatherReplaySample | None:
        index = bisect_right(self._weather_timestamps, timestamp) - 1
        if index < 0:
            return None
        return self.session.weather_samples[index]

    def _prepare_sector_records(self) -> None:
        """Precompute race-best sector snapshots for inexpensive UI frames."""
        events = sorted(
            (
                completion.timestamp,
                driver.driver_code,
                completion,
            )
            for driver in self.session.drivers
            for completion in driver.lap_completions
            if completion.counts_for_sector_records
        )
        best: list[tuple[float | None, str]] = [(None, ""), (None, ""), (None, "")]
        timestamps: list[float] = []
        snapshots: list[tuple[tuple[float | None, str], ...]] = []
        for timestamp, driver_code, completion in events:
            for index, value in enumerate(
                (
                    completion.sector_1_seconds,
                    completion.sector_2_seconds,
                    completion.sector_3_seconds,
                )
            ):
                if (
                    value is not None
                    and isfinite(value)
                    and value > 0
                    and (best[index][0] is None or value < best[index][0])
                ):
                    best[index] = (value, driver_code)
            timestamps.append(timestamp)
            snapshots.append(tuple(best))
        self._sector_record_timestamps = tuple(timestamps)
        self._sector_record_snapshots = tuple(snapshots)

    def _sector_records_at(
        self, timestamp: float
    ) -> tuple[tuple[float | None, str], ...]:
        index = bisect_right(self._sector_record_timestamps, timestamp) - 1
        if index < 0:
            return ((None, ""), (None, ""), (None, ""))
        return self._sector_record_snapshots[index]

    def _qualifying_phase_at(self, timestamp: float) -> tuple[str, float]:
        periods = self._qualifying_periods()
        index = len(periods) - 1
        for candidate, (start, end) in enumerate(periods):
            next_start = (
                periods[candidate + 1][0]
                if candidate + 1 < len(periods)
                else float("inf")
            )
            if timestamp <= end or timestamp < next_start:
                index = candidate
                break
        start, end = periods[index]
        remaining = max(0.0, end - max(start, timestamp))
        return f"Q{min(3, index + 1)}", remaining

    def _qualifying_periods(self) -> tuple[tuple[float, float], ...]:
        periods: list[tuple[float, float]] = []
        active_start: float | None = None
        for event in self.session.session_status_events:
            status = event.status.strip().casefold()
            if status == "started" and active_start is None:
                active_start = event.timestamp
            elif status == "finished" and active_start is not None:
                periods.append((active_start, max(active_start, event.timestamp)))
                active_start = None
                if len(periods) == 3:
                    break
        if active_start is not None and len(periods) < 3:
            periods.append((active_start, self.session.duration_seconds))
        if not periods:
            periods.append((0.0, self.session.duration_seconds))
        return tuple(periods)

    def _qualifying_best_lap(
        self, driver: DriverReplaySeries, timestamp: float
    ) -> float | None:
        phase_start, _phase_end = self._qualifying_phase_window_at(timestamp)
        return min(
            (
                lap.lap_time_seconds
                for lap in driver.lap_completions
                if phase_start <= lap.timestamp <= timestamp
                and lap.counts_for_fastest
                and lap.lap_time_seconds is not None
            ),
            default=None,
        )

    def _qualifying_phase_window_at(self, timestamp: float) -> tuple[float, float]:
        periods = self._qualifying_periods()
        for index, period in enumerate(periods):
            next_start = (
                periods[index + 1][0] if index + 1 < len(periods) else float("inf")
            )
            if timestamp <= period[1] or timestamp < next_start:
                return period
        return periods[-1]

    def _qualifying_sector_statuses(
        self,
        driver: DriverReplaySeries,
        sample: DriverReplaySample | None,
        timestamp: float,
    ) -> tuple[str, str, str]:
        if sample is None or sample.lap_number is None:
            return ("NOT_SET", "NOT_SET", "NOT_SET")
        lap = next(
            (
                completion
                for completion in driver.lap_completions
                if completion.lap_number == sample.lap_number
            ),
            None,
        )
        if lap is None:
            return ("NOT_SET", "NOT_SET", "NOT_SET")
        statuses = []
        for sector_index in range(3):
            value = self._sector_value(lap, sector_index)
            crossing = self._sector_crossing(lap, sector_index)
            if value is None or crossing > timestamp:
                statuses.append("NOT_SET")
                continue
            if not lap.counts_for_sector_records:
                statuses.append("RED")
                continue
            session_values = [
                candidate_value
                for candidate in self.session.drivers
                for candidate_lap in candidate.lap_completions
                if candidate_lap.counts_for_sector_records
                and self._sector_crossing(candidate_lap, sector_index) <= timestamp
                and (candidate_value := self._sector_value(candidate_lap, sector_index))
                is not None
            ]
            previous_values = [
                candidate_value
                for candidate_lap in driver.lap_completions
                if candidate_lap is not lap
                and candidate_lap.counts_for_sector_records
                and self._sector_crossing(candidate_lap, sector_index) < crossing
                and (candidate_value := self._sector_value(candidate_lap, sector_index))
                is not None
            ]
            if session_values and value <= min(session_values) + 0.0005:
                statuses.append("PURPLE")
            elif previous_values and value < min(previous_values) - 0.0005:
                statuses.append("GREEN")
            elif previous_values and abs(value - min(previous_values)) <= 0.0005:
                statuses.append("WHITE")
            elif previous_values:
                statuses.append("YELLOW")
            else:
                statuses.append("WHITE")
        return tuple(statuses)

    @staticmethod
    def _sector_value(lap, sector_index: int) -> float | None:
        return (
            lap.sector_1_seconds,
            lap.sector_2_seconds,
            lap.sector_3_seconds,
        )[sector_index]

    @staticmethod
    def _sector_crossing(lap, sector_index: int) -> float:
        explicit = (
            lap.sector_1_timestamp,
            lap.sector_2_timestamp,
            lap.sector_3_timestamp,
        )[sector_index]
        return lap.timestamp if explicit is None else explicit

    def _build_tower_row_frame(
        self,
        position_index: int,
        driver: DriverReplaySeries,
        sample: DriverReplaySample | None,
        leader: DriverReplaySeries,
        preceding: DriverReplaySeries | None,
        is_qualifying: bool,
        fastest_lap_driver_code: str | None = None,
        driver_status=None,
        movement=None,
        effective_timestamp: float | None = None,
        qualifying_best: float | None = None,
        qualifying_leader_best: float | None = None,
        sector_timing=None,
    ) -> TimingTowerRowFrame:
        pos = position_index
        timestamp = (
            self.state.current_timestamp
            if effective_timestamp is None
            else effective_timestamp
        )
        lifecycle = determine_driver_lifecycle(
            driver,
            sample,
            timestamp,
            self.session.duration_seconds,
        )

        interval, timing_lap, source = self._timing_index.timing(
            self._timing_mode,
            driver,
            leader,
            preceding,
            timestamp,
        )
        status = self._status_text(driver, sample)
        if lifecycle is DriverLifecycleState.PITTING:
            status = ""
            sector_timing = DriverSectorFrame.empty()

        sector_statuses: tuple[str, ...] = ()
        if is_qualifying:
            # Retained as a compatibility field for callers that still inspect
            # the old static qualifying statuses. Rendering uses sector_timing.
            sector_statuses = self._qualifying_sector_statuses(driver, sample, timestamp)
            if qualifying_best is None:
                interval = "NO TIME"
            elif pos == 1 or qualifying_leader_best is None:
                interval = format_pit_time(qualifying_best)
            else:
                interval = f"+{qualifying_best - qualifying_leader_best:.3f}"

        tyre = latest(driver.tyre_updates, timestamp)
        tyre_text = (
            tyre.compound
            if tyre
            and tyre.compound
            and not driver.did_not_start
            and lifecycle
            not in {
                DriverLifecycleState.RETIRED,
                DriverLifecycleState.DNS,
            }
            else ""
        )

        outside_statuses = resolve_outside_statuses(
            lifecycle,
            driver.driver_code,
            fastest_lap_driver_code,
        )
        outside_statuses = tuple(
            badge for badge in outside_statuses if badge not in {"P", "PIT"}
        )

        return TimingTowerRowFrame(
            position=pos,
            driver_code=driver.driver_code,
            team_name=driver.team_name or "Team unavailable",
            team_colour=_team_colour(driver.team_colour),
            interval_text=interval,
            tyre_text=tyre_text,
            status_text=status,
            outside_statuses=outside_statuses,
            sector_statuses=sector_statuses,
            timing_lap=timing_lap,
            timing_source=source,
            pit_timer_text="",
            position_estimated=bool(sample and sample.position_estimated),
            fastest_lap_time_text=(
                format_pit_time(self._fastest_lap_flash.lap_time_seconds)
                if self._fastest_lap_flash and "FASTEST LAP" in outside_statuses
                else ""
            ),
            driver_badge=driver_status.visible if driver_status else None,
            driver_badges=(
                (driver_status.visible,)
                if driver_status
                and driver_status.visible
                not in {
                    DriverBadgeKind.OUT,
                    DriverBadgeKind.STOPPED,
                    DriverBadgeKind.NO_DATA,
                }
                else ()
            ),
            driver_badge_reason=driver_status.reason if driver_status else "",
            previous_position=(movement.previous_position if movement else None),
            movement_direction=(movement.direction if movement else None),
            movement_progress=(movement.progress if movement else 1.0),
            sector_timing=sector_timing,
        )

    def sector_timing_for_driver(self, driver_code: str):
        """Return the shared sector snapshot used by both replay views."""
        driver = self._prepared_drivers[driver_code]
        sample = self.sample_for_driver(driver_code)
        if determine_driver_lifecycle(
            driver,
            sample,
            self.state.current_timestamp,
            self.session.duration_seconds,
        ) is DriverLifecycleState.PITTING:
            return DriverSectorFrame.empty()
        return self._sector_timing.frame(
            driver_code, sample, self.state.current_timestamp
        )

    def _driver_colour(self, driver_code: str):
        driver = next(
            (item for item in self.session.drivers if item.driver_code == driver_code),
            None,
        )
        return _team_colour(driver.team_colour) if driver is not None else (185, 177, 174)

    def _driver_status(self, driver: DriverReplaySeries) -> str:
        return self._status_text(
            driver, self._sample_at(driver, self.state.current_timestamp)
        )

    def _status_text(self, driver, sample) -> str:
        lifecycle = determine_driver_lifecycle(
            driver, sample, self.state.current_timestamp, self.session.duration_seconds
        )
        return {
            DriverLifecycleState.RETIRED: "OUT",
            DriverLifecycleState.DNS: "DNS",
            DriverLifecycleState.STOPPED: "STOPPED",
            DriverLifecycleState.PITTING: "IN PIT",
            DriverLifecycleState.FINISHED: "FINISHED",
            DriverLifecycleState.UNKNOWN: "NO DATA",
            DriverLifecycleState.NOT_STARTED: "NOT STARTED",
        }.get(lifecycle, "")

    def _selected_driver_status_text(self, driver, sample) -> str:
        status = self._status_text(driver, sample)
        return "" if status in {"STOPPED", "NO DATA"} else status

    def pit_timer_for_driver(self, driver_code: str):
        """Public, replay-aware timer record for future pit-analysis views."""
        driver = self._prepared_drivers[driver_code]
        if self._status_text(
            driver, self._sample_at(driver, self.state.current_timestamp)
        ) in {"RETIRED", "DNS", "FINISHED"}:
            from f1_replay.models.race_timing import PitTimer
            return PitTimer()
        return pit_timer_at(driver, self.state.current_timestamp)

    def _pit_text(self, driver, sample) -> str:
        timer = self.pit_timer_for_driver(driver.driver_code)
        return (
            f"{timer.label} {format_pit_time(timer.elapsed_seconds)}"
            if timer.label
            else ""
        )

    def _sample_at(
        self,
        driver: DriverReplaySeries,
        timestamp: float,
    ) -> DriverReplaySample | None:
        driver = self._prepared_drivers[driver.driver_code]
        requested_timestamp = timestamp
        event = latest(driver.status_events, requested_timestamp)
        terminal = event is not None and event.status in {"retired", "finished"}
        stopped = event is not None and event.status == "stopped"
        if terminal or stopped:
            timestamp = min(timestamp, event.timestamp)
        timestamps = self._timestamps[driver.driver_code]
        index = bisect_right(timestamps, timestamp) - 1
        if index < 0:
            return None
        previous = driver.samples[index]
        previous = replace(
            previous,
            race_position=self._timing_index.position(driver, previous, timestamp),
        )
        completed = latest(driver.lap_completions, timestamp)
        if completed is not None:
            previous = replace(
                previous,
                lap_number=min(
                    completed.lap_number + 1,
                    self.session.lap_count or completed.lap_number + 1,
                ),
                last_lap_time_seconds=completed.lap_time_seconds,
            )
        if terminal:
            return replace(
                previous,
                speed_kmh=None,
                lap_number=completed.lap_number
                if completed is not None and event.status == "finished"
                else previous.lap_number,
            )
        next_index = index + 1
        if next_index >= len(driver.samples):
            return (
                replace(previous, speed_kmh=None)
                if timestamp > previous.timestamp + 5.0
                else previous
            )
        following = driver.samples[next_index]
        span = following.timestamp - previous.timestamp
        if span <= 0:
            return previous
        progress = (timestamp - previous.timestamp) / span
        if progress <= 0:
            return previous
        if span > 10.0 and not previous.position_estimated:
            # A telemetry outage is not permission to animate across the map.
            return replace(previous, speed_kmh=None)
        estimated = (
            estimate_opening_position(
                self.session.circuit_geometry, previous, following, progress
            )
            if previous.position_estimated
            else None
        )
        return DriverReplaySample(
            timestamp=timestamp,
            x_coordinate=estimated[0]
            if estimated
            else _interpolate_optional(
                previous.x_coordinate, following.x_coordinate, progress
            ),
            y_coordinate=estimated[1]
            if estimated
            else _interpolate_optional(
                previous.y_coordinate, following.y_coordinate, progress
            ),
            speed_kmh=_interpolate_optional(
                previous.speed_kmh, following.speed_kmh, progress
            ),
            rpm=_interpolate_optional_int(previous.rpm, following.rpm, progress),
            gear=previous.gear,
            throttle_percent=_interpolate_optional(
                previous.throttle_percent, following.throttle_percent, progress
            ),
            brake_applied=previous.brake_applied,
            drs=previous.drs,
            lap_number=previous.lap_number,
            race_position=previous.race_position,
            last_lap_time_seconds=previous.last_lap_time_seconds,
            position_estimated=previous.position_estimated,
        )


def _interpolate_optional(
    start: float | None,
    end: float | None,
    progress: float,
) -> float | None:
    """Linearly interpolate continuous telemetry when both endpoints exist."""
    if start is None or end is None:
        return start
    return float(start) + (float(end) - float(start)) * progress


def _interpolate_optional_int(
    start: int | None,
    end: int | None,
    progress: float,
) -> int | None:
    value = _interpolate_optional(start, end, progress)
    return round(value) if value is not None else None


def _driver_position(
    driver: DriverReplaySeries,
    sample: DriverReplaySample | None,
) -> int | None:
    if sample is not None and sample.race_position is not None:
        return sample.race_position
    if driver.grid_position is not None and driver.grid_position > 0:
        return driver.grid_position
    return None


def _leader_code(positions: dict[str, int]) -> str | None:
    if not positions:
        return None
    return min(positions, key=lambda code: positions[code])


def _team_colour(value: str | None) -> tuple[int, int, int]:
    if not value:
        return (205, 209, 217)
    cleaned = value.strip().lstrip("#")
    if len(cleaned) != 6:
        return (205, 209, 217)
    try:
        return tuple(int(cleaned[index : index + 2], 16) for index in (0, 2, 4))
    except ValueError:
        return (205, 209, 217)

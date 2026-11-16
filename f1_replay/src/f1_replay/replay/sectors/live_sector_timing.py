"""Deterministic live sector progress and pace classification."""

from __future__ import annotations

from bisect import bisect_right
from math import hypot

from f1_replay.models.replay_loading import (
    DriverReplaySample,
    LoadedReplaySession,
)
from f1_replay.models.sector_timing import (
    DriverSectorFrame,
    SectorPerformance,
    SectorProgressFrame,
)


class LiveSectorTimingService:
    """Build seek-safe sector snapshots from recorded crossings and live XY.

    Crossing timestamps decide the sector (so a noisy coordinate cannot put a
    car in the wrong sector); projected centre-line distance supplies the fluid
    within-sector fill. Time/reference progress is a truthful fallback when a
    circuit reference or a usable position sample is unavailable.
    """

    MATCH_TOLERANCE = 0.001

    def __init__(self, session: LoadedReplaySession) -> None:
        self._session = session
        self._drivers = {driver.driver_code: driver for driver in session.drivers}
        self._sample_times = {
            driver.driver_code: tuple(sample.timestamp for sample in driver.samples)
            for driver in session.drivers
        }
        self._boundaries = self._derive_boundaries()

    def frame(
        self,
        driver_code: str,
        sample: DriverReplaySample | None,
        timestamp: float,
    ) -> DriverSectorFrame:
        driver = self._drivers[driver_code]
        lap_number = sample.lap_number if sample is not None else None
        if lap_number is None:
            return DriverSectorFrame.empty()
        lap = next(
            (
                item
                for item in driver.lap_completions
                if item.lap_number == lap_number
            ),
            None,
        )
        previous = next(
            (
                item
                for item in reversed(driver.lap_completions)
                if item.lap_number < lap_number
            ),
            None,
        )
        lap_start = previous.timestamp if previous is not None else 0.0
        lap_end = lap.timestamp if lap is not None else float("inf")
        crossings = self._crossings(lap, lap_start, lap_end)
        current = 1
        if timestamp >= crossings[0]:
            current = 2
        if timestamp >= crossings[1]:
            current = 3
        if timestamp >= crossings[2]:
            current = None
        lap_elapsed = max(0.0, timestamp - lap_start)
        latest = self._latest_completion(driver, timestamp)
        sectors = []
        for index in range(3):
            number = index + 1
            completed = crossings[index] <= timestamp
            active = current == number
            official = self._value(lap, index) if completed else None
            sector_start = lap_start if index == 0 else crossings[index - 1]
            elapsed = (
                official
                if completed
                else max(0.0, timestamp - sector_start)
                if active
                else None
            )
            progress = (
                1.0
                if completed
                else self._progress(sample, index, elapsed, driver, timestamp)
                if active
                else 0.0
            )
            pace_available = completed or self._spatial_progress(sample, index) is not None
            performance, delta = self._performance(
                driver,
                lap,
                index,
                elapsed,
                progress,
                timestamp,
                completed,
                pace_available,
            )
            token = (
                f"{driver_code}:{lap_number}:{number}:{crossings[index]:.6f}"
                if completed
                else ""
            )
            sectors.append(
                SectorProgressFrame(
                    number,
                    progress,
                    elapsed,
                    official,
                    delta,
                    performance,
                    active,
                    completed,
                    token,
                )
            )
        return DriverSectorFrame(
            tuple(sectors),
            current,
            lap_number,
            lap_elapsed,
            latest[0] if latest else "",
            latest[1] if latest else None,
            latest[2] if latest else None,
            latest[3] if latest else SectorPerformance.NOT_SET,
        )

    def _progress(self, sample, index, elapsed, driver, timestamp) -> float:
        spatial = self._spatial_progress(sample, index)
        if spatial is not None:
            return spatial
        reference = self._personal_best(
            driver, index, timestamp
        ) or self._session_best(index, timestamp)
        if elapsed is None or reference is None or reference <= 0:
            return 0.0
        return min(0.995, max(0.0, elapsed / reference))

    def _spatial_progress(self, sample, index) -> float | None:
        fraction = self._project(sample)
        if fraction is None or self._boundaries is None:
            return None
        start = (0.0, self._boundaries[0], self._boundaries[1])[index]
        end = (self._boundaries[0], self._boundaries[1], 1.0)[index]
        if end <= start or not start - 0.04 <= fraction <= end + 0.04:
            return None
        return min(0.995, max(0.0, (fraction - start) / (end - start)))

    def _performance(
        self,
        driver,
        lap,
        index,
        elapsed,
        progress,
        timestamp,
        completed,
        pace_available,
    ):
        if elapsed is None or progress <= 0:
            return SectorPerformance.NOT_SET, None
        if not pace_available:
            return SectorPerformance.NOT_SET, None
        if lap is not None and not lap.counts_for_sector_records:
            return SectorPerformance.INVALID, None
        session_best = self._session_best(index, timestamp)
        personal_best = self._personal_best(driver, index, timestamp, exclude=lap)
        scale = 1.0 if completed else progress
        session_target = None if session_best is None else session_best * scale
        personal_target = None if personal_best is None else personal_best * scale
        delta = None if personal_target is None else elapsed - personal_target
        if (
            session_target is not None
            and elapsed <= session_target + self.MATCH_TOLERANCE
        ):
            return SectorPerformance.SESSION_BEST, delta
        if (
            personal_target is not None
            and elapsed < personal_target - self.MATCH_TOLERANCE
        ):
            return SectorPerformance.PERSONAL_BEST, delta
        if (
            personal_target is not None
            and abs(elapsed - personal_target) <= self.MATCH_TOLERANCE
        ):
            return SectorPerformance.MATCHED, delta
        if session_target is None and personal_target is None:
            return SectorPerformance.NOT_SET, None
        return SectorPerformance.SLOWER, delta

    def _session_best(self, index, timestamp):
        return min(
            (
                value
                for driver in self._session.drivers
                for lap in driver.lap_completions
                if self._crossing(lap, index) <= timestamp
                and lap.counts_for_sector_records
                and (value := self._value(lap, index)) is not None
                and value > 0
            ),
            default=None,
        )

    def _personal_best(self, driver, index, timestamp, *, exclude=None):
        return min(
            (
                value
                for lap in driver.lap_completions
                if lap is not exclude
                and self._crossing(lap, index) <= timestamp
                and lap.counts_for_sector_records
                and (value := self._value(lap, index)) is not None
                and value > 0
            ),
            default=None,
        )

    def _latest_completion(self, driver, timestamp):
        candidates = []
        for lap in driver.lap_completions:
            for index in range(3):
                crossing = self._crossing(lap, index)
                value = self._value(lap, index)
                if crossing <= timestamp and value is not None:
                    candidates.append(
                        (
                            crossing,
                            f"{driver.driver_code}:{lap.lap_number}:"
                            f"{index + 1}:{crossing:.6f}",
                            index + 1,
                            value,
                            self._completed_performance(
                                driver, lap, index, crossing, value
                            ),
                        )
                    )
        if not candidates:
            return None
        _, token, sector, value, performance = max(candidates)
        return token, sector, value, performance

    def _completed_performance(self, driver, lap, index, timestamp, value):
        if not lap.counts_for_sector_records:
            return SectorPerformance.INVALID
        session_best = self._session_best(index, timestamp)
        if session_best is not None and value <= session_best + self.MATCH_TOLERANCE:
            return SectorPerformance.SESSION_BEST
        personal_best = self._personal_best(
            driver, index, timestamp, exclude=lap
        )
        if personal_best is None:
            return SectorPerformance.NOT_SET
        if value < personal_best - self.MATCH_TOLERANCE:
            return SectorPerformance.PERSONAL_BEST
        if abs(value - personal_best) <= self.MATCH_TOLERANCE:
            return SectorPerformance.MATCHED
        return SectorPerformance.SLOWER

    def _derive_boundaries(self):
        values = [[], []]
        for driver in self._session.drivers:
            for lap in driver.lap_completions:
                for index in range(2):
                    sample = self._sample(driver, self._crossing(lap, index))
                    fraction = self._project(sample)
                    if fraction is not None:
                        values[index].append(fraction)
        if not all(values):
            return None
        medians = tuple(sorted(group)[len(group) // 2] for group in values)
        return medians if 0.03 < medians[0] < medians[1] < 0.98 else None

    def _project(self, sample):
        geometry = self._session.circuit_geometry
        if (
            geometry is None
            or sample is None
            or sample.x_coordinate is None
            or sample.y_coordinate is None
        ):
            return None
        point = geometry.rotate_point((sample.x_coordinate, sample.y_coordinate))
        best_index = min(
            range(len(geometry.centre_line)),
            key=lambda i: hypot(
                float(geometry.centre_line[i][0]) - point[0],
                float(geometry.centre_line[i][1]) - point[1],
            ),
        )
        total = float(geometry.cumulative_distances[-1])
        return (
            None
            if total <= 0
            else float(geometry.cumulative_distances[best_index]) / total
        )

    def _sample(self, driver, timestamp):
        times = self._sample_times[driver.driver_code]
        index = bisect_right(times, timestamp) - 1
        return None if index < 0 else driver.samples[index]

    @staticmethod
    def _value(lap, index):
        if lap is None:
            return None
        return (lap.sector_1_seconds, lap.sector_2_seconds, lap.sector_3_seconds)[index]

    @staticmethod
    def _crossing(lap, index):
        explicit = (
            lap.sector_1_timestamp,
            lap.sector_2_timestamp,
            lap.sector_3_timestamp,
        )[index]
        return lap.timestamp if explicit is None else explicit

    @classmethod
    def _crossings(cls, lap, lap_start, lap_end):
        if lap is None:
            return (float("inf"), float("inf"), float("inf"))
        values = [cls._crossing(lap, index) for index in range(3)]
        return tuple(max(lap_start, min(lap_end, value)) for value in values)

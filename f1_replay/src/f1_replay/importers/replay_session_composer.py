"""Compose framework-independent replay sessions from FastF1 records."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from math import isfinite
from time import sleep
from typing import Any

from f1_replay.importers.circuit_geometry import load_circuit_geometry
from f1_replay.importers.race_timing import (
    fetch_timing,
    lap_records,
    prepare_driver_timing,
    split_timing,
    text,
)
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    RaceControlReplayEvent,
    SessionStatusReplayEvent,
    TrackStatusReplayEvent,
    WeatherReplaySample,
)
from f1_replay.models.replay_session import ReplaySession
from f1_replay.replay.start_positions import initialise_grid


class ReplaySessionComposer:
    """Convert provider records into a session, including telemetry and timing."""

    def __init__(self, fallback_sample_interval: float = 1.0) -> None:
        if fallback_sample_interval <= 0:
            raise ValueError("fallback_sample_interval must be greater than zero")
        self._fallback_sample_interval = float(fallback_sample_interval)

    def compose(
        self,
        event_name: str,
        scheduled: ReplaySession,
        raw_session: Any,
    ) -> LoadedReplaySession:
        position_by_driver = self._mapping_attr(raw_session, "pos_data")
        car_by_driver = self._mapping_attr(raw_session, "car_data")
        lap_rows = self._records(self._safe_attr(raw_session, "laps"))
        result_rows = self._records(self._safe_attr(raw_session, "results"))
        weather_rows = self._records(self._safe_attr(raw_session, "weather_data"))
        message_rows = self._records(
            self._safe_attr(raw_session, "race_control_messages")
        )
        track_status_rows = self._records(self._safe_attr(raw_session, "track_status"))
        recorded_start = self._seconds(
            self._safe_attr(raw_session, "session_start_time")
        )
        session_origin = (
            recorded_start
            if recorded_start is not None
            else self._session_origin(lap_rows)
        )
        status_rows = self._records(self._safe_attr(raw_session, "session_status"))
        finish_times = [
            self._seconds(row.get("Time"))
            for row in status_rows
            if row.get("Status") == "Finished"
        ]
        race_finished_at = next(
            (
                value - session_origin
                for value in finish_times
                if value is not None and value >= session_origin
            ),
            None,
        )
        raw_timing, timing_warning = fetch_timing(raw_session)
        timing_by_number = split_timing(raw_timing, session_origin)
        metadata = self._driver_metadata(result_rows)
        source_keys: dict[str, list[str]] = {}
        for raw_key in (*position_by_driver.keys(), *car_by_driver.keys()):
            source_key = str(raw_key).strip().upper()
            if not source_key:
                continue
            identity = metadata.get(source_key, {})
            driver_code = str(identity.get("code") or source_key).strip().upper()
            source_keys.setdefault(driver_code, [])
            if source_key not in source_keys[driver_code]:
                source_keys[driver_code].append(source_key)
        # Entries without telemetry (including DNS) still belong in the tower.
        for identity in metadata.values():
            source_keys.setdefault(identity["code"], [])

        drivers: list[DriverReplaySeries] = []
        duration = 0.0
        for code in sorted(source_keys):
            keys = source_keys[code]
            position_rows = self._normalise_timed_rows(
                sorted(
                    (
                        row
                        for key in keys
                        for row in self._timed_rows(
                            position_by_driver.get(key),
                            minimum_interval=self._fallback_sample_interval,
                            fields=("X", "Y"),
                        )
                    ),
                    key=lambda item: item[0],
                ),
                session_origin,
                maximum_baseline_age=2.0,
            )
            car_rows = self._normalise_timed_rows(
                sorted(
                    (
                        row
                        for key in keys
                        for row in self._timed_rows(
                            car_by_driver.get(key),
                            minimum_interval=self._fallback_sample_interval,
                            fields=(
                                "Speed",
                                "RPM",
                                "nGear",
                                "Throttle",
                                "Brake",
                                "DRS",
                            ),
                        )
                    ),
                    key=lambda item: item[0],
                ),
                session_origin,
            )
            samples = self._combine_driver_rows(
                code,
                position_rows,
                car_rows,
                lap_rows,
                session_origin=session_origin,
            )
            if samples:
                duration = max(duration, samples[-1].timestamp)
            identity = metadata.get(code, {})
            drivers.append(
                DriverReplaySeries(
                    driver_code=code,
                    driver_name=str(identity.get("name") or code),
                    team_name=str(identity.get("team") or "Unknown Team"),
                    team_colour=self._normalise_colour(identity.get("colour")),
                    samples=samples,
                    grid_position=self._optional_int(identity.get("grid_position")),
                    driver_number=text(identity.get("number")) or code,
                )
            )

        def matches_driver(row, driver):
            identifiers = {
                text(row.get(name)).upper()
                for name in ("Driver", "DriverNumber", "Abbreviation")
            }
            return (
                driver.driver_code in identifiers or driver.driver_number in identifiers
            )

        laps_by_driver = {
            driver.driver_code: [row for row in lap_rows if matches_driver(row, driver)]
            for driver in drivers
        }
        completed = tuple(
            lap
            for driver in drivers
            for lap in lap_records(
                laps_by_driver[driver.driver_code],
                session_origin,
            )
        )
        if race_finished_at is not None:
            # Exclude the in-lap/paddock telemetry after the race. Keep every
            # finisher's crossing, including cars finishing behind the winner.
            ends = [
                lap.timestamp
                for lap in completed
                if lap.timestamp >= race_finished_at - 2.0
            ]
            duration = max([race_finished_at, *ends])
        enriched = []
        for driver in drivers:
            identity = metadata.get(driver.driver_code, {})
            driver_laps = laps_by_driver[driver.driver_code]
            timing = prepare_driver_timing(
                timing_by_number.get(
                    driver.driver_number, timing_by_number.get(driver.driver_code, [])
                ),
                driver_laps,
                session_origin,
                duration=duration,
                result=identity,
                race_finished_at=race_finished_at,
            )
            enriched.append(
                replace(
                    driver,
                    samples=tuple(
                        sample
                        for sample in driver.samples
                        if sample.timestamp <= duration
                    ),
                    **timing,
                )
            )
        drivers = enriched

        available = []
        if position_by_driver:
            available.append("position")
        if car_by_driver:
            available.append("telemetry")
        for attribute, label in (
            ("weather_data", "weather"),
            ("race_control_messages", "messages"),
            ("track_status", "track_status"),
            ("session_status", "session_status"),
        ):
            if self._has_rows(self._safe_attr(raw_session, attribute)):
                available.append(label)

        lap_numbers = [self._optional_int(row.get("LapNumber")) for row in lap_rows]
        valid_laps = [number for number in lap_numbers if number is not None]
        event = self._safe_attr(raw_session, "event")
        scheduled_start = (
            scheduled.scheduled_start
            or self._event_datetime(event, f"Session{scheduled.session_number}DateUtc")
            or self._event_datetime(event, f"Session{scheduled.session_number}Date")
        )
        circuit_geometry, circuit_unavailable_reason = load_circuit_geometry(
            raw_session
        )
        drivers = list(initialise_grid(tuple(drivers), circuit_geometry))
        return LoadedReplaySession(
            scheduled_session=replace(scheduled, scheduled_start=scheduled_start),
            event_name=event_name,
            drivers=tuple(drivers),
            duration_seconds=max(0.0, duration),
            lap_count=max(valid_laps) if valid_laps else None,
            available_data=tuple(available),
            circuit_name=(
                self._event_text(event, "CircuitName")
                or self._event_text(event, "Circuit")
                or self._event_text(event, "Location")
                or "Not available"
            ),
            country_name=self._event_text(event, "Country") or "Not available",
            weather_samples=self._weather_samples(weather_rows, session_origin),
            race_control_events=self._race_control_events(message_rows, session_origin),
            track_status_events=self._track_status_events(
                track_status_rows, session_origin
            ),
            session_status_events=self._session_status_events(
                status_rows, session_origin
            ),
            circuit_geometry=circuit_geometry,
            circuit_unavailable_reason=circuit_unavailable_reason,
            timing_warnings=(timing_warning,) if timing_warning else (),
            session_origin_seconds=session_origin,
        )

    def _combine_driver_rows(
        self,
        driver_code: str,
        position_rows: list[tuple[float, Mapping[str, Any]]],
        car_rows: list[tuple[float, Mapping[str, Any]]],
        lap_rows: list[Mapping[str, Any]],
        *,
        session_origin: float = 0.0,
    ) -> tuple[DriverReplaySample, ...]:
        base_rows = position_rows or self._downsample(car_rows)
        if not base_rows:
            return ()
        driver_laps = self._driver_laps(driver_code, lap_rows, session_origin)
        samples: list[DriverReplaySample] = []
        car_index = 0
        position_index = 0
        lap_index = -1
        for sample_index, (timestamp, base) in enumerate(base_rows):
            car_index = self._advance_index(car_rows, car_index, timestamp)
            position_index = self._advance_index(
                position_rows,
                position_index,
                timestamp,
            )
            car = (
                car_rows[car_index][1]
                if car_rows and car_rows[car_index][0] <= timestamp
                else {}
            )
            position = position_rows[position_index][1] if position_rows else base
            while (
                lap_index + 1 < len(driver_laps)
                and driver_laps[lap_index + 1][0] <= timestamp
            ):
                lap_index += 1
            if lap_index >= 0:
                _, lap_number, race_position = driver_laps[lap_index]
            else:
                lap_number, race_position = None, None
            sample = DriverReplaySample(
                timestamp=timestamp,
                x_coordinate=self._optional_float(position.get("X")),
                y_coordinate=self._optional_float(position.get("Y")),
                speed_kmh=self._optional_float(car.get("Speed")),
                rpm=self._optional_int(car.get("RPM")),
                gear=self._optional_int(car.get("nGear")),
                throttle_percent=self._optional_percentage(car.get("Throttle")),
                brake_applied=self._optional_bool(car.get("Brake")),
                drs=self._optional_int(car.get("DRS")),
                lap_number=lap_number,
                race_position=race_position,
            )
            if sample.x_coordinate is None or sample.y_coordinate is None:
                continue
            if samples and sample.timestamp <= samples[-1].timestamp:
                continue
            samples.append(sample)
            if sample_index and sample_index % 2048 == 0:
                # Let the Pygame/video thread run even when this loader uses
                # the thread fallback instead of process isolation.
                sleep(0)
        return tuple(samples)

    def _downsample(
        self,
        rows: list[tuple[float, Mapping[str, Any]]],
    ) -> list[tuple[float, Mapping[str, Any]]]:
        selected: list[tuple[float, Mapping[str, Any]]] = []
        next_timestamp = -1.0
        for item in rows:
            if item[0] + 1e-9 < next_timestamp:
                continue
            selected.append(item)
            next_timestamp = item[0] + self._fallback_sample_interval
        return selected

    @staticmethod
    def _driver_laps(
        driver_code: str,
        lap_rows: list[Mapping[str, Any]],
        session_origin: float = 0.0,
    ) -> list[tuple[float, int | None, int | None]]:
        result = []
        for row in lap_rows:
            row_codes = {
                str(row.get(field) or "").strip().upper()
                for field in ("Driver", "Abbreviation")
                if str(row.get(field) or "").strip()
            }
            if row_codes and driver_code not in row_codes:
                continue
            start = ReplaySessionComposer._seconds(
                ReplaySessionComposer._first_present(
                    row,
                    "LapStartTime",
                    "Time",
                )
            )
            if start is None:
                continue
            result.append(
                (
                    max(0.0, start - session_origin),
                    ReplaySessionComposer._optional_int(row.get("LapNumber")),
                    # Position describes the END of this lap, not its start.
                    None,
                )
            )
        result.sort(key=lambda item: item[0])
        return result

    @classmethod
    def _session_origin(cls, lap_rows: list[Mapping[str, Any]]) -> float:
        """Return the first racing-lap timestamp, excluding pre-session waiting."""
        starts = []
        for row in lap_rows:
            lap_number = cls._optional_int(row.get("LapNumber"))
            if lap_number is None or lap_number < 1:
                continue
            start = cls._seconds(cls._first_present(row, "LapStartTime", "Time"))
            if start is not None and start >= 0:
                starts.append(start)
        return min(starts) if starts else 0.0

    @staticmethod
    def _normalise_timed_rows(
        rows: list[tuple[float, Mapping[str, Any]]],
        origin: float,
        maximum_baseline_age: float | None = None,
    ) -> list[tuple[float, Mapping[str, Any]]]:
        """Shift session-time rows to race time while retaining a t=0 baseline."""
        if origin <= 0:
            return rows
        baseline: tuple[float, Mapping[str, Any]] | None = None
        normalised = []
        for timestamp, row in rows:
            if timestamp <= origin:
                if (
                    maximum_baseline_age is None
                    or origin - timestamp <= maximum_baseline_age
                ):
                    baseline = (0.0, row)
                continue
            normalised.append((timestamp - origin, row))
        if baseline is not None:
            normalised.insert(0, baseline)
        return normalised

    @staticmethod
    def _lap_at(
        laps: list[tuple[float, int | None, int | None]],
        timestamp: float,
    ) -> tuple[int | None, int | None]:
        selected: tuple[float, int | None, int | None] | None = None
        for lap in laps:
            if lap[0] > timestamp:
                break
            selected = lap
        return (selected[1], selected[2]) if selected is not None else (None, None)

    @staticmethod
    def _advance_index(
        rows: list[tuple[float, Mapping[str, Any]]],
        index: int,
        timestamp: float,
    ) -> int:
        if not rows:
            return 0
        while index + 1 < len(rows) and rows[index + 1][0] <= timestamp:
            index += 1
        return index

    @classmethod
    def _timed_rows(
        cls,
        table: Any,
        *,
        minimum_interval: float = 0.0,
        fields: tuple[str, ...] | None = None,
    ) -> list[tuple[float, Mapping[str, Any]]]:
        columns = getattr(table, "columns", None)
        itertuples = getattr(table, "itertuples", None)
        if columns is not None and callable(itertuples):
            names = tuple(str(column) for column in columns)
            timestamp_name = next(
                (name for name in ("SessionTime", "Time") if name in names),
                None,
            )
            if timestamp_name is not None:
                fast_rows = cls._timed_dataframe_rows(
                    table,
                    timestamp_name=timestamp_name,
                    fields=fields,
                    minimum_interval=minimum_interval,
                )
                if fast_rows is not None:
                    return fast_rows

                selected_names = (
                    tuple(name for name in fields if name in names)
                    if fields is not None
                    else names
                )
                projected_names = (timestamp_name, *selected_names)
                projected = table[list(dict.fromkeys(projected_names))]
                timestamp_index = tuple(projected.columns).index(timestamp_name)
                timed = []
                next_timestamp = -1.0
                for values in projected.itertuples(index=False, name=None):
                    timestamp = cls._seconds(values[timestamp_index])
                    if timestamp is None or timestamp < 0:
                        continue
                    if timestamp + 1e-9 < next_timestamp:
                        continue
                    row = dict(zip(projected.columns, values, strict=True))
                    timed.append((timestamp, row))
                    next_timestamp = timestamp + minimum_interval
                return timed

        timed = []
        next_timestamp = -1.0
        for row in cls._records(table):
            timestamp = cls._seconds(cls._first_present(row, "SessionTime", "Time"))
            if timestamp is None or timestamp < 0:
                continue
            if timestamp + 1e-9 < next_timestamp:
                continue
            timed.append((timestamp, row))
            next_timestamp = timestamp + minimum_interval
        timed.sort(key=lambda item: item[0])
        return timed

    @classmethod
    def _timed_dataframe_rows(
        cls,
        table: Any,
        *,
        timestamp_name: str,
        fields: tuple[str, ...] | None,
        minimum_interval: float,
    ) -> list[tuple[float, Mapping[str, Any]]] | None:
        """Extract a sampled DataFrame without boxing every unused column.

        FastF1 telemetry frames contain several datetime/timedelta columns.
        Iterating the complete frame makes pandas convert all of them into
        Python objects for every raw telemetry row, even though the replay
        needs only one timestamp and a small set of numeric values.
        """

        try:
            timestamp_series = table[timestamp_name]
            total_seconds = timestamp_series.dt.total_seconds()
            timestamps = total_seconds.to_numpy(copy=False)
        except (AttributeError, KeyError, TypeError, ValueError):
            return None

        names = tuple(str(column) for column in table.columns)
        selected_names = (
            tuple(name for name in fields if name in names)
            if fields is not None
            else tuple(name for name in names if name != timestamp_name)
        )
        try:
            values_by_name = {
                name: table[name].to_numpy(copy=False) for name in selected_names
            }
        except (AttributeError, KeyError, TypeError, ValueError):
            return None

        timed: list[tuple[float, Mapping[str, Any]]] = []
        next_timestamp = -1.0
        for index, raw_timestamp in enumerate(timestamps):
            timestamp = cls._optional_float(raw_timestamp)
            if timestamp is None or timestamp < 0:
                continue
            if timestamp + 1e-9 < next_timestamp:
                continue
            timed.append(
                (
                    timestamp,
                    {name: values[index] for name, values in values_by_name.items()},
                )
            )
            next_timestamp = timestamp + minimum_interval
        return timed

    @staticmethod
    def _driver_metadata(
        rows: list[Mapping[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        metadata = {}
        for row in rows:
            code = str(row.get("Abbreviation") or "").strip().upper()
            if not code:
                continue
            identity = {
                "code": code,
                "name": row.get("FullName") or row.get("BroadcastName") or code,
                "team": row.get("TeamName"),
                "colour": row.get("TeamColor") or row.get("TeamColour"),
                "grid_position": row.get("GridPosition"),
                "number": row.get("DriverNumber"),
                "status": row.get("Status"),
            }
            metadata[code] = identity
            driver_number = str(row.get("DriverNumber") or "").strip().upper()
            if driver_number:
                metadata[driver_number] = identity
        return metadata

    @classmethod
    def _weather_samples(
        cls, rows: list[Mapping[str, Any]], session_origin: float = 0.0
    ) -> tuple[WeatherReplaySample, ...]:
        samples = []
        for row in rows:
            timestamp = cls._seconds(cls._first_present(row, "Time", "SessionTime"))
            if timestamp is None or timestamp < 0:
                continue
            wind_speed = cls._optional_float(row.get("WindSpeed"))
            samples.append(
                WeatherReplaySample(
                    timestamp=max(0.0, timestamp - session_origin),
                    air_temperature_c=cls._optional_float(row.get("AirTemp")),
                    track_temperature_c=cls._optional_float(row.get("TrackTemp")),
                    humidity_percent=cls._optional_float(row.get("Humidity")),
                    wind_speed_kmh=(
                        wind_speed * 3.6 if wind_speed is not None else None
                    ),
                )
            )
        return tuple(sorted(samples, key=lambda sample: sample.timestamp))

    @classmethod
    def _race_control_events(
        cls, rows: list[Mapping[str, Any]], session_origin: float = 0.0
    ) -> tuple[RaceControlReplayEvent, ...]:
        events = []
        for row in rows:
            timestamp = cls._seconds(cls._first_present(row, "Time", "SessionTime"))
            message = str(row.get("Message") or "").strip()
            if timestamp is None or timestamp < session_origin or not message:
                continue
            events.append(
                RaceControlReplayEvent(
                    timestamp=timestamp - session_origin,
                    category=str(row.get("Category") or "Information").strip(),
                    message=message,
                    flag=str(row.get("Flag") or "").strip(),
                    scope=str(row.get("Scope") or "").strip(),
                    sector=cls._optional_int(row.get("Sector")),
                )
            )
        return tuple(sorted(events, key=lambda event: event.timestamp))

    @classmethod
    def _track_status_events(
        cls, rows: list[Mapping[str, Any]], session_origin: float = 0.0
    ) -> tuple[TrackStatusReplayEvent, ...]:
        events = []
        for row in rows:
            timestamp = cls._seconds(cls._first_present(row, "Time", "SessionTime"))
            status = str(row.get("Status") or "").strip()
            if timestamp is None or timestamp < session_origin or not status:
                continue
            events.append(
                TrackStatusReplayEvent(
                    timestamp=timestamp - session_origin,
                    status=status,
                    message=str(row.get("Message") or "").strip(),
                )
            )
        return tuple(sorted(events, key=lambda event: event.timestamp))

    @classmethod
    def _session_status_events(
        cls, rows: list[Mapping[str, Any]], session_origin: float = 0.0
    ) -> tuple[SessionStatusReplayEvent, ...]:
        events = []
        for row in rows:
            timestamp = cls._seconds(cls._first_present(row, "Time", "SessionTime"))
            status = str(row.get("Status") or "").strip()
            if timestamp is None or timestamp < session_origin or not status:
                continue
            events.append(SessionStatusReplayEvent(timestamp - session_origin, status))
        return tuple(sorted(events, key=lambda event: event.timestamp))

    @staticmethod
    def _event_text(event: Any, key: str) -> str | None:
        getter = getattr(event, "get", None)
        value = getter(key) if callable(getter) else None
        text = str(value or "").strip()
        return text if text and text.casefold() not in {"nan", "nat", "none"} else None

    @staticmethod
    def _event_datetime(event: Any, key: str) -> datetime | None:
        getter = getattr(event, "get", None)
        value = getter(key) if callable(getter) else None
        if value is None:
            return None
        converter = getattr(value, "to_pydatetime", None)
        if callable(converter):
            try:
                value = converter()
            except (TypeError, ValueError, OverflowError):
                return None
        return value if isinstance(value, datetime) else None

    @staticmethod
    def _normalise_colour(value: Any) -> str | None:
        text = str(value or "").strip().lstrip("#")
        if len(text) == 6 and all(
            character in "0123456789abcdefABCDEF" for character in text
        ):
            return f"#{text.upper()}"
        return None

    @staticmethod
    def _mapping_attr(instance: Any, attribute: str) -> Mapping[str, Any]:
        value = ReplaySessionComposer._safe_attr(instance, attribute)
        return value if isinstance(value, Mapping) else {}

    @staticmethod
    def _safe_attr(instance: Any, attribute: str) -> Any:
        try:
            return getattr(instance, attribute)
        except Exception:  # noqa: BLE001 - partially loaded FastF1 properties
            return None

    @staticmethod
    def _records(table: Any) -> list[Mapping[str, Any]]:
        if table is None:
            return []
        if isinstance(table, list | tuple):
            return [row for row in table if isinstance(row, Mapping)]
        to_dict = getattr(table, "to_dict", None)
        if callable(to_dict):
            try:
                records = to_dict("records")
            except (TypeError, ValueError):
                records = None
            if isinstance(records, list):
                return [row for row in records if isinstance(row, Mapping)]
        iterrows = getattr(table, "iterrows", None)
        if callable(iterrows):
            result = []
            for _, row in iterrows():
                if isinstance(row, Mapping):
                    result.append(row)
                elif hasattr(row, "to_dict"):
                    result.append(row.to_dict())
            return result
        return []

    @classmethod
    def _has_rows(cls, value: Any) -> bool:
        if value is None:
            return False
        try:
            return len(value) > 0
        except TypeError:
            return bool(cls._records(value))

    @staticmethod
    def _first_present(row: Mapping[str, Any], *names: str) -> Any:
        for name in names:
            value = row.get(name)
            if value is not None:
                return value
        return None

    @staticmethod
    def _seconds(value: Any) -> float | None:
        if value is None:
            return None
        total_seconds = getattr(value, "total_seconds", None)
        if callable(total_seconds):
            try:
                value = total_seconds()
            except (TypeError, ValueError, OverflowError):
                return None
        return ReplaySessionComposer._optional_float(value)

    @staticmethod
    def _optional_float(value: Any) -> float | None:
        if value is None or isinstance(value, bool):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if isfinite(number) else None

    @staticmethod
    def _optional_percentage(value: Any) -> float | None:
        number = ReplaySessionComposer._optional_float(value)
        return None if number is None else max(0.0, min(number, 100.0))

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        number = ReplaySessionComposer._optional_float(value)
        if number is None or not number.is_integer():
            return None
        return int(number)

    @staticmethod
    def _optional_bool(value: Any) -> bool | None:
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        number = ReplaySessionComposer._optional_float(value)
        return bool(number) if number is not None else None

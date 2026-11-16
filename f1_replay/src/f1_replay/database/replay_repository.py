"""Transactional persistence and reconstruction of complete replay weekends."""

from __future__ import annotations

from dataclasses import replace
from datetime import timezone
from hashlib import sha256
from re import sub

import numpy as np
from psycopg import Connection
from uuid import uuid4
from f1_replay.database.payload_contract import CONTRACT_VERSION, fingerprint, validate_session
from f1_replay.database.corrections import apply_corrections
from f1_replay.models.session_identity import SavedDataStatus, SessionKey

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
from f1_replay.models.replay_session import WeekendReplayPlan, ReplaySession
from f1_replay.track.circuit_geometry import CircuitCorner, CircuitGeometry


# 
# - catalogue_service.py ("from f1_replay.database.replay_repository import ReplayRepository")
# - database_first_replay_loader.py ("from f1_replay.database.replay_repository import ReplayRepository")


def _utc_start(value):
    """Naive provider dates represent UTC, as in the fingerprint contract."""
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _verify_saved_session(session, expected):
    if not expected or fingerprint(session) == expected:
        return session
    # Older saves sent naive UTC to TIMESTAMPTZ, which interpreted it in the
    # connection's local zone. Recover only when the ENTIRE original hash matches.
    start = session.scheduled_session.scheduled_start
    if start is not None and start.tzinfo is not None:
        legacy = replace(session, scheduled_session=replace(
            session.scheduled_session, scheduled_start=start.replace(tzinfo=timezone.utc)))
        if fingerprint(legacy) == expected:
            return legacy
    raise ValueError("Saved replay fingerprint mismatch")


class ReplayRepository:
    """Store and load replay objects without exposing SQL to the UI."""

    def __init__(self, connection: Connection[dict[str, object]]) -> None:
        self._connection = connection

    def get_saved_session_status(self, key: SessionKey) -> SavedDataStatus:
        """Return the saved data status for a given session key."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT rs.is_complete, rs.contract_version
                FROM f1_replay.replay_session rs
                JOIN f1_replay.race_weekend rw USING (race_weekend_id)
                WHERE rw.season=%s AND rw.round_number=%s AND rs.session_type=%s
                """,
                (key.season, key.round_number, key.session_type.value)
            )
            row = cursor.fetchone()
            if row is None:
                return SavedDataStatus.NOT_SAVED
            
            if row["contract_version"] not in (None, CONTRACT_VERSION):
                return SavedDataStatus.NEEDS_REPAIR
                
            if row["is_complete"]:
                return SavedDataStatus.SAVED
                
            return SavedDataStatus.NOT_SAVED

    def save_weekend(self, replay: LoadedWeekendReplay, *, save_token=None) -> LoadedWeekendReplay:
        """Replace every requested session atomically with the loaded data."""
        digests = [validate_session(session) for session in replay.sessions]
        saved_sessions = []
        with self._connection.cursor() as cursor:
            # Serialise replacement and management operations for this weekend.
            cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)",
                           (replay.plan.season, replay.plan.round_number))
            cursor.execute(
                "INSERT INTO f1_replay.import_batch (source_name) VALUES ('FastF1') RETURNING import_batch_id"
            )
            batch_id = cursor.fetchone()["import_batch_id"]
            cursor.execute(
                """
                INSERT INTO f1_replay.race_weekend (season, round_number, event_name)
                VALUES (%s, %s, %s)
                ON CONFLICT (season, round_number) DO UPDATE SET event_name=EXCLUDED.event_name
                RETURNING race_weekend_id
                """,
                (replay.plan.season, replay.plan.round_number, replay.plan.event_name),
            )
            weekend_id = cursor.fetchone()["race_weekend_id"]
            for session, digest in zip(replay.sessions, digests, strict=True):
                circuit_id = self._upsert_circuit(cursor, session)
                layout_id = self._upsert_layout(cursor, circuit_id, session.circuit_geometry)
                cursor.execute(
                    "UPDATE f1_replay.race_weekend SET circuit_id=%s WHERE race_weekend_id=%s",
                    (circuit_id, weekend_id),
                )
                session_id = self._upsert_session(
                    cursor, weekend_id, layout_id, batch_id, session
                )
                self._replace_session_children(cursor, session_id, session)
                cursor.execute(
                    "UPDATE f1_replay.replay_session SET is_complete=TRUE, contract_version=%s, "
                    "payload_fingerprint=%s, save_token=%s WHERE replay_session_id=%s",
                    (CONTRACT_VERSION, digest, save_token or uuid4(), session_id),
                )
                saved_sessions.append(replace(session,storage_session_id=session_id,storage_fingerprint=digest))
            cursor.execute(
                "UPDATE f1_replay.import_batch SET status='complete', completed_at=CURRENT_TIMESTAMP WHERE import_batch_id=%s",
                (batch_id,),
            )
        return replace(replay,sessions=tuple(saved_sessions))
    def load_session(self, plan: WeekendReplayPlan, key: SessionKey) -> LoadedReplaySession | None:
        """Load one requested session, returning None when it is not saved."""
        scheduled = next((s for s in plan.sessions if s.get_session_key("fastf1", plan.season, plan.round_number) == key), None)
        if not scheduled:
            raise ValueError("The session must belong to the requested plan")

        single_session_plan = replace(plan, sessions=(scheduled,))
        loaded = self.load_weekend(single_session_plan)

        if loaded is None:
            return None

        if len(loaded.sessions) != 1:
            raise ValueError("Expected exactly one loaded session")

        return loaded.sessions[0]

    def load_weekend(self, plan: WeekendReplayPlan) -> LoadedWeekendReplay | None:
        """Return a complete cached replay, or ``None`` on any cache miss."""
        sessions: list[LoadedReplaySession] = []
        with self._connection.cursor() as cursor:
            for scheduled in plan.sessions:
                cursor.execute(
                    """
                    SELECT rs.*, rw.event_name, c.circuit_name, c.country_name
                    FROM f1_replay.replay_session rs
                    JOIN f1_replay.race_weekend rw USING (race_weekend_id)
                    LEFT JOIN f1_replay.circuit c USING (circuit_id)
                    WHERE rw.season=%s AND rw.round_number=%s
                      AND rs.session_type=%s AND rs.is_complete
                    """,
                    (plan.season, plan.round_number, scheduled.session_type.value),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                if row.get("contract_version") not in (None, CONTRACT_VERSION):
                    raise ValueError("Unsupported saved replay contract version")
                if int(row["session_number"]) != scheduled.session_number:
                    raise ValueError("Saved session slot does not match the selected schedule")
                start_time = row.get("scheduled_start") or scheduled.scheduled_start
                scheduled_session = replace(scheduled, scheduled_start=start_time)
                session_id = int(row["replay_session_id"])
                sessions.append(
                    LoadedReplaySession(
                        scheduled_session=scheduled_session,
                        event_name=str(row["event_name"]),
                        drivers=self._load_drivers(cursor, session_id),
                        duration_seconds=float(row["duration_seconds"]),
                        lap_count=row["lap_count"],
                        available_data=tuple(row["available_data"]),
                        circuit_name=str(row["circuit_name"] or "Not available"),
                        country_name=str(row["country_name"] or "Not available"),
                        weather_samples=self._load_weather(cursor, session_id),
                        race_control_events=self._load_race_control(cursor, session_id),
                        track_status_events=self._load_track_status(cursor, session_id),
                        session_status_events=self._load_session_status(cursor, session_id),
                        circuit_geometry=self._load_geometry(cursor, row["circuit_layout_id"]),
                        circuit_unavailable_reason=row["circuit_unavailable_reason"],
                        timing_warnings=tuple(row["timing_warnings"]),
                        session_origin_seconds=float(row["session_origin_seconds"]),
                    )
                )
                sessions[-1] = _verify_saved_session(sessions[-1], row.get("payload_fingerprint"))
                sessions[-1] = replace(sessions[-1], storage_session_id=session_id,
                    storage_fingerprint=row.get("payload_fingerprint"))
                cursor.execute("SELECT to_regclass('f1_replay.manual_correction') AS name")
                if cursor.fetchone()["name"] is not None:
                    cursor.execute("SELECT * FROM f1_replay.manual_correction WHERE replay_session_id=%s ORDER BY correction_id", (session_id,))
                    sessions[-1] = apply_corrections(sessions[-1], cursor.fetchall())
                if plan.resume_requested:
                    cursor.execute("SELECT to_jsonb(rh) AS history FROM f1_replay.replay_history rh WHERE replay_session_id=%s", (session_id,))
                    found = cursor.fetchone()
                    history = found["history"] if found else {}
                    if history.get("payload_fingerprint") == row.get("payload_fingerprint") and row.get("payload_fingerprint"):
                        sessions[-1] = replace(sessions[-1],
                            resume_position=min(float(history.get("last_position_seconds",0)), sessions[-1].duration_seconds),
                            resume_driver_code=history.get("selected_driver_code"),
                            resume_speed=float(history.get("replay_speed",1)))
        return LoadedWeekendReplay(plan, tuple(sessions))

    @staticmethod
    def _upsert_circuit(cursor, session: LoadedReplaySession) -> int:
        positions = [
            (sample.x_coordinate, sample.y_coordinate)
            for driver in session.drivers
            for sample in driver.samples
            if sample.x_coordinate is not None and sample.y_coordinate is not None
        ]
        if session.circuit_geometry is not None:
            positions.extend(session.circuit_geometry.source_points)
        xs = [float(point[0]) for point in positions] or [0.0, 1.0]
        ys = [float(point[1]) for point in positions] or [0.0, 1.0]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        if min_x == max_x:
            max_x += 1.0
        if min_y == max_y:
            max_y += 1.0
        key = sub(r"[^a-z0-9]+", "-", f"{session.country_name}-{session.circuit_name}".casefold()).strip("-")
        cursor.execute(
            """
            INSERT INTO f1_replay.circuit
                (circuit_key, circuit_name, country_name, min_x, max_x, min_y, max_y)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (circuit_key) DO UPDATE SET
                circuit_name=EXCLUDED.circuit_name, country_name=EXCLUDED.country_name,
                min_x=EXCLUDED.min_x, max_x=EXCLUDED.max_x,
                min_y=EXCLUDED.min_y, max_y=EXCLUDED.max_y
            RETURNING circuit_id
            """,
            (key or "unknown", session.circuit_name, session.country_name, min_x, max_x, min_y, max_y),
        )
        return int(cursor.fetchone()["circuit_id"])

    @staticmethod
    def _upsert_layout(cursor, circuit_id: int, geometry: CircuitGeometry | None) -> int | None:
        if geometry is None:
            return None
        digest = fingerprint(geometry)
        cursor.execute(
            """
            INSERT INTO f1_replay.circuit_layout
                (circuit_id, layout_hash, track_width, rotation_degrees, rotation_origin_x, rotation_origin_y)
            VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (circuit_id, layout_hash) DO NOTHING
            RETURNING circuit_layout_id
            """,
            (circuit_id, digest, geometry.track_width, geometry.rotation_degrees, *geometry.rotation_origin),
        )
        result = cursor.fetchone()
        if result is None:
            cursor.execute("SELECT circuit_layout_id FROM f1_replay.circuit_layout WHERE circuit_id=%s AND layout_hash=%s", (circuit_id, digest))
            return int(cursor.fetchone()["circuit_layout_id"])
        layout_id = int(result["circuit_layout_id"])
        cursor.execute("DELETE FROM f1_replay.circuit_corner WHERE circuit_layout_id=%s", (layout_id,))
        cursor.execute("DELETE FROM f1_replay.track_control_point WHERE circuit_layout_id=%s", (layout_id,))
        cursor.execute("DELETE FROM f1_replay.generated_track_sample WHERE circuit_layout_id=%s", (layout_id,))
        cursor.executemany(
            "INSERT INTO f1_replay.track_control_point (circuit_layout_id,point_order,x_coordinate,y_coordinate) VALUES (%s,%s,%s,%s)",
            ((layout_id, index, x, y) for index, (x, y) in enumerate(geometry.source_points)),
        )
        cursor.executemany(
            "INSERT INTO f1_replay.circuit_corner (circuit_layout_id,corner_order,label,x_coordinate,y_coordinate) VALUES (%s,%s,%s,%s,%s)",
            ((layout_id, index, corner.label, float(corner.point[0]), float(corner.point[1])) for index, corner in enumerate(geometry.corners)),
        )
        cursor.executemany(
            """INSERT INTO f1_replay.generated_track_sample
            (circuit_layout_id,sample_order,centre_x,centre_y,left_x,left_y,right_x,right_y,tangent_x,tangent_y,normal_x,normal_y,cumulative_distance)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                (layout_id, i, *map(float, geometry.centre_line[i]), *map(float, geometry.left_edge[i]),
                 *map(float, geometry.right_edge[i]), *map(float, geometry.tangent_vectors[i]),
                 *map(float, geometry.normal_vectors[i]), float(geometry.cumulative_distances[i]))
                for i in range(len(geometry.centre_line))
            ),
        )
        return layout_id

    @staticmethod
    def _upsert_session(cursor, weekend_id, layout_id, batch_id, session) -> int:
        cursor.execute(
            """
            INSERT INTO f1_replay.replay_session
                (race_weekend_id,circuit_layout_id,import_batch_id,session_type,session_number,scheduled_start,
                 duration_seconds,lap_count,available_data,circuit_unavailable_reason,timing_warnings,session_origin_seconds,is_complete)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,FALSE)
            ON CONFLICT (race_weekend_id,session_type) DO UPDATE SET
                circuit_layout_id=EXCLUDED.circuit_layout_id, import_batch_id=EXCLUDED.import_batch_id,
                session_number=EXCLUDED.session_number, scheduled_start=EXCLUDED.scheduled_start,
                duration_seconds=EXCLUDED.duration_seconds, lap_count=EXCLUDED.lap_count,
                available_data=EXCLUDED.available_data, circuit_unavailable_reason=EXCLUDED.circuit_unavailable_reason,
                timing_warnings=EXCLUDED.timing_warnings, session_origin_seconds=EXCLUDED.session_origin_seconds,
                is_complete=FALSE, imported_at=CURRENT_TIMESTAMP
            RETURNING replay_session_id
            """,
            (weekend_id, layout_id, batch_id, session.scheduled_session.session_type.value,
             session.scheduled_session.session_number, _utc_start(session.scheduled_session.scheduled_start),
             session.duration_seconds, session.lap_count, list(session.available_data),
             session.circuit_unavailable_reason, list(session.timing_warnings), session.session_origin_seconds),
        )
        return int(cursor.fetchone()["replay_session_id"])

    def _replace_session_children(self, cursor, session_id: int, session: LoadedReplaySession) -> None:
        cursor.execute("DELETE FROM f1_replay.session_entry WHERE replay_session_id=%s", (session_id,))
        for table in ("race_control_event", "track_status_event", "session_status_event", "weather_sample"):
            cursor.execute(f"DELETE FROM f1_replay.{table} WHERE replay_session_id=%s", (session_id,))
        for driver in session.drivers:
            cursor.execute(
                """INSERT INTO f1_replay.driver (driver_code,driver_name,driver_number) VALUES (%s,%s,%s)
                ON CONFLICT (driver_code) DO UPDATE SET driver_name=EXCLUDED.driver_name,driver_number=EXCLUDED.driver_number RETURNING driver_id""",
                (driver.driver_code, driver.driver_name, driver.driver_number),
            )
            driver_id = cursor.fetchone()["driver_id"]
            cursor.execute(
                """INSERT INTO f1_replay.team (team_name,team_colour) VALUES (%s,%s)
                ON CONFLICT (team_name) DO UPDATE SET team_colour=EXCLUDED.team_colour RETURNING team_id""",
                (driver.team_name, driver.team_colour),
            )
            team_id = cursor.fetchone()["team_id"]
            cursor.execute(
                """INSERT INTO f1_replay.session_entry
                (replay_session_id,driver_id,team_id,grid_position,pit_lane_start,did_not_start,
                 driver_code_snapshot,driver_name_snapshot,driver_number_snapshot,team_name_snapshot,team_colour_snapshot)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING session_entry_id""",
                (session_id, driver_id, team_id, driver.grid_position, driver.pit_lane_start, driver.did_not_start,
                 driver.driver_code,driver.driver_name,driver.driver_number,driver.team_name,driver.team_colour),
            )
            self._write_driver_rows(cursor, int(cursor.fetchone()["session_entry_id"]), driver)
        self._write_session_rows(cursor, session_id, session)

    @staticmethod
    def _write_driver_rows(cursor, entry_id: int, driver: DriverReplaySeries) -> None:
        cursor.executemany(
            """INSERT INTO f1_replay.telemetry_sample
            (session_entry_id,replay_timestamp,x_coordinate,y_coordinate,speed_kmh,rpm,gear,throttle_percent,brake_applied,drs,lap_number,race_position,last_lap_time_seconds,position_estimated)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            ((entry_id, s.timestamp, s.x_coordinate, s.y_coordinate, s.speed_kmh, s.rpm, s.gear,
              s.throttle_percent, s.brake_applied, s.drs, s.lap_number, s.race_position,
              s.last_lap_time_seconds, s.position_estimated) for s in driver.samples),
        )
        cursor.executemany(
            """INSERT INTO f1_replay.timing_update
            (session_entry_id,replay_timestamp,position,gap_to_leader,interval_to_ahead,completed_laps,leader_number,ahead_number,position_timestamp)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            ((entry_id, t.timestamp, t.position, t.gap_to_leader, t.interval_to_ahead, t.completed_laps,
              t.leader_number, t.ahead_number, t.position_timestamp) for t in driver.timing_updates),
        )
        cursor.executemany(
            """INSERT INTO f1_replay.lap_completion
            (session_entry_id,lap_number,replay_timestamp,position,lap_time_seconds,counts_for_fastest,
             sector_1_seconds,sector_2_seconds,sector_3_seconds,counts_for_sector_records,
             sector_1_timestamp,sector_2_timestamp,sector_3_timestamp)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            ((entry_id, l.lap_number, l.timestamp, l.position, l.lap_time_seconds, l.counts_for_fastest,
              l.sector_1_seconds, l.sector_2_seconds, l.sector_3_seconds, l.counts_for_sector_records,
              l.sector_1_timestamp, l.sector_2_timestamp, l.sector_3_timestamp) for l in driver.lap_completions),
        )
        cursor.executemany(
            "INSERT INTO f1_replay.tyre_update (session_entry_id,replay_timestamp,compound,source) VALUES (%s,%s,%s,%s)",
            ((entry_id, t.timestamp, t.compound, t.source) for t in driver.tyre_updates),
        )
        cursor.executemany(
            """INSERT INTO f1_replay.pit_visit
            (session_entry_id,visit_number,entry_timestamp,exit_timestamp,entry_lap,exit_lap,source,active_from,observed_until)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            ((entry_id, p.visit_id, p.entry_timestamp, p.exit_timestamp, p.entry_lap, p.exit_lap,
              p.source, p.active_from, p.observed_until) for p in driver.pit_visits),
        )
        cursor.executemany(
            "INSERT INTO f1_replay.driver_status_event (session_entry_id,replay_timestamp,status,source) VALUES (%s,%s,%s,%s)",
            ((entry_id, s.timestamp, s.status, s.source) for s in driver.status_events),
        )

    @staticmethod
    def _write_session_rows(cursor, session_id: int, session: LoadedReplaySession) -> None:
        cursor.executemany(
            """INSERT INTO f1_replay.weather_sample
            (replay_session_id,replay_timestamp,air_temperature_c,track_temperature_c,humidity_percent,wind_speed_kmh)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            ((session_id, w.timestamp, w.air_temperature_c, w.track_temperature_c, w.humidity_percent, w.wind_speed_kmh) for w in session.weather_samples),
        )
        cursor.executemany(
            """INSERT INTO f1_replay.race_control_event
            (replay_session_id,replay_timestamp,category,message,flag,scope,sector) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            ((session_id, e.timestamp, e.category, e.message, e.flag, e.scope, e.sector) for e in session.race_control_events),
        )
        cursor.executemany(
            "INSERT INTO f1_replay.track_status_event (replay_session_id,replay_timestamp,status,message) VALUES (%s,%s,%s,%s)",
            ((session_id, e.timestamp, e.status, e.message) for e in session.track_status_events),
        )
        cursor.executemany(
            "INSERT INTO f1_replay.session_status_event (replay_session_id,replay_timestamp,status) VALUES (%s,%s,%s)",
            ((session_id, e.timestamp, e.status) for e in session.session_status_events),
        )

    @staticmethod
    def _select(cursor, sql_text: str, values: tuple[object, ...]):
        cursor.execute(sql_text, values)
        return cursor.fetchall()

    def _load_drivers(self, cursor, session_id: int) -> tuple[DriverReplaySeries, ...]:
        entries = self._select(cursor, """SELECT se.*,
            COALESCE(to_jsonb(se)->>'driver_code_snapshot',d.driver_code) AS driver_code,
            COALESCE(to_jsonb(se)->>'driver_name_snapshot',d.driver_name) AS driver_name,
            COALESCE(to_jsonb(se)->>'driver_number_snapshot',d.driver_number) AS driver_number,
            COALESCE(to_jsonb(se)->>'team_name_snapshot',t.team_name) AS team_name,
            CASE WHEN to_jsonb(se)->>'driver_code_snapshot' IS NOT NULL
                 THEN to_jsonb(se)->>'team_colour_snapshot' ELSE t.team_colour END AS team_colour
            FROM f1_replay.session_entry se JOIN f1_replay.driver d USING(driver_id)
            JOIN f1_replay.team t USING(team_id) WHERE replay_session_id=%s ORDER BY session_entry_id""", (session_id,))
        drivers = []
        for entry in entries:
            entry_id = int(entry["session_entry_id"])
            rows = lambda table: self._select(cursor, f"SELECT * FROM f1_replay.{table} WHERE session_entry_id=%s ORDER BY replay_timestamp", (entry_id,))
            telemetry = rows("telemetry_sample")
            timing = rows("timing_update")
            laps = self._select(cursor, "SELECT * FROM f1_replay.lap_completion WHERE session_entry_id=%s ORDER BY lap_number", (entry_id,))
            tyres = rows("tyre_update")
            pits = self._select(cursor, "SELECT * FROM f1_replay.pit_visit WHERE session_entry_id=%s ORDER BY visit_number", (entry_id,))
            statuses = rows("driver_status_event")
            drivers.append(DriverReplaySeries(
                driver_code=str(entry["driver_code"]), driver_name=str(entry["driver_name"]),
                team_name=str(entry["team_name"]), team_colour=entry["team_colour"],
                samples=tuple(DriverReplaySample(float(r["replay_timestamp"]), r["x_coordinate"], r["y_coordinate"], r["speed_kmh"], r["rpm"], r["gear"], r["throttle_percent"], r["brake_applied"], r["drs"], r["lap_number"], r["race_position"], r["last_lap_time_seconds"], bool(r["position_estimated"])) for r in telemetry),
                grid_position=entry["grid_position"], driver_number=str(entry["driver_number"]),
                timing_updates=tuple(DriverTimingUpdate(float(r["replay_timestamp"]), r["position"], r["gap_to_leader"], r["interval_to_ahead"], r["completed_laps"], r["leader_number"], r["ahead_number"], float(r["position_timestamp"])) for r in timing),
                lap_completions=tuple(LapCompletion(r["lap_number"], float(r["replay_timestamp"]), r["position"], r["lap_time_seconds"], bool(r["counts_for_fastest"]), r["sector_1_seconds"], r["sector_2_seconds"], r["sector_3_seconds"], bool(r["counts_for_sector_records"]), r["sector_1_timestamp"], r["sector_2_timestamp"], r["sector_3_timestamp"]) for r in laps),
                pit_visits=tuple(PitVisit(r["visit_number"], r["entry_timestamp"], r["exit_timestamp"], r["entry_lap"], r["exit_lap"], str(r["source"]), float(r["active_from"]), r["observed_until"]) for r in pits),
                status_events=tuple(DriverStatusEvent(float(r["replay_timestamp"]), str(r["status"]), str(r["source"])) for r in statuses),
                pit_lane_start=bool(entry["pit_lane_start"]), did_not_start=bool(entry["did_not_start"]),
                tyre_updates=tuple(TyreCompoundUpdate(float(r["replay_timestamp"]), r["compound"], str(r["source"])) for r in tyres),
            ))
        return tuple(drivers)

    def _load_weather(self, cursor, session_id):
        return tuple(WeatherReplaySample(float(r["replay_timestamp"]), r["air_temperature_c"], r["track_temperature_c"], r["humidity_percent"], r["wind_speed_kmh"]) for r in self._select(cursor, "SELECT * FROM f1_replay.weather_sample WHERE replay_session_id=%s ORDER BY replay_timestamp, weather_sample_id", (session_id,)))

    def _load_race_control(self, cursor, session_id):
        return tuple(RaceControlReplayEvent(float(r["replay_timestamp"]), str(r["category"]), str(r["message"]), str(r["flag"]), str(r["scope"]), r["sector"]) for r in self._select(cursor, "SELECT * FROM f1_replay.race_control_event WHERE replay_session_id=%s ORDER BY replay_timestamp", (session_id,)))

    def _load_track_status(self, cursor, session_id):
        return tuple(TrackStatusReplayEvent(float(r["replay_timestamp"]), str(r["status"]), str(r["message"])) for r in self._select(cursor, "SELECT * FROM f1_replay.track_status_event WHERE replay_session_id=%s ORDER BY replay_timestamp", (session_id,)))

    def _load_session_status(self, cursor, session_id):
        return tuple(SessionStatusReplayEvent(float(r["replay_timestamp"]), str(r["status"])) for r in self._select(cursor, "SELECT * FROM f1_replay.session_status_event WHERE replay_session_id=%s ORDER BY replay_timestamp", (session_id,)))

    def _load_geometry(self, cursor, layout_id):
        if layout_id is None:
            return None
        cursor.execute("SELECT * FROM f1_replay.circuit_layout WHERE circuit_layout_id=%s", (layout_id,))
        layout = cursor.fetchone()
        source = self._select(cursor, "SELECT * FROM f1_replay.track_control_point WHERE circuit_layout_id=%s ORDER BY point_order", (layout_id,))
        samples = self._select(cursor, "SELECT * FROM f1_replay.generated_track_sample WHERE circuit_layout_id=%s ORDER BY sample_order", (layout_id,))
        corners = self._select(cursor, "SELECT * FROM f1_replay.circuit_corner WHERE circuit_layout_id=%s ORDER BY corner_order", (layout_id,))
        def array(*names):
            value = np.asarray([[r[name] for name in names] for r in samples], dtype=float)
            value.setflags(write=False)
            return value
        distances = np.asarray([r["cumulative_distance"] for r in samples], dtype=float)
        distances.setflags(write=False)
        corner_values = []
        for row in corners:
            point = np.asarray([row["x_coordinate"], row["y_coordinate"]], dtype=float)
            point.setflags(write=False)
            corner_values.append(CircuitCorner(str(row["label"]), point))
        return CircuitGeometry(
            tuple((float(r["x_coordinate"]), float(r["y_coordinate"])) for r in source),
            float(layout["track_width"]), float(layout["rotation_degrees"]),
            (float(layout["rotation_origin_x"]), float(layout["rotation_origin_y"])),
            array("centre_x", "centre_y"), array("left_x", "left_y"), array("right_x", "right_y"),
            array("tangent_x", "tangent_y"), array("normal_x", "normal_y"), distances, tuple(corner_values),
        )

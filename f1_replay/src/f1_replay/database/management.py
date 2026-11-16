"""Session catalogue and explicit maintenance; no work runs on the UI thread."""

from dataclasses import dataclass
from f1_replay.database.connection import database_read_transaction, database_transaction
from f1_replay.models.replay_session import ReplaySession, ReplaySessionType, ReplayScope, WeekendReplayPlan


# 
# - database_management.py ("from f1_replay.database.management import delete_session, list_sessions")
# - recent_sessions.py ("from f1_replay.database.management import delete_session, list_sessions")


@dataclass(frozen=True)
class SavedSession:
    session_id: int
    season: int
    round_number: int
    event_name: str
    session_type: str
    session_number: int
    is_complete: bool
    duration_seconds: float
    country_name: str | None = None
    circuit_name: str | None = None

    size_bytes: int | None = None

    @property
    def size_label(self) -> str:
        if self.size_bytes is None:
            return "Size unavailable"
        value = float(self.size_bytes)
        for unit in ("B", "KiB", "MiB", "GiB"):
            if value < 1024 or unit == "GiB":
                return f"~{value:.1f} {unit}"
            value /= 1024
        return "Size unavailable"

    def plan(self) -> WeekendReplayPlan:
        kind = ReplaySessionType(self.session_type)
        scope = {ReplaySessionType.RACE: ReplayScope.RACE_ONLY,
                 ReplaySessionType.SPRINT: ReplayScope.SPRINT_ONLY,
                 ReplaySessionType.QUALIFYING: ReplayScope.QUALIFYING_ONLY}[kind]
        return WeekendReplayPlan(self.season, self.round_number, self.event_name,
                                 scope, (ReplaySession(kind, self.session_number),))


def list_sessions(config, text: str = "", *, field: str = "race", offset: int = 0, include_sizes: bool = False) -> tuple[SavedSession, ...]:
    if offset < 0:
        raise ValueError("Offset cannot be negative")
    # Literal substring search: wildcard input must not change query semantics.
    pattern = "%" + text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    predicates = {
        "race": "rw.event_name ILIKE %s",
        "circuit": "c.circuit_name ILIKE %s",
        "driver": "EXISTS (SELECT 1 FROM f1_replay.session_entry se JOIN f1_replay.driver d USING(driver_id) WHERE se.replay_session_id=rs.replay_session_id AND (d.driver_code || ' ' || d.driver_name) ILIKE %s)",
        "event": "EXISTS (SELECT 1 FROM f1_replay.race_control_event e WHERE e.replay_session_id=rs.replay_session_id AND e.category ILIKE %s)",
        "temperature": "EXISTS (SELECT 1 FROM f1_replay.weather_sample w WHERE w.replay_session_id=rs.replay_session_id AND w.air_temperature_c >= %s)",
    }
    if field not in predicates:
        raise ValueError("Unknown search field")
    value = pattern
    if field == "temperature":
        from math import isfinite
        value = float(text)
        if not isfinite(value):
            raise ValueError("Temperature must be a finite number in Celsius")
    with database_read_transaction(config, statement_timeout_ms=5000) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rs.replay_session_id AS session_id, rw.season, rw.round_number, "
                "rw.event_name, rs.session_type, rs.session_number, rs.is_complete, rs.duration_seconds, c.country_name, c.circuit_name "
                "FROM f1_replay.replay_session rs JOIN f1_replay.race_weekend rw USING(race_weekend_id) "
                "LEFT JOIN f1_replay.replay_history rh USING(replay_session_id) "
                "LEFT JOIN f1_replay.circuit c USING(circuit_id) WHERE " + predicates[field] +
                " ORDER BY COALESCE(rh.last_opened_at,rs.imported_at) DESC, rs.replay_session_id LIMIT 8 OFFSET %s",
                (value, offset),
            )
            rows = tuple(SavedSession(**row) for row in cursor.fetchall())
    if include_sizes:
        from dataclasses import replace
        rows = tuple(replace(row, size_bytes=session_row_bytes(config, row.session_id)) for row in rows)
    return rows


def delete_session(config, selected: SavedSession) -> None:
    """Caller must obtain explicit confirmation for this exact identity."""
    with database_transaction(config) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", (selected.season, selected.round_number))
            cursor.execute(
                "DELETE FROM f1_replay.replay_session rs USING f1_replay.race_weekend rw "
                "WHERE rs.race_weekend_id=rw.race_weekend_id AND rs.replay_session_id=%s "
                "AND rw.season=%s AND rw.round_number=%s AND rs.session_type=%s",
                (selected.session_id, selected.season, selected.round_number, selected.session_type),
            )
            if cursor.rowcount != 1:
                raise ValueError("The selected session changed; refresh the list")


def session_row_bytes(config, session_id: int) -> int | None:
    """Estimate owned row bytes; exclude indexes, shared geometry and caches."""
    from f1_replay.errors import DatabaseError
    direct = ("replay_session", "session_entry", "race_control_event", "track_status_event",
              "session_status_event", "weather_sample", "replay_history")
    per_driver = ("telemetry_sample", "timing_update", "lap_completion", "tyre_update",
                  "pit_visit", "driver_status_event")
    # Table names are fixed application constants, never user input.
    pieces = [f"SELECT COALESCE(SUM(pg_column_size(t)),0) AS n FROM f1_replay.{table} t WHERE replay_session_id=%s" for table in direct]
    pieces += [f"SELECT COALESCE(SUM(pg_column_size(t)),0) AS n FROM f1_replay.{table} t JOIN f1_replay.session_entry e USING(session_entry_id) WHERE e.replay_session_id=%s" for table in per_driver]
    try:
        with database_read_transaction(config, statement_timeout_ms=5000) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT SUM(n) AS size_bytes FROM (" + " UNION ALL ".join(pieces) + ") sizes", (session_id,) * len(pieces))
                return int(cursor.fetchone()["size_bytes"])
    except DatabaseError:
        return None

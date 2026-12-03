"""Small read models for search, recent sessions, and analysis evidence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from psycopg import Connection


# 
# - random_race.py ("from f1_replay.database.query_repository import QueryRepository")


@dataclass(frozen=True, slots=True)
class RecentReplay:
    season: int
    round_number: int
    event_name: str
    session_type: str
    last_opened_at: datetime
    last_position_seconds: float
    completed: bool

@dataclass(frozen=True, slots=True)
class RaceStats:
    lap_count: int 
    avg_temperature: float | None


@dataclass(frozen=True, slots=True)
class RaceSearchResult:
    """One saved session that matched a search."""

    season: int
    round_number: int
    event_name: str
    circuit_name: str | None
    session_type: str


def _contains(text: str) -> str:
    """An ILIKE pattern matching ``text`` anywhere, with its own % and _ taken literally."""
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"

class QueryRepository:
    def __init__(self, connection: Connection[dict[str, object]]) -> None:
        self._connection = connection

    def search_events(self, text: str, *, limit: int = 20) -> tuple[dict[str, object], ...]:
        """Search imported weekends by event/circuit/country using parameters."""
        pattern = f"%{text.strip()}%"
        with self._connection.cursor() as cursor:
            cursor.execute(
                """SELECT rw.season,rw.round_number,rw.event_name,c.circuit_name,c.country_name
                FROM f1_replay.race_weekend rw LEFT JOIN f1_replay.circuit c USING(circuit_id)
                WHERE rw.event_name ILIKE %s OR c.circuit_name ILIKE %s OR c.country_name ILIKE %s
                ORDER BY rw.season DESC,rw.round_number LIMIT %s""",
                (pattern, pattern, pattern, limit),
            )
            return tuple(cursor.fetchall())

    def search_races(
        self,
        *,
        driver: str | None = None,
        circuit: str | None = None,
        race_name: str | None = None,
        min_air_temp: float | None = None,
        max_air_temp: float | None = None,
        event_type: str | None = None,
        limit: int = 20,
    ) -> tuple[RaceSearchResult, ...]:
        """Search saved sessions; every filter given must match (Objective 8.6).

        Each filter adds a fixed piece of SQL. The values the user typed are
        only ever passed as parameters, never written into the SQL text.
        """
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200.")
        conditions: list[str] = []
        params: list[object] = []
        if driver:
            conditions.append(
                """EXISTS (SELECT 1 FROM f1_replay.session_entry se
                    JOIN f1_replay.driver d USING(driver_id)
                    WHERE se.replay_session_id = rs.replay_session_id
                      AND (d.driver_code ILIKE %s ESCAPE '\\' OR d.driver_name ILIKE %s ESCAPE '\\'))"""
            )
            params += [_contains(driver)] * 2
        if circuit:
            conditions.append(
                "c.circuit_name ILIKE %s ESCAPE '\\' OR c.country_name ILIKE %s ESCAPE '\\'"
            )
            params += [_contains(circuit)] * 2
        if race_name:
            conditions.append("rw.event_name ILIKE %s ESCAPE '\\'")
            params.append(_contains(race_name))
        if min_air_temp is not None or max_air_temp is not None:
            low = -1000.0 if min_air_temp is None else float(min_air_temp)
            high = 1000.0 if max_air_temp is None else float(max_air_temp)
            if low > high:
                raise ValueError("The minimum temperature is above the maximum.")
            conditions.append(
                """EXISTS (SELECT 1 FROM f1_replay.weather_sample ws
                    WHERE ws.replay_session_id = rs.replay_session_id
                      AND ws.air_temperature_c BETWEEN %s AND %s)"""
            )
            params += [low, high]
        if event_type:
            conditions.append(
                """EXISTS (SELECT 1 FROM f1_replay.race_control_event rce
                    WHERE rce.replay_session_id = rs.replay_session_id
                      AND (rce.category ILIKE %s ESCAPE '\\' OR rce.flag ILIKE %s ESCAPE '\\'))"""
            )
            params += [_contains(event_type)] * 2
        if not conditions:
            raise ValueError("Give at least one search filter.")
        where = " AND ".join(f"({condition})" for condition in conditions)
        with self._connection.cursor() as cursor:
            cursor.execute(
                f"""SELECT DISTINCT rw.season, rw.round_number, rw.event_name,
                          c.circuit_name, rs.session_type
                FROM f1_replay.replay_session rs
                JOIN f1_replay.race_weekend rw USING(race_weekend_id)
                LEFT JOIN f1_replay.circuit c ON c.circuit_id = rw.circuit_id
                WHERE rs.is_complete AND {where}
                ORDER BY rw.season DESC, rw.round_number, rs.session_type
                LIMIT %s""",
                (*params, limit),
            )
            return tuple(RaceSearchResult(**row) for row in cursor.fetchall())

    def recent_replays(self, *, limit: int = 10) -> tuple[RecentReplay, ...]:
        with self._connection.cursor() as cursor:
            cursor.execute(
                """SELECT rw.season,rw.round_number,rw.event_name,rs.session_type,
                          COALESCE(rh.last_opened_at,rs.imported_at) AS last_opened_at,
                          COALESCE(rh.last_position_seconds,0) AS last_position_seconds,
                          COALESCE(rh.completed,FALSE) AS completed
                FROM f1_replay.replay_session rs
                JOIN f1_replay.race_weekend rw USING(race_weekend_id)
                LEFT JOIN f1_replay.replay_history rh USING(replay_session_id)
                WHERE rs.is_complete
                ORDER BY COALESCE(rh.last_opened_at,rs.imported_at) DESC LIMIT %s""",
                (limit,),
            )
            return tuple(RecentReplay(**row) for row in cursor.fetchall())

    def record_progress(self, session_id: int, position_seconds: float, completed: bool) -> None:
        with self._connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO f1_replay.replay_history
                    (replay_session_id,last_position_seconds,completed)
                VALUES (%s,%s,%s)
                ON CONFLICT (replay_session_id) DO UPDATE SET
                    last_opened_at=CURRENT_TIMESTAMP,
                    last_position_seconds=EXCLUDED.last_position_seconds,
                    completed=EXCLUDED.completed""",
                (session_id, max(0.0, position_seconds), completed),
            )

    def fastest_laps(self, season: int, round_number: int) -> tuple[dict[str, object], ...]:
        """Aggregate example required by the analysis objectives."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """SELECT rs.session_type,d.driver_code,MIN(lc.lap_time_seconds) AS fastest_lap_seconds
                FROM f1_replay.lap_completion lc
                JOIN f1_replay.session_entry se USING(session_entry_id)
                JOIN f1_replay.driver d USING(driver_id)
                JOIN f1_replay.replay_session rs USING(replay_session_id)
                JOIN f1_replay.race_weekend rw USING(race_weekend_id)
                WHERE rw.season=%s AND rw.round_number=%s AND lc.counts_for_fastest
                  AND lc.lap_time_seconds IS NOT NULL
                GROUP BY rs.session_type,d.driver_code
                ORDER BY rs.session_type,fastest_lap_seconds""",
                (season, round_number),
            )
            return tuple(cursor.fetchall())
    
    def race_weather(self, season: int, round_number: int, session_type: str = "race") -> RaceStats | None:
        """Fetch aggregated race statistics like lap count and average air temperature."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """SELECT rs.lap_count, AVG(ws.air_temperature_c) AS avg_temperature
                FROM f1_replay.replay_session rs
                JOIN f1_replay.race_weekend rw USING (race_weekend_id)
                LEFT JOIN f1_replay.weather_sample ws USING (replay_session_id)
                WHERE rw.season = %s AND rw.round_number = %s AND rs.session_type = %s
                GROUP BY rs.replay_session_id, rs.lap_count""",
                (season, round_number, session_type),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return RaceStats(**row)

    def average_speed_per_driver(
        self, season: int, round_number: int, session_type: str = "race"
    ) -> tuple[dict[str, object], ...]:
        """Average speed of each driver in one session, fastest first (Objective 8.5.1)."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """SELECT d.driver_code, AVG(ts.speed_kmh) AS average_speed_kmh
                FROM f1_replay.telemetry_sample ts
                JOIN f1_replay.session_entry se USING(session_entry_id)
                JOIN f1_replay.driver d USING(driver_id)
                JOIN f1_replay.replay_session rs USING(replay_session_id)
                JOIN f1_replay.race_weekend rw USING(race_weekend_id)
                WHERE rw.season = %s AND rw.round_number = %s AND rs.session_type = %s
                  AND ts.speed_kmh IS NOT NULL
                GROUP BY d.driver_code
                ORDER BY average_speed_kmh DESC""",
                (season, round_number, session_type),
            )
            return tuple(cursor.fetchall())

    def max_speed_per_lap(
        self, season: int, round_number: int, driver_code: str, session_type: str = "race"
    ) -> tuple[dict[str, object], ...]:
        """One driver's top speed on each lap (Objective 8.5.2)."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """SELECT ts.lap_number, MAX(ts.speed_kmh) AS max_speed_kmh
                FROM f1_replay.telemetry_sample ts
                JOIN f1_replay.session_entry se USING(session_entry_id)
                JOIN f1_replay.driver d USING(driver_id)
                JOIN f1_replay.replay_session rs USING(replay_session_id)
                JOIN f1_replay.race_weekend rw USING(race_weekend_id)
                WHERE rw.season = %s AND rw.round_number = %s AND rs.session_type = %s
                  AND d.driver_code = %s AND ts.lap_number IS NOT NULL
                GROUP BY ts.lap_number
                ORDER BY ts.lap_number""",
                (season, round_number, session_type, driver_code.strip().upper()),
            )
            return tuple(cursor.fetchall())

    def event_counts(self, season: int, round_number: int) -> tuple[dict[str, object], ...]:
        """Number of race control events in each session of a weekend (Objective 8.5.3)."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """SELECT rs.session_type, COUNT(rce.race_control_event_id) AS event_count
                FROM f1_replay.replay_session rs
                JOIN f1_replay.race_weekend rw USING(race_weekend_id)
                LEFT JOIN f1_replay.race_control_event rce USING(replay_session_id)
                WHERE rw.season = %s AND rw.round_number = %s
                GROUP BY rs.replay_session_id, rs.session_type
                ORDER BY rs.replay_session_id""",
                (season, round_number),
            )
            return tuple(cursor.fetchall())

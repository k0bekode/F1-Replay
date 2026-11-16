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

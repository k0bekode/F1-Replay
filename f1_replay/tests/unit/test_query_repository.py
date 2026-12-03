"""QueryRepository searches and aggregates, checked against a fake connection.

These check the SQL sent and its parameters. The opt-in PostgreSQL tests in
tests/integration run the same queries against a real database.
"""

from __future__ import annotations

import pytest

from f1_replay.database.query_repository import QueryRepository, RaceSearchResult


class FakeCursor:
    def __init__(self, connection: "FakeConnection") -> None:
        self._connection = connection

    def __enter__(self) -> "FakeCursor":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, sql: str, params: tuple = ()) -> None:
        self._connection.executed.append((sql, tuple(params)))

    def fetchall(self) -> list[dict]:
        return list(self._connection.rows)

    def fetchone(self) -> dict | None:
        return self._connection.rows[0] if self._connection.rows else None


class FakeConnection:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.executed: list[tuple[str, tuple]] = []

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)


def last(conn: FakeConnection) -> tuple[str, tuple]:
    return conn.executed[-1]


# ---- search_races (Objective 8.6) ---------------------------------------


def test_search_needs_a_filter():
    with pytest.raises(ValueError, match="at least one"):
        QueryRepository(FakeConnection([])).search_races()


@pytest.mark.parametrize("limit", [0, 201])
def test_search_limit_is_checked(limit):
    with pytest.raises(ValueError):
        QueryRepository(FakeConnection([])).search_races(race_name="x", limit=limit)


def test_driver_filter_is_parameterised():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(driver="O'Connor")
    sql, params = last(conn)
    assert "O'Connor" not in sql
    assert params.count("%O'Connor%") == 2  # driver code or name
    assert "driver_code ILIKE" in sql and "driver_name ILIKE" in sql


def test_like_wildcards_are_escaped():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(race_name="50%_")
    sql, params = last(conn)
    assert "%50\\%\\_%" in params
    assert "ESCAPE" in sql


def test_circuit_filter_checks_circuit_and_country():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(circuit="Italy")
    sql, params = last(conn)
    assert "circuit_name ILIKE" in sql and "country_name ILIKE" in sql
    assert params.count("%Italy%") == 2


def test_temperature_filter_fills_missing_bound():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(min_air_temp=25.0)
    sql, params = last(conn)
    assert "air_temperature_c BETWEEN %s AND %s" in sql
    assert (25.0, 1000.0) == params[:2]


def test_temperature_range_must_be_in_order():
    with pytest.raises(ValueError):
        QueryRepository(FakeConnection([])).search_races(min_air_temp=30, max_air_temp=20)


def test_event_type_checks_category_and_flag():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(event_type="SafetyCar")
    sql, params = last(conn)
    assert "race_control_event" in sql and "category ILIKE" in sql and "flag ILIKE" in sql
    assert params.count("%SafetyCar%") == 2


def test_filters_are_combined_with_and():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(circuit="Monza", event_type="SafetyCar", limit=5)
    sql, params = last(conn)
    assert sql.count(") AND (") == 1
    assert params[-1] == 5


def test_only_complete_sessions_are_searched():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(race_name="x")
    assert "rs.is_complete" in last(conn)[0]


def test_rows_become_results():
    row = {"season": 2024, "round_number": 1, "event_name": "Bahrain Grand Prix",
           "circuit_name": "Sakhir", "session_type": "race"}
    results = QueryRepository(FakeConnection([row])).search_races(race_name="bah")
    assert results == (RaceSearchResult(2024, 1, "Bahrain Grand Prix", "Sakhir", "race"),)


def test_no_matches_is_empty():
    assert QueryRepository(FakeConnection([])).search_races(driver="ZZZ") == ()


# ---- aggregates (Objective 8.5) -----------------------------------------


def test_average_speed_per_driver():
    conn = FakeConnection([{"driver_code": "VER", "average_speed_kmh": 200.0}])
    rows = QueryRepository(conn).average_speed_per_driver(2024, 1)
    sql, params = last(conn)
    assert "AVG(ts.speed_kmh)" in sql and "GROUP BY" in sql
    assert params == (2024, 1, "race")
    assert rows[0]["average_speed_kmh"] == 200.0


def test_max_speed_per_lap():
    conn = FakeConnection([])
    QueryRepository(conn).max_speed_per_lap(2024, 1, "ver", session_type="sprint")
    sql, params = last(conn)
    assert "MAX(ts.speed_kmh)" in sql and "GROUP BY ts.lap_number" in sql
    assert "ts.lap_number IS NOT NULL" in sql
    assert params == (2024, 1, "sprint", "VER")


def test_event_counts_include_sessions_without_events():
    conn = FakeConnection([])
    QueryRepository(conn).event_counts(2024, 1)
    sql, params = last(conn)
    assert "COUNT(rce.race_control_event_id)" in sql and "LEFT JOIN" in sql
    assert params == (2024, 1)


# ---- f1-replay-db search / stats output ---------------------------------


def test_search_output():
    from f1_replay.database.cli import format_search_results

    assert format_search_results(()) == "No matching races."
    text = format_search_results((RaceSearchResult(2024, 1, "Bahrain Grand Prix", "Sakhir", "race"),))
    assert text == "2024 R1 Bahrain Grand Prix · Sakhir · race"


def test_stats_output():
    from f1_replay.database.cli import format_stats

    class Repo:
        def average_speed_per_driver(self, *a):
            return ({"driver_code": "VER", "average_speed_kmh": 201.25},)

        def max_speed_per_lap(self, *a):
            return ({"lap_number": 1, "max_speed_kmh": 310.0},)

        def event_counts(self, *a):
            return ({"session_type": "race", "event_count": 4},)

    text = format_stats(Repo(), 2024, 1, "race", "ver")
    assert "  VER    201.2 km/h" in text
    assert "Top speed per lap, VER:" in text and "Lap   1   310.0 km/h" in text
    assert "race       4" in text

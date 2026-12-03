"""Interactive PostgreSQL setup and diagnostics for students."""

from __future__ import annotations

import argparse
import getpass
from pathlib import Path

import psycopg
from psycopg import sql

from f1_replay.database import DatabaseConfig, check_database_health, database_transaction
from f1_replay.database.connection import database_read_transaction
from f1_replay.database.query_repository import QueryRepository, RaceSearchResult
from f1_replay.database.migration_runner import apply_migrations
from f1_replay.database.setup import create_project_folders, save_config


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Set up the F1 Replay PostgreSQL database")
    parser.add_argument("command", choices=("bootstrap", "migrate", "doctor", "correct", "corrections", "reset-correction", "search", "stats"))
    parser.add_argument("--project-folder", type=Path, default=Path.cwd())
    parser.add_argument("--session-id", type=int)
    parser.add_argument("--driver-code", default="")
    parser.add_argument("--field")
    parser.add_argument("--value")
    parser.add_argument("--reason")
    # search: every filter given must match
    parser.add_argument("--driver", help="search: driver code or name, e.g. VER")
    parser.add_argument("--circuit", help="search: circuit or country, e.g. Monza")
    parser.add_argument("--race-name", help="search: race name, e.g. British")
    parser.add_argument("--min-temp", type=float, help="search: lowest air temperature (C)")
    parser.add_argument("--max-temp", type=float, help="search: highest air temperature (C)")
    parser.add_argument("--event-type", help="search: race control category or flag, e.g. SafetyCar")
    # stats
    parser.add_argument("--season", type=int)
    parser.add_argument("--round", type=int)
    parser.add_argument("--session-type", default="race", choices=("qualifying", "sprint", "race"))
    args = parser.parse_args(argv)
    config_path = args.project_folder.resolve() / "database" / "connection.json"
    if args.command == "bootstrap":
        _bootstrap(args.project_folder.resolve(), config_path)
        return
    config = DatabaseConfig.from_file(config_path)
    if args.command == "search":
        filters = dict(driver=args.driver, circuit=args.circuit, race_name=args.race_name,
                       min_air_temp=args.min_temp, max_air_temp=args.max_temp,
                       event_type=args.event_type)
        if all(value is None for value in filters.values()):
            parser.error("search needs at least one of --driver, --circuit, --race-name, "
                         "--min-temp, --max-temp or --event-type")
        with database_read_transaction(config) as connection:
            print(format_search_results(QueryRepository(connection).search_races(**filters)))
        return
    if args.command == "stats":
        if args.season is None or args.round is None:
            parser.error("stats needs --season and --round")
        with database_read_transaction(config) as connection:
            print(format_stats(QueryRepository(connection), args.season, args.round,
                               args.session_type, args.driver))
        return
    if args.command in ("correct", "reset-correction", "corrections"):
        from f1_replay.database.corrections import set_correction


        if args.session_id is None:
            parser.error("--session-id is required")
        with database_transaction(config) as connection:
            if args.command == "corrections":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT driver_code,field_name,field_value,source_reason,enabled,revision FROM f1_replay.manual_correction WHERE replay_session_id=%s ORDER BY correction_id", (args.session_id,))
                    for row in cursor.fetchall():
                        print(row)
            else:
                if not args.field or not args.value or not args.reason:
                    parser.error("--field, --value and --reason are required; reset disables this correction")
                set_correction(connection,args.session_id,args.driver_code,args.field,args.value,args.reason,
                               enabled=args.command == "correct")
        print("Correction operation complete. Reopen the replay to see changes.")
    elif args.command == "migrate":
        with database_transaction(config) as connection:
            applied = apply_migrations(connection)
        print(f"Database ready. Applied {len(applied)} new migration(s).")
    else:
        _doctor(config)


def format_search_results(results: tuple[RaceSearchResult, ...]) -> str:
    """One line per matching saved session."""
    if not results:
        return "No matching races."
    return "\n".join(
        f"{r.season} R{r.round_number} {r.event_name} · {r.circuit_name or 'unknown circuit'} · {r.session_type}"
        for r in results
    )


def format_stats(repository: QueryRepository, season: int, round_number: int,
                 session_type: str = "race", driver_code: str | None = None) -> str:
    """The aggregate queries for one weekend as plain text."""
    lines = [f"{season} Round {round_number} ({session_type})", "", "Average speed per driver:"]
    speeds = repository.average_speed_per_driver(season, round_number, session_type)
    lines += [f"  {row['driver_code']:<4} {float(row['average_speed_kmh']):7.1f} km/h" for row in speeds]
    lines += ["  (no data)"] if not speeds else []
    if driver_code:
        lines += ["", f"Top speed per lap, {driver_code.upper()}:"]
        laps = repository.max_speed_per_lap(season, round_number, driver_code, session_type)
        lines += [f"  Lap {row['lap_number']:>3} {float(row['max_speed_kmh']):7.1f} km/h" for row in laps]
        lines += ["  (no data)"] if not laps else []
    lines += ["", "Race control events per session:"]
    counts = repository.event_counts(season, round_number)
    lines += [f"  {row['session_type']:<10} {row['event_count']}" for row in counts]
    lines += ["  (no sessions saved)"] if not counts else []
    return "\n".join(lines)


def _bootstrap(project_folder: Path, config_path: Path) -> None:
    """Create/reset the least-privileged app login, database, then schema."""
    create_project_folders(project_folder)
    host = input("PostgreSQL host [localhost]: ").strip() or "localhost"
    port = int(input("PostgreSQL port [5432]: ").strip() or "5432")
    admin_user = input("PostgreSQL administrator [postgres]: ").strip() or "postgres"
    admin_password = getpass.getpass("Administrator password (hidden): ")
    app_password = getpass.getpass("Choose f1_replay_app password (hidden): ")
    confirmation = getpass.getpass("Repeat application password: ")
    if not app_password or app_password != confirmation:
        raise SystemExit("Application passwords did not match.")
    with psycopg.connect(
        host=host, port=port, dbname="postgres", user=admin_user,
        password=admin_password, autocommit=True,
    ) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname='f1_replay_app'")
        if cursor.fetchone():
            cursor.execute(
                sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
                    sql.Identifier("f1_replay_app"), sql.Literal(app_password)
                )
            )
        else:
            cursor.execute(
                sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {}").format(
                    sql.Identifier("f1_replay_app"), sql.Literal(app_password)
                )
            )
        cursor.execute("SELECT 1 FROM pg_database WHERE datname='f1_replay'")
        if cursor.fetchone() is None:
            cursor.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(
                    sql.Identifier("f1_replay"), sql.Identifier("f1_replay_app")
                )
            )
        cursor.execute("GRANT CONNECT, CREATE ON DATABASE f1_replay TO f1_replay_app")
    config = DatabaseConfig(host, port, "f1_replay", "f1_replay_app", app_password)
    with database_transaction(config) as connection:
        applied = apply_migrations(connection)
    save_config(config, config_path, store_local_password=True)
    print(f"Database ready. Applied {len(applied)} migration(s).")
    print(f"Local connection saved to {config_path} (excluded by .gitignore).")


def _doctor(config: DatabaseConfig) -> None:
    if not check_database_health(config):
        raise SystemExit("PostgreSQL did not return the expected health response.")
    with database_transaction(config) as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT version, name, applied_at FROM f1_replay.schema_migration ORDER BY version"
        )
        migrations = cursor.fetchall()
    print(f"Connection healthy: {config.host}:{config.port}/{config.dbname}")
    print("Applied migrations: " + ", ".join(str(row["version"]) for row in migrations))


if __name__ == "__main__":
    main()

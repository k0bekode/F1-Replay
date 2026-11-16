"""Interactive PostgreSQL setup and diagnostics for students."""

from __future__ import annotations

import argparse
import getpass
from pathlib import Path

import psycopg
from psycopg import sql

from f1_replay.database import DatabaseConfig, check_database_health, database_transaction
from f1_replay.database.migration_runner import apply_migrations
from f1_replay.database.setup import create_project_folders, save_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Set up the F1 Replay PostgreSQL database")
    parser.add_argument("command", choices=("bootstrap", "migrate", "doctor", "correct", "corrections", "reset-correction"))
    parser.add_argument("--project-folder", type=Path, default=Path.cwd())
    parser.add_argument("--session-id", type=int)
    parser.add_argument("--driver-code", default="")
    parser.add_argument("--field")
    parser.add_argument("--value")
    parser.add_argument("--reason")
    args = parser.parse_args()
    config_path = args.project_folder.resolve() / "database" / "connection.json"
    if args.command == "bootstrap":
        _bootstrap(args.project_folder.resolve(), config_path)
        return
    config = DatabaseConfig.from_file(config_path)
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

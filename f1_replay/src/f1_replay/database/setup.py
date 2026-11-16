"""Safe project-folder and PostgreSQL setup helpers."""

from __future__ import annotations

import getpass
import json
from pathlib import Path

import psycopg
from psycopg import sql

from f1_replay.database.config import DatabaseConfig
from f1_replay.database.schema import create_schema


# 
# - cli.py ("from f1_replay.database.setup import create_project_folders, save_config")


def setup_database(folder: Path) -> DatabaseConfig:
    """Create folders, validate credentials, create the DB, and migrate it."""
    create_project_folders(folder)
    config_file = folder / "database" / "connection.json"
    config = (
        DatabaseConfig.from_file(config_file)
        if config_file.exists()
        else ask_user_for_details()
    )
    create_database(config)
    with psycopg.connect(**config.connection_parameters()) as connection:
        create_schema(connection)
    if not config_file.exists():
        save_config(config, config_file)
    return config


def create_project_folders(folder: Path) -> None:
    database_folder = folder / "database"
    database_folder.mkdir(parents=True, exist_ok=True)
    for subfolder in ("logs", "exports", "backups", "cache"):
        (database_folder / subfolder).mkdir(exist_ok=True)


def ask_user_for_details() -> DatabaseConfig:
    """Prompt locally; password input is hidden from the terminal."""
    host = input("PostgreSQL host [localhost]: ").strip() or "localhost"
    port = int(input("PostgreSQL port [5432]: ").strip() or "5432")
    user = input("Application username [f1_replay_app]: ").strip() or "f1_replay_app"
    password = getpass.getpass("Application password: ")
    return DatabaseConfig(host, port, "f1_replay", user, password)


def save_config(
    config: DatabaseConfig,
    path: Path,
    *,
    store_local_password: bool = False,
) -> None:
    """Save settings, optionally including a local git-ignored password."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "host": config.host,
        "port": config.port,
        "dbname": config.dbname,
        "user": config.user,
        "connect_timeout": config.connect_timeout,
        "sslmode": config.sslmode,
    }
    if store_local_password:
        data["password"] = config.password
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def create_database(config: DatabaseConfig) -> None:
    """Create the database when the supplied role has permission."""
    parameters = config.connection_parameters() | {"dbname": "postgres"}
    with (
        psycopg.connect(**parameters, autocommit=True) as connection,
        connection.cursor() as cursor,
    ):
        cursor.execute("SELECT 1 FROM pg_database WHERE datname=%s", (config.dbname,))
        if cursor.fetchone() is None:
            cursor.execute(
                sql.SQL("CREATE DATABASE {}").format(sql.Identifier(config.dbname))
            )

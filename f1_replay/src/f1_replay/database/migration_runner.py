"""Apply immutable SQL migrations in order."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from importlib.resources import files

from psycopg import Connection


# 
# - __init__.py ("from f1_replay.database.migration_runner import apply_migrations")
# - cli.py ("from f1_replay.database.migration_runner import apply_migrations")
# - schema.py ("from f1_replay.database.migration_runner import apply_migrations")


@dataclass(frozen=True, slots=True)
class AppliedMigration:
    """A migration applied during this run."""

    version: int
    name: str


def apply_migrations(connection: Connection[object]) -> tuple[AppliedMigration, ...]:
    """Apply each unapplied bundled migration in one transaction."""
    migration_root = files("f1_replay.database.migrations")
    scripts = sorted(
        item for item in migration_root.iterdir() if item.name.endswith(".sql")
    )
    applied_now: list[AppliedMigration] = []
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext('f1_replay_migrations'))")
        cursor.execute("CREATE SCHEMA IF NOT EXISTS f1_replay")
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS f1_replay.schema_migration (
                version INTEGER PRIMARY KEY,
                name VARCHAR(160) NOT NULL,
                checksum CHAR(64) NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute("SELECT version, checksum FROM f1_replay.schema_migration")
        existing = {
            int(row["version"] if isinstance(row, dict) else row[0]):
            str(row["checksum"] if isinstance(row, dict) else row[1])
            for row in cursor.fetchall()
        }
        for script in scripts:
            version_text, _, descriptive_name = script.name.partition("_")
            version = int(version_text)
            sql_text = script.read_text(encoding="utf-8")
            checksum = sha256(sql_text.encode("utf-8")).hexdigest()
            if version in existing:
                if existing[version] != checksum:
                    raise RuntimeError(
                        f"Applied migration {version} has been modified; "
                        "restore it and add a new migration."
                    )
                continue
            cursor.execute(sql_text)
            name = descriptive_name.removesuffix(".sql")
            cursor.execute(
                "INSERT INTO f1_replay.schema_migration (version, name, checksum) VALUES (%s, %s, %s)",
                (version, name, checksum),
            )
            applied_now.append(AppliedMigration(version, name))
    return tuple(applied_now)

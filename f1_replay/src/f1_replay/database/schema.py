"""Compatibility entry point for creating/upgrading the PostgreSQL schema."""

from psycopg import Connection

from f1_replay.database.migration_runner import apply_migrations


# 
# - setup.py ("from f1_replay.database.schema import create_schema")


def create_schema(connection: Connection[object]) -> None:
    """Apply every pending versioned migration."""
    apply_migrations(connection)

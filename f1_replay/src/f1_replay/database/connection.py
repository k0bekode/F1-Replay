"""PostgreSQL connection and transaction boundaries."""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg import Connection
from psycopg.rows import dict_row, tuple_row

from f1_replay.database.config import DatabaseConfig
from f1_replay.errors import DatabaseConnectionError, DatabaseOperationError
from f1_replay.errors.database import DatabaseCommitUnknownError


# 
# - __init__.py ("from f1_replay.database.connection import (")
# - management.py ("from f1_replay.database.connection import database_read_transaction, database_transaction")
# - save_attempts.py ("from f1_replay.database.connection import database_transaction")
# - settings.py ("from f1_replay.database.connection import check_database_health")


def connect_database(
    config: DatabaseConfig | None = None,
) -> Connection[dict[str, object]]:
    """Open a non-autocommit PostgreSQL connection with dictionary rows."""
    resolved_config = config or DatabaseConfig.from_environment()
    try:
        return psycopg.connect(
            **resolved_config.connection_parameters(),
            autocommit=False,
            row_factory=dict_row,
        )
    except psycopg.Error as error:
        raise DatabaseConnectionError(
            "Unable to connect to PostgreSQL "
            f"at {resolved_config.host}:{resolved_config.port}/"
            f"{resolved_config.dbname}"
        ) from error


@contextmanager
def database_transaction(
    config: DatabaseConfig | None = None,
    *, statement_timeout_ms: int = 120_000,
) -> Iterator[Connection[dict[str, object]]]:
    """Commit successful work and roll back failed work."""
    connection = connect_database(config)
    try:
        _set_timeouts(connection, statement_timeout_ms)
        yield connection
    except Exception as error:
        try:
            connection.rollback()
        except psycopg.Error:
            pass  # Preserve the original diagnostic; close releases the transaction.
        if isinstance(error, psycopg.Error):
            raise DatabaseOperationError(
                "PostgreSQL transaction failed and was rolled back"
            ) from error
        raise
    else:
        try:
            connection.commit()
        except psycopg.Error as error:
            raise DatabaseCommitUnknownError(
                "PostgreSQL commit outcome is unknown; verify the saved session before retrying"
            ) from error
    finally:
        connection.close()


def check_database_health(config: DatabaseConfig | None = None) -> bool:
    """Execute a minimal query to confirm that PostgreSQL responds."""
    with (
        database_transaction(config) as connection,
        connection.cursor(row_factory=tuple_row) as cursor,
    ):
        cursor.execute("SELECT 1")
        result = cursor.fetchone()
    return result == (1,)


@contextmanager
def database_read_transaction(
    config: DatabaseConfig | None = None,
    *, statement_timeout_ms: int = 60_000,
) -> Iterator[Connection[dict[str, object]]]:
    """Give multi-query readers one consistent, read-only snapshot."""
    connection = connect_database(config)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
            )
        _set_timeouts(connection, statement_timeout_ms)
        yield connection
        connection.commit()
    except Exception as error:
        connection.rollback()
        if isinstance(error, psycopg.Error):
            raise DatabaseOperationError(
                "PostgreSQL read transaction failed and was rolled back"
            ) from error
        raise
    finally:
        connection.close()


def _set_timeouts(connection, statement_timeout_ms: int) -> None:
    if isinstance(statement_timeout_ms, bool) or not 1 <= statement_timeout_ms <= 600_000:
        raise ValueError("Statement timeout must be between 1 and 600000 ms")
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('statement_timeout', %s, true), "
            "set_config('lock_timeout', '2000', true)",
            (str(statement_timeout_ms),),
        )

from contextlib import contextmanager
from unittest.mock import MagicMock

import psycopg
import pytest

from f1_replay.database import connection as connection_module
from f1_replay.database.config import DatabaseConfig
from f1_replay.errors import DatabaseConnectionError, DatabaseOperationError


@pytest.fixture
def config() -> DatabaseConfig:
    return DatabaseConfig(
        host="localhost",
        port=5432,
        dbname="f1_replay_test",
        user="test_user",
        password="secret",
    )


def test_connect_database_passes_validated_parameters(
    monkeypatch: pytest.MonkeyPatch,
    config: DatabaseConfig,
) -> None:
    connection = MagicMock()
    connect = MagicMock(return_value=connection)
    monkeypatch.setattr(connection_module.psycopg, "connect", connect)

    result = connection_module.connect_database(config)

    assert result is connection
    kwargs = connect.call_args.kwargs
    assert kwargs["dbname"] == "f1_replay_test"
    assert kwargs["connect_timeout"] == 5
    assert kwargs["autocommit"] is False
    assert kwargs["password"] == "secret"


def test_connect_database_wraps_driver_error_without_password(
    monkeypatch: pytest.MonkeyPatch,
    config: DatabaseConfig,
) -> None:
    monkeypatch.setattr(
        connection_module.psycopg,
        "connect",
        MagicMock(side_effect=psycopg.OperationalError("secret")),
    )

    with pytest.raises(DatabaseConnectionError) as captured:
        connection_module.connect_database(config)

    assert "secret" not in str(captured.value)


def test_transaction_commits_and_closes(
    monkeypatch: pytest.MonkeyPatch,
    config: DatabaseConfig,
) -> None:
    connection = MagicMock()
    monkeypatch.setattr(
        connection_module,
        "connect_database",
        MagicMock(return_value=connection),
    )

    with connection_module.database_transaction(config) as active_connection:
        assert active_connection is connection

    connection.commit.assert_called_once_with()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once_with()


def test_transaction_rolls_back_and_closes_on_application_error(
    monkeypatch: pytest.MonkeyPatch,
    config: DatabaseConfig,
) -> None:
    connection = MagicMock()
    monkeypatch.setattr(
        connection_module,
        "connect_database",
        MagicMock(return_value=connection),
    )

    with (
        pytest.raises(ValueError, match="bad input"),
        connection_module.database_transaction(config),
    ):
        raise ValueError("bad input")

    connection.commit.assert_not_called()
    connection.rollback.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_transaction_wraps_postgresql_error(
    monkeypatch: pytest.MonkeyPatch,
    config: DatabaseConfig,
) -> None:
    connection = MagicMock()
    monkeypatch.setattr(
        connection_module,
        "connect_database",
        MagicMock(return_value=connection),
    )

    with (
        pytest.raises(DatabaseOperationError, match="rolled back"),
        connection_module.database_transaction(config),
    ):
        raise psycopg.DatabaseError("query failed")

    connection.rollback.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_health_check_executes_select_one(
    monkeypatch: pytest.MonkeyPatch,
    config: DatabaseConfig,
) -> None:
    cursor = MagicMock()
    cursor.__enter__.return_value = cursor
    cursor.fetchone.return_value = (1,)
    connection = MagicMock()
    connection.cursor.return_value = cursor

    @contextmanager
    def fake_transaction(
        supplied_config: DatabaseConfig | None = None,
    ):
        assert supplied_config is config
        yield connection

    monkeypatch.setattr(
        connection_module,
        "database_transaction",
        fake_transaction,
    )

    assert connection_module.check_database_health(config)
    cursor.execute.assert_called_once_with("SELECT 1")

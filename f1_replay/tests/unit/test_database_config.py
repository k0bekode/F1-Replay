import pytest

from f1_replay.database.config import DatabaseConfig
from f1_replay.errors import DatabaseConfigurationError


def valid_environment() -> dict[str, str]:
    return {
        "F1_REPLAY_DB_NAME": "f1_replay_test",
        "F1_REPLAY_DB_USER": "test_user",
        "F1_REPLAY_DB_PASSWORD": "secret",
    }


def test_database_config_uses_safe_defaults() -> None:
    config = DatabaseConfig.from_environment(valid_environment())

    assert config.host == "localhost"
    assert config.port == 5432
    assert config.connect_timeout == 5
    assert config.sslmode == "prefer"
    assert config.application_name == "f1-replay"


def test_database_config_reads_explicit_values() -> None:
    environment = valid_environment() | {
        "F1_REPLAY_DB_HOST": "database.internal",
        "F1_REPLAY_DB_PORT": "5433",
        "F1_REPLAY_DB_CONNECT_TIMEOUT": "8",
        "F1_REPLAY_DB_SSLMODE": "require",
    }

    config = DatabaseConfig.from_environment(environment)

    assert config.host == "database.internal"
    assert config.port == 5433
    assert config.connect_timeout == 8
    assert config.sslmode == "require"


@pytest.mark.parametrize(
    "missing_name",
    [
        "F1_REPLAY_DB_NAME",
        "F1_REPLAY_DB_USER",
        "F1_REPLAY_DB_PASSWORD",
    ],
)
def test_database_config_requires_credentials(missing_name: str) -> None:
    environment = valid_environment()
    del environment[missing_name]

    with pytest.raises(DatabaseConfigurationError, match=missing_name):
        DatabaseConfig.from_environment(environment)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("F1_REPLAY_DB_PORT", "not-a-port"),
        ("F1_REPLAY_DB_PORT", "0"),
        ("F1_REPLAY_DB_PORT", "65536"),
        ("F1_REPLAY_DB_CONNECT_TIMEOUT", "0"),
    ],
)
def test_database_config_rejects_invalid_numbers(name: str, value: str) -> None:
    environment = valid_environment() | {name: value}

    with pytest.raises(DatabaseConfigurationError, match=name):
        DatabaseConfig.from_environment(environment)


def test_database_config_rejects_invalid_ssl_mode() -> None:
    environment = valid_environment() | {"F1_REPLAY_DB_SSLMODE": "unsafe"}

    with pytest.raises(DatabaseConfigurationError, match="SSLMODE"):
        DatabaseConfig.from_environment(environment)


def test_database_password_is_not_exposed_by_repr() -> None:
    config = DatabaseConfig.from_environment(valid_environment())

    assert "secret" not in repr(config)

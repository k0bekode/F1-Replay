"""Validated PostgreSQL connection configuration."""

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from f1_replay.errors import DatabaseConfigurationError


# 
# - __init__.py ("from f1_replay.database.config import DatabaseConfig")
# - connection.py ("from f1_replay.database.config import DatabaseConfig")
# - database_management.py ("from f1_replay.database.config import DatabaseConfig")
# - settings.py ("from f1_replay.database.config import DatabaseConfig")
# - setup.py ("from f1_replay.database.config import DatabaseConfig")


_VALID_SSL_MODES = {
    "disable",
    "allow",
    "prefer",
    "require",
    "verify-ca",
    "verify-full",
}


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    dbname: str
    user: str
    password: str = field(repr=False)
    connect_timeout: int = 5
    sslmode: str = "prefer"
    application_name: str = "f1-replay"

    @classmethod
    def from_environment(
        cls,
        environment: Mapping[str, str] | None = None,
    ) -> "DatabaseConfig":
        """Build validated settings from ``F1_REPLAY_DB_*`` variables."""
        values = os.environ if environment is None else environment
        host = values.get("F1_REPLAY_DB_HOST", "localhost").strip()
        dbname = _required(values, "F1_REPLAY_DB_NAME")
        user = _required(values, "F1_REPLAY_DB_USER")
        password = _required(values, "F1_REPLAY_DB_PASSWORD")
        port = _positive_integer(
            values.get("F1_REPLAY_DB_PORT", "5432"),
            "F1_REPLAY_DB_PORT",
            maximum=65535,
        )
        connect_timeout = _positive_integer(
            values.get("F1_REPLAY_DB_CONNECT_TIMEOUT", "5"),
            "F1_REPLAY_DB_CONNECT_TIMEOUT",
        )
        sslmode = values.get("F1_REPLAY_DB_SSLMODE", "prefer").strip().lower()

        if not host:
            raise DatabaseConfigurationError("F1_REPLAY_DB_HOST must not be empty")
        cls._validate_sslmode(sslmode, "F1_REPLAY_DB_SSLMODE")

        return cls(
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            connect_timeout=connect_timeout,
            sslmode=sslmode,
        )

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        environment: Mapping[str, str] | None = None,
    ) -> "DatabaseConfig":
        """Build settings from JSON, preferring an environment password."""
        target_path = Path(path)
        if not target_path.exists():
            raise DatabaseConfigurationError(f"Configuration file not found: {path}")

        try:
            with open(target_path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except json.JSONDecodeError as error:
            raise DatabaseConfigurationError(
                f"Invalid JSON format in {path}"
            ) from error
        except OSError as error:
            raise DatabaseConfigurationError(f"Failed to read file {path}") from error

        if not isinstance(data, dict):
            raise DatabaseConfigurationError("JSON root element must be an object")

        string_data = {str(k): str(v) for k, v in data.items() if v is not None}

        host = string_data.get("host", "localhost").strip()
        dbname = _required(string_data, "dbname")
        user = _required(string_data, "user")
        values = os.environ if environment is None else environment
        password = values.get("F1_REPLAY_DB_PASSWORD", "").strip()
        if not password:
            password = _required(string_data, "password")

        port = _positive_integer(
            string_data.get("port", "5432"),
            "port",
            maximum=65535,
        )
        connect_timeout = _positive_integer(
            string_data.get("connect_timeout", "5"),
            "connect_timeout",
        )
        sslmode = string_data.get("sslmode", "prefer").strip().lower()

        if not host:
            raise DatabaseConfigurationError("host must not be empty")
        cls._validate_sslmode(sslmode, "sslmode")

        return cls(
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            connect_timeout=connect_timeout,
            sslmode=sslmode,
        )

    @staticmethod
    def _validate_sslmode(sslmode: str, name: str) -> None:
        if sslmode not in _VALID_SSL_MODES:
            allowed = ", ".join(sorted(_VALID_SSL_MODES))
            raise DatabaseConfigurationError(f"{name} must be one of: {allowed}")

    def connection_parameters(self) -> dict[str, str | int]:
        """Return keyword arguments accepted by ``psycopg.connect``."""
        return {
            "host": self.host,
            "port": self.port,
            "dbname": self.dbname,
            "user": self.user,
            "password": self.password,
            "connect_timeout": self.connect_timeout,
            "sslmode": self.sslmode,
            "application_name": self.application_name,
        }


def _required(values: Mapping[str, str], name: str) -> str:
    value = values.get(name, "").strip()
    if not value:
        raise DatabaseConfigurationError(f"{name} is required")
    return value


def _positive_integer(
    value: str,
    name: str,
    *,
    maximum: int | None = None,
) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError) as error:
        raise DatabaseConfigurationError(f"{name} must be a whole number") from error
    if parsed < 1 or (maximum is not None and parsed > maximum):
        constraint = f"from 1 to {maximum}" if maximum is not None else "greater than 0"
        raise DatabaseConfigurationError(f"{name} must be {constraint}")
    return parsed

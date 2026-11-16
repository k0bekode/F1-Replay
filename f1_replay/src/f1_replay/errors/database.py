"""PostgreSQL configuration, connection, and transaction errors."""


# 
# - __init__.py ("from f1_replay.errors.database import (")
# - connection.py ("from f1_replay.errors.database import DatabaseCommitUnknownError")
# - database_first_replay_loader.py ("from f1_replay.errors.database import DatabaseCommitUnknownError")


class DatabaseError(RuntimeError):
    """Base error for database operations."""


class DatabaseConfigurationError(DatabaseError):
    """Raised when required connection settings are missing or invalid."""


class DatabaseConnectionError(DatabaseError):
    """Raised when PostgreSQL cannot be reached."""


class DatabaseOperationError(DatabaseError):
    """Raised when a PostgreSQL transaction fails."""


class DatabaseCommitUnknownError(DatabaseOperationError):
    """The connection failed while committing; server outcome needs reconciliation."""

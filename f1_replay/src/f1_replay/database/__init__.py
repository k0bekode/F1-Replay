"""Database connection, repositories, search, and aggregate queries."""

from f1_replay.database.config import DatabaseConfig
from f1_replay.database.connection import (
    check_database_health,
    connect_database,
    database_read_transaction,
    database_transaction,
)
from f1_replay.database.migration_runner import apply_migrations


# 
# - app.py ("from f1_replay.database import DatabaseConfig")
# - cli.py ("from f1_replay.database import DatabaseConfig, check_database_health, database_transaction")
# - database_first_replay_loader.py ("from f1_replay.database import DatabaseConfig, database_read_transaction, database_transaction")
# - history.py ("from f1_replay.database import DatabaseConfig, database_transaction")
# - random_race.py ("from f1_replay.database import DatabaseConfig, database_read_transaction")
# - recent_sessions.py ("from f1_replay.database import DatabaseConfig")
# - saved_race_catalog.py ("from f1_replay.database import DatabaseConfig, database_read_transaction")


__all__ = [
    "DatabaseConfig",
    "check_database_health",
    "connect_database",
    "database_read_transaction",
    "database_transaction",
    "apply_migrations",
]

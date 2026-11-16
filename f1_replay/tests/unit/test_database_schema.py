from unittest.mock import MagicMock, patch

from f1_replay.database.schema import create_schema


def test_create_schema_runs_versioned_migrations() -> None:
    connection = MagicMock()

    with patch("f1_replay.database.schema.apply_migrations") as migrate:
        create_schema(connection)

    migrate.assert_called_once_with(connection)

# Local database resources

`connection.json` supplies this project's PostgreSQL connection settings. Keep its password private if present. The `cache` folder contains provider/prepared replay caches. Runtime setup can create `logs`, `exports` and `backups` folders as needed.

The PostgreSQL server's live data directory is managed separately. Schema changes are defined by the six packaged SQL migrations in `f1_replay/src/f1_replay/database/migrations`. Historical backup and schema snapshots have moved to `D:\CS NEA\database`. Run the `doctor` command from the application README to check the current connection and migration state.

# Current components

Updated 28 September 2026. This describes the retained source, including its limitations. The cleanup reorganised files and documentation; it did not rewrite replay algorithms.

## Data flow

Event selection → session plan and request → loading controller → saved-session/provider loader → prepared weekend → replay controller → presentation frames → Pygame components.

Saving is optional and requires permission before commit. Progress messages, cancellation and operation identifiers coordinate the background worker with the active request. PostgreSQL work belongs at loading/history boundaries rather than in the drawing loop.

| Component | Responsibility | Detail to understand |
| --- | --- | --- |
| [models](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/models>) | Defines structured domain records, loaded-session contracts, playback state and presentation frames. | A type annotation describes an expected type; validation still needs executable checks. |
| [importers](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/importers>) | Retrieves schedules and session data, normalises provider records, reads handmade metadata and reuses saved sessions. | Database-first loading can combine saved and newly prepared sessions. |
| [replay](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/replay>) | Controls loading, cancellation, save permission, shared playback time, driver focus, event state and completion. | One controller builds consistent views for the chosen timestamp. |
| [replay/sectors](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/replay/sectors>) | Derives live sector progress and completed-sector information. | Missing timing and estimated crossings must remain distinguishable. |
| [replay/completion](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/replay/completion>) | Builds the final result records from loaded session information. | The displayed summary is derived from available observations. |
| [timing](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/timing>) | Looks up race timing, gaps, intervals, lifecycle events and historical driver numbers. | A time gap is not a distance measured on the screen. |
| [track](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/track>) | Generates and prepares geometry, including splines, vectors, boundaries and distance. | The control-point generator and provider reference-lap geometry are distinct paths. |
| [validation](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/validation>) | Checks race and track values and returns structured issues. | Persistence has additional validation in database/payload_contract.py. |
| [database](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/database>) | Manages configuration, transactions, migrations, persistence, queries, corrections and replay history. | Six SQL migrations are packaged with the application. Live storage uses PostgreSQL. |
| [errors](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/errors>) | Defines database connection, operation and unknown-commit errors. | An unknown commit result must not be reported as a confirmed rollback. |
| [export](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/export>) | Serialises generated track evidence as JSON. | Do not infer a general CSV importer or a full export suite from folder names. |
| [ui](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/ui>) | Coordinates Pygame screens, input, asset loading, settings and rendering. | Several UI modules include transforms, caching and state handling as well as appearance. |
| [tools](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/tools>) | Contains the registered timing-tower preview with deterministic demonstration data. | Retained because it is a declared package command and has relevant tests. |
| [services](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/services>) | Contains the partly implemented CatalogueService abstraction. | Online merging is incomplete; availability remains UNKNOWN and weekend listing returns an empty list. |
| [analysis](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/src/f1_replay/analysis>) | Currently a package placeholder. | Implemented timing and summary calculations live elsewhere; no prediction pipeline is claimed. |

## Known scope limits

The temporary ready screen remains imported. Their names do not make them safe to remove. The analysis package and catalogue scaffold should not be presented as completed features. There is no implemented AI prediction pipeline established by this review.

Prepared caches and worker result files use HMAC verification before pickle loading. This is an internal trust boundary, not permission to import arbitrary pickle files. File verification and loading are separate operations in the current implementation; the study guide explains that limitation.

## Review and learning

[The file index](<D:/CS NEA/code_understanding/FILE_INDEX.md>) covers each retained Python source/test file and SQL migration. [The core guides](<D:/CS NEA/code_understanding/README.md>) explain the algorithms, database relationships, security and likely teacher questions. [The cleanup report](<D:/CS NEA/CLEANUP_REPORT.md>) records verification results and remaining limits.

Keep tests alongside the implementation: they provide concrete normal, boundary and failure cases to discuss. A passing unit test is evidence for its tested behaviour, not a guarantee about every live dataset.

## Session loading boundaries (4 October 2026)

`importers/replay_session_loader.py` coordinates provider loading, progress and
error reporting. `replay_session_composer.py` normalises provider records and
merges position, telemetry, timing and event data into session models.
`replay_session_cache.py` owns FastF1 cache setup, cache identity, schema checks
and authenticated prepared-session reads/writes. The loader's public constructor
and `load` method are unchanged.

Explicit cache directories take precedence. Otherwise the provider loader uses
`APPDATA/F1Replay/cache/fastf1` on Windows (falling back to
`~/AppData/Roaming/F1Replay/cache/fastf1`), `~/Library/Caches/F1Replay/fastf1`
on macOS, and `$XDG_CACHE_HOME/F1Replay/fastf1` on other platforms (falling back
to `~/.cache/F1Replay/fastf1` when unset or relative). Custom session factories
continue to disable caching unless given an explicit directory.

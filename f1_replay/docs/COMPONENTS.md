# Current components

Updated 16 November 2026. This describes the current source, including its limitations.

## Data flow

Event selection → session plan and request → loading controller → saved-session/provider loader → prepared weekend → replay controller → presentation frames → Pygame components.

Saving is optional and requires permission before commit. Progress messages, cancellation and operation identifiers coordinate the background worker with the active request. PostgreSQL work belongs at loading/history boundaries rather than in the drawing loop.

| Component | Responsibility | Detail to understand |
| --- | --- | --- |
| [models](../src/f1_replay/models) | Defines structured domain records, loaded-session contracts, playback state and presentation frames. | A type annotation describes an expected type; validation still needs executable checks. |
| [importers](../src/f1_replay/importers) | Retrieves schedules and session data, normalises provider records, reads handmade metadata and reuses saved sessions. | Database-first loading can combine saved and newly prepared sessions. `fastf1_access.py` wraps FastF1 cache setup and F1 account sign-in (see below). |
| [replay](../src/f1_replay/replay) | Controls loading, cancellation, save permission, shared playback time, driver focus, event state and completion. | One controller builds consistent views for the chosen timestamp. |
| [replay/sectors](../src/f1_replay/replay/sectors) | Derives live sector progress and completed-sector information. | Missing timing and estimated crossings must remain distinguishable. |
| [replay/completion](../src/f1_replay/replay/completion) | Builds the final result records from loaded session information. | The displayed summary is derived from available observations. |
| [timing](../src/f1_replay/timing) | Looks up race timing, gaps, intervals, lifecycle events and historical driver numbers. | A time gap is not a distance measured on the screen. |
| [track](../src/f1_replay/track) | Generates and prepares geometry, including splines, vectors, boundaries and distance. | The control-point generator and provider reference-lap geometry are distinct paths. |
| [validation](../src/f1_replay/validation) | Checks race and track values and returns structured issues. | Persistence has additional validation in database/payload_contract.py. |
| [database](../src/f1_replay/database) | Manages configuration, transactions, migrations, persistence, queries, corrections and replay history. | Six SQL migrations are packaged with the application. Live storage uses PostgreSQL. |
| [errors](../src/f1_replay/errors) | Defines database connection, operation and unknown-commit errors. | An unknown commit result must not be reported as a confirmed rollback. |
| [export](../src/f1_replay/export) | Serialises generated track evidence as JSON. | Do not infer a general CSV importer or a full export suite from folder names. |
| [ui](../src/f1_replay/ui) | Coordinates Pygame screens, input, asset loading, settings and rendering. | Several UI modules include transforms, caching and state handling as well as appearance. |
| [tools](../src/f1_replay/tools) | Contains the registered timing-tower preview with deterministic demonstration data. | Retained because it is a declared package command and has relevant tests. |
| [services](../src/f1_replay/services) | Contains the partly implemented CatalogueService abstraction. | Online merging is incomplete; availability remains UNKNOWN and weekend listing returns an empty list. |
| [analysis](../src/f1_replay/analysis) | Currently an empty package placeholder. | Timing and summary calculations live in `timing` and `replay`; there is no prediction feature. |

## UI screens

| Screen | Purpose |
| --- | --- |
| `start_menu.py` | Landing screen with Recent, Random, Browse and Settings sections. |
| `settings.py` | General, Database, Account and About sections. The Account section shows the signed-in F1 account, plan and sign-in expiry, and offers browser sign-in and sign-out. |
| `race_replay.py`, `driver_view.py` | The replay: timing tower, track, controls and the Driver View with the 3D car. |
| `replay_loading.py`, `replay_save_popup.py`, `start_race_popup.py` | Loading progress and the save-to-database choice. |
| `database_management.py`, `database_popups/` | Database administration screens. |

Icons are monochrome PNGs in `assets/icons`, recoloured at runtime. They are rendered from the Ghostline icon set (a Lucide fork); the originals are kept in `assets/icons/_original_f1`.

## F1 account sign-in

FastF1 3.9 needs an F1 account token (F1 TV subscription) to download data. `importers/fastf1_access.py` provides:

- `configure_cache(directory)`: uses `Cache.configure` where available, else the older `enable_cache`.
- `auth_status()`: returns an `AuthStatus` (`SIGNED_IN`, `EXPIRED`, `SIGNED_OUT` or `UNSUPPORTED`) with the account name, plan and expiry read from FastF1's stored token.
- `sign_in_browser()` and `sign_out()`: sign in through the browser and clear the stored token. The application never sees the password. Sign-in opens the F1 page itself, waits at most five minutes and can be stopped with `cancel_sign_in()`. FastF1's own browser sign-in only prints the address and waits forever, which fails in the packaged app because it has no console. The local reply server also does not log requests, because a windowed app has no `stderr` to write to.
- `is_auth_error(error)`: lets loaders show "Sign in to your F1 account" instead of a raw error.

FastF1 stores the token at `%LOCALAPPDATA%astf11auth_token.json`. It lasts about four days; after that, sign in again from Settings, Account. Replays already saved in PostgreSQL still open without signing in.

## Known scope limits

The analysis package and catalogue scaffold should not be presented as completed features. There is no prediction feature and no "labs" section.

Prepared caches and worker result files use HMAC verification before pickle loading. This is an internal trust boundary, not permission to import arbitrary pickle files. File verification and loading are separate operations in the current implementation.

Keep tests alongside the implementation: they provide concrete normal, boundary and failure cases. A passing unit test is evidence for its tested behaviour, not a guarantee about every live dataset.

## Session loading boundaries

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

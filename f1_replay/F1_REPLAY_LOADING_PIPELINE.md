# F1 Replay Loading Pipeline

## Overview

The loading pipeline has two pathways:
1. **Database-first**: Try PostgreSQL cache, fall back to FastF1, then persist
2. **Direct FastF1**: Load directly from FastF1 (no cache)

Both produce `LoadedWeekendReplay` objects consumed by `ReplayPageController`.

---

## Pathway A: Database-First Loader

### `DatabaseFirstReplayLoader.load()` (`src/f1_replay/importers/database_first_replay_loader.py`)

```python
def load(self, request, progress=None, *, commit_gate=None):
```

### Step-by-Step

1. **Check PostgreSQL cache** (lines 46-64)
   - Opens read transaction, creates `ReplayRepository`
   - For each user decision, calls `repository.load_session(plan, decision.key)`
   - If session found and valid (contract version match), returns cached `LoadedReplaySession`
   - On DB error: `database_available = False`, continue with FastF1

2. **Determine which sessions need FastF1 loading** (lines 66-100)
   - For each decision, find the matching `scheduled` session from the plan
   - If cached session exists → use it
   - If `plan.saved_only` or `decision.source == "local"` → raise error (no FastF1 allowed)
   - Otherwise → load from FastF1 fallback: `self._fallback.load(single_plan, progress)`
   - Validate contract: `LoadedWeekendReplay(single_plan, loaded.sessions)`
   - If `decision.save_intent` and DB available → persist to PostgreSQL

3. **Final assembly** (lines 102-108)
   - Check if save was requested but DB unavailable
   - Report final progress stage
   - Return `LoadedWeekendReplay(plan, tuple(sessions), tuple(warnings))`

### Key Logic

- **`plan.refresh_requested or decision.source == "online"`**: Bypass cache, always go online
- **`plan.saved_only`**: Only use cached data, no FastF1
- **Save flow**: Begin attempt → `ReplayRepository.save_weekend()` → `mark_saved()` → commit gate authorise/completed
- **Artifact signing**: `write_result()` pickles the replay, computes HMAC signature, writes to `result.bin`

---

## Pathway B: FastF1 Direct Load

### `FastF1ReplaySessionLoader.load()` (`src/f1_replay/importers/replay_session_loader.py`)

```python
def load(self, plan, progress=None)
```

### Step-by-Step

1. **Check cache first** (lines 60-76)
   - `self._cache.enable()` - configures the FastF1 cache directory (`fastf1_access.configure_cache`)
   - `cached = self._cache.load(plan)` - loads prepared pickle if exists
   - If cached found and compatible → return early after progress stages

2. **Load raw sessions from FastF1** (lines 77-93)
   - For each scheduled session in plan: `self._session_factory(season, round, identifier)`
   - `raw_session.load(laps=True, telemetry=True, weather=True, messages=True)`
   - Wrapped in try/error handling

3. **Compose sessions** (lines 113-136)
   - `self._composer.compose(event_name, scheduled, raw_session)` for each session
   - `ReplaySessionComposer` combines: position data, car data, laps, results, weather, messages, track status
   - Creates `LoadedReplaySession` with drivers, timing, lap completions, pit visits, tyre status

4. **Processing & caching** (lines 138-145)
   - Check `any(session.sample_count for session in prepared)` - must have position data
   - `loaded = LoadedWeekendReplay(plan, prepared)`
   - `self._cache.save(loaded)` - persist to user cache as signed pickle

### `ReplaySessionComposer.compose()` - The Core Transformation

This is the heart of the loading pipeline, converting FastF1 DataFrame objects into replay-native formats:

#### Input FastF1 Data
- `raw_session.replay_timing_data` (optional, pre-fetched)
- `raw_session.laps` - Lap DataFrame
- `raw_session.telemetry` - Per-driver telemetry DataFrames
- `raw_session.weather_data` - Weather DataFrame
- `raw_session.race_control_messages` - Race control messages
- `raw_session.track_status` - Track status DataFrame
- `raw_session.session_status` - Session status DataFrame
- `raw_session.results` - Final results

#### Output `LoadedReplaySession`

Key transformations:

**Driver Discovery** (lines 81-93):
- Extract driver identities from results metadata
- Build `source_keys` mapping driver codes to their data sources
- Handle DNS (did not start) drivers

**Per-Driver Processing** (lines 95-157):
```python
for code in sorted(source_keys):
    keys = source_keys[code]           # which FastF1 key(s) belong to this driver
    position_rows = _normalise_timed_rows(...)  # position telemetry
    car_rows = _normalise_timed_rows(...)         # car telemetry (speed, RPM, gear, DRS, brake)
    samples = _combine_driver_rows(code, position_rows, car_rows, lap_rows, session_origin)
    # Creates DriverReplaySeries with samples, timing, lap data, pit status, tyre data
```

**`_combine_driver_rows()`** (lines 270-331) - The critical sample merging:
- Iterates through base rows (position data, fallback from downsampled car data)
- Advances car and position indices as timestamp progresses
- Extracts car data: Speed, RPM, nGear, Throttle, Brake, DRS
- Extracts position data: X, Y coordinates
- Extracts lap info: current lap number, race position
- Creates `DriverReplaySample` with all fields
- Handles position estimation via circuit geometry when X/Y are missing

**Lap Records** (lines 168-179):
- Collects all finishers' lap completions
- If race finished, extends duration to include all finishers

**Timing Integration** (lines 189-213):
- `prepare_driver_timing()` from `race_timing.py` processes timing data
- Produces: timing_updates, lap_completions, status_events, pit_visits, tyre_updates
- Handles DNF finishes, retired cars, classified results

**Circuit Geometry** (lines 238-241):
- `load_circuit_geometry(raw_session)` - extracts track layout from FastF1

**Grid Initialisation** (line 241):
- `initialise_grid(tuple(drivers), circuit_geometry)` - positions cars on starting grid
- Uses grid positions, pit lane start logic, estimated baseline positions

**Available Data** (lines 216-228):
- Tracks what data types are available: position, telemetry, weather, messages, track_status, session_status

---

## Caching Strategy

### Two-Level Cache

1. **FastF1 Disk Cache** (`ReplaySessionCache`)
   - Directory: `%APPDATA%\F1Replay\cache\fastf1\` (Windows)
   - Configured via `fastf1.Cache.configure(cache_dir=path)` (older `enable_cache` is used only if `configure` is missing)
   - Stores raw FastF1 session data
   - Checked via `cache.load(plan)` → returns prepared pickle or None

2. **Prepared Pickle Cache** (within FastF1 cache)
   - File: `prepared/{sha256_digest}.pickle`
   - Identity string includes: version, sample interval, season, round, event name, scope
   - Signed with HMAC for authentication
   - `ReplaySessionCache.load()` validates compatibility and signature
   - `ReplaySessionCache.save()` writes new prepared pickle

3. **PostgreSQL Persistent Cache**
   - Full replay data stored relationaly
   - Transactional saves with advisory locks
   - Fingerprint validation per session
   - Contract version tracking for schema evolution

### Cache Compatibility Checks (`is_compatible()`)

Rejects pickles created before current schema:
- Check `LoadedWeekendReplay` has expected fields
- Verify session count matches plan
- Verify session types and numbers match
- Check driver, record models have expected fields
- Validate timing updates, status events, pit visits, lap completions, tyre updates

---

## Progress Reporting

Both loaders use `ReplayLoadProgress` / `ReplayLoadStage` / `ReplayLoadStageState`:

Stages (ordered):
1. `FINDING` - checking availability/catalog
2. `LOADING` - fetching raw FastF1 data
3. `WRAP_COMPOSITION` - assembling session data
4. `PROCESSING` - finalizing and validating
5. `COMPLETE` - ready for UI

Progress updates sent via queue:
- `("progress", operation_id, update)` → `ReplayLoadController._apply_progress()`
- `("ready", operation_id, signature)` → artifact signature crosses queue
- `("failure", operation_id, message)` → load failed
- `("commit_request")`, `("commit_finished")` → database saving

---

## Error Handling

- **`ReplayLoadError`**: User-facing error, typically "replay could not be prepared"
- **`DatabaseConnectionError` / `DatabaseOperationError`**: PostgreSQL issues
- **FastF1 networking errors**: Handled with graceful degradation
- **F1 sign-in missing or expired**: `is_auth_error` detects it; the loader raises "Sign in to your F1 account to download replay data.", the race catalogue shows a sign-in hint, and detailed timing falls back to recorded lap checkpoints. Sign in from Settings, Account.
- **Contract version mismatches**: "Saved replay data is incompatible or damaged"
- **Sample count zero**: "Position data for this session is unavailable"

The pipeline is designed for robustness: database cache hits are prioritized, FastF1 fallback is graceful, and every step has validation and progress reporting.
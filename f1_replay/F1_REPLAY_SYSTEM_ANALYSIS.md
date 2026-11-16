# F1 Replay System Analysis

## Overview
The F1 Replay system is a Python application that prepares and displays controllable replays of Formula 1 sessions with timing, driver information, and circuit geometry. It uses FastF1 (signed in with an F1 TV account) for data ingestion and PostgreSQL for caching and saved replays.

## Architecture

### 1. Data Flow

```
FastF1 Session Data
        ↓
FastF1ReplaySessionLoader → ReplaySessionComposer → LoadedWeekendReplay
        ↓                                          ↓
DatabaseFirstReplayLoader (cache-aside) → PostgreSQL Cache ← Saved replays
        ↓                                          ↓
User UI (Pygame) ← ReplayPageController ← ReplayState
```

### 2. Key Components

#### a) **Loading System** (`src/f1_replay/importers/`)
- **`FastF1ReplaySessionLoader`**: Loads sessions directly from FastF1, handling telemetry, laps, weather, and track status
- **`ReplaySessionComposer`**: Converts FastF1 records into internal replay format, composing driver series with samples, timing updates, lap completions, pit visits, tyre status, etc.
- **`ReplaySessionCache`**: Manages authenticated prepared-session persistence in user's cache directory (pickle files with HMAC signatures)
- **`DatabaseFirstReplayLoader`**: Cache-aside loader - tries PostgreSQL first, falls back to FastF1, then persists to DB

#### b) **Database Layer** (`src/f1_replay/database/`)
- **`ReplayRepository`**: High-level API for saving/loading complete replay weekends
- **Schema** (`schema.py`): Creates/upgrades PostgreSQL tables
- **Key tables**:
  - `replay_session` - session metadata (complete flag, contract version, fingerprints)
  - `race_weekend` - event info (season, round, event name)
  - `circuit` - circuit key/name/country bounding box
  - `circuit_layout` - geometry layout (track width, rotation, control points)
  - `session_entry` - driver assignments per session (grid position, team, did_not_start)
  - `telemetry_sample` - X,Y coordinates, speed, RPM, gear, throttle, brake, DRS, lap number, position
  - `timing_update` - position, gap to leader, interval to ahead, completed laps
  - `lap_completion` - lap numbers, times, fastest sector flags
  - `tyre_update` - compound changes with timestamps
  - `pit_visit` - entry/exit timestamps and laps
  - `driver_status_event` - retired/stopped/DNS status events

#### c) **Playback Control** (`src/f1_replay/replay/`)
- **`ReplayPageController`**: Core playback state manager
  - `ReplayState` dataclass: `current_timestamp`, `current_speed`, `is_playing`, `selected_driver_id`, `current_lap_number`
  - Controls: play/pause, seek_relative, set_speed (0.5x, 1x, 2x, 4x), select_driver
  - Manages session transitions, auto-focus, position changes
- **`ReplayLoadController`**: Non-blocking loader with progress reporting
  - Supports process isolation for FastF1 loading
  - Commit gate for database saving
  - Signs handoff artifacts with HMAC-SHA256

#### d) **Driver View** (`src/f1_replay/replay/driver_view_adapter.py`)
- **`build_driver_view_frame()`**: Constructs `DriverViewFrame` with:
  - Telemetry: throttle, brake, speed, RPM, gear, DRS
  - Tyre state: compound, age, stint number, wheel images
  - Session state: race name, circuit, current/lap/best times, flags
  - Context: pit status, lifecycle, rival gaps
  - Qualifying sectors and attempts
  - Trend points (speed/throttle/brake graphs)

#### e) **Timing Tower View** (`src/f1_replay/replay/page_controller.py`)
- **`frame()`**: Constructs `RaceReplayPageFrame` with:
  - Timing tower rows: positions, intervals, tyre text, status badges, sector timing
  - Selected driver frame: position, name, team, number, lap data, speed, tyre compound
  - Session information: weather, best lap, sector records
  - Track viewport: circuit geometry with car markers and pit lane info
  - Controls: timestamp, duration, playback speed, playing state

## Data Formats

### `LoadedWeekendReplay`
- Plan (season, round, event_name, scope, sessions)
- Sessions tuple of `LoadedReplaySession`

### `LoadedReplaySession`
- scheduled_session (ReplaySession with scheduled_start)
- event_name, duration_seconds, lap_count
- drivers (tuple of `DriverReplaySeries`)
- available_data (position/telemetry/weather etc.)
- circuit_name, country_name
- circuit_geometry (CircuitGeometry with source points, track width, rotation)
- weather_samples, race_control_events, track_status_events, session_status_events
- circuit_unavailable_reason, timing_warnings, session_origin_seconds

### `DriverReplaySeries`
- driver_code, driver_name, team_name, team_colour
- samples (tuple of `DriverReplaySample`) - position over time
- grid_position, driver_number
- timing_updates, lap_completions, pit_visits, status_events
- tyre_updates, pit_lane_start, did_not_start

### `DriverReplaySample`
- timestamp, x_coordinate, y_coordinate, speed_kmh, rpm, gear, throttle_percent, brake_applied, drs, lap_number, race_position, position_estimated

## Playback Features

1. **Timeline Playback**: Seeking, playing/pausing, speed multipliers (0.5x, 1x, 2x, 4x)
2. **Driver Selection**: Manual selection with auto-focus fallback
3. **Position Tracking**: Timing tower with gaps, position changes
4. **Lap Analysis**: Lap completions, sector times, fastest laps
5. **Pit Stop Analysis**: Pit visit tracking with personal/best session timing
6. **Race Control**: Flags (red, chequered), safety car, track status
7. **Weather**: Air/track temperature, humidity, wind
8. **Circuit Geometry**: Track layout with source points, corners, edges

## Data Persistence

### PostgreSQL Caching
- Replays are saved atomically with transaction locks
- Circuit geometry is normalized and stored per layout hash
- Session data includes full telemetry timeline
- Fingerprint validation ensures data integrity
- Contract versioning for schema evolution

### File Caching
- Prepared pickle files in user cache directory
- HMAC-signed for authentication
- Versioned format identifier ("prepared-v17-authenticated-session-identity")

## Session Types Supported
- **RACE**: Grand Prix main race
- **QUALIFYING**: Single-lap qualifying (with Q1/Q2/Q3 phases)
- **SPRINT**: Sprint races (2026+ season)

## F1 account

FastF1 3.9 needs an F1 account token. `importers/fastf1_access.py` reads its status and starts or clears sign-in; Settings, Account shows the result. The token lasts about four days. Loaders turn authentication failures into a "Sign in to your F1 account" message.

## Key Design Decisions

1. **Process isolation** for FastF1 loading to prevent UI blocking
2. **Authenticated caching** with HMAC signatures to prevent tampering
3. **Circuit geometry normalization** for consistent track representation
4. **Rolling visualisation** - cars animate based on elapsed time, not RPM simulation
5. **Session origin** - timing anchored to first racing lap, not session start
6. **Estimated positions** - when telemetry gaps exist, cars are placed along circuit geometry
# Export Capabilities Summary

> Current implementation: **`f1r.v2`**, read and written by the [`f1r` package](packages/f1r/README.md)
> (`import f1r; f1r.load(path)`); the manifest schema is in `schemas/f1r.schema.json`.
> `export_f1r` writes a ZIP package with every session, all telemetry channels,
> timing records, events, weather, circuit geometry, provenance and a SHA-256 for
> every part. `import_f1r` reads v2 and still reads legacy `f1r.v1` JSON;
> `convert_v1_to_v2` converts a v1 file. The v1 JSON layout below is kept for
> reference only.

The F1 replay system supports exporting data out of the application in two formats:

## **.f1r Format** - Custom replay export

**Export function**: `f1_replay.export.export_f1r(session, path)`

**Output**: JSON file with `.f1r` extension containing:

```json
{
  "format_version": "f1r.v1",
  "race_metadata": {
    "race_id": "2024_1_race",
    "race_name": "Bahrain Grand Prix", 
    "season": 2024,
    "round_number": 1,
    "session_type": "race",
    "scheduled_start": "2024-03-02T15:00:00+00:00",
    "duration_seconds": 7800.0,
    "lap_count": 57
  },
  "circuit": {
    "circuit_id": "bahrain",
    "circuit_name": "Bahrain International Circuit",
    "country": "Bahrain",
    "min_x": -5000.0, "max_x": 5000.0,
    "min_y": -5000.0, "max_y": 5000.0,
    "default_track_width": 12.0
  },
  "drivers": [
    {
      "driver_id": "VER",
      "driver_code": "VER",
      "driver_name": "Max Verstappen",
      "team": "Red Bull",
      "team_colour": "#RBBLUE",
      "driver_number": 1,
      "grid_position": 1
    }
  ],
  "samples": [
    {
      "sample_id": "VER_0",
      "race_entry_id": "entry_VER",
      "driver_id": "VER",
      "driver_code": "VER",
      "lap_number": 1,
      "replay_timestamp": 0.0,
      "x_coordinate": 0.0,
      "y_coordinate": 0.0,
      "speed_kmh": 0.0,
      "race_position": 1,
      "lap_time": null,
      "sector_time": null
    }
  ]
}
```

**Key features**:
- Round-trip compatible: `import_f1r()` can reload the data into `LoadedWeekendReplay`
- Human-readable JSON format
- Contains telemetry samples (position, speed, lap, position per timestamp)
- Includes circuit bounding box and driver metadata

**Usage**:
```python
from f1_replay.export import export_f1r

# Export session to .f1r file
export_f1r(loaded_weekend_replay, "replay.f1r")

# Import back later
from f1_replay.importers import import_f1r
replay = import_f1r("replay.f1r")  # Loads into LoadedWeekendReplay
```

## **JSON Track Evidence** - Generated track models

**Export function**: `f1_replay.export.export_generated_track_json(samples, path)`

**Output**: JSON file with `f1_replay.generated_track.v1` format containing `GeneratedTrackSample` records.

**Usage**:
```python
from f1_replay.export import export_generated_track_json

export_generated_track_json(track_samples, "track_evidence.json")
```

## **Data Model** - `ReplaySample` (core unit)

The fundamental export unit is `ReplaySample` dataclass:
- `sample_id`, `race_entry_id`, `driver_id`, `driver_code`
- `lap_number`, `replay_timestamp` (seconds)
- `x_coordinate`, `y_coordinate`
- `speed_kmh`, `race_position`
- `lap_time`, `sector_time` (optional)

**Objectives covered**: 1.1.1-1.1.3, 1.2.1-1.2.7, 3.4, 4.1.1-4.1.2, 4.4.3-4.4.8, 6.1.5, 8.1.5, 8.3.4

## Export Workflow

1. Load replay via `DatabaseFirstReplayLoader` or `FastF1ReplaySessionLoader`
2. Access `loaded_replay.sessions[0].drivers` and `.samples`
3. Call `export_f1r(replay, "path.f1r")` to export
4. Share/Store the `.f1r` JSON file
5. Re-import with `import_f1r("path.f1r")` when needed

# f1r

Read and write **F1 Replay (`.f1r`)** files in Python.

An `.f1r` file holds a whole Formula 1 session or weekend, ready to replay:
every car's position, speed, gear, throttle, brake and DRS over time, lap and
pit records, race control messages, weather, and the generated track. It is a
ZIP of NumPy arrays plus a JSON manifest, with a SHA-256 check for every part.
A full race weekend is about 4 MB.

The files are made by the [F1 Replay](https://github.com/k0bekode/F1-Replay) desktop app.
This package lets you use them anywhere, and needs only NumPy.

## Install

```
pip install f1r
pip install f1r[pandas]     # if you want DataFrames
```

Until it is on PyPI, install it from a clone of F1 Replay:

```
pip install -e f1_replay/packages/f1r
```

## Quick start

```python
import f1r

replay = f1r.load("australia-2026.f1r")
print(replay)                      # <Replay 2026 R1 Australian Grand Prix: qualifying, race>

race = replay["race"]              # or replay["s1"], or replay[1]
ver = race["VER"]                  # driver codes are not case sensitive
print(ver.name, ver.team)

ver.speed_kmh                      # NumPy array; missing samples are masked, never 0
ver.speed_kmh.max()                # top speed
ver.laps                           # list of completed laps

df = race.to_pandas()              # every driver, one row per sample
race.weather["air_temperature_c"]
race.race_control                  # flags, safety cars, penalties

f1r.save(replay, "copy.f1r")
```

## Command line

```
f1r info australia-2026.f1r        # event, sessions and drivers
f1r verify australia-2026.f1r      # check every part of the file
```

## Driver channels

| Channel | Unit | Can be missing |
|---|---|---|
| `timestamp` | seconds from session start | no |
| `x_coordinate`, `y_coordinate` | track units | yes |
| `speed_kmh` | km/h | yes |
| `rpm` | rpm | yes |
| `gear` | | yes |
| `throttle_percent` | % | yes |
| `brake_applied` | 0 / 1 | yes |
| `drs` | | yes |
| `lap_number` | | yes |
| `race_position` | | yes |
| `last_lap_time_seconds` | seconds | yes |
| `position_estimated` | 0 / 1 | no |

Session weather: `air_temperature_c`, `track_temperature_c`, `humidity_percent`,
`wind_speed_kmh`.

## Lower-level API

`f1r.open(path)` reads members on demand without loading the whole file, and
`f1r.read_document` / `f1r.write_document` work with the raw document classes.
See `help(f1r)`.

## Data and licence

Race data in `.f1r` files made by F1 Replay comes from
[FastF1](https://github.com/theOehrly/Fast-F1) and is for personal,
non-commercial use. F1 Replay and this package are fan-made and are not
affiliated with Formula 1. Code licensed under Apache-2.0.

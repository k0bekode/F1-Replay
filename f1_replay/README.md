# Running F1 Replay

F1 Replay prepares recorded Formula 1 sessions and displays a controllable replay with timing, driver information and circuit geometry. It can reuse sessions saved in PostgreSQL. Updated 4 December 2026. The current build is vb1.0.3 Hamilton.

## Run the existing installation

Open PowerShell and run:

```powershell
Set-Location 'D:\Users\Kobbie\Documents\Education\Computer Science NEA\f1_replay'
$env:PYTHONPATH = (Join-Path (Get-Location) 'src') + ';' + (Join-Path (Get-Location) 'packages\f1r\src')
& '.\.venv\Scripts\python.exe' -m f1_replay
```

In the application's database settings, keep the project folder set to the folder that contains `f1_replay`, `assets`, `data` and `database`.

## Sign in to F1 (needed to download new races)

FastF1 3.9 needs an F1 account with an F1 TV subscription. In the app open Settings, then Account, and choose Sign in. A browser opens and you log in on F1's own page; the app never sees your password. Settings shows the account name, plan and when the sign-in expires. It lasts about four days, then you sign in again. Races already saved in PostgreSQL open without signing in.

## Interactive cars in Driver View

For 2026 replays, Audi, Cadillac, Ferrari, McLaren, Mercedes and Red Bull use
the supplied GLB cars in `../assets/cars/2026`. Drag inside the centre car panel
to orbit, scroll there to zoom, and right-click there to restore the camera.
Other seasons and teams retain the existing artwork/unavailable state.

Tyres, sidewalls, wheel hubs and brake discs rotate around four pivots derived
from the supplied tyre geometry. The body and suspension remain still. Rotation
uses speed and elapsed replay time (including playback-rate changes), freezes
while paused/stopped or when speed is missing, and resets on driver changes and
large/backward seeks. This is a rolling visualisation, not measured wheel RPM or
a tyre-slip simulation. Dragging the camera while paused does not advance it.

The first view of a car loads asynchronously; the replay controls remain active.
One background worker owns an off-screen OpenGL 3.3 context and keeps one model
on the GPU. Switching teams replaces that model. Stationary views reuse the last
image; rapid camera requests are coalesced. ModernGL and trimesh are installed
by the normal project requirements. If loading or graphics initialization fails,
the panel reports `3D view unavailable` and writes the details to the application log.

These are team model presentations: the supplied livery numbers and tyre markings
are baked into the assets, not dynamically changed to match replay telemetry.
Lighting uses base-colour textures and directional shading, rather than a full
physically based material pipeline. Original GLBs remain unmodified.

## Check PostgreSQL

```powershell
Get-Service -Name 'postgresql-x64-18'
& '.\.venv\Scripts\python.exe' -m f1_replay.database.cli doctor --project-folder '..'
```

If the service is stopped, start it from a PowerShell session with the required Windows permissions:

```powershell
Start-Service -Name 'postgresql-x64-18'
```

The application reads the selected project's `database\connection.json`; configuration also supports environment variables. `.env.example` lists the variable names but is not automatically loaded. Opening pgAdmin is optional: it is a database administration client, not the PostgreSQL server.

For an existing configured database that needs schema updates, the command is:

```powershell
& '.\.venv\Scripts\python.exe' -m f1_replay.database.cli migrate --project-folder '..'
```

Use `doctor` first. `bootstrap` is a separate initial setup operation and is not needed every time the replay starts.

## Search saved races and see statistics

`search` finds saved races. Every filter given must match, and at least one is needed:

```powershell
& '.\.venv\Scripts\python.exe' -m f1_replay.database.cli search --project-folder '..' --driver HAM --event-type SafetyCar
& '.\.venv\Scripts\python.exe' -m f1_replay.database.cli search --project-folder '..' --circuit Monza --min-temp 20 --max-temp 30
```

The filters are `--driver` (code or name), `--circuit` (circuit or country), `--race-name`, `--min-temp` / `--max-temp` (air temperature in °C) and `--event-type` (race control category or flag). Only fully saved sessions are searched.

`stats` summarises one weekend: average speed per driver, race control events per session, and with `--driver`, top speed on each lap:

```powershell
& '.\.venv\Scripts\python.exe' -m f1_replay.database.cli stats --project-folder '..' --season 2024 --round 1 --driver HAM
```

## Use `.f1r` files in Python

The `f1r` package in `packages/f1r` reads and writes exported replay files and needs only NumPy. `import f1r`, then `f1r.load("race.f1r")`; see [its README](packages/f1r/README.md). It has its own tests:

```powershell
& '.\.venv\Scripts\python.exe' -m pytest packages/f1r -q
```

## Run the tests

```powershell
& '.\.venv\Scripts\python.exe' -m pytest -q
```

The suite has 913 tests; 912 run and the real PostgreSQL integration test is skipped unless explicitly enabled for a disposable test database (`F1_REPLAY_TEST_DATABASE=1`). A full run takes around five minutes. The ordinary test command does not prove a live provider download works, because it does not use your F1 sign-in.

## Install on another machine

Use Python 3.12 or newer, create a new environment in this folder and install the project, the test runner and the linter:

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -e .\packages\f1r -e ".[dev]"
```

The `assets` and `data` folders sit next to this one and are included in the repository, so a clone already has the layout the app expects: `assets`, `data`, `database`, `f1_replay`. Configure PostgreSQL for that machine if saved replay features are required. Do not copy a local password-containing configuration into a shared submission.

## Build a desktop executable

PyInstaller must run on the operating system that is receiving the executable. It
cannot produce a Windows build from macOS or a macOS build from Linux.

On Windows, macOS or Linux, run:

```powershell
cd f1_replay
python -m pip install -e ./packages/f1r -e ".[packaging]"
python -m PyInstaller f1_replay.spec --noconfirm --clean
```

The build is written to `f1_replay/dist/F1 Replay`:

- Windows: zip the `F1 Replay` folder (it contains `F1-Replay.exe`) and distribute the zip.
- macOS: PyInstaller creates `F1-Replay.app`; zip the app for distribution.
- Linux: distribute `dist/F1 Replay` as a tar/zip folder.

The GitHub Actions workflow in `.github/workflows/build-executables.yml` builds
all three native packages on their corresponding runners. Run it by hand with
**Actions > Build executables > Run workflow** to get test builds (kept as
workflow artifacts, nothing published), or push a version tag to build a draft
release (below).

## Versions and releases

The version number lives in one place, `__version__` in
`src/f1_replay/__init__.py`; `pyproject.toml`, the main menu and Settings read
it from there. Releases are built by pushing a tag: `v1.1.0` for a stable
release, `vb1.1.0` for the first beta of 1.1.0 and `vb1.1.0.2` for the second. The
workflow saves each one as a draft to check before publishing. Old versions are
kept on `vb/X.Y.Z` branches; `main` holds the newest. The rules for what counts as a patch, minor or
major version, and for the beta, current and LTS channels, are in
[RELEASING.md](../RELEASING.md). To contribute a change, see
[CONTRIBUTING.md](../CONTRIBUTING.md).

## Documentation

- [Acknowledgements](ACKNOWLEDGEMENTS.md): sources, licences and assistance.
- [Release notes](docs/releases/) for each beta, and the [changelog](../CHANGELOG.md).
- [`f1r` package](packages/f1r/README.md): reading `.f1r` files in your own code.
- [System analysis](F1_REPLAY_SYSTEM_ANALYSIS.md), [loading pipeline](F1_REPLAY_LOADING_PIPELINE.md) and [export capabilities](F1_REPLAY_EXPORT_CAPABILITIES.md): how the data flows.
- [Tests](tests/README.md): how to run and filter the tests.

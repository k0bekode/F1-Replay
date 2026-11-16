# Running F1 Replay

F1 Replay prepares recorded Formula 1 sessions and displays a controllable replay with timing, driver information and circuit geometry. It can reuse sessions saved in PostgreSQL. This is the current application overview, checked against the source on 28 September 2026.

## Run the existing installation

Open PowerShell and run:

```powershell
Set-Location 'D:\Users\Kobbie\Documents\Education\Computer Science NEA\f1_replay'
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
& '.\.venv\Scripts\python.exe' -m f1_replay
```

In the application's database settings, keep the project folder set to `D:\Users\Kobbie\Documents\Education\Computer Science NEA`. The archive at `D:\CS NEA` is not the runtime project folder.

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

## Run the tests

```powershell
& '.\.venv\Scripts\python.exe' -m pytest -q
```

The real PostgreSQL integration test is skipped unless explicitly enabled for a disposable test database. The ordinary test command does not prove a complete live provider download has succeeded.

## Install on another machine

Use Python 3.12 or newer, create a new environment in this folder and install the project and test runner:

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -e . pytest
```

Supply the sibling `assets` and `data` folders as well as the source. Configure PostgreSQL for that machine if saved replay features are required. Do not copy a local password-containing configuration into a shared submission.

## Documentation

See [components](docs/COMPONENTS.md) for the current module responsibilities and known incomplete areas, and [acknowledgements](docs/ACKNOWLEDGEMENTS.md) for preserved provenance. The detailed study guide is outside this review folder at `D:\CS NEA\code_understanding\README.md`.

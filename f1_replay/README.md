# Running F1 Replay

F1 Replay prepares recorded Formula 1 sessions and displays a controllable replay with timing, driver information and circuit geometry. It can reuse sessions saved in PostgreSQL. Updated 16 November 2026.

## Run the existing installation

Open PowerShell and run:

```powershell
Set-Location 'D:\Users\Kobbie\Documents\Education\Computer Science NEA\f1_replay'
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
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

## Run the tests

```powershell
& '.\.venv\Scripts\python.exe' -m pytest -q
```

The suite has 830 tests. The real PostgreSQL integration test is skipped unless explicitly enabled for a disposable test database. A full run takes around four minutes. The ordinary test command does not prove a live provider download works, because it does not use your F1 sign-in.

## Install on another machine

Use Python 3.12 or newer, create a new environment in this folder and install the project and test runner:

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -e ".[dev]"
```

The `assets` and `data` folders sit next to this one and are not stored in the Git repository (they are large). Copy them beside `f1_replay`, giving this layout: `assets`, `data`, `database`, `f1_replay`. Configure PostgreSQL for that machine if saved replay features are required. Do not copy a local password-containing configuration into a shared submission.

## Build a desktop executable

PyInstaller must run on the operating system that is receiving the executable. It
cannot produce a Windows build from macOS or a macOS build from Linux.

On Windows, macOS or Linux, run:

```powershell
cd f1_replay
python -m pip install -e ".[packaging]"
python -m PyInstaller f1_replay.spec --noconfirm --clean
```

The build is written to `f1_replay/dist/F1-Replay`:

- Windows: zip the `F1-Replay` folder and distribute the zip.
- macOS: PyInstaller creates `F1-Replay.app`; zip the app for distribution.
- Linux: distribute `dist/F1-Replay` as a tar/zip folder.

The GitHub Actions workflow in `.github/workflows/build-executables.yml` builds
all three native packages on their corresponding runners. Run it by hand with
**Actions > Build executables > Run workflow** to get test builds (kept as
workflow artifacts, nothing published), or push a version tag to publish a
release (below).

## Versions and releases

The version number lives in one place, `__version__` in
`src/f1_replay/__init__.py`. `pyproject.toml`, the main menu and Settings all
read it from there. Versions follow semantic versioning (`MAJOR.MINOR.PATCH`):
MAJOR for changes that break saved data or remove features, MINOR for new
features, PATCH for bug fixes only.

There are three release channels:

| Channel | Example tag | Where it comes from | GitHub shows it as |
|---|---|---|---|
| Beta | `v1.1.0-beta.1` | `main`, while a new version is being tested | Pre-release |
| Current | `v1.1.0` | `main`, once the beta is stable | Latest |
| LTS | `v1.0.1` | a `release/1.0` branch that only receives bug fixes | Release |

To publish a release:

1. Set `__version__` to the new version, for example `"1.1.0-beta.1"`.
2. Add a `## [1.1.0-beta.1] - YYYY-MM-DD` section to `CHANGELOG.md`.
3. Commit, then tag and push from the repository root:

   ```powershell
   git tag v1.1.0-beta.1
   git push origin main v1.1.0-beta.1
   ```

The workflow checks that the tag matches `__version__`, builds Windows, macOS
and Linux, and publishes a GitHub release with the zips attached and the
changelog section as its notes. Any tag containing a hyphen is a pre-release.

For an LTS line, branch from its last release (`git switch -c release/1.0
v1.0.0`), copy bug fixes onto it with `git cherry-pick`, bump the patch
version and tag it the same way (`v1.0.1`). Keep at most one LTS line.

PostgreSQL is not bundled. On each user's machine, install PostgreSQL, create
the tables with `python -m f1_replay.database.cli bootstrap` from the source
folder, and put `database/connection.json` in the project folder chosen in
Settings (the password may come from `F1_REPLAY_DB_PASSWORD` instead). Without a
database the app still downloads and replays races through FastF1.

The packaged app has no console. Anything it would print goes to
`%LOCALAPPDATA%\F1Replay\logs\output.log` on Windows. Settings are saved in the
normal per-user location, not inside the executable folder.

## Documentation

- [Components](docs/COMPONENTS.md): module responsibilities, UI screens, F1 sign-in and known limits.
- [Acknowledgements](docs/ACKNOWLEDGEMENTS.md): sources, licences and assistance.
- [System analysis](F1_REPLAY_SYSTEM_ANALYSIS.md), [loading pipeline](F1_REPLAY_LOADING_PIPELINE.md) and [export capabilities](F1_REPLAY_EXPORT_CAPABILITIES.md): how the data flows.
- [Tests](tests/README.md): how to run and filter the tests.

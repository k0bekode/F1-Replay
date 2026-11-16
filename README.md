![F1 Replay banner](assets/Logos/F1%20Replay%20Header.png)

# F1 Replay

F1 Replay is a Python desktop app I built for my Computer Science NEA. It takes recorded Formula 1 timing and telemetry and plays the session back on a circuit map. You can watch the whole field, pause when two drivers swap places, then wind back and follow one of them through the same corner.

## Inside a replay

The **timing tower** shows the running order alongside the map. In a race or sprint, you can follow the gap to the leader and the interval to the car ahead. Qualifying has its own tower and timeline. The map and timing display use the same replay clock, so they stay together when you scrub through the session or change playback speed.

**Driver View** follows one car. Speed, sector times, tyre compound and tyre age give you a closer look at a lap. Six teams also have interactive 3D cars for the 2026 season: Audi, Cadillac, Ferrari, McLaren, Mercedes and Red Bull. Drag to rotate the car and scroll to zoom.

## Run it locally

You'll need Python 3.12 or newer. From PowerShell:

```powershell
git clone https://github.com/k0bekode/F1-Replay.git
cd F1-Replay/f1_replay
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m f1_replay
```

To load your first session, open **Settings → Account → Sign in** and complete the F1 TV sign-in in your browser. Then open **Browse** and choose a race weekend and session. The circuit artwork, team assets and event metadata come with the repository.

You can also try the timing tower with sample data before signing in:

```powershell
.\.venv\Scripts\f1-replay-timing-tower.exe
```

## Saved sessions

F1 Replay can save a prepared session in PostgreSQL. Once saved, you can reopen it without downloading the telemetry or signing in to F1 again. To set this up, open **Settings → Database** and select the repository root as the project folder. That's the folder containing `assets`, `data`, `database` and `f1_replay`.

## Development

The [Python source](f1_replay/src/f1_replay) covers the FastF1 importer, replay clock, timing calculations and Pygame interface. The [component guide](f1_replay/docs/COMPONENTS.md) traces a session from the loader to the screen. To run the [test suite](f1_replay/tests/README.md), use the same environment from the installation steps:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

[NEA write-up](nea_docs/writeup/current) · [Sources and acknowledgements](f1_replay/docs/ACKNOWLEDGEMENTS.md)

<img src="assets/Logos/F1-REPLAY-Logo.png" alt="F1 Replay logo" width="160">

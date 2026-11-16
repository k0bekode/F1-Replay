![F1 Replay banner](assets/Logos/F1%20Replay%20Header.png)

# F1 Replay

<img src="assets/Logos/F1-REPLAY-Logo.png" alt="F1 Replay logo" width="160" align="right">

F1 Replay is a Python desktop application created for a Computer Science NEA. It prepares recorded Formula 1 sessions and lets you replay them against a circuit map, inspect timing and telemetry, and follow individual drivers.

## Features

- Replay supported Grand Prix, sprint and qualifying sessions using a shared timeline for the track and timing display.
- Play, pause, seek and adjust playback speed; follow the full field or focus on a driver.
- Inspect lap and sector times, gaps, tyre information, weather and race-control events when that data is available.
- Open Driver View for a closer look at a selected driver's telemetry and lap.
- View interactive 3D car models for Audi, Cadillac, Ferrari, McLaren, Mercedes and Red Bull in the 2026 season.
- Browse recent or saved sessions. Saving and reopening sessions uses PostgreSQL and is optional.
- Preview the timing tower with sample data without signing in.

![Main menu design reference](assets/Logos/Menu.png)

## Controls

The replay screens also have clickable playback controls and a seek bar. Keyboard shortcuts:

| Key | Action |
| --- | --- |
| `Space` | Play or pause |
| `Left` / `Right` | Seek backward or forward by 5 seconds |
| `Home` | Reset playback to the start |
| `1` / `2` / `3` / `4` | Set speed to 0.5x / 1x / 2x / 4x |
| `Esc` | Open the pause menu |
| `P` | Open the pause menu |
| `D` or `Enter` | Open Driver View |
| `C` | Toggle circuit corner labels |
| `T` | Toggle the timing display mode where available |

In Driver View, drag the 3D car to rotate it and scroll over it to zoom. The telemetry graph supports scroll-to-zoom, click-and-drag to select a time range, and middle-click or Shift-drag to pan. Double-click the graph to reset its view.

## Safety Car

Race-control and track-status data can mark Safety Car and Virtual Safety Car periods on the replay timeline and in the session display. The exact events shown depend on the data supplied for that session; this is a replay of recorded events, not a live race-control feed.

## How it works

1. Choose an event and one of the available replay options.
2. The loader reads saved session data when available, or downloads and prepares it through FastF1.
3. Prepared telemetry, timing, weather and event data are converted into the app's replay models.
4. The replay controller supplies a consistent snapshot for the selected time to the track, timing tower and Driver View.

See the [component guide](f1_replay/docs/COMPONENTS.md) and [loading pipeline](f1_replay/F1_REPLAY_LOADING_PIPELINE.md) for more detail.

## Technical details

- The application is written in Python and uses Pygame CE for its desktop interface.
- FastF1 supplies recorded event/session data. An F1 account with an F1 TV subscription is required to download data.
- PostgreSQL can store saved replays and session history; it is not required for the timing-tower sample preview.
- Prepared session caches are stored locally. The database, cache and replay pipeline are described in the [system analysis](f1_replay/F1_REPLAY_SYSTEM_ANALYSIS.md).
- `.f1r` replay export/import and generated-track JSON export are available in the Python package; see [export capabilities](f1_replay/F1_REPLAY_EXPORT_CAPABILITIES.md).

## Qualifying Session Support (in development)

Qualifying replay is implemented in the current application. It has a qualifying timing tower and Q1/Q2/Q3 timeline support. Work on qualifying features and edge cases may continue, and which details are available depends on the loaded session data.

## Requirements

- Windows, macOS or Linux with a desktop environment.
- Python 3.12 or newer.
- An internet connection and an F1 TV subscription to download session data through FastF1.
- PostgreSQL only if you want to save and reopen replays in the database.

## Environment Setup

From PowerShell, clone the repository and install the app with its development/test dependencies:

```powershell
git clone https://github.com/k0bekode/F1-Replay.git
Set-Location .\F1-Replay\f1_replay
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m f1_replay
```

In the app, open **Settings → Account → Sign in** to authenticate in your browser before downloading a new session. The app does not receive your F1 password. The sign-in token expires after a few days; saved database sessions can be opened without signing in again.

To try the timing tower using sample data:

```powershell
.\.venv\Scripts\f1-replay-timing-tower.exe
```

For details on an existing local installation, PostgreSQL setup and tests, see [f1_replay/README.md](f1_replay/README.md).

## Troubleshooting

- **Sign-in or download fails:** Check that your F1 TV account is active, then sign in again under **Settings → Account**. Network/provider failures can also prevent a download.
- **Saved sessions cannot be opened:** Check that PostgreSQL is running and that the project folder in **Settings → Database** is the repository root (the folder containing `assets`, `data`, `database` and `f1_replay`).
- **Database configuration or schema errors:** Run the `doctor` command shown in [f1_replay/README.md](f1_replay/README.md) before attempting a migration.
- **Track or telemetry details are missing:** Some sessions have incomplete provider data. The app can only display information available in the loaded session.
- **3D car view is unavailable:** The model renderer requires compatible graphics support. The rest of the replay remains usable if 3D initialization fails.

## Usage

Launch the application, then use **Browse** to choose an event and session, **Recent** to reopen a recent session, or **Random** to choose an event. Review the available replay options and start the replay. Use **Settings** to configure your account and, optionally, the database.

## Practice Session Replay

Practice sessions are not currently among the replay session types supported by the app. The supported session types are qualifying, sprint and Grand Prix race. This section is retained to make the current limitation clear rather than imply that practice replays are available.

## Qualifying Session Replay

Choose an event with qualifying data and select the qualifying replay option. The qualifying display can show phase, lap/sector information, and comparisons between drivers as the replay advances through the session. Missing or incomplete source data can limit the displayed details.

## File Structure

```text
assets/       UI, circuit, team, car and other visual assets
data/         Curated event metadata and generated/processed data
database/     Local PostgreSQL configuration and runtime data folders
f1_replay/    Python package, tests, documentation and project configuration
nea_docs/     NEA write-up materials
README.md     Project overview and setup guide
```

The `assets`, `data` and `database` folders are located beside `f1_replay`; keep this layout intact when configuring the project folder.

## Building Custom Telemetry Windows

There is no in-app editor for creating arbitrary telemetry windows. Driver View currently provides built-in telemetry graphs that can be zoomed and panned to inspect a time range.

For code changes, start with the [Driver View graph](f1_replay/src/f1_replay/ui/components/driver_view/trend_graph.py), the [Driver View screen](f1_replay/src/f1_replay/ui/screens/driver_view.py), and the [`DriverViewFrame` model](f1_replay/src/f1_replay/models/driver_view.py). Keep new display data in the frame/model flow, add rendering and input handling in the relevant UI component, and cover the behavior with focused tests.

## Customization

Use the application's **Settings** screen for available account and database options. Visual assets live under `assets`; the asset folders and licensing notes are documented in [assets/README.md](assets/README.md) and [the acknowledgements](f1_replay/docs/ACKNOWLEDGEMENTS.md). Keep asset paths and filenames consistent with the code that loads them.

## Contributing

This is an NEA project. For a change, keep the scope focused, preserve existing behavior, and add or update tests for changed functionality. Run the tests from the `f1_replay` directory:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

If you plan to contribute through GitHub, describe the change and how it was tested. Do not include passwords, F1 authentication tokens, or private database configuration in commits.

## Known Issues

- Practice session replay is not currently supported.
- Online catalogue merging is incomplete; see the limitations in the [component guide](f1_replay/docs/COMPONENTS.md).
- Replay details depend on provider data quality and availability.
- The 2026 3D cars are team model presentations; their baked-in livery numbers and tyre markings do not change to match replay telemetry.

## 📝 License

No single project-wide license is included in this repository. Third-party asset sources and acknowledgements are listed in [f1_replay/docs/ACKNOWLEDGEMENTS.md](f1_replay/docs/ACKNOWLEDGEMENTS.md); the track artwork's license is also kept with the assets. Ask the author before reusing or redistributing project code or bundled material.

## ⚠️ Disclaimer

This is an independent educational project and is not affiliated with, endorsed by, or sponsored by Formula 1, the FIA, F1 TV, or any team. Formula 1, team and driver names, marks and logos belong to their respective owners. FastF1 data access may require an F1 TV subscription and is intended for personal, non-commercial use; do not redistribute exported timing data.

## Reference images

The following design references are kept with the project:

### Track reference design

![Track reference design](assets/Tracks/ref%20image.png)

[Open the track reference image](assets/Tracks/ref%20image.png)

## Further reading

- [Component guide](f1_replay/docs/COMPONENTS.md)
- [Loading pipeline](f1_replay/F1_REPLAY_LOADING_PIPELINE.md)
- [System analysis](f1_replay/F1_REPLAY_SYSTEM_ANALYSIS.md)
- [Export capabilities](f1_replay/F1_REPLAY_EXPORT_CAPABILITIES.md)
- [Tests](f1_replay/tests/README.md)
- [Sources and acknowledgements](f1_replay/docs/ACKNOWLEDGEMENTS.md)

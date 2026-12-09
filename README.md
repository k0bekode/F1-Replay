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

| Key                   | Action                                         |
| --------------------- | ---------------------------------------------- |
| `Space`               | Play or pause                                  |
| `Left` / `Right`      | Seek backward or forward by 5 seconds          |
| `Home`                | Reset playback to the start                    |
| `1` / `2` / `3` / `4` | Set speed to 0.5x / 1x / 2x / 4x               |
| `Esc`                 | Open the pause menu                            |
| `P`                   | Open the pause menu                            |
| `D` or `Enter`        | Open Driver View                               |
| `C`                   | Toggle circuit corner labels                   |
| `T`                   | Toggle the timing display mode where available |

In Driver View, drag the 3D car to rotate it and scroll over it to zoom. The telemetry graph supports scroll-to-zoom, click-and-drag to select a time range, and middle-click or Shift-drag to pan. Double-click the graph to reset its view.

## Safety Car

Race-control and track-status data can mark Safety Car and Virtual Safety Car periods on the replay timeline and in the session display. The exact events shown depend on the data supplied for that session; this is a replay of recorded events, not a live race-control feed.

## How it works

1. Choose an event and one of the available replay options.
2. The loader reads saved session data when available, or downloads and prepares it through FastF1.
3. Prepared telemetry, timing, weather and event data are converted into the app's replay models.
4. The replay controller supplies a consistent snapshot for the selected time to the track, timing tower and Driver View.

See the [loading pipeline](f1_replay/F1_REPLAY_LOADING_PIPELINE.md) and [system analysis](f1_replay/F1_REPLAY_SYSTEM_ANALYSIS.md) for more detail.

## Technical details

- The application is written in Python and uses Pygame CE for its desktop interface.
- FastF1 supplies recorded event/session data. An F1 account with an F1 TV subscription is required to download data.
- PostgreSQL can store saved replays and session history; it is not required for the timing-tower sample preview.
- Prepared session caches are stored locally. The database, cache and replay pipeline are described in the [system analysis](f1_replay/F1_REPLAY_SYSTEM_ANALYSIS.md).
- Replays export to `.f1r` v2 files: a ZIP of NumPy columns and a JSON manifest, with a SHA-256 check for every part. Older v1 files still import. See [export capabilities](f1_replay/F1_REPLAY_EXPORT_CAPABILITIES.md).
- The standalone [`f1r` package](f1_replay/packages/f1r/README.md) reads and writes `.f1r` files with only NumPy.

## Beta builds

The beta builds are on the [Releases page](https://github.com/k0bekode/F1-Replay/releases), each named after a great Formula 1 debut:

| Build | Name | What it adds |
|---|---|---|
| [vb1.1.0](f1_replay/docs/releases/vb1.1.0.md) | Farina | The core replay, plus the build name in the menu and Settings → About |
| [vb1.2.0](f1_replay/docs/releases/vb1.2.0.md) | Villeneuve | `.f1r` v2: replay files about 36× smaller and 3.5× faster to load |
| [vb1.3.0](f1_replay/docs/releases/vb1.3.0.md) | Hamilton | `import f1r`, saved-race search and statistics, and a Send feedback button |
| [vb1.3.1](f1_replay/docs/releases/vb1.3.1.md) | Hamilton | How to open the unsigned builds on macOS and Windows |

Each release has Windows, macOS and Linux downloads. Feedback goes through the [beta feedback form](https://docs.google.com/forms/d/e/1FAIpQLSf09BTSeoq_Qb0ib8zTi19JoWhPaWUGei8m2_IYtSVQN3rVcA/viewform), which also opens from **Settings → About → Send feedback**.

## Opening the app

F1 Replay is a free student project, so the builds are not code-signed. Apple and Windows warn about apps from developers they have not verified. You only need these steps the first time you open each download.

### macOS

1. Unzip `F1-Replay-macOS.zip` and drag **F1-Replay.app** into **Applications**.
2. Double-click it. macOS says it cannot check the app; click **Done** (or **OK**).
3. Open **System Settings → Privacy & Security**, scroll down to the message about F1-Replay and click **Open Anyway**. Enter your password if asked, then click **Open Anyway** again.

If macOS says the app **"is damaged and can't be opened"**, open **Terminal** and run the command below, then open the app again. It removes the download quarantine flag; it does not change the app.

```
xattr -dr com.apple.quarantine /Applications/F1-Replay.app
```

### Windows

1. Unzip `F1-Replay-Windows.zip` (right-click → **Extract All**). Do not run it from inside the zip.
2. Open the `F1 Replay` folder and run `F1-Replay.exe`. If **Windows protected your PC** appears, click **More info**, then **Run anyway**.

### Linux

Extract `F1-Replay-Linux.tar.gz` and run `F1 Replay/F1-Replay`. No extra steps are needed.

## Use replays in your own Python

Exported `.f1r` files can be opened without the app. The package is installed with the app; to install it on its own, from the repository root:

```powershell
pip install -e ./f1_replay/packages/f1r
```

```python
import f1r

replay = f1r.load("race.f1r")
race = replay["race"]
race["VER"].speed_kmh       # NumPy array; missing samples are masked
race.to_pandas()            # needs f1r[pandas]
```

`f1r info race.f1r` and `f1r verify race.f1r` work on the command line. The [package README](f1_replay/packages/f1r/README.md) lists every channel.

## Search and statistics

With PostgreSQL set up, `f1-replay-db` can search saved races and summarise them. Run it from `f1_replay` with the virtual environment active:

```powershell
f1-replay-db search --driver HAM --event-type SafetyCar
f1-replay-db search --circuit Monza --min-temp 25
f1-replay-db stats --season 2024 --round 1 --driver HAM
```

Search filters are driver, circuit or country, race name, air temperature range and race control event; every filter given must match. `stats` shows average speed per driver, top speed per lap for one driver, and race control events per session.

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
.\.venv\Scripts\python.exe -m pip install -e .\packages\f1r -e ".[dev]"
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

The repository contains 1,384 tracked files. Expand a folder to see its contents.

**Root files**

```text
.gitignore
CHANGELOG.md
CODE_OF_CONDUCT.md
CONTRIBUTING.md
LICENSE
NOTICE
README.md
RELEASING.md
SECURITY.md
```

<details>
<summary><code>.github/</code> · 9 files</summary>

```text
.github/
├── ISSUE_TEMPLATE/
│   ├── bug_report.yml
│   ├── config.yml
│   └── feature_request.yml
├── rulesets/
│   ├── protect-branches.json
│   └── protect-release-tags.json
├── workflows/
│   ├── build-executables.yml
│   └── tests.yml
├── CODEOWNERS
└── PULL_REQUEST_TEMPLATE.md
```

</details>

<details>
<summary><code>assets/</code> · 1,009 files</summary>

```text
assets/
├── cars/
│   ├── 2026/
│   │   ├── audi-r26.glb
│   │   ├── cadillac-mac-26.glb
│   │   ├── ferrari-sf-26.glb
│   │   ├── manifest.json
│   │   ├── mclaren-mcl40.glb
│   │   ├── mercedes-w17.glb
│   │   └── redbull-rb22.glb
│   ├── 3d/
│   │   ├── No Background/
│   │   │   ├── Alpine A526.png
│   │   │   ├── Aston Martin AMR26.png
│   │   │   ├── Audi R26.png
│   │   │   ├── Cadillac MAC-26.png
│   │   │   ├── Ferrari SF-26.png
│   │   │   ├── HAAS VF-26.png
│   │   │   ├── Kick Sauber C45.png
│   │   │   ├── McLaren MCL40.png
│   │   │   ├── Mercedes-AMG F1 W17.png
│   │   │   ├── Racing Bulls VCARB03.png
│   │   │   ├── Red Bull RB22.png
│   │   │   └── Williams FW48.png
│   │   ├── Alpine A526.png
│   │   ├── Aston Martin AMR26.png
│   │   ├── Audi R26.png
│   │   ├── Cadillac MAC-26.png
│   │   ├── Ferrari SF-26.png
│   │   ├── HAAS VF-26.png
│   │   ├── McLaren MCL40 (testing).png
│   │   ├── McLaren MCL40.png
│   │   ├── Mercedes-AMG F1 W17.png
│   │   ├── Racing Bulls VCARB03.png
│   │   ├── Red Bull RB22.png
│   │   └── Williams FW48.png
│   ├── Alpine A526.png
│   ├── Aston Martin AMR26.png
│   ├── Audi R26.png
│   ├── Cadillac MAC-26.png
│   ├── Ferrari SF-26.png
│   ├── HAAS VF-26.png
│   ├── McLaren MCL40.png
│   ├── Mercedes-AMG F1 W17.png
│   ├── Racing Bulls VCARB03.png
│   ├── Red Bull RB22.png
│   └── Williams FW48.png
├── data/
│   └── f1 driver number data.csv
├── drivers/
│   └── 2026/
│       ├── alpine/
│       │   ├── franco colapinto - 43.avif
│       │   ├── mascot.png
│       │   └── pierre gasly - 10.avif
│       ├── aston martin/
│       │   ├── fernando alonso - 14.avif
│       │   ├── lance stroll - 18.avif
│       │   └── mascot.png
│       ├── audi/
│       │   ├── gabriel bortoleto - 5.avif
│       │   ├── mascot.png
│       │   └── nico hulkenberg - 27.avif
│       ├── cadillac/
│       │   ├── mascot.png
│       │   ├── sergio perez - 11.avif
│       │   └── valtteri bottas - 77.avif
│       ├── ferrari/
│       │   ├── charles leclerc - 16.avif
│       │   ├── lewis hamilton - 44.avif
│       │   └── mascot.png
│       ├── haas/
│       │   ├── esteban ocon - 31.avif
│       │   └── oliver bearman - 87.avif
│       ├── mclaren/
│       │   ├── lando norris - 1.avif
│       │   ├── mascot.png
│       │   └── oscar piastri - 81.avif
│       ├── mercedes/
│       │   ├── george russell - 63.avif
│       │   ├── kimi antonelli - 12.avif
│       │   └── mascot.png
│       ├── racing bulls/
│       │   ├── arvid lindblad - 41.avif
│       │   ├── liam lawson - 30.avif
│       │   └── mascot.png
│       ├── red bull racing/
│       │   ├── isack hadjar  - 6.avif
│       │   ├── liam lawson - 30.avif
│       │   ├── mascot.png
│       │   └── max verstappen - 3.avif
│       └── williams/
│           ├── alexander albon - 23.avif
│           ├── carlos sainz - 55.avif
│           └── mascot.png
├── flags/
│   ├── countries/
│   │   ├── Abu Dhabi.svg
│   │   ├── Argentina.svg
│   │   ├── Australia.svg
│   │   ├── Austria.svg
│   │   ├── Azerbaijan.svg
│   │   ├── Bahrain.svg
│   │   ├── Belgium.svg
│   │   ├── Brazil.svg
│   │   ├── Canada.svg
│   │   ├── China.svg
│   │   ├── France.svg
│   │   ├── Germany.svg
│   │   ├── Hungary.svg
│   │   ├── India.svg
│   │   ├── Italy.svg
│   │   ├── Japan.svg
│   │   ├── Malaysia.svg
│   │   ├── Mexico.svg
│   │   ├── Monaco.svg
│   │   ├── Morocco.svg
│   │   ├── Netherlands.svg
│   │   ├── Portugal.svg
│   │   ├── Qatar.svg
│   │   ├── Russia.svg
│   │   ├── Singapore.svg
│   │   ├── South Africa.svg
│   │   ├── South Korea.svg
│   │   ├── Spain.svg
│   │   ├── Sweden.svg
│   │   ├── Switzerland.svg
│   │   ├── Turkey.svg
│   │   ├── United Kingdom.svg
│   │   └── United States.svg
│   ├── checkered flag.png
│   ├── flag.png
│   ├── green flag.png
│   ├── red flag.png
│   └── yellow flag.png
├── fonts/
│   ├── Web Fonts/
│   │   ├── 7a45cffcf1eee0797d566deb425ebaa9.eot
│   │   ├── 7a45cffcf1eee0797d566deb425ebaa9.svg
│   │   ├── 7a45cffcf1eee0797d566deb425ebaa9.ttf
│   │   ├── 7a45cffcf1eee0797d566deb425ebaa9.woff
│   │   ├── 7a45cffcf1eee0797d566deb425ebaa9.woff2
│   │   └── Web Fonts Demo.html
│   ├── Formula1 Display-Regular.ttf
│   ├── gauge.ttf
│   └── Position.ttf
├── Gif/
│   ├── Driver.gif
│   └── Flag.gif
├── icons/
│   ├── _original_f1/
│   │   ├── arrow-left.png
│   │   ├── arrow-right.png
│   │   ├── bin.png
│   │   ├── calendar.png
│   │   ├── chevron-down.png
│   │   ├── chevron-left.png
│   │   ├── chevron-right.png
│   │   ├── database.png
│   │   ├── fast-backward.png
│   │   ├── fast-forward.png
│   │   ├── flag.png
│   │   ├── folder-search.png
│   │   ├── home.png
│   │   ├── info.png
│   │   ├── labs.png
│   │   ├── log-out.png
│   │   ├── pause.png
│   │   ├── pit.png
│   │   ├── play.png
│   │   ├── random.png
│   │   ├── recent.png
│   │   ├── replay.png
│   │   ├── search.png
│   │   ├── settings.png
│   │   ├── stopwatch.png
│   │   ├── time.png
│   │   └── trophy.png
│   ├── arrow-left.png
│   ├── arrow-right.png
│   ├── bin.png
│   ├── calendar.png
│   ├── chevron-down.png
│   ├── chevron-left.png
│   ├── chevron-right.png
│   ├── circle-user.png
│   ├── database.png
│   ├── fast-backward.png
│   ├── fast-forward.png
│   ├── flag.png
│   ├── folder-search.png
│   ├── home.png
│   ├── info.png
│   ├── labs.png
│   ├── log-out.png
│   ├── pause.png
│   ├── pit.png
│   ├── play.png
│   ├── random.png
│   ├── recent.png
│   ├── replay.png
│   ├── search.png
│   ├── settings.png
│   ├── stopwatch.png
│   ├── time.png
│   └── trophy.png
├── loading/
│   ├── failure/
│   │   └── Failure image.png
│   ├── startup/
│   │   └── starting image.png
│   ├── Loading Image.png
│   ├── Loading Video.mp4
│   └── Loading Video.optimized.mp4
├── Logos/
│   ├── Teams/
│   │   ├── Alfa Romeo/
│   │   │   ├── Alfa Romeo Logo.png
│   │   │   └── Alfa Romeo Team Logo.png
│   │   ├── Alpine/
│   │   │   ├── Alpine logo.png
│   │   │   ├── Alpine Team Logo.png
│   │   │   └── alpine_logo_fixed_v2.png
│   │   ├── Aston Martin/
│   │   │   ├── Aston Martin Logo.png
│   │   │   └── Aston Martin Team Logo.png
│   │   ├── Audi/
│   │   │   ├── Audi Logo.png
│   │   │   └── Audi Team Logo.png
│   │   ├── Cadillac/
│   │   │   ├── Cadillac Logo.png
│   │   │   └── Cadillac Team Logo.png
│   │   ├── Ferrari/
│   │   │   ├── Ferrari Logo.png
│   │   │   └── Ferrari Team Logo.png
│   │   ├── Haas/
│   │   │   ├── Haas Logo.png
│   │   │   └── Haas Team Logo.png
│   │   ├── McLaren/
│   │   │   ├── McLaren Logo.png
│   │   │   └── McLaren Team Logo.png
│   │   ├── Mercedes/
│   │   │   ├── Mercedes Logo.png
│   │   │   └── Mercedes Team Logo.png
│   │   ├── Racing Bulls/
│   │   │   ├── Racing Bulls Logo.png
│   │   │   └── Racing Bulls Team Logo.png
│   │   ├── Red Bull/
│   │   │   ├── Red Bull Logo.png
│   │   │   └── Red Bull Team Logo.png
│   │   ├── Scuderia AlphaTauri/
│   │   │   ├── Scuderia AlphaTauri Logo.png
│   │   │   └── Scuderia AlphaTauri Team Logo.png
│   │   ├── Stake/
│   │   │   ├── Stake Logo.png
│   │   │   └── Stake Team Logo.png
│   │   └── Williams/
│   │       ├── Williams Logo.png
│   │       └── Williams Team Logo.png
│   ├── F1 Replay Header.png
│   ├── F1-Logo.ico
│   ├── F1-Logo.png
│   ├── F1-REPLAY-Logo-2.png
│   ├── F1-REPLAY-Logo-White.png
│   ├── F1-REPLAY-Logo.png
│   ├── F1-Window-Icon.png
│   └── Menu.png
├── notification/
│   ├── time penalty/
│   │   ├── time penalty (+10).png
│   │   └── time penalty (+5).png
│   ├── incident.png
│   ├── new race leader.png
│   ├── retired out.png
│   ├── safety car.png
│   ├── track limits.png
│   └── virtual safety car.png
├── positions/
│   ├── -.png
│   ├── 1.png
│   ├── 10.png
│   ├── 11.png
│   ├── 12.png
│   ├── 13.png
│   ├── 14.png
│   ├── 15.png
│   ├── 16.png
│   ├── 17.png
│   ├── 18.png
│   ├── 19.png
│   ├── 2.png
│   ├── 20.png
│   ├── 21.png
│   ├── 22.png
│   ├── 3.png
│   ├── 4.png
│   ├── 5.png
│   ├── 6.png
│   ├── 7.png
│   ├── 8.png
│   ├── 9.png
│   ├── move_down.png
│   └── moved_up.png
├── race type images/
│   ├── Full Race.png
│   ├── Full Race.svg
│   ├── Main Race.png
│   ├── Main_Race_Only.svg
│   ├── Qualifying.png
│   ├── Qualifying_Race_Only.svg
│   ├── Sprint Only.png
│   └── Sprint_Only.svg
├── status/
│   ├── Fastest Lap - timeing_tower.png
│   ├── fastest-lap-car-1.jpg
│   ├── Flag - timing_tower.png
│   ├── Flag Horizontal.png
│   ├── Investigation - timeing_tower.png
│   ├── Penalty- timeing_tower.png
│   └── Pit - timeing_tower.png
├── track condition/
│   ├── air temp.png
│   ├── humidity.png
│   ├── track temp.png
│   └── wind speed.png
├── Tracks/
│   ├── black/
│   │   ├── adelaide-1.svg
│   │   ├── aida-1.svg
│   │   ├── ain-diab-1.svg
│   │   ├── aintree-1.svg
│   │   ├── anderstorp-1.svg
│   │   ├── austin-1.svg
│   │   ├── avus-1.svg
│   │   ├── bahrain-1.svg
│   │   ├── bahrain-2.svg
│   │   ├── bahrain-3.svg
│   │   ├── baku-1.svg
│   │   ├── brands-hatch-1.svg
│   │   ├── brands-hatch-2.svg
│   │   ├── bremgarten-1.svg
│   │   ├── buddh-1.svg
│   │   ├── buenos-aires-1.svg
│   │   ├── buenos-aires-2.svg
│   │   ├── buenos-aires-3.svg
│   │   ├── buenos-aires-4.svg
│   │   ├── bugatti-1.svg
│   │   ├── caesars-palace-1.svg
│   │   ├── catalunya-1.svg
│   │   ├── catalunya-2.svg
│   │   ├── catalunya-3.svg
│   │   ├── catalunya-4.svg
│   │   ├── catalunya-5.svg
│   │   ├── catalunya-6.svg
│   │   ├── clermont-ferrand-1.svg
│   │   ├── dallas-1.svg
│   │   ├── detroit-1.svg
│   │   ├── detroit-2.svg
│   │   ├── dijon-1.svg
│   │   ├── dijon-2.svg
│   │   ├── donington-1.svg
│   │   ├── east-london-1.svg
│   │   ├── estoril-1.svg
│   │   ├── estoril-2.svg
│   │   ├── fuji-1.svg
│   │   ├── fuji-2.svg
│   │   ├── hockenheimring-1.svg
│   │   ├── hockenheimring-2.svg
│   │   ├── hockenheimring-3.svg
│   │   ├── hockenheimring-4.svg
│   │   ├── hungaroring-1.svg
│   │   ├── hungaroring-2.svg
│   │   ├── hungaroring-3.svg
│   │   ├── imola-1.svg
│   │   ├── imola-2.svg
│   │   ├── imola-3.svg
│   │   ├── indianapolis-1.svg
│   │   ├── indianapolis-2.svg
│   │   ├── interlagos-1.svg
│   │   ├── interlagos-2.svg
│   │   ├── istanbul-1.svg
│   │   ├── jacarepagua-1.svg
│   │   ├── jarama-1.svg
│   │   ├── jarama-2.svg
│   │   ├── jeddah-1.svg
│   │   ├── jerez-1.svg
│   │   ├── jerez-2.svg
│   │   ├── kyalami-1.svg
│   │   ├── kyalami-2.svg
│   │   ├── las-vegas-1.svg
│   │   ├── long-beach-1.svg
│   │   ├── long-beach-2.svg
│   │   ├── long-beach-3.svg
│   │   ├── lusail-1.svg
│   │   ├── madring-1.svg
│   │   ├── magny-cours-1.svg
│   │   ├── magny-cours-2.svg
│   │   ├── magny-cours-3.svg
│   │   ├── marina-bay-1.svg
│   │   ├── marina-bay-2.svg
│   │   ├── marina-bay-3.svg
│   │   ├── marina-bay-4.svg
│   │   ├── melbourne-1.svg
│   │   ├── melbourne-2.svg
│   │   ├── mexico-city-1.svg
│   │   ├── mexico-city-2.svg
│   │   ├── mexico-city-3.svg
│   │   ├── miami-1.svg
│   │   ├── monaco-1.svg
│   │   ├── monaco-2.svg
│   │   ├── monaco-3.svg
│   │   ├── monaco-4.svg
│   │   ├── monaco-5.svg
│   │   ├── monaco-6.svg
│   │   ├── monsanto-1.svg
│   │   ├── mont-tremblant-1.svg
│   │   ├── montjuic-1.svg
│   │   ├── montreal-1.svg
│   │   ├── montreal-2.svg
│   │   ├── montreal-3.svg
│   │   ├── montreal-4.svg
│   │   ├── montreal-5.svg
│   │   ├── montreal-6.svg
│   │   ├── monza-1.svg
│   │   ├── monza-2.svg
│   │   ├── monza-3.svg
│   │   ├── monza-4.svg
│   │   ├── monza-5.svg
│   │   ├── monza-6.svg
│   │   ├── monza-7.svg
│   │   ├── mosport-1.svg
│   │   ├── mugello-1.svg
│   │   ├── nivelles-1.svg
│   │   ├── nurburgring-1.svg
│   │   ├── nurburgring-2.svg
│   │   ├── nurburgring-3.svg
│   │   ├── nurburgring-4.svg
│   │   ├── paul-ricard-1.svg
│   │   ├── paul-ricard-2.svg
│   │   ├── paul-ricard-3.svg
│   │   ├── pedralbes-1.svg
│   │   ├── pescara-1.svg
│   │   ├── phoenix-1.svg
│   │   ├── phoenix-2.svg
│   │   ├── portimao-1.svg
│   │   ├── porto-1.svg
│   │   ├── reims-1.svg
│   │   ├── reims-2.svg
│   │   ├── riverside-1.svg
│   │   ├── rouen-1.svg
│   │   ├── rouen-2.svg
│   │   ├── sebring-1.svg
│   │   ├── sepang-1.svg
│   │   ├── shanghai-1.svg
│   │   ├── silverstone-1.svg
│   │   ├── silverstone-2.svg
│   │   ├── silverstone-3.svg
│   │   ├── silverstone-4.svg
│   │   ├── silverstone-5.svg
│   │   ├── silverstone-6.svg
│   │   ├── silverstone-7.svg
│   │   ├── silverstone-8.svg
│   │   ├── sochi-1.svg
│   │   ├── spa-francorchamps-1.svg
│   │   ├── spa-francorchamps-2.svg
│   │   ├── spa-francorchamps-3.svg
│   │   ├── spa-francorchamps-4.svg
│   │   ├── spielberg-1.svg
│   │   ├── spielberg-2.svg
│   │   ├── spielberg-3.svg
│   │   ├── suzuka-1.svg
│   │   ├── suzuka-2.svg
│   │   ├── valencia-1.svg
│   │   ├── watkins-glen-1.svg
│   │   ├── watkins-glen-2.svg
│   │   ├── watkins-glen-3.svg
│   │   ├── yas-marina-1.svg
│   │   ├── yas-marina-2.svg
│   │   ├── yeongam-1.svg
│   │   ├── zandvoort-1.svg
│   │   ├── zandvoort-2.svg
│   │   ├── zandvoort-3.svg
│   │   ├── zandvoort-4.svg
│   │   ├── zandvoort-5.svg
│   │   ├── zeltweg-1.svg
│   │   ├── zolder-1.svg
│   │   └── zolder-2.svg
│   ├── black-outline/
│   │   ├── adelaide-1.svg
│   │   ├── aida-1.svg
│   │   ├── ain-diab-1.svg
│   │   ├── aintree-1.svg
│   │   ├── anderstorp-1.svg
│   │   ├── austin-1.svg
│   │   ├── avus-1.svg
│   │   ├── bahrain-1.svg
│   │   ├── bahrain-2.svg
│   │   ├── bahrain-3.svg
│   │   ├── baku-1.svg
│   │   ├── brands-hatch-1.svg
│   │   ├── brands-hatch-2.svg
│   │   ├── bremgarten-1.svg
│   │   ├── buddh-1.svg
│   │   ├── buenos-aires-1.svg
│   │   ├── buenos-aires-2.svg
│   │   ├── buenos-aires-3.svg
│   │   ├── buenos-aires-4.svg
│   │   ├── bugatti-1.svg
│   │   ├── caesars-palace-1.svg
│   │   ├── catalunya-1.svg
│   │   ├── catalunya-2.svg
│   │   ├── catalunya-3.svg
│   │   ├── catalunya-4.svg
│   │   ├── catalunya-5.svg
│   │   ├── catalunya-6.svg
│   │   ├── clermont-ferrand-1.svg
│   │   ├── dallas-1.svg
│   │   ├── detroit-1.svg
│   │   ├── detroit-2.svg
│   │   ├── dijon-1.svg
│   │   ├── dijon-2.svg
│   │   ├── donington-1.svg
│   │   ├── east-london-1.svg
│   │   ├── estoril-1.svg
│   │   ├── estoril-2.svg
│   │   ├── fuji-1.svg
│   │   ├── fuji-2.svg
│   │   ├── hockenheimring-1.svg
│   │   ├── hockenheimring-2.svg
│   │   ├── hockenheimring-3.svg
│   │   ├── hockenheimring-4.svg
│   │   ├── hungaroring-1.svg
│   │   ├── hungaroring-2.svg
│   │   ├── hungaroring-3.svg
│   │   ├── imola-1.svg
│   │   ├── imola-2.svg
│   │   ├── imola-3.svg
│   │   ├── indianapolis-1.svg
│   │   ├── indianapolis-2.svg
│   │   ├── interlagos-1.svg
│   │   ├── interlagos-2.svg
│   │   ├── istanbul-1.svg
│   │   ├── jacarepagua-1.svg
│   │   ├── jarama-1.svg
│   │   ├── jarama-2.svg
│   │   ├── jeddah-1.svg
│   │   ├── jerez-1.svg
│   │   ├── jerez-2.svg
│   │   ├── kyalami-1.svg
│   │   ├── kyalami-2.svg
│   │   ├── las-vegas-1.svg
│   │   ├── long-beach-1.svg
│   │   ├── long-beach-2.svg
│   │   ├── long-beach-3.svg
│   │   ├── lusail-1.svg
│   │   ├── madring-1.svg
│   │   ├── magny-cours-1.svg
│   │   ├── magny-cours-2.svg
│   │   ├── magny-cours-3.svg
│   │   ├── marina-bay-1.svg
│   │   ├── marina-bay-2.svg
│   │   ├── marina-bay-3.svg
│   │   ├── marina-bay-4.svg
│   │   ├── melbourne-1.svg
│   │   ├── melbourne-2.svg
│   │   ├── mexico-city-1.svg
│   │   ├── mexico-city-2.svg
│   │   ├── mexico-city-3.svg
│   │   ├── miami-1.svg
│   │   ├── monaco-1.svg
│   │   ├── monaco-2.svg
│   │   ├── monaco-3.svg
│   │   ├── monaco-4.svg
│   │   ├── monaco-5.svg
│   │   ├── monaco-6.svg
│   │   ├── monsanto-1.svg
│   │   ├── mont-tremblant-1.svg
│   │   ├── montjuic-1.svg
│   │   ├── montreal-1.svg
│   │   ├── montreal-2.svg
│   │   ├── montreal-3.svg
│   │   ├── montreal-4.svg
│   │   ├── montreal-5.svg
│   │   ├── montreal-6.svg
│   │   ├── monza-1.svg
│   │   ├── monza-2.svg
│   │   ├── monza-3.svg
│   │   ├── monza-4.svg
│   │   ├── monza-5.svg
│   │   ├── monza-6.svg
│   │   ├── monza-7.svg
│   │   ├── mosport-1.svg
│   │   ├── mugello-1.svg
│   │   ├── nivelles-1.svg
│   │   ├── nurburgring-1.svg
│   │   ├── nurburgring-2.svg
│   │   ├── nurburgring-3.svg
│   │   ├── nurburgring-4.svg
│   │   ├── paul-ricard-1.svg
│   │   ├── paul-ricard-2.svg
│   │   ├── paul-ricard-3.svg
│   │   ├── pedralbes-1.svg
│   │   ├── pescara-1.svg
│   │   ├── phoenix-1.svg
│   │   ├── phoenix-2.svg
│   │   ├── portimao-1.svg
│   │   ├── porto-1.svg
│   │   ├── reims-1.svg
│   │   ├── reims-2.svg
│   │   ├── riverside-1.svg
│   │   ├── rouen-1.svg
│   │   ├── rouen-2.svg
│   │   ├── sebring-1.svg
│   │   ├── sepang-1.svg
│   │   ├── shanghai-1.svg
│   │   ├── silverstone-1.svg
│   │   ├── silverstone-2.svg
│   │   ├── silverstone-3.svg
│   │   ├── silverstone-4.svg
│   │   ├── silverstone-5.svg
│   │   ├── silverstone-6.svg
│   │   ├── silverstone-7.svg
│   │   ├── silverstone-8.svg
│   │   ├── sochi-1.svg
│   │   ├── spa-francorchamps-1.svg
│   │   ├── spa-francorchamps-2.svg
│   │   ├── spa-francorchamps-3.svg
│   │   ├── spa-francorchamps-4.svg
│   │   ├── spielberg-1.svg
│   │   ├── spielberg-2.svg
│   │   ├── spielberg-3.svg
│   │   ├── suzuka-1.svg
│   │   ├── suzuka-2.svg
│   │   ├── valencia-1.svg
│   │   ├── watkins-glen-1.svg
│   │   ├── watkins-glen-2.svg
│   │   ├── watkins-glen-3.svg
│   │   ├── yas-marina-1.svg
│   │   ├── yas-marina-2.svg
│   │   ├── yeongam-1.svg
│   │   ├── zandvoort-1.svg
│   │   ├── zandvoort-2.svg
│   │   ├── zandvoort-3.svg
│   │   ├── zandvoort-4.svg
│   │   ├── zandvoort-5.svg
│   │   ├── zeltweg-1.svg
│   │   ├── zolder-1.svg
│   │   └── zolder-2.svg
│   ├── Cards - small/
│   │   ├── Bahrain.svg
│   │   ├── Baku.svg
│   │   ├── Barcelona.svg
│   │   ├── Budapest.svg
│   │   ├── Hockenheim.svg
│   │   ├── Kuala Lumpur.svg
│   │   ├── Le Castellet.svg
│   │   ├── Magny-Cours.svg
│   │   ├── Melbourne.svg
│   │   ├── Mexico City.svg
│   │   ├── Monte Carlo.svg
│   │   ├── Montreal.svg
│   │   ├── Monza.svg
│   │   ├── Sao Paulo.svg
│   │   ├── Silverstone.svg
│   │   ├── Spielberg.svg
│   │   ├── Suzuka.svg
│   │   └── Yas Marina.svg
│   ├── Cards - UI/
│   │   ├── Track Image 1.png
│   │   ├── Track Image 10.png
│   │   ├── Track Image 11.png
│   │   ├── Track Image 12.png
│   │   ├── Track Image 2.png
│   │   ├── Track Image 3.png
│   │   ├── Track Image 4.png
│   │   ├── Track Image 5.png
│   │   ├── Track Image 6.png
│   │   ├── Track Image 7.png
│   │   ├── Track Image 8.png
│   │   └── Track Image 9.png
│   ├── detailed/
│   │   ├── Austin.avif
│   │   ├── Bahrain.avif
│   │   ├── Baku.avif
│   │   ├── Budapest.avif
│   │   ├── Canada_Circuit.avif
│   │   ├── Catalunya.avif
│   │   ├── Imola.avif
│   │   ├── Las Vegas.avif
│   │   ├── Las Vegas.webp
│   │   ├── Lusail.avif
│   │   ├── Marina Bay.avif
│   │   ├── Melborne.avif
│   │   ├── Mexico.avif
│   │   ├── miami.avif
│   │   ├── miami.webp
│   │   ├── monaco.webp
│   │   ├── Montreal.avif
│   │   ├── Monza.avif
│   │   ├── Sao Paulo.avif
│   │   ├── Saudi.avif
│   │   ├── Shanghai.avif
│   │   ├── Silverstone.avif
│   │   ├── Spa.avif
│   │   ├── Spielberg.avif
│   │   ├── Suzuka.avif
│   │   ├── Yas Island.avif
│   │   └── Zandvoort.avif
│   ├── white/
│   │   ├── adelaide-1.svg
│   │   ├── aida-1.svg
│   │   ├── ain-diab-1.svg
│   │   ├── aintree-1.svg
│   │   ├── anderstorp-1.svg
│   │   ├── austin-1.svg
│   │   ├── avus-1.svg
│   │   ├── bahrain-1.svg
│   │   ├── bahrain-2.svg
│   │   ├── bahrain-3.svg
│   │   ├── baku-1.svg
│   │   ├── brands-hatch-1.svg
│   │   ├── brands-hatch-2.svg
│   │   ├── bremgarten-1.svg
│   │   ├── buddh-1.svg
│   │   ├── buenos-aires-1.svg
│   │   ├── buenos-aires-2.svg
│   │   ├── buenos-aires-3.svg
│   │   ├── buenos-aires-4.svg
│   │   ├── bugatti-1.svg
│   │   ├── caesars-palace-1.svg
│   │   ├── catalunya-1.svg
│   │   ├── catalunya-2.svg
│   │   ├── catalunya-3.svg
│   │   ├── catalunya-4.svg
│   │   ├── catalunya-5.svg
│   │   ├── catalunya-6.svg
│   │   ├── clermont-ferrand-1.svg
│   │   ├── dallas-1.svg
│   │   ├── detroit-1.svg
│   │   ├── detroit-2.svg
│   │   ├── dijon-1.svg
│   │   ├── dijon-2.svg
│   │   ├── donington-1.svg
│   │   ├── east-london-1.svg
│   │   ├── estoril-1.svg
│   │   ├── estoril-2.svg
│   │   ├── fuji-1.svg
│   │   ├── fuji-2.svg
│   │   ├── hockenheimring-1.svg
│   │   ├── hockenheimring-2.svg
│   │   ├── hockenheimring-3.svg
│   │   ├── hockenheimring-4.svg
│   │   ├── hungaroring-1.svg
│   │   ├── hungaroring-2.svg
│   │   ├── hungaroring-3.svg
│   │   ├── imola-1.svg
│   │   ├── imola-2.svg
│   │   ├── imola-3.svg
│   │   ├── indianapolis-1.svg
│   │   ├── indianapolis-2.svg
│   │   ├── interlagos-1.svg
│   │   ├── interlagos-2.svg
│   │   ├── istanbul-1.svg
│   │   ├── jacarepagua-1.svg
│   │   ├── jarama-1.svg
│   │   ├── jarama-2.svg
│   │   ├── jeddah-1.svg
│   │   ├── jerez-1.svg
│   │   ├── jerez-2.svg
│   │   ├── kyalami-1.svg
│   │   ├── kyalami-2.svg
│   │   ├── las-vegas-1.svg
│   │   ├── long-beach-1.svg
│   │   ├── long-beach-2.svg
│   │   ├── long-beach-3.svg
│   │   ├── lusail-1.svg
│   │   ├── madring-1.svg
│   │   ├── magny-cours-1.svg
│   │   ├── magny-cours-2.svg
│   │   ├── magny-cours-3.svg
│   │   ├── marina-bay-1.svg
│   │   ├── marina-bay-2.svg
│   │   ├── marina-bay-3.svg
│   │   ├── marina-bay-4.svg
│   │   ├── melbourne-1.svg
│   │   ├── melbourne-2.svg
│   │   ├── mexico-city-1.svg
│   │   ├── mexico-city-2.svg
│   │   ├── mexico-city-3.svg
│   │   ├── miami-1.svg
│   │   ├── monaco-1.svg
│   │   ├── monaco-2.svg
│   │   ├── monaco-3.svg
│   │   ├── monaco-4.svg
│   │   ├── monaco-5.svg
│   │   ├── monaco-6.svg
│   │   ├── monsanto-1.svg
│   │   ├── mont-tremblant-1.svg
│   │   ├── montjuic-1.svg
│   │   ├── montreal-1.svg
│   │   ├── montreal-2.svg
│   │   ├── montreal-3.svg
│   │   ├── montreal-4.svg
│   │   ├── montreal-5.svg
│   │   ├── montreal-6.svg
│   │   ├── monza-1.svg
│   │   ├── monza-2.svg
│   │   ├── monza-3.svg
│   │   ├── monza-4.svg
│   │   ├── monza-5.svg
│   │   ├── monza-6.svg
│   │   ├── monza-7.svg
│   │   ├── mosport-1.svg
│   │   ├── mugello-1.svg
│   │   ├── nivelles-1.svg
│   │   ├── nurburgring-1.svg
│   │   ├── nurburgring-2.svg
│   │   ├── nurburgring-3.svg
│   │   ├── nurburgring-4.svg
│   │   ├── paul-ricard-1.svg
│   │   ├── paul-ricard-2.svg
│   │   ├── paul-ricard-3.svg
│   │   ├── pedralbes-1.svg
│   │   ├── pescara-1.svg
│   │   ├── phoenix-1.svg
│   │   ├── phoenix-2.svg
│   │   ├── portimao-1.svg
│   │   ├── porto-1.svg
│   │   ├── reims-1.svg
│   │   ├── reims-2.svg
│   │   ├── riverside-1.svg
│   │   ├── rouen-1.svg
│   │   ├── rouen-2.svg
│   │   ├── sebring-1.svg
│   │   ├── sepang-1.svg
│   │   ├── shanghai-1.svg
│   │   ├── silverstone-1.svg
│   │   ├── silverstone-2.svg
│   │   ├── silverstone-3.svg
│   │   ├── silverstone-4.svg
│   │   ├── silverstone-5.svg
│   │   ├── silverstone-6.svg
│   │   ├── silverstone-7.svg
│   │   ├── silverstone-8.svg
│   │   ├── sochi-1.svg
│   │   ├── spa-francorchamps-1.svg
│   │   ├── spa-francorchamps-2.svg
│   │   ├── spa-francorchamps-3.svg
│   │   ├── spa-francorchamps-4.svg
│   │   ├── spielberg-1.svg
│   │   ├── spielberg-2.svg
│   │   ├── spielberg-3.svg
│   │   ├── suzuka-1.svg
│   │   ├── suzuka-2.svg
│   │   ├── valencia-1.svg
│   │   ├── watkins-glen-1.svg
│   │   ├── watkins-glen-2.svg
│   │   ├── watkins-glen-3.svg
│   │   ├── yas-marina-1.svg
│   │   ├── yas-marina-2.svg
│   │   ├── yeongam-1.svg
│   │   ├── zandvoort-1.svg
│   │   ├── zandvoort-2.svg
│   │   ├── zandvoort-3.svg
│   │   ├── zandvoort-4.svg
│   │   ├── zandvoort-5.svg
│   │   ├── zeltweg-1.svg
│   │   ├── zolder-1.svg
│   │   └── zolder-2.svg
│   ├── white-outline/
│   │   ├── adelaide-1.svg
│   │   ├── aida-1.svg
│   │   ├── ain-diab-1.svg
│   │   ├── aintree-1.svg
│   │   ├── anderstorp-1.svg
│   │   ├── austin-1.svg
│   │   ├── avus-1.svg
│   │   ├── bahrain-1.svg
│   │   ├── bahrain-2.svg
│   │   ├── bahrain-3.svg
│   │   ├── baku-1.svg
│   │   ├── brands-hatch-1.svg
│   │   ├── brands-hatch-2.svg
│   │   ├── bremgarten-1.svg
│   │   ├── buddh-1.svg
│   │   ├── buenos-aires-1.svg
│   │   ├── buenos-aires-2.svg
│   │   ├── buenos-aires-3.svg
│   │   ├── buenos-aires-4.svg
│   │   ├── bugatti-1.svg
│   │   ├── caesars-palace-1.svg
│   │   ├── catalunya-1.svg
│   │   ├── catalunya-2.svg
│   │   ├── catalunya-3.svg
│   │   ├── catalunya-4.svg
│   │   ├── catalunya-5.svg
│   │   ├── catalunya-6.svg
│   │   ├── clermont-ferrand-1.svg
│   │   ├── dallas-1.svg
│   │   ├── detroit-1.svg
│   │   ├── detroit-2.svg
│   │   ├── dijon-1.svg
│   │   ├── dijon-2.svg
│   │   ├── donington-1.svg
│   │   ├── east-london-1.svg
│   │   ├── estoril-1.svg
│   │   ├── estoril-2.svg
│   │   ├── fuji-1.svg
│   │   ├── fuji-2.svg
│   │   ├── hockenheimring-1.svg
│   │   ├── hockenheimring-2.svg
│   │   ├── hockenheimring-3.svg
│   │   ├── hockenheimring-4.svg
│   │   ├── hungaroring-1.svg
│   │   ├── hungaroring-2.svg
│   │   ├── hungaroring-3.svg
│   │   ├── imola-1.svg
│   │   ├── imola-2.svg
│   │   ├── imola-3.svg
│   │   ├── indianapolis-1.svg
│   │   ├── indianapolis-2.svg
│   │   ├── interlagos-1.svg
│   │   ├── interlagos-2.svg
│   │   ├── istanbul-1.svg
│   │   ├── jacarepagua-1.svg
│   │   ├── jarama-1.svg
│   │   ├── jarama-2.svg
│   │   ├── jeddah-1.svg
│   │   ├── jerez-1.svg
│   │   ├── jerez-2.svg
│   │   ├── kyalami-1.svg
│   │   ├── kyalami-2.svg
│   │   ├── las-vegas-1.svg
│   │   ├── long-beach-1.svg
│   │   ├── long-beach-2.svg
│   │   ├── long-beach-3.svg
│   │   ├── lusail-1.svg
│   │   ├── madring-1.svg
│   │   ├── magny-cours-1.svg
│   │   ├── magny-cours-2.svg
│   │   ├── magny-cours-3.svg
│   │   ├── marina-bay-1.svg
│   │   ├── marina-bay-2.svg
│   │   ├── marina-bay-3.svg
│   │   ├── marina-bay-4.svg
│   │   ├── melbourne-1.svg
│   │   ├── melbourne-2.svg
│   │   ├── mexico-city-1.svg
│   │   ├── mexico-city-2.svg
│   │   ├── mexico-city-3.svg
│   │   ├── miami-1.svg
│   │   ├── monaco-1.svg
│   │   ├── monaco-2.svg
│   │   ├── monaco-3.svg
│   │   ├── monaco-4.svg
│   │   ├── monaco-5.svg
│   │   ├── monaco-6.svg
│   │   ├── monsanto-1.svg
│   │   ├── mont-tremblant-1.svg
│   │   ├── montjuic-1.svg
│   │   ├── montreal-1.svg
│   │   ├── montreal-2.svg
│   │   ├── montreal-3.svg
│   │   ├── montreal-4.svg
│   │   ├── montreal-5.svg
│   │   ├── montreal-6.svg
│   │   ├── monza-1.svg
│   │   ├── monza-2.svg
│   │   ├── monza-3.svg
│   │   ├── monza-4.svg
│   │   ├── monza-5.svg
│   │   ├── monza-6.svg
│   │   ├── monza-7.svg
│   │   ├── mosport-1.svg
│   │   ├── mugello-1.svg
│   │   ├── nivelles-1.svg
│   │   ├── nurburgring-1.svg
│   │   ├── nurburgring-2.svg
│   │   ├── nurburgring-3.svg
│   │   ├── nurburgring-4.svg
│   │   ├── paul-ricard-1.svg
│   │   ├── paul-ricard-2.svg
│   │   ├── paul-ricard-3.svg
│   │   ├── pedralbes-1.svg
│   │   ├── pescara-1.svg
│   │   ├── phoenix-1.svg
│   │   ├── phoenix-2.svg
│   │   ├── portimao-1.svg
│   │   ├── porto-1.svg
│   │   ├── reims-1.svg
│   │   ├── reims-2.svg
│   │   ├── riverside-1.svg
│   │   ├── rouen-1.svg
│   │   ├── rouen-2.svg
│   │   ├── sebring-1.svg
│   │   ├── sepang-1.svg
│   │   ├── shanghai-1.svg
│   │   ├── silverstone-1.svg
│   │   ├── silverstone-2.svg
│   │   ├── silverstone-3.svg
│   │   ├── silverstone-4.svg
│   │   ├── silverstone-5.svg
│   │   ├── silverstone-6.svg
│   │   ├── silverstone-7.svg
│   │   ├── silverstone-8.svg
│   │   ├── sochi-1.svg
│   │   ├── spa-francorchamps-1.svg
│   │   ├── spa-francorchamps-2.svg
│   │   ├── spa-francorchamps-3.svg
│   │   ├── spa-francorchamps-4.svg
│   │   ├── spielberg-1.svg
│   │   ├── spielberg-2.svg
│   │   ├── spielberg-3.svg
│   │   ├── suzuka-1.svg
│   │   ├── suzuka-2.svg
│   │   ├── valencia-1.svg
│   │   ├── watkins-glen-1.svg
│   │   ├── watkins-glen-2.svg
│   │   ├── watkins-glen-3.svg
│   │   ├── yas-marina-1.svg
│   │   ├── yas-marina-2.svg
│   │   ├── yeongam-1.svg
│   │   ├── zandvoort-1.svg
│   │   ├── zandvoort-2.svg
│   │   ├── zandvoort-3.svg
│   │   ├── zandvoort-4.svg
│   │   ├── zandvoort-5.svg
│   │   ├── zeltweg-1.svg
│   │   ├── zolder-1.svg
│   │   └── zolder-2.svg
│   ├── F1_CIRCUITS_LICENCE.txt
│   ├── ref image.png
│   └── TRACK_LAYOUT_SEASONS.md
├── trophy/
│   ├── 1st.png
│   ├── 2nd.png
│   └── 3rd.png
├── tyres/
│   ├── tyre life/
│   │   ├── full wet/
│   │   │   ├── FL - full wet.png
│   │   │   ├── FR - full wet.png
│   │   │   ├── RL - full wet.png
│   │   │   └── RR - full wet.png
│   │   ├── hard/
│   │   │   ├── FL - hard.png
│   │   │   ├── FR - hard.png
│   │   │   ├── RL - hard.png
│   │   │   └── RR - hard.png
│   │   ├── intermediate/
│   │   │   ├── FL - intermediate.png
│   │   │   ├── FR - intermediate.png
│   │   │   ├── RL - intermediate.png
│   │   │   └── RR - intermediate.png
│   │   ├── medium/
│   │   │   ├── FL - medium.png
│   │   │   ├── FR - medium.png
│   │   │   ├── RL - medium.png
│   │   │   └── RR - medium.png
│   │   └── soft/
│   │       ├── FL - soft.png
│   │       ├── FR - soft.png
│   │       ├── RL - soft.png
│   │       └── RR - soft.png
│   ├── full wet.png
│   ├── hard.png
│   ├── intermediate.png
│   ├── medium.png
│   └── soft.png
├── videos/
│   ├── Background.mp4
│   ├── main_menu_1080p.mp4
│   └── main_menu_background.mp4
├── wallpapers/
│   └── 1.png
├── background.png
├── Main Menu.png
└── README.md
```

</details>

<details>
<summary><code>data/</code> · 13 files</summary>

```text
data/
├── fixtures/
│   ├── invalid/
│   │   ├── invalid_empty_driver.f1r
│   │   ├── invalid_lap_number.f1r
│   │   ├── invalid_negative_speed.f1r
│   │   ├── invalid_negative_timestamp.f1r
│   │   ├── invalid_out_of_bounds.f1r
│   │   ├── invalid_race_position.f1r
│   │   ├── invalid_unordered_timestamp.f1r
│   │   ├── missing_mandatory.f1r
│   │   ├── truncated.f1r
│   │   └── wrong_extension.json
│   └── valid/
│       └── silverstone_replay.f1r
├── handmade/
│   └── track data.json
└── README.md
```

</details>

<details>
<summary><code>database/</code> · 10 files</summary>

```text
database/
├── cache/
│   └── catalogue/
│       ├── 2018.json
│       ├── 2019.json
│       ├── 2020.json
│       ├── 2021.json
│       ├── 2022.json
│       ├── 2023.json
│       ├── 2024.json
│       ├── 2025.json
│       └── 2026.json
└── README.md
```

</details>

<details>
<summary><code>f1_replay/</code> · 334 files</summary>

```text
f1_replay/
├── docs/
│   ├── proposals/
│   │   ├── F1R_FIELD_INVENTORY.md
│   │   ├── F1R_V2_DRAFT.md
│   │   └── F1R_V2_PLAN.md
│   └── releases/
│       ├── banners/
│       │   ├── vb1.1.0-farina.webp
│       │   ├── vb1.2.0-villeneuve.webp
│       │   └── vb1.3.0-hamilton.webp
│       ├── vb1.1.0.md
│       ├── vb1.2.0.md
│       ├── vb1.3.0.md
│       └── vb1.3.1.md
├── packages/
│   └── f1r/
│       ├── src/
│       │   └── f1r/
│       │       ├── __init__.py
│       │       ├── __main__.py
│       │       ├── checks.py
│       │       ├── document.py
│       │       ├── errors.py
│       │       ├── friendly.py
│       │       ├── manifest.py
│       │       ├── reader.py
│       │       ├── registry.py
│       │       ├── schema.py
│       │       ├── summary.py
│       │       └── writer.py
│       ├── tests/
│       │   ├── conftest.py
│       │   ├── test_f1r_boundary.py
│       │   ├── test_f1r_hostile.py
│       │   ├── test_f1r_reader.py
│       │   ├── test_f1r_registry.py
│       │   ├── test_f1r_review_fixes.py
│       │   ├── test_f1r_writer.py
│       │   ├── test_friendly.py
│       │   ├── test_pandas.py
│       │   └── test_summary_cli.py
│       ├── LICENSE
│       ├── pyproject.toml
│       └── README.md
├── schemas/
│   └── f1r.schema.json
├── src/
│   └── f1_replay/
│       ├── analysis/
│       │   └── __init__.py
│       ├── database/
│       │   ├── migrations/
│       │   │   ├── 001_replay_store.sql
│       │   │   ├── 002_query_indexes.sql
│       │   │   ├── 003_allow_simultaneous_weather.sql
│       │   │   ├── 004_session_contract.sql
│       │   │   ├── 005_corrections_history.sql
│       │   │   ├── 006_save_attempts.sql
│       │   │   └── __init__.py
│       │   ├── __init__.py
│       │   ├── cli.py
│       │   ├── config.py
│       │   ├── connection.py
│       │   ├── corrections.py
│       │   ├── history.py
│       │   ├── management.py
│       │   ├── migration_runner.py
│       │   ├── payload_contract.py
│       │   ├── query_repository.py
│       │   ├── replay_repository.py
│       │   ├── save_attempts.py
│       │   ├── schema.py
│       │   └── setup.py
│       ├── errors/
│       │   ├── __init__.py
│       │   ├── database.py
│       │   └── f1r_errors.py
│       ├── export/
│       │   ├── __init__.py
│       │   ├── f1r_export.py
│       │   ├── f1r_v2_adapter.py
│       │   └── track_json.py
│       ├── importers/
│       │   ├── __init__.py
│       │   ├── circuit_geometry.py
│       │   ├── database_first_replay_loader.py
│       │   ├── f1r_importer.py
│       │   ├── f1r_v2_adapter.py
│       │   ├── fastf1_access.py
│       │   ├── race_catalog.py
│       │   ├── race_details.py
│       │   ├── race_timing.py
│       │   ├── replay_session_cache.py
│       │   ├── replay_session_composer.py
│       │   ├── replay_session_loader.py
│       │   ├── request_replay_loader.py
│       │   └── saved_race_catalog.py
│       ├── models/
│       │   ├── __init__.py
│       │   ├── circuit.py
│       │   ├── driver.py
│       │   ├── driver_view.py
│       │   ├── generated_track_sample.py
│       │   ├── race.py
│       │   ├── race_entry.py
│       │   ├── race_event.py
│       │   ├── race_timing.py
│       │   ├── replay_completion.py
│       │   ├── replay_loading.py
│       │   ├── replay_page.py
│       │   ├── replay_sample.py
│       │   ├── replay_session.py
│       │   ├── replay_state.py
│       │   ├── sector_timing.py
│       │   ├── session_identity.py
│       │   ├── track_control_point.py
│       │   └── weather_condition.py
│       ├── replay/
│       │   ├── completion/
│       │   │   ├── __init__.py
│       │   │   └── result_builder.py
│       │   ├── sectors/
│       │   │   ├── __init__.py
│       │   │   └── live_sector_timing.py
│       │   ├── __init__.py
│       │   ├── authenticated_pickle.py
│       │   ├── cache_security.py
│       │   ├── commit_gate.py
│       │   ├── driver_focus_controller.py
│       │   ├── driver_status_manager.py
│       │   ├── driver_view_adapter.py
│       │   ├── load_controller.py
│       │   ├── loading_words.py
│       │   ├── page_controller.py
│       │   ├── race_flag_presentation.py
│       │   ├── race_state_timeline.py
│       │   ├── result_artifact.py
│       │   ├── session_planner.py
│       │   ├── start_positions.py
│       │   └── timing_tower_position_changes.py
│       ├── services/
│       │   └── catalogue_service.py
│       ├── timing/
│       │   ├── __init__.py
│       │   ├── data_source.py
│       │   ├── demo_timing_source.py
│       │   ├── driver_lifecycle.py
│       │   ├── driver_numbers.py
│       │   ├── gap_calculation.py
│       │   ├── interval_calculation.py
│       │   └── race_timing.py
│       ├── tools/
│       │   ├── __init__.py
│       │   └── timing_tower_preview.py
│       ├── track/
│       │   ├── __init__.py
│       │   ├── boundary_builder.py
│       │   ├── catmull_rom.py
│       │   ├── circuit_geometry.py
│       │   ├── distance_calculator.py
│       │   ├── track_generator.py
│       │   └── vector_math.py
│       ├── ui/
│       │   ├── components/
│       │   │   ├── driver_view/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── car_renderer.py
│       │   │   │   ├── car_stage.py
│       │   │   │   ├── last_lap_card.py
│       │   │   │   ├── primitives.py
│       │   │   │   ├── replay_footer.py
│       │   │   │   ├── rival_panel.py
│       │   │   │   ├── sector_times_card.py
│       │   │   │   ├── session_details.py
│       │   │   │   ├── session_rail.py
│       │   │   │   ├── speed_card.py
│       │   │   │   ├── telemetry_rail.py
│       │   │   │   ├── trend_graph.py
│       │   │   │   ├── tyre_compound_card.py
│       │   │   │   ├── tyre_life_panel.py
│       │   │   │   ├── weather_panel.py
│       │   │   │   └── wheel_animation.py
│       │   │   ├── race_replay/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── circuit_renderer.py
│       │   │   │   ├── controls.py
│       │   │   │   ├── driver_marker_callout.py
│       │   │   │   ├── qualifying_timeline.py
│       │   │   │   ├── qualifying_timing_tower.py
│       │   │   │   ├── race_timing_tower.py
│       │   │   │   ├── sector_progress_pills.py
│       │   │   │   ├── selected_driver_summary.py
│       │   │   │   ├── session_information.py
│       │   │   │   ├── sprint_timing_tower.py
│       │   │   │   ├── timing_tower.py
│       │   │   │   ├── timing_tower_driver_badge.py
│       │   │   │   ├── timing_tower_mode.py
│       │   │   │   ├── timing_tower_position_marker.py
│       │   │   │   ├── timing_tower_race_status.py
│       │   │   │   └── track_viewport.py
│       │   │   ├── replay_pause/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── hero.py
│       │   │   │   └── menu.py
│       │   │   ├── replay_results/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── classification_table.py
│       │   │   │   ├── completion_scene.py
│       │   │   │   ├── header.py
│       │   │   │   ├── image_cache.py
│       │   │   │   ├── podium.py
│       │   │   │   ├── result_actions.py
│       │   │   │   ├── result_statistics.py
│       │   │   │   └── trophy_layer.py
│       │   │   ├── __init__.py
│       │   │   ├── back_button.py
│       │   │   ├── button.py
│       │   │   ├── shared_replay_controls.py
│       │   │   └── video_background.py
│       │   ├── screens/
│       │   │   ├── database_popups/
│       │   │   │   ├── __init__.py
│       │   │   │   ├── delete_popup.py
│       │   │   │   └── rebuild_popup.py
│       │   │   ├── __init__.py
│       │   │   ├── database_management.py
│       │   │   ├── driver_view.py
│       │   │   ├── main_menu.py
│       │   │   ├── race_details.py
│       │   │   ├── race_replay.py
│       │   │   ├── random_race.py
│       │   │   ├── recent_sessions.py
│       │   │   ├── replay_loading.py
│       │   │   ├── replay_pause.py
│       │   │   ├── replay_ready.py
│       │   │   ├── replay_results.py
│       │   │   ├── replay_save_popup.py
│       │   │   ├── replay_transition.py
│       │   │   ├── settings.py
│       │   │   ├── start_menu.py
│       │   │   └── start_race_popup.py
│       │   ├── __init__.py
│       │   ├── app.py
│       │   ├── app_settings.py
│       │   ├── assets.py
│       │   ├── car_models.py
│       │   ├── country_flags.py
│       │   ├── race_details_data.py
│       │   ├── replay_driver_transition.py
│       │   ├── replay_pause_context.py
│       │   ├── replay_theme.py
│       │   ├── svg_images.py
│       │   ├── track_layouts.py
│       │   └── window_config.py
│       ├── validation/
│       │   ├── __init__.py
│       │   ├── race_data_validator.py
│       │   ├── track_data_validator.py
│       │   └── validation_result.py
│       ├── __init__.py
│       ├── __main__.py
│       └── temp_test_catmull_rom.py
├── tests/
│   ├── fixtures/
│   │   └── f1r/
│   │       └── valid_silverstone.f1r
│   ├── integration/
│   │   └── test_postgresql_replay_round_trip.py
│   ├── unit/
│   │   ├── f1r_v2_fixtures.py
│   │   ├── test_app_settings.py
│   │   ├── test_authenticated_pickle.py
│   │   ├── test_back_button.py
│   │   ├── test_boundary_builder.py
│   │   ├── test_button.py
│   │   ├── test_car_stage.py
│   │   ├── test_catmull_rom.py
│   │   ├── test_circuit_geometry.py
│   │   ├── test_commit_gate.py
│   │   ├── test_country_flags.py
│   │   ├── test_database_config.py
│   │   ├── test_database_connection.py
│   │   ├── test_database_management_panel.py
│   │   ├── test_database_migrations.py
│   │   ├── test_database_partial_loader.py
│   │   ├── test_database_schema.py
│   │   ├── test_distance_calculator.py
│   │   ├── test_driver_focus_controller.py
│   │   ├── test_driver_lifecycle.py
│   │   ├── test_driver_metric_cards.py
│   │   ├── test_driver_numbers.py
│   │   ├── test_driver_trend_graph.py
│   │   ├── test_driver_view.py
│   │   ├── test_driver_view_adapter.py
│   │   ├── test_f1r_format.py
│   │   ├── test_f1r_v1_conversion.py
│   │   ├── test_f1r_v2_export.py
│   │   ├── test_f1r_v2_import.py
│   │   ├── test_fastf1_access.py
│   │   ├── test_live_sector_timing.py
│   │   ├── test_loading_words.py
│   │   ├── test_main_menu.py
│   │   ├── test_p1_race_states.py
│   │   ├── test_query_repository.py
│   │   ├── test_race_catalog.py
│   │   ├── test_race_data_validator.py
│   │   ├── test_race_details.py
│   │   ├── test_race_details_importer.py
│   │   ├── test_race_replay_screen.py
│   │   ├── test_race_timing_p1.py
│   │   ├── test_random_metadata.py
│   │   ├── test_recent_sessions_ui.py
│   │   ├── test_replay_app_handoff.py
│   │   ├── test_replay_completion.py
│   │   ├── test_replay_controls.py
│   │   ├── test_replay_driver_transition.py
│   │   ├── test_replay_load_controller.py
│   │   ├── test_replay_loading_screen.py
│   │   ├── test_replay_page_controller.py
│   │   ├── test_replay_pause_screen.py
│   │   ├── test_replay_repository_session.py
│   │   ├── test_replay_request_boundary.py
│   │   ├── test_replay_session_cache.py
│   │   ├── test_replay_session_loader.py
│   │   ├── test_replay_session_models.py
│   │   ├── test_replay_session_planner.py
│   │   ├── test_result_artifact.py
│   │   ├── test_saved_replay_timezone.py
│   │   ├── test_sector_presentations.py
│   │   ├── test_selected_driver_summary.py
│   │   ├── test_session_information.py
│   │   ├── test_settings_screen.py
│   │   ├── test_start_menu.py
│   │   ├── test_start_menu_sections.py
│   │   ├── test_start_race_popup.py
│   │   ├── test_timing_calculations.py
│   │   ├── test_timing_tower.py
│   │   ├── test_timing_tower_preview.py
│   │   ├── test_track_data_validator.py
│   │   ├── test_track_generator.py
│   │   ├── test_track_json_export.py
│   │   ├── test_track_layouts.py
│   │   ├── test_track_viewport.py
│   │   ├── test_vector_math.py
│   │   ├── test_version.py
│   │   ├── test_video_background.py
│   │   └── test_wheel_animation.py
│   └── README.md
├── tools/
│   ├── vscode-f1r/
│   │   ├── icons/
│   │   │   └── f1-logo.png
│   │   ├── src/
│   │   │   ├── extension.js
│   │   │   ├── f1rReader.js
│   │   │   ├── render.js
│   │   │   └── zip.js
│   │   ├── syntaxes/
│   │   │   └── f1r.tmLanguage.json
│   │   ├── test/
│   │   │   ├── f1rReader.test.js
│   │   │   ├── make_fixtures.py
│   │   │   └── render.test.js
│   │   ├── CHANGELOG.md
│   │   ├── language-configuration.json
│   │   ├── package.json
│   │   ├── package_vsix.py
│   │   └── readme.md
│   └── f1r_size_check.py
├── .env.example
├── .gitignore
├── ACKNOWLEDGEMENTS.md
├── f1_replay.spec
├── F1_REPLAY_EXPORT_CAPABILITIES.md
├── F1_REPLAY_LOADING_PIPELINE.md
├── F1_REPLAY_SYSTEM_ANALYSIS.md
├── LICENSE
├── NOTICE
├── pyproject.toml
├── README.md
└── requirements.txt
```

</details>

## Building Custom Telemetry Windows

There is no in-app editor for creating arbitrary telemetry windows. Driver View currently provides built-in telemetry graphs that can be zoomed and panned to inspect a time range.

For code changes, start with the [Driver View graph](f1_replay/src/f1_replay/ui/components/driver_view/trend_graph.py), the [Driver View screen](f1_replay/src/f1_replay/ui/screens/driver_view.py), and the [`DriverViewFrame` model](f1_replay/src/f1_replay/models/driver_view.py). Keep new display data in the frame/model flow, add rendering and input handling in the relevant UI component, and cover the behavior with focused tests.

![Driver View Gif](assets/Gif/Driver.gif)

## Customization

Use the application's **Settings** screen for available account and database options. Visual assets live under `assets`; the asset folders and licensing notes are documented in [assets/README.md](assets/README.md) and [the acknowledgements](f1_replay/ACKNOWLEDGEMENTS.md). Keep asset paths and filenames consistent with the code that loads them.

## Contributing

This is an NEA project. For a change, keep the scope focused, preserve existing behavior, and add or update tests for changed functionality. Run the tests from the `f1_replay` directory:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

If you plan to contribute through GitHub, describe the change and how it was tested. Do not include passwords, F1 authentication tokens, or private database configuration in commits.

## Known Issues

- Practice session replay is not currently supported.
- Online catalogue merging is incomplete.
- Search and statistics are command-line only, and the `f1r` package is not on PyPI yet.
- Replay details depend on provider data quality and availability.
- The 2026 3D cars are team model presentations; their baked-in livery numbers and tyre markings do not change to match replay telemetry.

## 📝 License

F1 Replay's source code is licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for what the licence does not cover.

The licence covers the code only. It grants no rights to Formula 1, F1, FIA or F1 TV names and logos, to team and driver names, or to race data obtained through FastF1. Third-party assets keep their own licences: sources are listed in [f1_replay/ACKNOWLEDGEMENTS.md](f1_replay/ACKNOWLEDGEMENTS.md), and the track artwork's licence is kept with the assets.

Contributions are accepted under the same licence; see [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

## ⚠️ Disclaimer

This is an independent educational project and is not affiliated with, endorsed by, or sponsored by Formula 1, the FIA, F1 TV, or any team. Formula 1, team and driver names, marks and logos belong to their respective owners. FastF1 data access may require an F1 TV subscription and is intended for personal, non-commercial use; do not redistribute exported timing data.

**The Replay works better for the current 2026 season and beyond, optimisation and improvement updates will be enforced in later versions**

## References

The following design references are kept with the project:

### Track reference design

![Track reference design](assets/Tracks/ref%20image.png)

[Open the track reference image](assets/Tracks/ref%20image.png)

### Yellow & Red Flag

![Track Red Gif](assets/Gif/Flag.gif)

[Open the Yellow & Red Flag Gif](assets/Gif/Flag.gif)

## Further reading

- [Loading pipeline](f1_replay/F1_REPLAY_LOADING_PIPELINE.md)
- [System analysis](f1_replay/F1_REPLAY_SYSTEM_ANALYSIS.md)
- [Export capabilities](f1_replay/F1_REPLAY_EXPORT_CAPABILITIES.md)
- [Tests](f1_replay/tests/README.md)
- [`f1r` package](f1_replay/packages/f1r/README.md)
- [Changelog](CHANGELOG.md)
- [Release notes](f1_replay/docs/releases/)
- [Sources and acknowledgements](f1_replay/ACKNOWLEDGEMENTS.md)

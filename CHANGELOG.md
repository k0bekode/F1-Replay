# Changelog

All notable changes to F1 Replay are listed here, newest first.
Versions follow [Semantic Versioning](https://semver.org/):
MAJOR for changes that break saved data or remove features, MINOR for new
features, PATCH for bug fixes only.

When releasing, add a section headed with the release tag, for example
`## [v1.1.0] - YYYY-MM-DD` or, for a beta, `## [vb1.1.0] - YYYY-MM-DD`. The
release workflow copies that section into the GitHub release notes.

## [Unreleased]

## [vb1.3.1] - 2026-12-09

Hamilton. Release notes: `f1_replay/docs/releases/vb1.3.1.md`.

### Changed
- The betas are renumbered as minor versions: vb1.0.1, vb1.0.2 and vb1.0.3
  are now vb1.1.0 Farina, vb1.2.0 Villeneuve and vb1.3.0 Hamilton. Their
  release notes, banners and build names moved with them. A patch keeps the
  build name of its minor release, so vb1.3.1 is still Hamilton.
- The README and every release explain how to open the unsigned builds:
  **Open Anyway** in macOS Privacy & Security (or clearing the download
  quarantine), and **More info → Run anyway** on Windows.
- Working docs and the NEA write-up are no longer tracked; only
  `f1_replay/docs/proposals` and `f1_replay/docs/releases` stay in the repository.
  Acknowledgements moved to `f1_replay/ACKNOWLEDGEMENTS.md`.

### Fixed
- The download tables named the Windows program `F1 Replay.exe`; it is
  `F1-Replay.exe` inside the `F1 Replay` folder. macOS no longer opens
  unsigned apps from right-click → Open, so that step was replaced.

## [vb1.3.0] - 2026-12-04

Hamilton. Release notes: `f1_replay/docs/releases/vb1.3.0.md`.

### Added
- `import f1r`: `f1r.load` and `f1r.save`, with `Replay`, `Session` and
  `Driver` objects. Missing samples come back masked, never as 0.
- `to_pandas()` on sessions and drivers (optional `f1r[pandas]` extra).
- `f1r info` and `f1r verify` on the command line.
- `f1-replay-db search`: find saved races by driver, circuit or country, race
  name, air temperature range or race control event. Filters are
  parameterised and combined with AND.
- `f1-replay-db stats`: average speed per driver, top speed per lap and race
  control events per session.
- **Send feedback** button in **Settings → About**, which opens the beta form.

### Changed
- The `f1r` package moved to `f1_replay/packages/f1r` and installs on its own
  (`pip install -e f1_replay/packages/f1r`). The app depends on `f1r>=2.1,<3`.
- Tagged releases are saved as drafts until they are published by hand.

### Fixed
- A document returned by `f1r.read_document` could not be written again.
- Two track geometry tests failed under pytest 9.

## [vb1.2.0] - 2026-12-04

Villeneuve. Release notes: `f1_replay/docs/releases/vb1.2.0.md`.

### Added
- `.f1r` v2 format (`f1r.v2`). A v2 file is a ZIP package with a JSON manifest and
  typed NumPy columns for every telemetry channel. It keeps every session of a
  weekend, plus timing records, events, weather, tyres, pit visits, circuit
  geometry and provenance (including whether the data is synthetic), with a
  SHA-256 for every part. A reader can load one driver's channel without
  decoding the rest. Missing values stay missing instead of becoming 0 or 1.
  On a synthetic 20-driver race, v2 files were about 36 times smaller than v1
  (4.2 MiB against 152 MiB) and loaded about 3.5 times faster.
- Standalone `f1r` Python package (needs only NumPy) for reading and writing
  v2 files without the rest of the app.
- `convert_v1_to_v2` turns a v1 file into v2 and lists what v1 could not hold.
- `tools/f1r_size_check.py` compares v1 and v2 size and load time on synthetic data.
- VS Code extension that previews what is inside an `.f1r` file.

### Changed
- `export_f1r` now writes v2. Exporting a single session needs
  `event=(season, round_number, event_name)` instead of assuming 2026, round 1.
  `import_f1r` detects v2 automatically and still imports v1 files unchanged.

## [vb1.1.0] - 2026-12-04

Farina. Release notes: `f1_replay/docs/releases/vb1.1.0.md`.

### Added
- Build nicknames: the main menu and **Settings → About** show the build's
  name in its colour (Farina, Villeneuve, Hamilton).

## [vb1.0.0] - 2026-11-24

First beta of F1 Replay 1.0.0, with desktop builds for Windows, macOS and
Linux. This is a test release: please report problems using the bug report
form. Only the Windows build has been tried so far; the macOS and Linux builds
are untested. The builds are not code-signed, so Windows and macOS may warn
when you first open them.

### Added
- Race replay with track map, timing tower, Driver View and interactive cars.
- Loading of sessions through FastF1, with saved replays in PostgreSQL.
- F1 account sign-in from Settings, Account, which opens the browser, times
  out after 5 minutes and can be cancelled.
- Desktop executable built with PyInstaller, published from GitHub Actions.
- Design documents for a future `.f1r` v2 format: field inventory, draft
  contract and evaluation plan (in `f1_replay/docs/proposals/`). v2 is not
  implemented.

### Fixed
- The packaged app can load races (the loader worker now starts correctly).
- The database migrations are included in the packaged app.
- Sign-in works in the packaged app, which has no console.
- `.f1r` import accepted any version starting with `f1r.` (such as `f1r.v2`)
  and read it as v1. It now accepts only `f1r.v1` and rejects anything else
  with a clear "unsupported format version" error.

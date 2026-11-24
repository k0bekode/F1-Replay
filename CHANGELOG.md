# Changelog

All notable changes to F1 Replay are listed here, newest first.
Versions follow [Semantic Versioning](https://semver.org/):
MAJOR for changes that break saved data or remove features, MINOR for new
features, PATCH for bug fixes only.

When releasing, add a section headed `## [x.y.z] - YYYY-MM-DD` (or
`## [x.y.z-beta.n] - YYYY-MM-DD`). The release workflow copies that section
into the GitHub release notes.

## [Unreleased]

## [1.0.0] - 2026-11-24

First public release, with desktop builds for Windows, macOS and Linux.

### Added
- Race replay with track map, timing tower, Driver View and interactive cars.
- Loading of sessions through FastF1, with saved replays in PostgreSQL.
- F1 account sign-in from Settings, Account, which opens the browser, times
  out after 5 minutes and can be cancelled.
- Desktop executable built with PyInstaller, published from GitHub Actions.

### Fixed
- The packaged app can load races (the loader worker now starts correctly).
- The database migrations are included in the packaged app.
- Sign-in works in the packaged app, which has no console.

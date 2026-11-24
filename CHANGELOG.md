# Changelog

All notable changes to F1 Replay are listed here, newest first.
Versions follow [Semantic Versioning](https://semver.org/):
MAJOR for changes that break saved data or remove features, MINOR for new
features, PATCH for bug fixes only.

When releasing, add a section headed with the release tag, for example
`## [v1.1.0] - YYYY-MM-DD` or, for a beta, `## [vb1.1.0] - YYYY-MM-DD`. The
release workflow copies that section into the GitHub release notes.

## [Unreleased]

### Added
- Design documents for a future `.f1r` v2 format: field inventory, draft
  contract and evaluation plan (in `f1_replay/docs/proposals/`). v2 is not implemented.

### Fixed
- `.f1r` import accepted any version starting with `f1r.` (such as `f1r.v2`)
  and read it as v1. It now accepts only `f1r.v1` and rejects anything else
  with a clear "unsupported format version" error.

## [v1.0.0] - 2026-11-24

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

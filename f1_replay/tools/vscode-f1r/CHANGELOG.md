# Changelog

## 2.0.0 - 2026-11-27

### Added
- Read-only preview for f1r.v2 files. It shows the event, sessions, drivers, channels, event tables, geometry and provenance, plus a SHA-256 check of every part.
- A warning banner for synthetic, mixed or unknown-source data.
- Legacy f1r.v1 files show a short summary and a hint to use `convert_v1_to_v2`, with an **Open as text** button.

### Changed
- The display name is now ".f1r F1 Replay Preview & Icon", and the extension needs VS Code 1.75 or later.
- The source now lives in the F1 Replay repository (`f1_replay/tools/vscode-f1r/`).

## 1.0.0 - 2026-11-16

- F1 Replay file icon and JSON syntax highlighting for `.f1r` files.

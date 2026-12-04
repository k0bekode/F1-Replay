# .f1r F1 Replay Preview & Icon

A VS Code extension for F1 Replay's `.f1r` race replay files.

- **Read-only preview of f1r.v2 files.** Opening a `.f1r` file shows a summary page:
  - the event, its season, round and scope;
  - each session's circuit, scheduled start, duration, laps, weather and event tables;
  - every driver with their number, grid slot, sample count, channels and tables, and whether they did not start or started from the pit lane;
  - provenance, with a clear warning when the data is **synthetic** or of unknown source;
  - a **SHA-256 check of every part**, naming any part that is corrupt or was changed.
- **Legacy f1r.v1 JSON files** open in the same preview with a note on converting them. **Open as text** shows the JSON with syntax highlighting.
- **The F1 Replay file icon** for `.f1r` files.

The preview never writes to the file. It reads the manifest and checks hashes, but it does not validate the data values; use `f1r.read_document()` or `import_f1r()` for that. The channels are listed in the `f1r` package README (`f1_replay/packages/f1r/README.md`).

To view a file as raw text instead, right-click it and choose **Open With… → Text Editor**.

## Development

The source lives in `f1_replay/tools/vscode-f1r/` and has no npm dependencies; it uses only Node's built-ins.

```powershell
node --test test/*.test.js
```

Regenerate the synthetic test fixtures from the Python reference writer, from `f1_replay/`:

```powershell
.venv/Scripts/python.exe tools/vscode-f1r/test/make_fixtures.py
```

Build the `.vsix` and install it, from `f1_replay/tools/vscode-f1r/`:

```powershell
python package_vsix.py
```

```powershell
code --install-extension f1r-syntax-2.0.0.vsix --force
```

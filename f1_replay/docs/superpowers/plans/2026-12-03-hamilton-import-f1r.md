# Hamilton (vb1.0.3): `import f1r` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship vb1.0.3 Hamilton: anyone can `pip install f1r`, then `import f1r` and read a `.f1r` replay in a few lines, the way they would use pandas or FastF1, without installing F1 Replay; plus the missing database searches and aggregate queries, green tests, and a Send feedback button.

**Architecture:** The `f1r` package already exists in `f1_replay/src/f1r` and only needs NumPy, but it is installed as part of the app and its API is low level (manifest dicts, `(values, valid)` tuples). This plan (1) moves it to its own project, `f1_replay/packages/f1r`, with its own `pyproject.toml`, so it can be built and published alone; (2) adds a friendly layer on top (`f1r.load()` → `Replay` → `Session` → `Driver`) that leaves the existing low-level API unchanged; (3) adds optional pandas export, a summary function and a command-line tool. The app keeps using the low-level API and installs the package from the local folder.

**Tech Stack:** Python 3.11+, NumPy ≥ 1.26, setuptools, pytest; pandas optional (`f1r[pandas]`).

**Spec:** This plan (no separate spec). The user's request: "an edit to .f1r so people can import it using a simple `import f1r` and have an easy way to use it like others". File format reference: `docs/F1R_FORMAT.md` (local only, gitignored) and `src/f1r/__init__.py` docstring.

## Global Constraints

- Distribution name and import name are both `f1r`. (`pip index versions f1r` found nothing on PyPI on 2026-12-03; recheck before publishing.)
- Package version goes from `2.0.0` to `2.1.0`. The new API is additions only, so nothing that already uses `f1r.open`, `f1r.read_document` or `f1r.write_document` breaks.
- The file format does not change: still `f1r.v2`, revision 0, profile `zip-npy-columns-v1`. Files written before and after this work are interchangeable.
- Runtime dependency: `numpy>=1.26` only. pandas is an optional extra and is imported only inside `to_pandas()`.
- The package must never import `f1_replay`.
- App version becomes `1.0.3b1` (vb1.0.3 Hamilton) in the last task. Before that, create branch `vb/1.0.2` if it does not exist (it already does, at commit f5481cb).
- Missing values are never shown as 0: in the friendly API a nullable channel comes back as a NumPy masked array (`numpy.ma.MaskedArray`) with invalid samples masked, and as `NaN`/`<NA>` in pandas.

## Review Focus

1. **A file with an empty driver** (a driver who did not start has zero samples): `driver.speed_kmh` should be an empty array and `to_pandas()` an empty frame, not an error. → Task 2 test `test_driver_with_no_samples`.
2. **A channel the file doesn't contain** (`driver.rpm` when that driver has only `timestamp`): a clear `AttributeError` naming the channel and listing the ones that exist, not a `KeyError` from deep inside. → Task 2 test `test_missing_channel_message_lists_available`.
3. **Asking for a session by a name that doesn't exist** (`replay["sprint"]` on a non-sprint weekend): a `KeyError` that lists the sessions in the file. → Task 4 test `test_unknown_session_lists_choices`.
4. **Driver codes in lower case** (`session["ver"]`): users will type this; it should work. → Task 3 test `test_driver_lookup_ignores_case`.
5. **Opening a v1 or a non-.f1r file with `f1r.load`**: the existing `f1r.errors` exception from the reader, with its message, not a NumPy or ZIP traceback. → Task 4 test `test_load_rejects_non_f1r_file`.

---

## File structure

```
f1_replay/packages/f1r/            ← new standalone project
  pyproject.toml                   name "f1r", deps numpy, extra [pandas], script f1r
  README.md                        quick start shown on PyPI
  LICENSE                          copy of the repo's Apache-2.0 licence
  src/f1r/                         moved from f1_replay/src/f1r (git mv)
    __init__.py                    + exports load, save, info, Replay, Session, Driver
    friendly.py                    NEW: Replay, Session, Driver, load, save
    summary.py                     NEW: info()
    __main__.py                    NEW: command line (python -m f1r / f1r)
    (checks, document, errors, manifest, reader, registry, schema, writer unchanged)
  tests/                           moved from f1_replay/tests/f1r_package
    test_friendly.py               NEW
    test_summary_cli.py            NEW
    test_pandas.py                 NEW
```

App side: `f1_replay/pyproject.toml`, `f1_replay.spec`, `.github/workflows/build-executables.yml`, `f1_replay/src/f1_replay/__init__.py`.

---

### Task 1: Move `f1r` into its own installable project

**Files:**
- Move: `f1_replay/src/f1r/` → `f1_replay/packages/f1r/src/f1r/` (`git mv`)
- Move: `f1_replay/tests/f1r_package/` → `f1_replay/packages/f1r/tests/` (`git mv`)
- Create: `f1_replay/packages/f1r/pyproject.toml`, `README.md` (one-paragraph placeholder; Task 6 fills it), `LICENSE` (copy of root `LICENSE`)
- Modify: `f1_replay/pyproject.toml`, `f1_replay/f1_replay.spec`, `.github/workflows/build-executables.yml`

**Interfaces:**
- Produces: an installable distribution `f1r` 2.1.0.dev0; `import f1r` works in the app after `pip install -e packages/f1r`.

- [ ] **Step 1:** `git mv` both folders. Delete any `__pycache__` left behind.
- [ ] **Step 2:** Write `packages/f1r/pyproject.toml`: setuptools build backend; `name = "f1r"`; dynamic version from `f1r.__version__`; `requires-python = ">=3.11"`; `dependencies = ["numpy>=1.26"]`; `[project.optional-dependencies] pandas = ["pandas>=2.0"]`, `dev = ["pytest>=8.0"]`; `[project.scripts] f1r = "f1r.__main__:main"`; licence Apache-2.0; `packages.find where = ["src"]`; `[tool.pytest.ini_options] testpaths = ["tests"]`. Set `f1r.__version__ = "2.1.0.dev0"`.
- [ ] **Step 3:** App `pyproject.toml`: add `"f1r>=2.1.0.dev0,<3"` to `dependencies`; set pytest `pythonpath = ["src", "packages/f1r/src"]`.
- [ ] **Step 4:** `f1_replay.spec`: `pathex=[str(project_root / "src"), str(project_root / "packages" / "f1r" / "src")]`.
- [ ] **Step 5:** Workflow install step becomes `python -m pip install -e ./packages/f1r -e ".[packaging]"`.
- [ ] **Step 6: Verify**
  Run: `pip install -e packages/f1r -e . ; pytest -q packages/f1r/tests` (from `f1_replay`), then `pytest -q`.
  Expected: the f1r tests pass in the new location; the full app suite gives the same result as before the move (945 passed, apart from the 2 known `pytest.approx` failures in the track tests).
- [ ] **Step 7: Commit** `refactor: move f1r into its own installable package`

### Task 2: `Driver`: channels as attributes, masked arrays, tables

**Files:** Create `packages/f1r/src/f1r/friendly.py`; Test `packages/f1r/tests/test_friendly.py`

**Interfaces:**
- Consumes: `F1RDriver` (`meta`, `channels: dict[str, Column]`, `tables`), `registry.DRIVER_CHANNELS`.
- Produces: `class Driver` with `Driver(raw: F1RDriver)` and:
  - `code: str`, `name: str | None`, `team: str | None`, `number: str | None`, `did_not_start: bool` (from `meta`)
  - `channels: list[str]`; `__getattr__(channel) -> np.ndarray | np.ma.MaskedArray`; `__getitem__(channel)` (same)
  - `laps -> list[dict]` (= `tables.get("lap_completions", [])`); `table(name) -> list[dict]`
  - `raw: F1RDriver`; `__repr__` → `<Driver VER Driver VER (Team), 5 samples>`

- [ ] **Step 1: Write the failing tests** (use `build_sample_document()` from the moved `conftest.py`):

```python
def test_driver_metadata(sample_document):
    ver = Driver(sample_document.sessions[0].drivers[0])
    assert (ver.code, ver.name, ver.team) == ("VER", "Driver VER", "Team")

def test_nullable_channel_is_masked_where_invalid(sample_document):
    speed = Driver(sample_document.sessions[0].drivers[0]).speed_kmh
    assert isinstance(speed, np.ma.MaskedArray)
    assert speed.mask.tolist() == [False, False, False, True, False]
    assert speed.compressed().tolist() == [0.0, 100.5, 200.25, 250.0]

def test_non_nullable_channel_is_plain_array(sample_document):
    t = Driver(sample_document.sessions[0].drivers[0]).timestamp
    assert type(t) is np.ndarray and t.tolist() == [0.0, 1.0, 2.0, 3.0, 4.0]

def test_item_access_matches_attribute(sample_document):
    ver = Driver(sample_document.sessions[0].drivers[0])
    assert ver["gear"].tolist() == ver.gear.tolist()

def test_missing_channel_message_lists_available(sample_document):
    ham = Driver(sample_document.sessions[1].drivers[0])
    with pytest.raises(AttributeError, match="rpm") as err:
        ham.rpm
    assert "timestamp" in str(err.value)

def test_driver_with_no_samples(sample_document):
    dns = Driver(sample_document.sessions[0].drivers[1])
    assert dns.did_not_start and dns.timestamp.size == 0

def test_laps_table(sample_document):
    assert Driver(sample_document.sessions[0].drivers[0]).laps[0]["lap_number"] == 1
```

- [ ] **Step 2:** Run `pytest packages/f1r/tests/test_friendly.py -v`. Expected: FAIL (`friendly` not found).
- [ ] **Step 3:** Implement `Driver` in `friendly.py`. Masked array: `np.ma.MaskedArray(values, mask=valid == 0)` when `valid is not None`, else the plain array. `__getattr__` must raise `AttributeError` for names starting with `_` straight away (so copying/pickling work).
- [ ] **Step 4:** Run the tests again. Expected: PASS.
- [ ] **Step 5: Commit** `feat(f1r): add friendly Driver view`

### Task 3: `Session`: drivers, weather, events, track

**Files:** Modify `friendly.py`; Test `test_friendly.py`

**Interfaces:**
- Consumes: `Driver` (Task 2), `F1RSession`.
- Produces: `class Session` with `Session(raw: F1RSession)` and:
  - `id: str` (`meta["session_id"]`), `type: str` (`meta["scheduled_session"]["session_type"]`, e.g. `"race"`), `event_name`, `circuit`, `country`, `duration_seconds`, `lap_count`
  - `drivers: list[Driver]`; `driver(code: str) -> Driver`; `__getitem__(code)`; `__iter__` over drivers; `__len__`
  - `weather -> dict[str, np.ndarray | np.ma.MaskedArray]`
  - `race_control -> list[dict]`, `track_status -> list[dict]` (session tables, `[]` if absent)
  - `track -> F1RGeometry | None`; `raw`; `__repr__` → `<Session qualifying: Test Grand Prix, 2 drivers>`

- [ ] **Step 1: Write the failing tests:**

```python
def test_session_basics(sample_document):
    s = Session(sample_document.sessions[0])
    assert (s.id, s.type, s.circuit, len(s)) == ("s0", "qualifying", "Test Circuit", 2)

def test_driver_lookup_ignores_case(sample_document):
    assert Session(sample_document.sessions[0])["ver"].code == "VER"

def test_unknown_driver_lists_codes(sample_document):
    with pytest.raises(KeyError, match="VER"):
        Session(sample_document.sessions[0])["ZZZ"]

def test_weather_is_masked(sample_document):
    air = Session(sample_document.sessions[0]).weather["air_temperature_c"]
    assert air.mask.tolist() == [False, True, False]

def test_race_control_and_track(sample_document):
    s = Session(sample_document.sessions[0])
    assert s.race_control[0]["flag"] == "YELLOW"
    assert s.track.arrays["centre_line"].shape == (4, 2)
    assert Session(sample_document.sessions[1]).track is None
```

- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement `Session` (match the code with `.upper()`; reuse the masked-array helper from Task 2). **Step 4:** Run; expect PASS.
- [ ] **Step 5: Commit** `feat(f1r): add friendly Session view`

### Task 4: `Replay`, `f1r.load()` and `f1r.save()`

**Files:** Modify `friendly.py`, `packages/f1r/src/f1r/__init__.py`; Test `test_friendly.py`

**Interfaces:**
- Consumes: `Session` (Task 3), `read_document`, `write_document`, `Limits`.
- Produces:
  - `load(path, *, limits: Limits = DEFAULT_LIMITS) -> Replay`: reads the whole file with `read_document` (files are small, about 4 MB for a full weekend)
  - `save(replay: Replay | F1RDocument, path) -> Path` (calls `write_document`)
  - `class Replay` with `season`, `round`, `event_name` (from `header["event"]`), `sessions: list[Session]`, `session(key) -> Session`, `__getitem__(key)` where `key` is a session id (`"s0"`), a type (`"race"`, case-insensitive; first match) or an int index; `__iter__`, `__len__`, `drivers -> list[str]` (unique codes across sessions, file order), `raw: F1RDocument`, `__repr__` → `<Replay 2026 R3 Test Grand Prix: qualifying, race>`
  - `__init__.py` exports `load`, `save`, `Replay`, `Session`, `Driver` (added to `__all__`); the docstring quick start shows `f1r.load` first.

- [ ] **Step 1: Write the failing tests:**

```python
def test_load_and_index(tmp_path, sample_document):
    path = f1r.write_document(sample_document, tmp_path / "t.f1r")
    replay = f1r.load(path)
    assert (replay.season, replay.round, len(replay)) == (2026, 3, 2)
    assert replay["race"].id == "s1" and replay["s0"].type == "qualifying" and replay[1].id == "s1"
    assert replay.drivers == ["VER", "DNS", "HAM"]

def test_unknown_session_lists_choices(tmp_path, sample_document):
    replay = f1r.load(f1r.write_document(sample_document, tmp_path / "t.f1r"))
    with pytest.raises(KeyError, match="qualifying"):
        replay["sprint"]

def test_save_round_trip(tmp_path, sample_document):
    replay = f1r.load(f1r.write_document(sample_document, tmp_path / "a.f1r"))
    again = f1r.load(f1r.save(replay, tmp_path / "b.f1r"))
    assert again["s0"]["VER"].speed_kmh.tolist() == replay["s0"]["VER"].speed_kmh.tolist()

def test_load_rejects_non_f1r_file(tmp_path):
    bad = tmp_path / "bad.f1r"
    bad.write_text("{}", encoding="utf-8")
    with pytest.raises(f1r.errors.F1RError):
        f1r.load(bad)
```
  (`f1r.errors.F1RError` is the base class of every reader error; `write_document` returns the written `Path`.)

- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement. **Step 4:** Run the friendly tests plus the whole `packages/f1r/tests`; expect PASS.
- [ ] **Step 5: Commit** `feat(f1r): add f1r.load, f1r.save and Replay`

### Task 5: pandas export (optional)

**Files:** Modify `friendly.py`; Test `packages/f1r/tests/test_pandas.py`

**Interfaces:**
- Produces: `Driver.to_pandas() -> pandas.DataFrame`: one row per sample, one column per channel, invalid values as `NaN` for floats and pandas nullable `Int64`/`boolean` `<NA>` for ints/flags. `Session.to_pandas() -> DataFrame`: all drivers stacked, with a `driver` column first. If pandas isn't installed, raise `ImportError("to_pandas() needs pandas: pip install f1r[pandas]")`.

- [ ] **Step 1: Write the failing tests** (top of file: `pd = pytest.importorskip("pandas")`):

```python
def test_driver_frame_has_nan_for_missing(sample_document):
    df = Driver(sample_document.sessions[0].drivers[0]).to_pandas()
    assert len(df) == 5 and pd.isna(df["speed_kmh"][3]) and df["gear"].dtype == "Int64"

def test_session_frame_stacks_drivers(sample_document):
    df = Session(sample_document.sessions[0]).to_pandas()
    assert df.columns[0] == "driver" and set(df["driver"]) == {"VER"}  # DNS has 0 rows

def test_missing_pandas_message(monkeypatch, sample_document):
    monkeypatch.setitem(sys.modules, "pandas", None)
    with pytest.raises(ImportError, match=r"f1r\[pandas\]"):
        Driver(sample_document.sessions[0].drivers[0]).to_pandas()
```

- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement (import pandas inside the method). **Step 4:** `pip install pandas`, run; expect PASS.
- [ ] **Step 5: Commit** `feat(f1r): add optional pandas export`

### Task 6: `f1r.info()`, command line, README, build check

**Files:** Create `summary.py`, `__main__.py`, `tests/test_summary_cli.py`; fill in `packages/f1r/README.md`; Modify `__init__.py` (export `info`).

**Interfaces:**
- Produces: `info(path) -> str`: plain-text summary using `f1r.open` (doesn't load everything): file name and size, format version, event (`2026 Round 3 Test Grand Prix`), then one line per session: `s0  qualifying  2 drivers  10.0 s`.
  `main(argv: list[str] | None = None) -> int` with subcommands `info <file>` (prints `info()`, returns 0), `verify <file>` (runs `F1RFile.verify()`, prints `OK` and returns 0, or prints the error and returns 1), `--version`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_info_summary(tmp_path, sample_document):
    text = f1r.info(f1r.write_document(sample_document, tmp_path / "t.f1r"))
    assert "f1r.v2" in text and "Test Grand Prix" in text and "qualifying" in text

def test_cli_verify_ok(tmp_path, sample_document, capsys):
    path = f1r.write_document(sample_document, tmp_path / "t.f1r")
    assert main(["verify", str(path)]) == 0 and "OK" in capsys.readouterr().out

def test_cli_verify_bad_file(tmp_path, capsys):
    bad = tmp_path / "bad.f1r"; bad.write_bytes(b"not a zip")
    assert main(["verify", str(bad)]) == 1
```

- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement with `argparse`. **Step 4:** Run; expect PASS.
- [ ] **Step 5:** Write the README: what an `.f1r` file is (one paragraph), install (`pip install f1r`, `pip install f1r[pandas]`), a 10-line quick start (`load` → `replay["race"]["VER"].speed_kmh` → `to_pandas()`), the command line, the channel table (name, unit, from `registry.DRIVER_CHANNELS`), the note that the data comes from FastF1 and is for personal, non-commercial use, and "fan-made, not affiliated with Formula 1".
- [ ] **Step 6: Build and test the build in a clean environment:**
  Run (in `packages/f1r`): `python -m pip install build && python -m build`, then make a new venv in the scratchpad, `pip install dist/f1r-*.whl`, and run `python -c "import f1r; print(f1r.__version__, f1r.load)"` and `f1r --version`.
  Expected: a wheel and an sdist in `dist/`; the clean install works with only NumPy installed.
- [ ] **Step 7: Commit** `feat(f1r): add info, command line and README`

### Task 7: Fix the two track tests broken by pytest 9

**Files:** Modify `tests/unit/test_boundary_builder.py`, `tests/unit/test_track_generator.py`

pytest 9 no longer accepts `pytest.approx()` of nested tuples (`TypeError: pytest.approx() does not support nested data structures`).

- [ ] **Step 1:** Run `pytest tests/unit/test_boundary_builder.py::test_build_track_boundaries_supports_per_point_widths tests/unit/test_track_generator.py::test_track_width_changes_do_not_move_centre_line -v`. Expected: 2 FAIL with that TypeError.
- [ ] **Step 2:** Compare flattened values instead: `assert [c for p in actual for c in p] == pytest.approx([c for p in expected for c in p])`. Change only the assertions; the expected values stay the same.
- [ ] **Step 3:** Run again. Expected: PASS. **Step 4: Commit** `test: fix nested pytest.approx in track tests`

### Task 8: Search stored races (Objective 8.6, NEA tests 72–76)

**Files:** Modify `src/f1_replay/database/query_repository.py`, `src/f1_replay/database/cli.py`; Test `tests/unit/test_query_repository.py` (new), `tests/integration/test_postgresql_replay_round_trip.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True, slots=True) class RaceSearchResult: season: int; round_number: int; event_name: str; circuit_name: str | None; session_type: str`
- `QueryRepository.search_races(*, driver: str | None = None, circuit: str | None = None, race_name: str | None = None, min_air_temp: float | None = None, max_air_temp: float | None = None, event_type: str | None = None, limit: int = 20) -> tuple[RaceSearchResult, ...]`
  - One `SELECT DISTINCT` over complete `replay_session` rows joined to `race_weekend` and `circuit`, ordered `season DESC, round_number, session_type`.
  - Each filter given adds a fixed SQL fragment joined with `AND`; values go only in the parameter tuple, never into the SQL text:
    - driver: `EXISTS (session_entry JOIN driver … WHERE driver_code ILIKE %s OR driver_name ILIKE %s)`
    - circuit: `(c.circuit_name ILIKE %s OR c.country_name ILIKE %s)`
    - race_name: `rw.event_name ILIKE %s`
    - temperature: `EXISTS (weather_sample WHERE air_temperature_c BETWEEN %s AND %s)`; a missing bound becomes `-1000` / `1000`
    - event_type: `EXISTS (race_control_event WHERE category ILIKE %s OR flag ILIKE %s)`
  - Text filters are `%text%` with `\`, `%` and `_` escaped (`ILIKE … ESCAPE '\'`), so `O'Connor` and `50%` are searched literally.
  - No filters → `ValueError("Give at least one search filter.")`. `limit` must be 1–200.
- CLI: `f1-replay-db search [--driver X] [--circuit X] [--race-name X] [--min-temp N] [--max-temp N] [--event-type X]` prints one line per result (`2024 R1 Bahrain Grand Prix · Bahrain International Circuit · race`) or `No matching races.`

- [ ] **Step 1: Write the failing unit tests** with a fake connection whose cursor records `execute(sql, params)` and returns canned rows:

```python
def test_search_needs_a_filter():
    with pytest.raises(ValueError): QueryRepository(FakeConnection([])).search_races()

def test_driver_filter_is_parameterised():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(driver="O'Connor")
    sql, params = conn.executed[-1]
    assert "O'Connor" not in sql and "%O'Connor%" in params

def test_like_wildcards_are_escaped():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(race_name="50%_")
    assert "%50\\%\\_%" in conn.executed[-1][1]

def test_filters_are_combined_with_and():
    conn = FakeConnection([])
    QueryRepository(conn).search_races(circuit="Monza", event_type="SafetyCar")
    assert conn.executed[-1][0].count(" AND ") >= 1

def test_rows_become_results():
    row = {"season": 2024, "round_number": 1, "event_name": "Bahrain Grand Prix",
           "circuit_name": "Sakhir", "session_type": "race"}
    assert QueryRepository(FakeConnection([row])).search_races(race_name="bah")[0].season == 2024
```

- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement `search_races` and the CLI command. **Step 4:** Run; expect PASS.
- [ ] **Step 5:** Add an opt-in integration test (same skip marker as the existing file) that saves the test session, then checks each filter finds it and a non-matching value returns `()` (NEA test 77).
- [ ] **Step 6: Commit** `feat(db): search stored races by driver, circuit, name, temperature and event type`

### Task 9: More aggregate queries (Objective 8.5)

**Files:** Modify `query_repository.py`, `cli.py`; Test `tests/unit/test_query_repository.py`, integration file

**Interfaces:**
- `average_speed_per_driver(season: int, round_number: int, session_type: str = "race") -> tuple[dict[str, object], ...]`: `driver_code`, `average_speed_kmh` (`AVG(speed_kmh)`, NULL speeds ignored), fastest first.
- `max_speed_per_lap(season: int, round_number: int, driver_code: str, session_type: str = "race") -> tuple[dict[str, object], ...]`: `lap_number`, `max_speed_kmh` (`MAX(speed_kmh) … GROUP BY lap_number`), ordered by lap; NULL laps excluded.
- `event_counts(season: int, round_number: int) -> tuple[dict[str, object], ...]`: `session_type`, `event_count` (`COUNT(rce.race_control_event_id)` with a LEFT JOIN, so a session with no events shows 0).
- CLI: `f1-replay-db stats --season N --round N [--driver VER]` prints all three tables.

- [ ] **Step 1: Write the failing unit tests:** each method sends its season/round (and driver code) only as parameters and its SQL contains `AVG(`, `MAX(` and `COUNT(` with `GROUP BY` respectively.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement. **Step 4:** Run; expect PASS.
- [ ] **Step 5:** Integration test: with the saved test session (one sample at 200 km/h), average = 200.0, max for lap 1 = 200.0, event count matches the events saved.
- [ ] **Step 6: Commit** `feat(db): add average speed, top speed per lap and event count queries`

### Task 10: "Send feedback" button in Settings → About

**Files:** Modify `src/f1_replay/__init__.py`, `src/f1_replay/ui/screens/settings.py`; Test `tests/unit/test_settings_screen.py`

**Interfaces:**
- `f1_replay.FEEDBACK_FORM_URL: str` (the user's Google Form link; `""` hides the button).
- `SettingsScreen._FEEDBACK_RECT = pygame.Rect(1450, 628, 280, 54)` (inside the version box); control id `"send_feedback"`, only on the About section and only when the URL is set. Clicking calls `webbrowser.open(FEEDBACK_FORM_URL)`; drawn with `_settings_button(..., "SEND FEEDBACK", "send_feedback", ...)`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_feedback_button_opens_form(shared_settings, monkeypatch):
    opened = []
    monkeypatch.setattr(settings_module, "FEEDBACK_FORM_URL", "https://forms.gle/test")
    monkeypatch.setattr(settings_module.webbrowser, "open", opened.append)
    shared_settings.selected_section = SettingsSection.ABOUT
    centre = shared_settings._transform_rect(shared_settings._FEEDBACK_RECT, (1280, 720)).center
    shared_settings.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=centre), (1280, 720))
    assert opened == ["https://forms.gle/test"]

def test_feedback_button_hidden_without_url(shared_settings, monkeypatch):
    monkeypatch.setattr(settings_module, "FEEDBACK_FORM_URL", "")
    shared_settings.selected_section = SettingsSection.ABOUT
    centre = shared_settings._transform_rect(shared_settings._FEEDBACK_RECT, (1280, 720)).center
    assert shared_settings._control_at(centre, (1280, 720)) is None
```
  (Use the event-handler name the screen actually has.)

- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement. **Step 4:** Run; expect PASS. Render the About page to an image and check the button sits inside the version box.
- [ ] **Step 5: Commit** `feat(settings): add Send feedback button`

### Task 11: Release as Hamilton

**Files:** Modify `packages/f1r/src/f1r/__init__.py` (`__version__ = "2.1.0"`), `src/f1_replay/__init__.py` (`__version__ = "1.0.3b1"`)

- [ ] **Step 1:** Confirm branch `vb/1.0.2` exists (`git branch --list vb/1.0.2`). It must point at the Villeneuve commit, not at Hamilton work.
- [ ] **Step 2:** Set both versions.
- [ ] **Step 3: Verify** `pytest -q` (app) and `pytest -q packages/f1r/tests`. Expected: everything passes except the 2 known track failures. Launch the app once: the main menu shows `vb1.0.3 · HAMILTON` in silver, and exporting then importing an `.f1r` still works.
- [ ] **Step 4: Commit** `Release vb1.0.3 Hamilton with the standalone f1r package` on `main`.
- [ ] **Step 5 (user, not the agent):** Publishing to PyPI needs the user's own PyPI account. First upload to TestPyPI (`twine upload -r testpypi dist/*`), install from there, then upload to PyPI. Tags `vb1.0.1`, `vb1.0.2`, `vb1.0.3` are pushed together when the user releases.

---

## Not in this plan

- Reading `f1r.v1` files in the standalone package (the app's converter already handles them).

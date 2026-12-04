# F1 Replay Tests

This directory contains the automated test suite for the F1 Replay application. The tests are written using `pytest` (913 at last count, including the F1 sign-in helpers, the Settings screens, build names, saved-race search and the release tag format). The `f1r` package has 92 more in `packages/f1r/tests`; run them with `pytest packages/f1r`.

## Directory Structure
- `unit/`: Contains isolated unit tests for individual components, algorithms, and UI screens.
- `integration/`: Contains tests that span multiple components, such as database round-trip testing.
- `fixtures/`: Reusable test data and mock objects used by the tests.

---

## How to Run the Tests

To run the tests, you should use your terminal (Command Prompt, PowerShell, or the terminal inside VS Code).

### 1. Run All Tests (about four minutes)
To run every test in the project, navigate to the `f1_replay` folder and run:
```bash
pytest
```

### 2. Run a Specific Test File
If you only want to test one specific file (for example, `test_track_generator.py`), provide the path to that file:
```bash
pytest tests/unit/test_track_generator.py
```

### 3. Run a Specific Test Function
If you are debugging a specific function inside a test file, you can isolate it by adding `::` followed by the function name:
```bash
pytest tests/unit/test_track_generator.py::test_track_spline_generation
```
*(Replace `test_track_spline_generation` with the actual name of the function you want to run).*

---

## Useful Pytest Commands
Here are a few extra flags you can add to the `pytest` command to make debugging easier:
- `pytest -v`: "Verbose" mode. Lists out every single test name as it runs them, rather than just showing a dot.
- `pytest -s`: Shows `print()` statements in the terminal. By default, `pytest` hides prints unless a test fails.
- `pytest --lf`: "Last failed". Only runs the tests that failed the last time you ran pytest.

---


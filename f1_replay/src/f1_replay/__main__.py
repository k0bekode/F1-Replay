"""Launch F1 Replay with ``python -m f1_replay``."""

import multiprocessing
import os
import sys
from pathlib import Path


def _give_windowed_app_an_output_file() -> None:
    """Send print and error output to a log file when there is no console.

    A packaged (windowed) exe starts with ``sys.stdout`` and ``sys.stderr``
    set to ``None``. Libraries that write to them then crash, so they are
    pointed at a log file, or discarded if the file cannot be opened.
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    log_path = base / "F1Replay" / "logs" / "output.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        stream = open(log_path, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    except OSError:
        stream = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


if __name__ == "__main__":
    # Replay loading runs in a spawned worker process. In a packaged
    # executable the worker is another copy of this program, and this call
    # makes that copy run the worker instead of opening a second window.
    # It runs before the UI import so a worker never loads the interface.
    multiprocessing.freeze_support()
    _give_windowed_app_an_output_file()

    from f1_replay.ui.app import run

    run()

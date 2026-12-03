"""The f1r package must stand alone: numpy and the standard library only."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"


def test_f1r_imports_without_f1_replay() -> None:
    code = (
        "import f1r, f1r.document, f1r.registry, f1r.errors, f1r.reader, f1r.writer, f1r.manifest, sys; "
        "bad = [m for m in sys.modules if m.startswith('f1_replay')]; "
        "assert not bad, bad"
    )
    subprocess.run(
        [sys.executable, "-c", code],
        env={**os.environ, "PYTHONPATH": str(SRC)},
        check=True,
    )

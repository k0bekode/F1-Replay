"""Regenerate the extension's test fixtures from the Python reference writer.

Run from f1_replay/:  .venv/Scripts/python.exe tools/vscode-f1r/test/make_fixtures.py

All fixtures are SYNTHETIC (built from packages/f1r/tests/conftest.py).
"""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages" / "f1r" / "src"))
sys.path.insert(0, str(ROOT / "packages" / "f1r" / "tests"))

from conftest import build_sample_document

import f1r

OUT = Path(__file__).resolve().parent / "fixtures"
SPEED = "sessions/0/drivers/0/speed_kmh/000000.npy"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    sample = f1r.write_document(build_sample_document(), OUT / "sample.f1r")
    f1r.write_document(build_sample_document(), OUT / "chunked.f1r", chunk_size=2)

    # Same-size tamper: one flipped byte inside the speed values, re-zipped.
    with zipfile.ZipFile(sample) as zf:
        members = {name: zf.read(name) for name in zf.namelist()}
    data = bytearray(members[SPEED])
    data[-1] ^= 0xFF
    members[SPEED] = bytes(data)
    with zipfile.ZipFile(OUT / "tampered.f1r", "w", zipfile.ZIP_DEFLATED) as zf:
        for name, blob in members.items():
            zf.writestr(name, blob)

    # A future major version the viewer must refuse to summarise as v2.
    import json

    manifest = json.loads(members["manifest.json"])
    manifest["format_version"] = "f1r.v3"
    members["manifest.json"] = json.dumps(manifest).encode()
    members[SPEED] = bytes(data[:-1] + bytes([data[-1] ^ 0xFF]))
    with zipfile.ZipFile(OUT / "future_version.f1r", "w", zipfile.ZIP_DEFLATED) as zf:
        for name, blob in members.items():
            zf.writestr(name, blob)

    shutil.copyfile(ROOT / "tests" / "fixtures" / "f1r" / "valid_silverstone.f1r",
                    OUT / "legacy_v1.f1r")
    (OUT / "not_a_zip.f1r").write_bytes(b"PK\x03\x04 truncated")
    print("fixtures written to", OUT)


if __name__ == "__main__":
    main()

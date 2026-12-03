"""Compare f1r.v1 (JSON) and f1r.v2 (ZIP + NPY) size and load speed on SYNTHETIC data.

The race is generated, not real: 20 drivers, 4 samples per second for 90 minutes,
every channel populated with smooth values at provider-like precision. It
shows the relative cost of the two encodings, not real-race fidelity.

Run from f1_replay/:  .venv/Scripts/python.exe tools/f1r_size_check.py
"""

from __future__ import annotations

import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import f1r
from f1_replay.export import export_f1r, session_to_f1r_dict
from f1_replay.importers import import_f1r
from f1_replay.models import Circuit
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)

DRIVERS = 20
HZ = 4
SECONDS = 90 * 60
REPEATS = 5


def build_weekend() -> LoadedWeekendReplay:
    rng = np.random.default_rng(2026)
    n = HZ * SECONDS
    t = np.arange(n) / HZ
    drivers = []
    for d in range(DRIVERS):
        phase = d * 0.07
        angle = 2 * np.pi * (t / 90.0 + phase)
        x = np.round(3000 * np.cos(angle) + rng.normal(0, 2, n), 1)
        y = np.round(2000 * np.sin(angle) + rng.normal(0, 2, n), 1)
        speed = np.round(np.clip(220 + 80 * np.sin(angle * 7) + rng.normal(0, 3, n), 60, 340))
        rpm = (8000 + speed * 15).astype(int)
        gear = np.clip((speed // 45).astype(int) + 1, 1, 8)
        throttle = np.round(np.clip(60 + 40 * np.sin(angle * 7), 0, 100))
        brake = throttle < 15
        drs = np.where(np.sin(angle * 3) > 0.9, 12, 0)
        lap = (t // 90).astype(int) + 1
        samples = tuple(
            DriverReplaySample(
                float(t[k]), float(x[k]), float(y[k]), speed_kmh=float(speed[k]),
                rpm=int(rpm[k]), gear=int(gear[k]), throttle_percent=float(throttle[k]),
                brake_applied=bool(brake[k]), drs=int(drs[k]), lap_number=int(lap[k]),
                race_position=d + 1,
            )
            for k in range(n)
        )
        drivers.append(DriverReplaySeries(f"D{d:02d}", f"Driver {d}", "Team", None, samples,
                                          grid_position=d + 1, driver_number=str(d + 1)))
    scheduled = ReplaySession(ReplaySessionType.RACE, 1)
    session = LoadedReplaySession(scheduled, "Synthetic Grand Prix", tuple(drivers),
                                  float(t[-1]), int(lap[-1]), ("position", "telemetry"),
                                  "Synthetic Circuit", "Nowhere")
    plan = WeekendReplayPlan(2026, 1, "Synthetic Grand Prix", ReplayScope.RACE_ONLY, (scheduled,))
    return LoadedWeekendReplay(plan, (session,))


def timed(fn, repeats: int = REPEATS) -> tuple[float, float]:
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        times.append(time.perf_counter() - start)
    return statistics.median(times), max(times)


def main() -> None:
    weekend = build_weekend()
    circuit = Circuit("syn", "Synthetic Circuit", "Nowhere", -4000, 4000, -3000, 3000, 12.0)
    total = sum(len(d.samples) for d in weekend.sessions[0].drivers)
    with tempfile.TemporaryDirectory() as tmp:
        v1 = Path(tmp) / "race_v1.f1r"
        v2 = Path(tmp) / "race_v2.f1r"
        v1_export = timed(lambda: v1.write_text(
            json.dumps(session_to_f1r_dict(weekend, circuit=circuit), indent=2), encoding="utf-8"), 1)
        v2_export = timed(lambda: export_f1r(weekend, v2, circuit=circuit,
                                             provenance={"data_kind": "synthetic"}), 1)
        v1_load = timed(lambda: import_f1r(v1))
        v2_load = timed(lambda: import_f1r(v2))

        def one_channel() -> None:
            with f1r.open(v2) as doc:
                doc.session("s0").driver("D07").read("speed_kmh")

        v2_channel = timed(one_channel)
        print(f"Synthetic race: {DRIVERS} drivers x {HZ * SECONDS} samples = {total} samples")
        print(f"Python {platform.python_version()}, numpy {np.__version__}, "
              f"{platform.system()} {platform.release()}, {platform.processor()}")
        print("| Measure | f1r.v1 (JSON) | f1r.v2 (ZIP+NPY) |")
        print("| --- | --- | --- |")
        print(f"| File size | {v1.stat().st_size / 2**20:.1f} MiB | {v2.stat().st_size / 2**20:.1f} MiB |")
        print(f"| Export (1 run) | {v1_export[0]:.2f} s | {v2_export[0]:.2f} s |")
        print(f"| Full import, median of {REPEATS} (max) | {v1_load[0]:.2f} s ({v1_load[1]:.2f}) | "
              f"{v2_load[0]:.2f} s ({v2_load[1]:.2f}) |")
        print(f"| One driver's speed channel, median of {REPEATS} | not possible | "
              f"{v2_channel[0] * 1000:.1f} ms |")
        print("Note: v1 stores fewer channels (no RPM, gear, throttle, brake, DRS).")


if __name__ == "__main__":
    main()

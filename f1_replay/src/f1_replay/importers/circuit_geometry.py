"""Prepare the prototype circuit from an already-loaded FastF1 session.

No second session is downloaded and no work here runs on the rendering thread.
"""

import logging
from math import isfinite

from f1_replay.track.circuit_geometry import CircuitGeometry, build_circuit_geometry


# 
# - replay_session_loader.py ("from f1_replay.importers.circuit_geometry import load_circuit_geometry")


logger = logging.getLogger(__name__)


def load_circuit_geometry(session) -> tuple[CircuitGeometry | None, str | None]:
    """Prefer the fastest lap, as the prototype does; try other complete laps."""
    laps = getattr(session, "laps", None)
    if laps is None or not callable(getattr(laps, "pick_fastest", None)):
        return None, "Circuit unavailable: no complete reference lap was supplied."

    rotation = 0.0
    corners = []
    try:
        info = session.get_circuit_info()
        candidate_rotation = float(getattr(info, "rotation", 0.0) or 0.0)
        if isfinite(candidate_rotation):
            rotation = candidate_rotation
        table = getattr(info, "corners", None)
        if table is not None:
            for _, row in table.iterrows():
                try:
                    x, y = float(row["X"]), float(row["Y"])
                    number = int(row["Number"])
                    letter = row.get("Letter", "")
                    suffix = letter if isinstance(letter, str) else ""
                    if isfinite(x) and isfinite(y):
                        corners.append((f"{number:02d}{suffix}", x, y))
                except (KeyError, TypeError, ValueError, OverflowError):
                    continue
    except Exception:  # noqa: BLE001 - optional external circuit metadata boundary
        # Circuit annotation availability must not disable the race or its map.
        logger.warning("Circuit annotations unavailable; reference lap remains usable.")

    def reference_laps():
        try:
            fastest = laps.pick_fastest()
            if fastest is not None:
                yield fastest
        except Exception:  # noqa: BLE001 - FastF1 lap-selection boundary
            logger.warning(
                "Fastest circuit reference lap unavailable; trying alternatives."
            )
        # A bounded fallback covers deleted/partial laps without walking the
        # whole race and repeatedly fetching telemetry during a failed load.
        if callable(getattr(laps, "sort_values", None)):
            for _, lap in laps.sort_values("LapTime").head(12).iterrows():
                yield lap

    reason = "No complete lap with usable position telemetry was found."
    try:
        for lap in reference_laps():
            try:
                position_data = lap.get_pos_data()
                if position_data is None or position_data.empty:
                    continue
                if "Status" in position_data.columns:
                    on_track = (
                        position_data["Status"].astype(str).str.casefold().eq("ontrack")
                    )
                    position_data = position_data.loc[on_track]
                if position_data.empty:
                    continue
                points = position_data[["X", "Y"]].to_numpy(dtype=float)
                geometry = build_circuit_geometry(
                    points,
                    rotation_degrees=rotation,
                    corners=tuple(corners),
                )
                return geometry, None
            except Exception as error:  # noqa: BLE001 - try the next external lap
                reason = type(error).__name__
                continue
    except Exception as error:  # noqa: BLE001 - map failure must not disable replay
        reason = type(error).__name__
    logger.warning(
        "Circuit preparation failed (%s); replay markers remain available.", reason
    )
    return None, "Circuit unavailable: no complete reference lap could be prepared."

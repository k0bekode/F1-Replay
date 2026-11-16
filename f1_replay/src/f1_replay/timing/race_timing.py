"""Indexed, seek-safe classification and timing (no graphics or wall clock)."""

import re
from bisect import bisect_right
from math import isfinite


# 
# - classification_table.py ("from f1_replay.timing.race_timing import format_race_time")
# - driver_view_adapter.py ("from f1_replay.timing.race_timing import format_race_time, latest")
# - page_controller.py ("from f1_replay.timing.race_timing import (")
# - podium.py ("from f1_replay.timing.race_timing import format_race_time")
# - replay_transition.py ("from f1_replay.timing.race_timing import format_race_time")
# - result_statistics.py ("from f1_replay.timing.race_timing import format_pit_time, format_race_time")


def format_race_time(
    seconds: float | None, *, include_milliseconds: bool = True
) -> str:
    if seconds is None or not isfinite(seconds) or seconds < 0:
        return "—"
    if not include_milliseconds:
        # Display completed seconds, without rounding into the next second.
        hours, remainder = divmod(int(seconds), 3600)
        minutes, whole_seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{whole_seconds:02}"
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    whole_seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02}.{milliseconds:03}"


def format_pit_time(seconds: float | None) -> str:
    value = format_race_time(seconds)
    return value.removeprefix("00:")


def format_gap(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip().upper().replace(" ", "")
    laps = re.fullmatch(r"\+?(\d+)L(?:APS?)?", clean)
    if laps:
        number = int(laps[1])
        return f"+{number} LAP{'S' if number != 1 else ''}" if number > 0 else None
    try:
        if ":" in clean:
            parts = clean.split(":")
            gap = sum(
                float(part) * 60**index for index, part in enumerate(reversed(parts))
            )
        else:
            gap = float(clean)
        if isfinite(gap) and gap >= 0:
            return f"+{gap:.3f}"
    except ValueError:
        pass
    return None


def latest(records, timestamp):
    index = bisect_right(records, timestamp, key=lambda record: record.timestamp) - 1
    return records[index] if index >= 0 else None


class RaceTimingIndex:
    def __init__(self, drivers):
        self.laps = {
            driver.driver_code: {lap.lap_number: lap for lap in driver.lap_completions}
            for driver in drivers
        }

    def position(self, driver, sample, timestamp):
        if timestamp <= 0 and driver.grid_position and driver.grid_position > 0:
            return driver.grid_position
        update = latest(driver.timing_updates, timestamp)
        if update is not None and update.position is not None:
            return update.position
        lap = latest(driver.lap_completions, timestamp)
        if lap is not None and lap.position is not None:
            return lap.position
        if sample is not None and sample.race_position is not None:
            return sample.race_position
        return (
            driver.grid_position
            if driver.grid_position and driver.grid_position > 0
            else None
        )

    def gap(self, driver, reference, timestamp, *, interval=False):
        update = latest(driver.timing_updates, timestamp)
        if update is not None:
            value = update.interval_to_ahead if interval else update.gap_to_leader
            reference_number = update.ahead_number if interval else update.leader_number
            # A gap received for the previous leader/car ahead is not a gap to
            # its replacement after an overtake. Wait for a fresh update.
            if reference_number is None or reference_number == reference.driver_number:
                formatted = format_gap(value)
                if formatted is not None:
                    return formatted, "recorded timing"
        lap = latest(driver.lap_completions, timestamp)
        if lap is None:
            return "—", "unavailable"
        other = self.laps[reference.driver_code].get(lap.lap_number)
        if (
            other is None
            or other.timestamp > timestamp
            or lap.timestamp < other.timestamp
        ):
            return "—", "unavailable"
        return (
            f"+{lap.timestamp - other.timestamp:.3f}",
            f"lap {lap.lap_number} checkpoint",
        )

    def timing(
        self,
        mode,
        driver,
        leader,
        ahead,
        timestamp,
    ):
        if mode == "TIME":
            leader_crossing = latest(leader.lap_completions, timestamp)
            if leader_crossing is None:
                return "—", None, "waiting for leader checkpoint"
            crossing = self.laps[driver.driver_code].get(leader_crossing.lap_number)
            if crossing is None or crossing.timestamp > timestamp:
                return "—", None, f"waiting for lap {leader_crossing.lap_number}"
            return (
                format_race_time(
                    crossing.timestamp,
                    include_milliseconds=False,
                ),
                None,
                f"lap {leader_crossing.lap_number} crossing",
            )
        if driver.driver_code == leader.driver_code:
            return (
                "INTERVAL" if mode == "INTERVAL" else "LEADER",
                None,
                "broadcast leader label",
            )
        reference = ahead if mode == "INTERVAL" else leader
        if reference is None:
            return "—", None, "unavailable"
        value, source = self.gap(
            driver, reference, timestamp, interval=mode == "INTERVAL"
        )
        return value, None, source

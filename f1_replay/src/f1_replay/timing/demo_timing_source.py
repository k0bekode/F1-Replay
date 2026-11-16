"""Deterministic, database-free Timing Tower development data."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite

from f1_replay.models.replay_page import TimingTowerFrame, TimingTowerRowFrame
from f1_replay.timing.data_source import DemoAction, SessionMode, TimingMode


# 
# - __init__.py ("from f1_replay.timing.demo_timing_source import DemoTimingTowerDataSource")
# - timing_tower_preview.py ("from f1_replay.timing.demo_timing_source import (")


_LEADER_LABEL_SECONDS = 0.5


class DemoScenario(str, Enum):
    """Preview states selectable from the command line."""

    STANDARD = "standard"
    MODE_SWITCH = "mode-switch"
    OVERTAKE = "overtake"
    PIT = "pit"
    FINISH = "finish"
    RETIREMENT = "retirement"
    QUALIFYING = "qualifying"


@dataclass(frozen=True)
class _Driver:
    code: str
    team: str
    colour: tuple[int, int, int]
    tyre: str
    gap: float


_DRIVERS = (
    _Driver("NOR", "McLaren", (255, 128, 0), "M", 0.000),
    _Driver("VER", "Red Bull Racing", (54, 113, 198), "H", 2.481),
    _Driver("PIA", "McLaren", (255, 128, 0), "M", 4.127),
    _Driver("LEC", "Ferrari", (232, 0, 32), "S", 7.863),
    _Driver("RUS", "Mercedes", (39, 244, 210), "H", 10.204),
    _Driver("HAM", "Ferrari", (232, 0, 32), "S", 12.755),
    _Driver("ANT", "Mercedes", (39, 244, 210), "M", 14.044),
    _Driver("ALO", "Aston Martin", (34, 153, 113), "M", 15.332),
    _Driver("STR", "Aston Martin", (34, 153, 113), "H", 18.008),
    _Driver("SAI", "Williams", (0, 144, 255), "M", 20.419),
    _Driver("ALB", "Williams", (0, 144, 255), "H", 23.067),
    _Driver("GAS", "Alpine", (0, 147, 204), "M", 25.330),
    _Driver("COL", "Alpine", (0, 147, 204), "S", 27.778),
    _Driver("HUL", "Audi", (82, 226, 82), "M", 30.041),
    _Driver("BOR", "Audi", (82, 226, 82), "H", 31.862),
    _Driver("LAW", "Racing Bulls", (102, 146, 255), "M", 34.404),
    _Driver("HAD", "Racing Bulls", (102, 146, 255), "S", 36.169),
    _Driver("OCO", "Haas", (182, 186, 189), "H", 38.811),
    _Driver("BEA", "Haas", (182, 186, 189), "M", 41.208),
    _Driver("PER", "Cadillac", (235, 231, 225), "H", 44.933),
    _Driver("BOT", "Cadillac", (235, 231, 225), "M", 47.114),
    _Driver("TSU", "Red Bull Racing", (54, 113, 198), "S", 49.806),
)


class DemoTimingTowerDataSource:
    """Create deterministic semantic frames for visual development."""

    def __init__(
        self,
        mode: SessionMode | str = SessionMode.RACE,
        timing_mode: TimingMode | str = TimingMode.GAP,
        driver_count: int = 20,
        scenario: DemoScenario | str = DemoScenario.STANDARD,
        *,
        animations_enabled: bool = True,
    ) -> None:
        self._mode = SessionMode(mode)
        self._timing_mode = TimingMode(timing_mode)
        self._driver_count = driver_count
        self._scenario = DemoScenario(scenario)
        self._animations_enabled = bool(animations_enabled)
        if driver_count not in {5, 20, 22}:
            raise ValueError("driver_count must be 5, 20, or 22")
        if self._scenario is DemoScenario.QUALIFYING:
            self._mode = SessionMode.QUALIFYING
        self.reset()

    @property
    def paused(self) -> bool:
        return self._paused

    def reset(self) -> None:
        self._elapsed = 0.0
        self._mode_elapsed = 0.0
        self._paused = False
        self._order = list(range(self._driver_count))
        self._statuses: dict[int, set[str]] = {
            index: set() for index in range(self._driver_count)
        }
        self._retired: set[int] = set()
        self._finished: set[int] = set()
        self._automatic_action_done = False
        preset = {
            DemoScenario.PIT: DemoAction.PIT,
            DemoScenario.FINISH: DemoAction.FINISH,
            DemoScenario.RETIREMENT: DemoAction.RETIREMENT,
        }.get(self._scenario)
        if preset is not None:
            self.trigger(preset)
        elif self._scenario is DemoScenario.OVERTAKE and not self._animations_enabled:
            self.trigger(DemoAction.OVERTAKE)
            self._automatic_action_done = True

    def update(self, elapsed_seconds: float) -> None:
        if (
            isinstance(elapsed_seconds, bool)
            or not isinstance(elapsed_seconds, (int, float))
            or not isfinite(float(elapsed_seconds))
            or elapsed_seconds < 0
        ):
            raise ValueError("elapsed_seconds must be finite and at least 0")
        if self._paused:
            return
        self._elapsed += float(elapsed_seconds)
        self._mode_elapsed += float(elapsed_seconds)
        if (
            self._animations_enabled
            and self._scenario is DemoScenario.MODE_SWITCH
            and self._elapsed >= 6.0
        ):
            self.toggle_timing_mode()
            self._elapsed = 0.0
        elif (
            self._animations_enabled
            and self._scenario is DemoScenario.OVERTAKE
            and self._elapsed >= 2.0
            and not self._automatic_action_done
        ):
            self.trigger(DemoAction.OVERTAKE)
            self._automatic_action_done = True

    def toggle_pause(self) -> None:
        self._paused = not self._paused

    def toggle_session_mode(self) -> SessionMode:
        self._mode = (
            SessionMode.QUALIFYING
            if self._mode is SessionMode.RACE
            else SessionMode.RACE
        )
        self._mode_elapsed = 0.0
        return self._mode

    def toggle_timing_mode(self) -> bool:
        if self._mode is SessionMode.QUALIFYING:
            return False
        self._timing_mode = (
            TimingMode.INTERVAL
            if self._timing_mode is TimingMode.GAP
            else TimingMode.GAP
        )
        self._mode_elapsed = 0.0
        return True

    def trigger(self, action: DemoAction) -> None:
        action = DemoAction(action)
        target = min(2, self._driver_count - 1)
        if action is DemoAction.OVERTAKE and self._driver_count >= 2:
            self._order[0], self._order[1] = self._order[1], self._order[0]
            self._mode_elapsed = 0.0
        elif action is DemoAction.PIT:
            self._toggle_status(target, "PIT")
        elif action is DemoAction.FINISH:
            self._toggle_set(self._finished, target)
            self._toggle_status(target, "FLAG", target in self._finished)
        elif action is DemoAction.FASTEST_LAP:
            for statuses in self._statuses.values():
                statuses.discard("FASTEST LAP")
            self._statuses[target].add("FASTEST LAP")
        elif action is DemoAction.INVESTIGATION:
            self._toggle_status(target, "INVESTIGATION")
        elif action is DemoAction.RETIREMENT:
            self._toggle_set(self._retired, target)
            if target in self._retired:
                self._statuses[target].discard("PIT")

    def frame(self) -> TimingTowerFrame:
        rows = tuple(
            self._row_frame(position, driver_index)
            for position, driver_index in enumerate(self._order, 1)
        )
        qualifying = self._mode is SessionMode.QUALIFYING
        return TimingTowerFrame(
            rows=rows,
            current_lap=None if qualifying else min(57, 32 + int(self._elapsed // 90)),
            total_laps=None
            if qualifying
            else (24 if self._mode is SessionMode.SPRINT else 57),
            timing_label="Q1" if qualifying else self._timing_mode.value.upper(),
            selected_driver_code=None,
            session_mode=self._mode.value,
            qualifying_part="Q1" if qualifying else None,
            qualifying_time_remaining_seconds=(
                max(0.0, 11 * 60 + 37 - self._elapsed) if qualifying else None
            ),
        )

    def _row_frame(self, position: int, driver_index: int) -> TimingTowerRowFrame:
        driver = _DRIVERS[driver_index]
        interval = self._timing_text(position, driver_index)
        priority = {"FLAG": 0, "PIT": 1, "FASTEST LAP": 2, "INVESTIGATION": 3}
        statuses = tuple(
            sorted(self._statuses[driver_index], key=priority.__getitem__)[:2]
        )
        status_text = "OUT" if driver_index in self._retired else ""
        return TimingTowerRowFrame(
            position=position,
            display_position=(
                "-"
                if self._mode is SessionMode.QUALIFYING and position > 14
                else str(position)
            ),
            driver_code=driver.code,
            team_name=driver.team,
            team_colour=driver.colour,
            interval_text=interval,
            tyre_text=driver.tyre,
            status_text=status_text,
            outside_statuses=statuses,
            sector_statuses=self._sector_statuses(position),
        )

    def _timing_text(self, position: int, driver_index: int) -> str:
        if driver_index in self._retired:
            return "OUT"
        driver = _DRIVERS[driver_index]
        leader_index = self._order[0]
        leader = _DRIVERS[leader_index]
        elapsed = 3600.0 + 23 * 60 + 45.678 + self._elapsed
        if driver_index in self._finished:
            return self._format_elapsed(elapsed + max(0.0, driver.gap - leader.gap))
        if self._mode is SessionMode.QUALIFYING:
            best = 76.003
            if position == 1:
                return self._format_lap(best)
            return f"+{driver.gap / 10:.3f}"
        if position == 1:
            if self._mode_elapsed < _LEADER_LABEL_SECONDS:
                return "LEADER" if self._timing_mode is TimingMode.GAP else "INTERVAL"
            return self._format_elapsed(elapsed)
        if self._timing_mode is TimingMode.GAP:
            difference = max(0.0, driver.gap - leader.gap)
        else:
            ahead = _DRIVERS[self._order[position - 2]]
            difference = max(0.0, driver.gap - ahead.gap)
        return f"+{difference:.3f}"

    @staticmethod
    def _format_elapsed(seconds: float) -> str:
        hours, remainder = divmod(seconds, 3600)
        minutes, remainder = divmod(remainder, 60)
        return f"{int(hours)}:{int(minutes):02d}:{remainder:06.3f}"

    @staticmethod
    def _format_lap(seconds: float) -> str:
        minutes, remainder = divmod(seconds, 60)
        return f"{int(minutes)}:{remainder:06.3f}"

    @staticmethod
    def _sector_statuses(position: int) -> tuple[str, str, str]:
        palette = ("purple", "green", "yellow")
        return tuple(palette[(position + offset - 1) % 3] for offset in range(3))  # type: ignore[return-value]

    def _toggle_status(
        self, index: int, status: str, enabled: bool | None = None
    ) -> None:
        statuses = self._statuses[index]
        should_enable = status not in statuses if enabled is None else enabled
        if should_enable:
            statuses.add(status)
        else:
            statuses.discard(status)

    @staticmethod
    def _toggle_set(values: set[int], item: int) -> None:
        if item in values:
            values.remove(item)
        else:
            values.add(item)

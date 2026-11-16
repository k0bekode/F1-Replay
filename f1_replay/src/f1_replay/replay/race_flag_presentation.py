"""Border-only circuit and timing-tower presentation for race flags."""

from __future__ import annotations

from math import pi, sin

from f1_replay.models.replay_page import (
    RaceFlagPresentationFrame,
    RaceFlagState,
)
from f1_replay.replay.race_state_timeline import RaceStateSnapshot


# 
# - page_controller.py ("from f1_replay.replay.race_flag_presentation import race_flag_presentation")


NORMAL_CIRCUIT_BORDER = (235, 235, 235)
NORMAL_TOWER_BORDER = (220, 224, 230)
SAFETY_CAR_BORDER = (255, 214, 10)
VSC_BORDER = (255, 164, 28)
RED_FLAG_BORDER = (255, 42, 42)
YELLOW_BORDER = (255, 214, 10)
WHITE_BORDER = (255, 255, 255)

FLASH_COUNT = 3
FLASH_PERIOD_SECONDS = 1.5
FLASH_DURATION_SECONDS = FLASH_COUNT * FLASH_PERIOD_SECONDS


def race_flag_presentation(
    snapshot: RaceStateSnapshot,
    timestamp: float,
    *,
    final_lap: bool = False,
    final_lap_started_at: float | None = None,
) -> RaceFlagPresentationFrame:
    """Return deterministic styling based solely on replay time."""
    age = max(0.0, timestamp - snapshot.started_at)
    opening_flash = (
        snapshot.state
        in {
            RaceFlagState.SAFETY_CAR,
            RaceFlagState.VIRTUAL_SAFETY_CAR,
            RaceFlagState.VSC_ENDING,
            RaceFlagState.RED_FLAG,
        }
        and age < FLASH_DURATION_SECONDS
    )
    colour = _state_colour(snapshot.state)
    intensity = _flash_intensity(age) if opening_flash else 1.0
    circuit_colour = (
        _blend(NORMAL_CIRCUIT_BORDER, colour, intensity) if opening_flash else colour
    )
    tower_colour = (
        _blend(NORMAL_TOWER_BORDER, colour, intensity)
        if opening_flash
        else NORMAL_TOWER_BORDER
    )

    final_age = (
        float("inf")
        if final_lap_started_at is None
        else max(0.0, timestamp - final_lap_started_at)
    )
    final_flash = final_lap and final_age < FLASH_DURATION_SECONDS
    if final_flash:
        tower_colour = _blend(
            NORMAL_TOWER_BORDER, WHITE_BORDER, _flash_intensity(final_age)
        )

    label = {
        RaceFlagState.GREEN: "",
        RaceFlagState.YELLOW: "YELLOW FLAG",
        RaceFlagState.SAFETY_CAR: "SAFETY CAR",
        RaceFlagState.VIRTUAL_SAFETY_CAR: "VIRTUAL SAFETY CAR",
        RaceFlagState.VSC_ENDING: "VSC ENDING",
        RaceFlagState.RED_FLAG: "RED FLAG",
        RaceFlagState.CHEQUERED: "CHEQUERED FLAG",
    }[snapshot.state]
    return RaceFlagPresentationFrame(
        state=snapshot.state,
        label=label,
        circuit_border_colour=circuit_colour,
        tower_border_colour=tower_colour,
        circuit_flashing=opening_flash,
        tower_flashing=opening_flash,
        show_status_panel=False,
        sector=snapshot.sector,
        final_lap=final_lap,
        final_lap_flashing=final_flash,
    )


def _flash_intensity(age: float) -> float:
    """Three smooth normal→event→normal pulses over 4.5 seconds."""
    phase = (age % FLASH_PERIOD_SECONDS) / FLASH_PERIOD_SECONDS
    return max(0.0, sin(pi * phase))


def _blend(
    start: tuple[int, int, int], end: tuple[int, int, int], amount: float
) -> tuple[int, int, int]:
    amount = min(1.0, max(0.0, amount))
    return tuple(round(a + (b - a) * amount) for a, b in zip(start, end))


def _state_colour(state: RaceFlagState) -> tuple[int, int, int]:
    return {
        RaceFlagState.GREEN: NORMAL_CIRCUIT_BORDER,
        RaceFlagState.YELLOW: YELLOW_BORDER,
        RaceFlagState.SAFETY_CAR: SAFETY_CAR_BORDER,
        RaceFlagState.VIRTUAL_SAFETY_CAR: VSC_BORDER,
        RaceFlagState.VSC_ENDING: VSC_BORDER,
        RaceFlagState.RED_FLAG: RED_FLAG_BORDER,
        RaceFlagState.CHEQUERED: WHITE_BORDER,
    }[state]

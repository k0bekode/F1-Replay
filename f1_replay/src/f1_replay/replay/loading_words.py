"""Playful, categorised labels for the replay-loading screen."""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from typing import TypeVar

from f1_replay.models.replay_loading import ReplayLoadPresentation


# 
# - __init__.py ("from f1_replay.replay.loading_words import choose_loading_presentation")
# - load_controller.py ("from f1_replay.replay.loading_words import choose_loading_presentation")


_T = TypeVar("_T")
Choice = Callable[[Sequence[_T]], _T]

FINDING_WORDS = (
    "Searching the Grid",
    "Scouting the Paddock",
    "Hunting for Laps",
    "Checking the Garage",
    "Finding the Apex",
    "Tracing the Weekend",
    "Consulting the Grid",
    "Looking Trackside",
    "Seeking the Session",
    "Scanning the Calendar",
    "Chasing the Data",
    "Peeking in the Pits",
)

LOADING_WORDS = (
    "Warming the Tyres",
    "Firing Up",
    "Rolling Out",
    "Leaving the Garage",
    "Filling the Grid",
    "Joining the Track",
    "Spooling Up",
    "Getting Up to Speed",
    "Fuelling the Replay",
    "Opening the Garage",
    "Bringing the Data In",
    "Starting the Engine",
)

COMPOSITION_WORDS = (
    "Stitching the Laps",
    "Building the Grid",
    "Joining the Dots",
    "Lining Things Up",
    "Setting the Scene",
    "Assembling the Replay",
    "Bolting It Together",
    "Shaping the Weekend",
    "Stacking the Sectors",
    "Pairing the Timings",
    "Mapping the Moments",
    "Composing the Replay",
)

PROCESSING_WORDS = (
    "Crunching the Laps",
    "Tuning the Timeline",
    "Plotting the Line",
    "Timing the Sectors",
    "Polishing the Replay",
    "Checking the Flags",
    "Sorting the Standings",
    "Reading the Telemetry",
    "Balancing the Data",
    "Running Final Checks",
    "Preparing the Track",
    "Finishing the Lap",
)


def choose_loading_presentation(
    chooser: Choice[str] | None = None,
    *,
    finding_words: Sequence[str] = FINDING_WORDS,
    loading_words: Sequence[str] = LOADING_WORDS,
    composition_words: Sequence[str] = COMPOSITION_WORDS,
    processing_words: Sequence[str] = PROCESSING_WORDS,
) -> ReplayLoadPresentation:
    """Choose one stable label per category for a single load attempt."""

    choose = chooser or random.SystemRandom().choice
    return ReplayLoadPresentation(
        _choose_or_default(choose, finding_words, "Finding"),
        _choose_or_default(choose, loading_words, "Loading"),
        _choose_or_default(choose, composition_words, "Composing"),
        _choose_or_default(choose, processing_words, "Processing"),
    )


def _choose_or_default(
    chooser: Choice[str],
    words: Sequence[str],
    default: str,
) -> str:
    if not words:
        return default
    try:
        selected = str(chooser(words)).strip()
    except (IndexError, TypeError, ValueError):
        return default
    return selected or default

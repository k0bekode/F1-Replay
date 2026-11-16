"""Truthful presentation builders for replay boundary screens."""

from .result_builder import (
    build_replay_result,
    build_session_summary,
    build_replay_transition,
)


# 
# - app.py ("from f1_replay.replay.completion import (")


__all__ = [
    "build_replay_result",
    "build_session_summary",
    "build_replay_transition",
]

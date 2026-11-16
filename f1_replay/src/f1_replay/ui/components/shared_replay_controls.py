"""Single replay-control contract imported by every replay screen."""

from f1_replay.ui.components.race_replay.controls import (
    SPEEDS,
    ReplayControlAction,
    ReplayControls,
    ReplaySeekRequest,
)


# 
# - driver_view.py ("from f1_replay.ui.components.shared_replay_controls import (")
# - race_replay.py ("from f1_replay.ui.components.shared_replay_controls import (")
# - replay_footer.py ("from f1_replay.ui.components.shared_replay_controls import ReplayControls")


__all__ = (
    "SPEEDS",
    "ReplayControlAction",
    "ReplayControls",
    "ReplaySeekRequest",
)

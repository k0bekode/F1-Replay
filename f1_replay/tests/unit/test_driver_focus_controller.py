from f1_replay.models.driver_view import RivalSide
from f1_replay.replay.driver_focus_controller import (
    DriverFocusController,
    RivalCandidate,
)


def _rival(code, side, gap):
    return RivalCandidate(code, side, gap, (255, 100, 0))


def test_close_rival_is_locked_and_followed_through_overtake() -> None:
    focus = DriverFocusController()
    rival, locked = focus.choose(
        "VER", 10.0, None, _rival("NOR", RivalSide.BEHIND, 0.6)
    )
    assert rival is not None and rival.code == "NOR" and locked

    rival, locked = focus.choose("VER", 10.2, _rival("NOR", RivalSide.AHEAD, 0.8), None)
    assert rival is not None and rival.side is RivalSide.AHEAD and locked

    rival, locked = focus.choose("VER", 12.5, _rival("NOR", RivalSide.AHEAD, 2.0), None)
    assert rival is not None and rival.code == "NOR" and locked


def test_seek_resets_focus_lock() -> None:
    focus = DriverFocusController()
    focus.choose("VER", 10.0, None, _rival("NOR", RivalSide.BEHIND, 0.5))
    rival, locked = focus.choose("VER", 30.0, _rival("LEC", RivalSide.AHEAD, 2.0), None)
    assert rival is not None and rival.code == "LEC"
    assert not locked


def test_real_gap_changes_drive_closing_opening_and_overtake_labels() -> None:
    focus = DriverFocusController()
    behind = _rival("NOR", RivalSide.BEHIND, 0.8)
    assert focus.presentation(behind, 10.0) == ("stable", None)

    closing = _rival("NOR", RivalSide.BEHIND, 0.6)
    assert focus.presentation(closing, 10.2) == ("closing", None)

    opening = _rival("NOR", RivalSide.BEHIND, 0.9)
    assert focus.presentation(opening, 10.4) == ("opening", None)

    ahead = _rival("NOR", RivalSide.AHEAD, 0.7)
    assert focus.presentation(ahead, 10.6) == ("stable", "OVERTAKE")

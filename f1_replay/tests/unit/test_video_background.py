import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.video_background import LoopingVideoBackground


@pytest.fixture(scope="module")
def video() -> LoopingVideoBackground:
    pygame.init()
    pygame.display.set_mode((1, 1))
    background = LoopingVideoBackground(
        resolve_asset("videos/main_menu_background.mp4")
    )
    yield background
    background.close()
    pygame.quit()


def test_video_background_decodes_and_advances(
    video: LoopingVideoBackground,
) -> None:
    first_frame = video.frame.copy()

    video.update(video.frame_interval * 2)

    assert video.frame.get_size() == (960, 540)
    assert pygame.image.tobytes(video.frame, "RGB") != pygame.image.tobytes(
        first_frame,
        "RGB",
    )


@pytest.mark.parametrize("elapsed", [-1.0, float("nan"), float("inf")])
def test_video_background_rejects_invalid_elapsed_time(
    video: LoopingVideoBackground,
    elapsed: float,
) -> None:
    with pytest.raises(ValueError, match="elapsed_seconds"):
        video.update(elapsed)


def test_video_background_rejects_non_numeric_elapsed_time(
    video: LoopingVideoBackground,
) -> None:
    with pytest.raises(TypeError, match="elapsed_seconds"):
        video.update("one second")


@pytest.mark.parametrize("brightness", [0, -0.1, 1.1, float("nan")])
def test_video_background_rejects_invalid_brightness(brightness: float) -> None:
    with pytest.raises(ValueError, match="brightness"):
        LoopingVideoBackground(
            resolve_asset("videos/main_menu_background.mp4"),
            brightness=brightness,
        )

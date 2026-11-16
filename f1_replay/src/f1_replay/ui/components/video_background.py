from math import isfinite
from pathlib import Path

import cv2
import pygame


# 
# - __init__.py ("from f1_replay.ui.components.video_background import LoopingVideoBackground")
# - main_menu.py ("from f1_replay.ui.components.video_background import LoopingVideoBackground")
# - race_details.py ("from f1_replay.ui.components.video_background import LoopingVideoBackground")
# - replay_loading.py ("from f1_replay.ui.components.video_background import LoopingVideoBackground")
# - settings.py ("from f1_replay.ui.components.video_background import LoopingVideoBackground")
# - start_menu.py ("from f1_replay.ui.components.video_background import LoopingVideoBackground")


class LoopingVideoBackground:
    """Decode a video at its source frame rate and expose the current pygame frame."""

    def __init__(
        self,
        video_path: str | Path,
        *,
        brightness: float = 1.0,
    ) -> None:
        self.video_path = Path(video_path)
        if not self.video_path.is_file():
            raise FileNotFoundError(
                f"Menu background video does not exist: {self.video_path}"
            )
        if (
            isinstance(brightness, bool)
            or not isinstance(brightness, (int, float))
            or not isfinite(float(brightness))
            or not 0 < float(brightness) <= 1
        ):
            raise ValueError(
                "brightness must be a finite number greater than 0 and at most 1"
            )
        self.brightness = float(brightness)

        self._capture = cv2.VideoCapture(str(self.video_path))
        if not self._capture.isOpened():
            raise RuntimeError(
                f"Unable to open menu background video: {self.video_path}"
            )

        source_fps = float(self._capture.get(cv2.CAP_PROP_FPS))
        self.fps = source_fps if isfinite(source_fps) and source_fps > 0 else 30.0
        self.frame_interval = 1.0 / self.fps
        self.frame_count = max(
            1,
            int(self._capture.get(cv2.CAP_PROP_FRAME_COUNT)),
        )
        self._elapsed = 0.0
        self.revision = 0
        self._frame = self._read_frame()

    @property
    def frame(self) -> pygame.Surface:
        return self._frame

    def update(self, elapsed_seconds: float) -> None:
        """Advance playback without tying animation speed to render frame rate."""
        if not isinstance(elapsed_seconds, (int, float)) or isinstance(
            elapsed_seconds,
            bool,
        ):
            raise TypeError("elapsed_seconds must be a numeric duration")
        elapsed_seconds = float(elapsed_seconds)
        if not isfinite(elapsed_seconds) or elapsed_seconds < 0:
            raise ValueError(
                "elapsed_seconds must be finite and greater than or equal to 0"
            )

        self._elapsed += elapsed_seconds
        frames_due = int(self._elapsed / self.frame_interval)
        if frames_due < 1:
            return
        self._elapsed -= frames_due * self.frame_interval

        if frames_due > 5:
            current_frame = int(self._capture.get(cv2.CAP_PROP_POS_FRAMES))
            target_frame = (current_frame + frames_due - 1) % self.frame_count
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
        else:
            for _ in range(frames_due - 1):
                if not self._capture.grab():
                    self._restart()

        self._frame = self._read_frame()

    def close(self) -> None:
        self._capture.release()

    def _read_frame(self) -> pygame.Surface:
        success, frame = self._capture.read()
        if not success:
            self._restart()
            success, frame = self._capture.read()
        if not success:
            raise RuntimeError(f"Unable to decode a frame from: {self.video_path}")

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if self.brightness < 1:
            rgb_frame = cv2.convertScaleAbs(
                rgb_frame,
                alpha=self.brightness,
                beta=0,
            )
        height, width = rgb_frame.shape[:2]
        surface = pygame.image.frombuffer(
            rgb_frame.tobytes(),
            (width, height),
            "RGB",
        ).convert()
        self.revision += 1
        return surface

    def _restart(self) -> None:
        self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)

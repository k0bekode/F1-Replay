import sys
from pathlib import Path

import pygame

from f1_replay.ui.assets import resolve_asset


# 
# - app.py ("from f1_replay.ui.window_config import WindowConfig")


F1_WINDOW_ICON_PATH = Path("Logos") / "F1-Window-Icon.png"


class WindowConfig:
    """Apply global pygame window settings for all pages in the app."""

    CAPTION = "Formula 1 Replay"
    DEFAULT_WINDOW_SIZE = (1280, 720)
    WINDOWS_APP_ID = "f1replay.app"

    @staticmethod
    def apply_process_identity() -> None:
        """Register a Windows taskbar identity before the window is created."""
        if sys.platform != "win32":
            return

        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                WindowConfig.WINDOWS_APP_ID
            )
        except (AttributeError, OSError):
            return

    @staticmethod
    def apply() -> None:
        """Apply global window configuration after the display is created."""
        pygame.display.set_caption(WindowConfig.CAPTION)
        try:
            icon = pygame.image.load(str(resolve_asset(F1_WINDOW_ICON_PATH)))
            pygame.display.set_icon(icon)
        except (FileNotFoundError, pygame.error):
            return

"""Large car hero stage with graceful no-art fallback."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.driver_view import DriverIdentity
from f1_replay.ui.components.driver_view.primitives import MUTED
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.car_stage import DriverCarStage")


class DriverCarStage:
    def __init__(self, fonts: FontBook | None = None) -> None:
        from .wheel_animation import WheelMotion
        self.motion = WheelMotion()
        self.fonts = fonts or FontBook()
        self._images: dict[Path, pygame.Surface] = {}
        self._scaled_images: dict[
            tuple[Path, tuple[int, int]], pygame.Surface
        ] = {}
        self._backgrounds: dict[tuple[int, int], pygame.Surface] = {}
        self.yaw, self.pitch, self.zoom = 1.05, 0.30, 1.0
        self.dragging = False
        self._model = None
        self._render_result = None
        self._render_surface = None
        self._fitted_surface = None
        self._fitted_size = None

    def cancel_interaction(self):
        self.dragging = False

    def handle_event(self, event, rect, identity):
        if identity.car_model is None:
            self.dragging = False
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and rect.collidepoint(event.pos):
            if event.button == 1:
                self.dragging = True
                return True
            if event.button == 3:
                self.yaw, self.pitch, self.zoom = 1.05, 0.30, 1.0
                return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return True
        if event.type == pygame.MOUSEMOTION and self.dragging:
            self.yaw = (self.yaw - event.rel[0] * 0.008) % 6.283185307
            self.pitch = max(-0.15, min(1.35, self.pitch + event.rel[1] * 0.008))
            return True
        if event.type == pygame.MOUSEWHEEL and rect.collidepoint(pygame.mouse.get_pos()):
            self.zoom = max(0.65, min(1.8, self.zoom * 1.1 ** max(-10, min(10, event.y))))
            return True
        return False

    def _draw_model(self, surface, rect, identity, scale):
        from f1_replay.ui.components.driver_view.car_renderer import car_render_worker

        if identity.car_model != self._model:
            self._model = identity.car_model
            self._render_result = self._render_surface = None
            self.yaw, self.pitch, self.zoom = 1.05, 0.30, 1.0
            self.dragging = False
        # Bound GPU readback on large/HiDPI windows, preserving the aspect ratio.
        ratio = min(2.0, 1600 / rect.width)
        size = (max(1, round(rect.width * ratio)), max(1, round(rect.height * ratio)))
        request = (self._model, size, self.yaw, self.pitch, self.zoom, self.motion.distance)
        result = car_render_worker().submit(request)
        label = "Loading 3D car..."
        if result is not None and result[0][0] == self._model:
            if result[1] is not None:
                if result is not self._render_result:
                    image = pygame.image.frombytes(result[1], result[0][1], "RGBA", True)
                    self._render_surface = image
                    self._render_result = result
                    self._fitted_size = None
                if self._fitted_size != rect.size:
                    self._fitted_surface = pygame.transform.smoothscale(self._render_surface, rect.size)
                    self._fitted_size = rect.size
                surface.blit(self._fitted_surface, rect)
                label = "Drag to rotate  |  Scroll to zoom  |  Right-click to reset"
            else:
                label = result[2]
        text = self.fonts.get(max(10, round(13 * scale))).render(label, True, MUTED)
        surface.blit(text, text.get_rect(midbottom=(rect.centerx, rect.bottom - round(10 * scale))))

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        identity: DriverIdentity,
        scale: float = 1.0,
    ) -> None:
        stage = self._backgrounds.get(rect.size)
        if stage is None:
            stage = pygame.Surface(rect.size, pygame.SRCALPHA)
            for y in range(rect.height):
                alpha = int(190 * y / max(1, rect.height))
                pygame.draw.line(
                    stage, (3, 10, 16, alpha), (0, y), (rect.width, y)
                )
            self._backgrounds[rect.size] = stage
        surface.blit(stage, rect)
        if identity.car_model is not None:
            self._draw_model(surface, rect, identity, scale)
            return
        image = self._load(identity.car_image)
        if image is None:
            text = self.fonts.get(round(18 * scale)).render(
                f"{identity.team} car artwork unavailable", True, MUTED
            )
            surface.blit(text, text.get_rect(center=rect.center))
            return
        ratio = min(
            (rect.width * 0.94) / image.get_width(),
            (rect.height * 0.82) / image.get_height(),
        )
        size = (
            max(1, round(image.get_width() * ratio)),
            max(1, round(image.get_height() * ratio)),
        )
        key = (identity.car_image, size)
        fitted = self._scaled_images.get(key)
        if fitted is None:
            fitted = pygame.transform.smoothscale(image, size)
            self._scaled_images[key] = fitted
        surface.blit(
            fitted,
            fitted.get_rect(midbottom=(rect.centerx, rect.bottom - round(22 * scale))),
        )

    def _load(self, path: Path | None) -> pygame.Surface | None:
        if path is None or not path.is_file():
            return None
        if path not in self._images:
            try:
                self._images[path] = pygame.image.load(str(path)).convert_alpha()
            except pygame.error:
                return None
        return self._images[path]

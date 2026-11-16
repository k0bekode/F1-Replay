"""Hero artwork used by both driver-view and track-view pause variants."""

from __future__ import annotations

from pathlib import Path

import pygame
from PIL import Image

from f1_replay.ui.replay_theme import FontBook


# 
# - replay_pause.py ("from f1_replay.ui.components.replay_pause.hero import ReplayPauseHero")


class ReplayPauseHero:
    """Load optional production artwork and provide deterministic fallbacks."""

    def __init__(self, fonts: FontBook) -> None:
        self.fonts = fonts
        self._images: dict[Path, pygame.Surface | None] = {}

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        *,
        image_path: Path | None,
        is_driver: bool,
        track_points: tuple[tuple[float, float], ...] = (),
        accent_colour: tuple[int, int, int] = (244, 22, 30),
        scale: float,
    ) -> None:
        inner = rect.inflate(-max(12, round(20 * scale)), -max(12, round(20 * scale)))
        image = self._load(image_path)
        if image is not None:
            self._contain(surface, image, inner)
        elif is_driver:
            self._draw_car_fallback(surface, inner, scale, accent_colour)
        else:
            self._draw_track(surface, inner, track_points, scale, accent_colour)

    def _load(self, path: Path | None) -> pygame.Surface | None:
        if path is None:
            return None
        path = Path(path)
        if path not in self._images:
            try:
                if path.suffix.casefold() == ".svg":
                    self._images[path] = pygame.image.load(str(path))
                else:
                    with Image.open(path) as source:
                        rgba = source.convert("RGBA")
                        self._images[path] = pygame.image.frombytes(
                            rgba.tobytes(), rgba.size, "RGBA"
                        )
            except (FileNotFoundError, OSError, pygame.error):
                self._images[path] = None
        return self._images[path]

    @staticmethod
    def _contain(
        surface: pygame.Surface,
        image: pygame.Surface,
        rect: pygame.Rect,
    ) -> None:
        bounds = image.get_bounding_rect(min_alpha=8)
        if bounds.width and bounds.height:
            image = image.subsurface(bounds)
        factor = min(rect.width / image.get_width(), rect.height / image.get_height())
        size = (
            max(1, round(image.get_width() * factor)),
            max(1, round(image.get_height() * factor)),
        )
        scaled = pygame.transform.smoothscale(image, size)
        surface.blit(scaled, scaled.get_rect(center=rect.center))

    def _draw_car_fallback(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        scale: float,
        accent_colour: tuple[int, int, int],
    ) -> None:
        floor_y = rect.bottom - round(42 * scale)
        shadow = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.ellipse(
            shadow,
            (*accent_colour, 42),
            (
                round(rect.width * 0.16),
                round(rect.height * 0.68),
                round(rect.width * 0.70),
                round(rect.height * 0.18),
            ),
        )
        surface.blit(shadow, rect)
        body = [
            (rect.x + round(rect.width * 0.08), floor_y - round(38 * scale)),
            (rect.x + round(rect.width * 0.35), floor_y - round(74 * scale)),
            (rect.x + round(rect.width * 0.58), floor_y - round(70 * scale)),
            (rect.x + round(rect.width * 0.80), floor_y - round(42 * scale)),
            (rect.x + round(rect.width * 0.91), floor_y - round(35 * scale)),
            (rect.x + round(rect.width * 0.84), floor_y - round(10 * scale)),
            (rect.x + round(rect.width * 0.16), floor_y - round(10 * scale)),
        ]
        pygame.draw.polygon(surface, (35, 39, 47), body)
        pygame.draw.lines(
            surface, accent_colour, False, body[:5], max(2, round(3 * scale))
        )
        for x in (0.24, 0.76):
            pygame.draw.circle(
                surface,
                (2, 3, 5),
                (rect.x + round(rect.width * x), floor_y),
                round(35 * scale),
            )
            pygame.draw.circle(
                surface,
                (90, 95, 104),
                (rect.x + round(rect.width * x), floor_y),
                round(18 * scale),
                width=max(2, round(3 * scale)),
            )

    def _draw_track(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        track_points: tuple[tuple[float, float], ...],
        scale: float,
        accent_colour: tuple[int, int, int],
    ) -> None:
        points = track_points or self._fallback_track_points()
        mapped = self._fit_track(points, rect)
        width = max(4, round(8 * scale))
        pygame.draw.lines(surface, (28, 31, 38), True, mapped, width * 3)
        pygame.draw.lines(surface, (234, 236, 239), True, mapped, width)

    @staticmethod
    def _fit_track(
        points: tuple[tuple[float, float], ...], rect: pygame.Rect
    ) -> list[tuple[int, int]]:
        minimum_x = min(point[0] for point in points)
        maximum_x = max(point[0] for point in points)
        minimum_y = min(point[1] for point in points)
        maximum_y = max(point[1] for point in points)
        width = max(1.0, maximum_x - minimum_x)
        height = max(1.0, maximum_y - minimum_y)
        drawing = rect.inflate(-round(rect.width * 0.16), -round(rect.height * 0.22))
        factor = min(drawing.width / width, drawing.height / height)
        mapped_width = width * factor
        mapped_height = height * factor
        left = drawing.centerx - mapped_width / 2
        top = drawing.centery - mapped_height / 2
        return [
            (
                round(left + (x - minimum_x) * factor),
                round(top + (maximum_y - y) * factor),
            )
            for x, y in points
        ]

    @staticmethod
    def _fallback_track_points() -> tuple[tuple[float, float], ...]:
        return (
            (0.14, 0.58),
            (0.23, 0.34),
            (0.39, 0.26),
            (0.54, 0.37),
            (0.72, 0.25),
            (0.86, 0.43),
            (0.76, 0.65),
            (0.57, 0.71),
            (0.42, 0.61),
            (0.29, 0.75),
        )

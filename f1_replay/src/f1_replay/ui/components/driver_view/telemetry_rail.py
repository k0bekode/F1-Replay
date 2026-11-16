"""Truthful radial telemetry rail for the detailed Driver View."""

from __future__ import annotations

import math
from pathlib import Path

import pygame

from f1_replay.models.driver_view import DriverTelemetry, SessionState
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.driver_view.primitives import (
    GREEN,
    LINE,
    MUTED,
    RED,
    WHITE,
    panel,
    value,
)
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.telemetry_rail import DriverTelemetryRail")


class DriverTelemetryRail:
    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()
        self._brand: pygame.Surface | None = None
        self._brand_loaded = False
        self._scaled_brands: dict[tuple[int, int], pygame.Surface] = {}
        self._gauge_fonts: dict[int, pygame.font.Font] = {}

    def draw(
        self,
        surface,
        rect,
        telemetry: DriverTelemetry,
        session: SessionState,
        scale=1.0,
    ):
        panel(surface, rect, border=False)
        pad = round(14 * scale)
        brand = self._brand_image()
        if brand is not None:
            target = pygame.Rect(
                rect.x + round(15 * scale),
                rect.y + round(5 * scale),
                rect.width - round(30 * scale),
                round(79 * scale),
            )
            ratio = min(
                target.width / brand.get_width(), target.height / brand.get_height()
            )
            size = (
                max(1, round(brand.get_width() * ratio)),
                max(1, round(brand.get_height() * ratio)),
            )
            fitted = self._scaled_brands.get(size)
            if fitted is None:
                fitted = pygame.transform.smoothscale(brand, size)
                self._scaled_brands[size] = fitted
            surface.blit(fitted, fitted.get_rect(center=target.center))
        else:
            fallback = self.fonts.get(round(18 * scale)).render(
                "F1 REPLAY", True, WHITE
            )
            surface.blit(
                fallback, fallback.get_rect(midtop=(rect.centerx, rect.y + 20))
            )
        lap = f"LAP  {value(session.current_lap)} / {value(session.total_laps)}"
        lap_image = self.fonts.get(round(22 * scale)).render(lap, True, WHITE)
        surface.blit(
            lap_image,
            lap_image.get_rect(midtop=(rect.centerx, rect.y + round(116 * scale))),
        )
        self._continuous_gauge(
            surface,
            (rect.centerx, rect.y + round(260 * scale)),
            round(99 * scale),
            "THROTTLE",
            telemetry.throttle_percent,
            100.0,
            GREEN,
            "%",
            scale,
        )
        self._continuous_gauge(
            surface,
            (rect.centerx, rect.y + round(472 * scale)),
            round(99 * scale),
            "ENGINE",
            None if telemetry.rpm is None else float(telemetry.rpm),
            15000.0,
            (45, 146, 255),
            "RPM",
            scale,
        )
        brake_rect = pygame.Rect(
            rect.x + pad,
            rect.y + round(580 * scale),
            rect.width - pad * 2,
            round(46 * scale),
        )
        active = telemetry.brake_active
        outline_colour = RED if active else MUTED
        label_colour = RED if active else WHITE
        state_colour = RED if active else MUTED
        pygame.draw.rect(
            surface,
            outline_colour,
            brake_rect,
            max(1, round(2 * scale)),
            border_radius=6,
        )
        surface.blit(
            self.fonts.get(round(14 * scale)).render("BRAKE", True, label_colour),
            (brake_rect.x + round(12 * scale), brake_rect.y + round(12 * scale)),
        )
        state = "ACTIVE" if active else ("OFF" if active is False else "--")
        label = self.fonts.get(round(14 * scale)).render(state, True, state_colour)
        surface.blit(
            label,
            label.get_rect(
                right=brake_rect.right - round(12 * scale), centery=brake_rect.centery
            ),
        )
        pygame.draw.line(
            surface,
            LINE,
            (rect.x + pad, rect.y + round(650 * scale)),
            (rect.right - pad, rect.y + round(650 * scale)),
        )
        surface.blit(
            self.fonts.get(round(12 * scale)).render("GEAR", True, MUTED),
            self.fonts.get(round(12 * scale))
            .render("GEAR", True, MUTED)
            .get_rect(midtop=(rect.centerx, rect.y + round(669 * scale))),
        )
        gear = self.fonts.get(round(76 * scale)).render(
            value(telemetry.gear), True, WHITE
        )
        surface.blit(
            gear, gear.get_rect(midtop=(rect.centerx, rect.y + round(690 * scale)))
        )

    def _brand_image(self) -> pygame.Surface | None:
        if self._brand_loaded:
            return self._brand
        self._brand_loaded = True
        try:
            path = resolve_asset(Path("Logos") / "F1-REPLAY-Logo-White.png")
            source = pygame.image.load(str(path))
            bounds = source.get_bounding_rect(min_alpha=15)
            self._brand = source.subsurface(bounds).copy() if bounds.width else source
        except (FileNotFoundError, OSError, pygame.error):
            self._brand = None
        return self._brand

    def _continuous_gauge(
        self, surface, center, radius, label, raw, maximum, colour, unit, scale
    ):
        """Draw the near-complete, bottom-opening dial used by the telemetry rail."""

        if label == "THROTTLE" and raw is not None:
            raw = max(0.0, min(float(raw), 100.0))

        # The dial runs from the lower-right to the lower-left, leaving a clean,
        # symmetric opening beneath the value. Progress grows clockwise from the
        # lower-left, matching the supplied dashboard reference.
        start, stop = -45.0, 225.0
        span = stop - start
        ratio = 0.0 if raw is None else max(0.0, min(raw / maximum, 1.0))
        outer_bounds = pygame.Rect(
            center[0] - radius,
            center[1] - radius,
            radius * 2,
            radius * 2,
        )
        inner_radius = radius - round(8 * scale)
        inner_bounds = pygame.Rect(
            center[0] - inner_radius,
            center[1] - inner_radius,
            inner_radius * 2,
            inner_radius * 2,
        )

        # Fine outer and inner rings reproduce the layered bezel in the reference.
        pygame.draw.arc(
            surface,
            WHITE,
            outer_bounds,
            math.radians(start),
            math.radians(stop),
            max(1, round(scale)),
        )
        pygame.draw.arc(
            surface,
            (82, 88, 96),
            inner_bounds,
            math.radians(start),
            math.radians(stop),
            max(1, round(scale)),
        )

        track_radius = radius - round(15 * scale)
        track_bounds = pygame.Rect(
            center[0] - track_radius,
            center[1] - track_radius,
            track_radius * 2,
            track_radius * 2,
        )
        track_width = max(4, round(11 * scale))
        pygame.draw.arc(
            surface,
            (25, 30, 37),
            track_bounds,
            math.radians(start),
            math.radians(stop),
            track_width,
        )

        if raw is not None and ratio > 0:
            indicator = stop - span * ratio
            # Adjacent overlapping pieces form one unbroken arc while allowing
            # the subtle dark-to-bright sweep visible in the supplied design.
            pieces = max(1, math.ceil((stop - indicator) / 2.0))
            dark = tuple(max(0, round(channel * 0.24)) for channel in colour)
            for index in range(pieces):
                progress = (index + 1) / pieces
                segment_colour = tuple(
                    round(dark[channel] + (colour[channel] - dark[channel]) * progress)
                    for channel in range(3)
                )
                a0 = stop - (stop - indicator) * (index + 1) / pieces
                a1 = stop - (stop - indicator) * index / pieces
                pygame.draw.arc(
                    surface,
                    segment_colour,
                    track_bounds,
                    math.radians(a0 - 0.8),
                    math.radians(a1 + 0.8),
                    track_width,
                )

            marker_angle = math.radians(indicator)
            marker_outer = track_radius + round(1 * scale)
            marker_inner = track_radius - track_width - round(16 * scale)
            pygame.draw.line(
                surface,
                WHITE,
                (
                    round(center[0] + math.cos(marker_angle) * marker_inner),
                    round(center[1] - math.sin(marker_angle) * marker_inner),
                ),
                (
                    round(center[0] + math.cos(marker_angle) * marker_outer),
                    round(center[1] - math.sin(marker_angle) * marker_outer),
                ),
                max(1, round(2 * scale)),
            )

        title = self.fonts.get(round(11 * scale)).render(label, True, MUTED)
        surface.blit(
            title, title.get_rect(midbottom=(center[0], center[1] - round(28 * scale)))
        )
        shown = (
            "--"
            if raw is None
            else (f"{raw / 1000:.1f}" if unit == "RPM" else str(round(raw)))
        )
        number = self._gauge_font(round(48 * scale)).render(shown, True, WHITE)
        surface.blit(number, number.get_rect(center=(center[0], center[1])))
        unit_img = self.fonts.get(round(12 * scale)).render(unit, True, MUTED)
        surface.blit(
            unit_img,
            unit_img.get_rect(midtop=(center[0], center[1] + round(28 * scale))),
        )

        # Endpoint labels sit immediately above the bottom opening.
        for angle, text in ((stop, "0"), (start, "15K" if unit == "RPM" else "100")):
            radians = math.radians(angle)
            label_image = self.fonts.get(round(8 * scale)).render(text, True, MUTED)
            anchor = (
                round(center[0] + math.cos(radians) * (radius - round(14 * scale))),
                round(center[1] - math.sin(radians) * radius + round(8 * scale)),
            )
            surface.blit(label_image, label_image.get_rect(center=anchor))

    def _gauge_font(self, size: int) -> pygame.font.Font:
        """Return the dedicated typeface used only for central gauge values."""

        size = max(8, size)
        if size not in self._gauge_fonts:
            path = resolve_asset(Path("fonts") / "gauge.ttf")
            self._gauge_fonts[size] = pygame.font.Font(str(path), size)
        return self._gauge_fonts[size]

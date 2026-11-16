"""Scalable central track viewport for the race replay page."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot
from pathlib import Path

import pygame
import pygame.gfxdraw

from f1_replay.models.replay_page import (
    PitLaneDriverFrame,
    TrackMarkerFrame,
    TrackViewportFrame,
)
from f1_replay.track.circuit_geometry import CircuitGeometry
from f1_replay.ui.components.race_replay.circuit_renderer import (
    ScreenTransform,
    draw_circuit,
)
from f1_replay.ui.components.race_replay.driver_marker_callout import (
    DriverMarkerCallout,
)
from f1_replay.ui.replay_theme import (
    BORDER,
    MUTED_TEXT,
    PANEL,
    PRIMARY_TEXT,
    SECONDARY_TEXT,
    FontBook,
)


# 
# - race_replay.py ("from f1_replay.ui.components.race_replay.track_viewport import TrackViewport")
# - replay_footer.py ("from f1_replay.ui.components.race_replay.track_viewport import TrackViewport")


TRACK_EDGE = (255, 255, 255)
SCENE_BACKGROUND = (2, 7, 11)
SUPERSAMPLE_SCALE = 3
TRACK_PADDING_RATIO = 0.09

BackgroundSource = pygame.Surface | str | Path


@dataclass(frozen=True)
class TrackTransform:
    """Affine coordinate transform fitted inside a viewport rectangle."""

    minimum_x: float
    minimum_y: float
    maximum_y: float
    scale: float
    offset_x: float
    offset_y: float
    geometry: CircuitGeometry | None = None

    def project(self, point: tuple[float, float]) -> tuple[int, int]:
        if self.geometry is not None:
            point = self.geometry.rotate_point(point)
        return (
            round(self.offset_x + (point[0] - self.minimum_x) * self.scale),
            round(self.offset_y + (self.maximum_y - point[1]) * self.scale),
        )


class TrackViewport:
    """Render the circuit and markers without owning replay selection state."""

    def __init__(
        self,
        fonts: FontBook | None = None,
        *,
        marker_radius: int = 7,
        background: BackgroundSource | None = None,
        show_selected_callout: bool = True,
        track_colour_override: tuple[int, int, int] | None = None,
        selected_halo_scale: float = 1.0,
        selected_outline_padding: int = 5,
        show_pit_lane: bool = True,
    ) -> None:
        self._fonts = fonts or FontBook()
        self.marker_radius = marker_radius
        self.show_selected_callout = show_selected_callout
        self.track_colour_override = track_colour_override
        self.selected_halo_scale = selected_halo_scale
        self.selected_outline_padding = selected_outline_padding
        self.show_pit_lane = show_pit_lane
        self.show_corners = False
        self._callout = DriverMarkerCallout(
            self._fonts,
            marker_radius=marker_radius,
        )
        self._background_source = background
        self._loaded_background: pygame.Surface | None = (
            background if isinstance(background, pygame.Surface) else None
        )
        self._background_load_attempted = isinstance(background, pygame.Surface)
        self._cached_track_key: tuple[object, ...] | None = None
        self._cached_track_points: tuple[tuple[float, float], ...] | None = None
        self._cached_track: pygame.Surface | None = None
        self._cached_transform_key: tuple[object, ...] | None = None
        self._cached_transform: TrackTransform | None = None

    def toggle_corners(self) -> bool:
        """Toggle only the prototype's corner numbers, never driver markers."""
        self.show_corners = not self.show_corners
        self._cached_track_key = None
        return self.show_corners

    def set_background(self, background: BackgroundSource | None) -> None:
        """Set an optional aerial image without making one a rendering requirement."""
        self._background_source = background
        self._loaded_background = (
            background if isinstance(background, pygame.Surface) else None
        )
        self._background_load_attempted = isinstance(background, pygame.Surface)
        self._cached_track_key = None
        self._cached_track_points = None
        self._cached_track = None

    def coordinate_transform(
        self,
        rect: pygame.Rect,
        frame: TrackViewportFrame,
    ) -> TrackTransform | None:
        """Return the aspect-preserving transform used by drawing and hit tests."""
        # The circuit is the canonical coordinate space.  In particular, do not
        # let a noisy/outlying live marker alter the bounds: the cached circuit
        # surface is rendered from ``track_points`` and marker projection must
        # use that exact same transform.
        geometry = frame.circuit_geometry
        transform_key = (*rect, id(geometry))
        if geometry is not None and self._cached_transform_key == transform_key:
            return self._cached_transform
        points = (
            [
                tuple(point)
                for edge in (geometry.left_edge, geometry.right_edge)
                for point in edge
            ]
            if geometry is not None
            else list(frame.track_points)
        )
        if not points:
            points.extend(
                (marker.x_coordinate, marker.y_coordinate) for marker in frame.markers
            )
        if not points:
            return None

        minimum_x = min(point[0] for point in points)
        maximum_x = max(point[0] for point in points)
        minimum_y = min(point[1] for point in points)
        maximum_y = max(point[1] for point in points)
        source_width = maximum_x - minimum_x
        source_height = maximum_y - minimum_y

        padding = max(18, round(min(rect.width, rect.height) * TRACK_PADDING_RATIO))
        available_width = max(1, rect.width - padding * 2)
        available_height = max(1, rect.height - padding * 2)
        x_scale = available_width / source_width if source_width else float("inf")
        y_scale = available_height / source_height if source_height else float("inf")
        scale = min(x_scale, y_scale)
        if scale == float("inf"):
            scale = 1.0

        rendered_width = source_width * scale
        rendered_height = source_height * scale
        offset_x = rect.left + (rect.width - rendered_width) / 2
        offset_y = rect.top + (rect.height - rendered_height) / 2
        transform = TrackTransform(
            minimum_x,
            minimum_y,
            maximum_y,
            scale,
            offset_x,
            offset_y,
            geometry,
        )
        if geometry is not None:
            self._cached_transform_key = transform_key
            self._cached_transform = transform
        return transform

    def marker_positions(
        self,
        rect: pygame.Rect,
        frame: TrackViewportFrame,
    ) -> tuple[tuple[TrackMarkerFrame, tuple[int, int]], ...]:
        transform = self.coordinate_transform(rect, frame)
        if transform is None:
            return ()
        return tuple(
            (
                marker,
                transform.project((marker.x_coordinate, marker.y_coordinate)),
            )
            for marker in frame.markers
        )

    def hit_test(
        self,
        point: tuple[int, int],
        rect: pygame.Rect,
        frame: TrackViewportFrame,
    ) -> str | None:
        """Return the closest clicked marker code; selection policy stays external."""
        if not rect.collidepoint(point):
            return None
        tolerance = self.marker_radius + 5
        matches = [
            (hypot(point[0] - position[0], point[1] - position[1]), marker)
            for marker, position in self.marker_positions(rect, frame)
            if hypot(point[0] - position[0], point[1] - position[1]) <= tolerance
        ]
        if not matches:
            for driver, row in self._pit_lane_layout(
                rect, frame.pit_lane_drivers if self.show_pit_lane else ()
            )[1]:
                if row.collidepoint(point):
                    return driver.driver_code
            return None
        _, closest = min(matches, key=lambda match: match[0])
        return closest.driver_code

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: TrackViewportFrame,
    ) -> None:
        transform = self.coordinate_transform(rect, frame)
        if transform is None:
            self._draw_unavailable(surface, rect, frame.unavailable_reason)
            return

        previous_clip = surface.get_clip()
        surface.set_clip(previous_clip.clip(rect))
        surface.blit(
            self._track_surface(
                rect,
                frame.track_points,
                frame.circuit_geometry,
                self.track_colour_override or frame.race_flag.circuit_border_colour,
            ),
            rect.topleft,
        )
        if frame.circuit_geometry is None:
            self._draw_unavailable(surface, rect, frame.unavailable_reason)

        selected: list[tuple[TrackMarkerFrame, tuple[int, int]]] = []
        for marker, position in self.marker_positions(rect, frame):
            self._draw_driver_marker(surface, position, marker.colour)
            if marker.manually_selected:
                selected.append((marker, position))

        for marker, position in selected:
            if self.show_selected_callout:
                self._callout.draw(
                    surface,
                    position,
                    marker.driver_code,
                    marker.colour,
                    rect,
                    animation_seconds=pygame.time.get_ticks() / 1000.0,
                )
            else:
                self._callout.draw_selected_halo(
                    surface,
                    position,
                    marker.colour,
                    pygame.time.get_ticks() / 1000.0,
                    self.selected_halo_scale,
                )
                pygame.draw.circle(
                    surface,
                    PRIMARY_TEXT,
                    position,
                    self.marker_radius + self.selected_outline_padding,
                    2,
                )
        if self.show_pit_lane:
            self._draw_pit_lane(surface, rect, frame.pit_lane_drivers)
        surface.set_clip(previous_clip)

    def _draw_pit_lane(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        drivers: tuple[PitLaneDriverFrame, ...],
    ) -> None:
        if not drivers:
            return
        panel, rows = self._pit_lane_layout(rect, drivers)
        layer = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (*PANEL, 232), layer.get_rect(), border_radius=6)
        pygame.draw.rect(layer, BORDER, layer.get_rect(), width=1, border_radius=6)
        surface.blit(layer, panel.topleft)
        heading_font = self._fonts.get(max(9, round(panel.width * 0.075)))
        row_font = self._fonts.get(max(11, round(panel.width * 0.09)))
        surface.blit(
            heading_font.render("PIT LANE", True, SECONDARY_TEXT),
            (panel.x + 9, panel.y + 7),
        )
        for driver, row in rows:
            if driver.manually_selected:
                pygame.draw.rect(surface, BORDER, row, border_radius=3)
            centre = (row.x + 9, row.centery)
            pygame.gfxdraw.filled_circle(surface, *centre, 4, driver.colour)
            pygame.gfxdraw.aacircle(surface, *centre, 4, driver.colour)
            surface.blit(
                row_font.render(driver.driver_code, True, PRIMARY_TEXT),
                (row.x + 19, row.centery - row_font.get_height() // 2),
            )
            timer = self._pit_time(driver.elapsed_seconds)
            timing = row_font.render(timer, True, MUTED_TEXT)
            surface.blit(
                timing,
                timing.get_rect(right=row.right - 5, centery=row.centery),
            )
        overflow = self._pit_lane_overflow(drivers)
        if overflow is not None and rows:
            text, colour = overflow
            overflow_row = rows[-1][1].move(0, rows[-1][1].height)
            label = row_font.render(text, True, colour)
            surface.blit(label, label.get_rect(center=overflow_row.center))

    @staticmethod
    def _pit_lane_layout(
        rect: pygame.Rect,
        drivers: tuple[PitLaneDriverFrame, ...],
    ) -> tuple[pygame.Rect, tuple[tuple[PitLaneDriverFrame, pygame.Rect], ...]]:
        if not drivers:
            return pygame.Rect(rect.right, rect.top, 0, 0), ()
        margin = max(8, round(min(rect.width, rect.height) * 0.018))
        width = max(132, min(180, round(rect.width * 0.21)))
        row_height = max(22, round(rect.height * 0.036))
        heading_height = max(27, round(rect.height * 0.045))
        visible = drivers[: min(len(drivers), 7)]
        overflow_rows = 1 if len(drivers) > len(visible) else 0
        panel = pygame.Rect(
            rect.right - width - margin,
            rect.top + margin,
            width,
            heading_height + row_height * (len(visible) + overflow_rows) + 5,
        )
        rows = tuple(
            (
                driver,
                pygame.Rect(
                    panel.x + 5,
                    panel.y + heading_height + index * row_height,
                    panel.width - 10,
                    row_height,
                ),
            )
            for index, driver in enumerate(visible)
        )
        return panel, rows

    @staticmethod
    def _pit_lane_overflow(
        drivers: tuple[PitLaneDriverFrame, ...],
    ) -> tuple[str, tuple[int, int, int]] | None:
        """Summarise hidden pit entries using the last visible driver's team."""
        visible_limit = 7
        hidden = len(drivers) - visible_limit
        if hidden <= 0:
            return None
        return f"+{hidden}", drivers[visible_limit - 1].colour

    @staticmethod
    def _pit_time(seconds: float | None) -> str:
        if seconds is None:
            return "—"
        minutes, whole_seconds = divmod(int(seconds), 60)
        return f"{minutes}:{whole_seconds:02}"

    def _track_surface(
        self,
        rect: pygame.Rect,
        track_points: tuple[tuple[float, float], ...],
        geometry: CircuitGeometry | None = None,
        edge_colour: tuple[int, int, int] = TRACK_EDGE,
    ) -> pygame.Surface:
        key = (
            rect.size,
            self._background_cache_key(),
            id(geometry),
            self.show_corners,
            edge_colour,
        )
        if (
            self._cached_track_key == key
            and self._cached_track_points is track_points
            and self._cached_track is not None
        ):
            return self._cached_track

        render_scale = SUPERSAMPLE_SCALE
        render_size = (rect.width * render_scale, rect.height * render_scale)
        track_surface = pygame.Surface(render_size, pygame.SRCALPHA)
        self._draw_background(track_surface, render_scale)
        # Fit once at display resolution. Scaling those exact offsets avoids
        # the old mismatch between supersampled circuit and driver projection.
        local_rect = pygame.Rect((0, 0), rect.size)
        local_frame = TrackViewportFrame(
            track_points, (), "Circuit unavailable", geometry
        )
        transform = self.coordinate_transform(local_rect, local_frame)
        if transform is not None and geometry is not None:
            draw_circuit(
                track_surface,
                geometry,
                ScreenTransform(
                    transform.minimum_x,
                    transform.maximum_y,
                    transform.scale * render_scale,
                    transform.offset_x * render_scale,
                    transform.offset_y * render_scale,
                ),
                show_corners=self.show_corners,
                fonts=self._fonts,
                render_scale=render_scale,
                edge_colour=edge_colour,
            )

        scaled_track = pygame.transform.smoothscale(track_surface, rect.size)
        self._cached_track = pygame.Surface(rect.size)
        self._cached_track.blit(scaled_track, (0, 0))
        self._cached_track_key = key
        self._cached_track_points = track_points
        return self._cached_track

    def _background_cache_key(self) -> tuple[str, object]:
        source = self._background_source
        if isinstance(source, pygame.Surface):
            return ("surface", id(source))
        if source is None:
            return ("generated", "default")
        return ("path", str(Path(source)))

    def _draw_background(
        self,
        surface: pygame.Surface,
        render_scale: int,
    ) -> None:
        surface.fill((*SCENE_BACKGROUND, 255))
        background = self._resolve_background()
        if background is None:
            return

        source_width, source_height = background.get_size()
        target_width, target_height = surface.get_size()
        if source_width < 1 or source_height < 1:
            surface.fill((*SCENE_BACKGROUND, 255))
            return
        scale = max(target_width / source_width, target_height / source_height)
        scaled_size = (
            max(1, round(source_width * scale)),
            max(1, round(source_height * scale)),
        )
        fitted = pygame.transform.smoothscale(background, scaled_size)
        crop = pygame.Rect(
            (fitted.get_width() - target_width) // 2,
            (fitted.get_height() - target_height) // 2,
            target_width,
            target_height,
        )
        surface.blit(fitted, (0, 0), crop)

    def _resolve_background(self) -> pygame.Surface | None:
        if self._background_load_attempted:
            return self._loaded_background
        self._background_load_attempted = True
        source = self._background_source
        if source is None:
            return None
        try:
            self._loaded_background = pygame.image.load(str(Path(source)))
        except (FileNotFoundError, pygame.error, OSError):
            self._loaded_background = None
        return self._loaded_background

    @staticmethod
    def _draw_scene_texture(
        surface: pygame.Surface,
        _render_scale: int,
    ) -> None:
        """Compatibility hook: the generated scene is now a grid-free fill."""
        surface.fill((*SCENE_BACKGROUND, 255))

    def _draw_driver_marker(
        self,
        surface: pygame.Surface,
        position: tuple[int, int],
        colour: tuple[int, int, int],
    ) -> None:
        """Draw the high-contrast team-colour dot used by every driver."""
        x, y = position
        ring_radius = self.marker_radius + 3
        pygame.gfxdraw.filled_circle(surface, x, y, ring_radius, TRACK_EDGE)
        pygame.gfxdraw.aacircle(surface, x, y, ring_radius, TRACK_EDGE)
        pygame.gfxdraw.filled_circle(surface, x, y, self.marker_radius, colour)
        pygame.gfxdraw.aacircle(surface, x, y, self.marker_radius, colour)

    def _draw_unavailable(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        reason: str | None,
    ) -> None:
        font = self._fonts.get(max(13, round(rect.height * 0.035)))
        message = reason.strip() if reason and reason.strip() else "Track unavailable"
        label = font.render(message, True, MUTED_TEXT)
        surface.blit(label, label.get_rect(center=rect.center))

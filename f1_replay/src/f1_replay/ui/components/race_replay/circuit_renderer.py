"""Road boundaries and corner bubbles ported from the track renderer prototype.

Only the circuit and corner display belong here. Driver dots, selection halos,
timing, controls, sector labels and speed-trap overlays are not owned here.
"""

from dataclasses import dataclass

import numpy as np
import pygame
import pygame.gfxdraw

from f1_replay.track.circuit_geometry import CircuitGeometry as TrackGeometry
from f1_replay.ui.replay_theme import FontBook


# 
# - track_viewport.py ("from f1_replay.ui.components.race_replay.circuit_renderer import (")


TRACK_SURFACE = (50, 54, 58)
TRACK_EDGE = (235, 235, 235)
CORNER_BUBBLE = (22, 24, 36)
WHITE = (255, 255, 255)


@dataclass(frozen=True)
class ScreenTransform:
    min_x: float
    max_y: float
    scale: float
    offset_x: float
    offset_y: float


def _to_screen(points: np.ndarray, transform: ScreenTransform) -> list[tuple[int, int]]:
    x = (points[:, 0] - transform.min_x) * transform.scale + transform.offset_x
    y = (transform.max_y - points[:, 1]) * transform.scale + transform.offset_y
    return list(zip(np.rint(x).astype(int), np.rint(y).astype(int)))


def _to_screen_point(point: np.ndarray, transform: ScreenTransform) -> tuple[int, int]:
    return _to_screen(np.array([point], dtype=float), transform)[0]


def _nearest_centre_index(geometry: TrackGeometry, point: np.ndarray) -> int:
    distances = np.linalg.norm(geometry.centre_line - point, axis=1)
    return int(np.argmin(distances))


def _get_corner_marker_sizes(
    screen_track_width: float, render_scale: int = 1
) -> tuple[int, int]:
    scale = max(render_scale, 1)
    display_track_width = max(screen_track_width / scale, 1.0)
    max_display_radius = max(10, int(display_track_width * 0.48))
    min_display_radius = (
        10 if display_track_width < 22 else max(10, int(display_track_width * 0.28))
    )
    display_radius = max(
        min_display_radius, min(max_display_radius, int(display_track_width * 0.42))
    )
    bubble_radius = max(min_display_radius, int(display_radius * scale))
    font_size = max(int(12 * scale), min(int(34 * scale), int(bubble_radius * 0.84)))
    return (int(bubble_radius), int(font_size))


def _get_outward_normal(geometry: TrackGeometry, index: int) -> np.ndarray:
    normal = geometry.normal_vectors[index]
    centre = np.mean(geometry.centre_line, axis=0)
    point = geometry.centre_line[index]
    outward_vector = point - centre
    if np.dot(normal, outward_vector) < 0:
        return -normal
    return normal


def _marker_track_distance(geometry: TrackGeometry, marker_point: np.ndarray) -> float:
    index = _nearest_centre_index(geometry, marker_point)
    return float(geometry.cumulative_distances[index])


_CORNER_OFFSET_MULTIPLIERS = (
    1.0,
    1.12,
    1.25,
    1.4,
    1.55,
    1.75,
    2.0,
    2.3,
    2.65,
    3.0,
    3.5,
    4.2,
    5.0,
)
_CORNER_TANGENT_OFFSETS = (-0.35, 0.0, 0.35)


def _iter_corner_marker_candidates(
    geometry: TrackGeometry,
    marker_point: np.ndarray,
    index: int,
    transform: ScreenTransform,
    bubble_radius: int,
    gap: float,
) -> list[tuple[tuple[int, int], np.ndarray]]:
    outward_normal = _get_outward_normal(geometry, index)
    tangent = geometry.tangent_vectors[index]
    tangent_length = float(np.linalg.norm(tangent))
    if tangent_length > 0:
        tangent = tangent / tangent_length
    base_offset = geometry.track_width / 2.0 + (bubble_radius + gap) / transform.scale
    candidates: list[tuple[tuple[int, int], np.ndarray]] = []
    seen: set[tuple[int, int]] = set()
    for distance_multiplier in _CORNER_OFFSET_MULTIPLIERS:
        for normal_sign in (1.0, -1.0):
            for tangent_offset in _CORNER_TANGENT_OFFSETS:
                candidate_point = marker_point + outward_normal * (
                    base_offset * distance_multiplier * normal_sign
                )
                if tangent_offset != 0.0:
                    candidate_point = candidate_point + tangent * (
                        base_offset * tangent_offset
                    )
                candidate_screen = _to_screen_point(candidate_point, transform)
                if candidate_screen in seen:
                    continue
                seen.add(candidate_screen)
                candidates.append((candidate_screen, candidate_point))
    return candidates


def _choose_corner_marker_position(
    geometry: TrackGeometry,
    marker_point: np.ndarray,
    index: int,
    transform: ScreenTransform,
    screen_track_width: float,
    bubble_radius: int,
    occupied_markers: list[tuple[tuple[int, int], int]],
) -> tuple[int, int]:
    """The prototype's candidate scoring, evaluated in batches instead of loops."""
    gap = max(8.0, screen_track_width * 0.14, bubble_radius * 0.22)
    anchor_point = marker_point + _get_outward_normal(geometry, index) * (
        geometry.track_width / 2.0 + (bubble_radius + gap) / transform.scale
    )
    anchor = np.asarray(_to_screen_point(anchor_point, transform), dtype=float)
    candidates = _iter_corner_marker_candidates(
        geometry, marker_point, index, transform, bubble_radius, gap
    )
    positions = np.asarray([screen for screen, _ in candidates], dtype=float)
    window = slice(max(0, index - 6), min(len(geometry.centre_line), index + 7))
    centres = np.asarray(
        _to_screen(geometry.centre_line[window], transform), dtype=float
    )
    left = np.asarray(_to_screen(geometry.left_edge[window], transform), dtype=float)
    right = np.asarray(_to_screen(geometry.right_edge[window], transform), dtype=float)
    half_widths = np.linalg.norm(left - right, axis=1) / 2.0
    track_margin = np.min(
        np.linalg.norm(positions[:, None, :] - centres[None, :, :], axis=2)
        - half_widths
        - bubble_radius,
        axis=1,
    )
    marker_margin = np.full(len(candidates), np.inf)
    if occupied_markers:
        occupied = np.asarray([point for point, _ in occupied_markers], dtype=float)
        radii = np.asarray([radius for _, radius in occupied_markers], dtype=float)
        marker_margin = np.min(
            np.linalg.norm(positions[:, None, :] - occupied[None, :, :], axis=2)
            - radii
            - bubble_radius
            - gap,
            axis=1,
        )
    scores = (
        np.maximum(gap - track_margin, 0) ** 2 * 2500.0
        + np.maximum(-marker_margin, 0) ** 2 * 2500.0
        + np.abs(track_margin - gap * 1.35) * 2.0
        + np.linalg.norm(positions - anchor, axis=1) * 0.4
    )
    clear = (track_margin >= gap) & (marker_margin >= 0)
    if clear.any():
        scores = np.where(clear, scores, np.inf)
    return candidates[int(np.argmin(scores))][0]


def _draw_corner_marker(
    surface: pygame.Surface,
    geometry: TrackGeometry,
    marker_point: np.ndarray,
    label: str,
    transform: ScreenTransform,
    screen_track_width: float,
    occupied_markers: list[tuple[tuple[int, int], int]],
    render_scale: int = 1,
    fonts: FontBook | None = None,
) -> None:
    index = _nearest_centre_index(geometry, marker_point)
    bubble_radius, font_size = _get_corner_marker_sizes(
        screen_track_width, render_scale
    )
    screen_point = _choose_corner_marker_position(
        geometry,
        marker_point,
        index,
        transform,
        screen_track_width,
        bubble_radius,
        occupied_markers,
    )
    occupied_markers.append((screen_point, bubble_radius))
    font = (
        fonts.get(font_size) if fonts is not None else pygame.font.Font(None, font_size)
    )
    x, y = (int(screen_point[0]), int(screen_point[1]))
    pygame.gfxdraw.filled_circle(surface, x, y, int(bubble_radius), CORNER_BUBBLE)
    pygame.gfxdraw.aacircle(surface, x, y, int(bubble_radius), CORNER_BUBBLE)
    label_surface = font.render(label, True, WHITE)
    bounding_rect = label_surface.get_bounding_rect()
    if bounding_rect.width > 0 and bounding_rect.height > 0:
        trimmed_surface = pygame.Surface(bounding_rect.size, pygame.SRCALPHA)
        trimmed_surface.blit(label_surface, (0, 0), bounding_rect)
        rect = trimmed_surface.get_rect(center=screen_point)
        surface.blit(trimmed_surface, rect)
    else:
        rect = label_surface.get_rect(center=screen_point)
        surface.blit(label_surface, rect)


def draw_circuit(
    surface: pygame.Surface,
    geometry: TrackGeometry,
    transform: ScreenTransform,
    *,
    show_corners: bool,
    fonts: FontBook,
    render_scale: int = 1,
    edge_colour: tuple[int, int, int] = TRACK_EDGE,
) -> None:
    """Draw the prototype road and only its optional corner-number display."""
    centre = _to_screen(geometry.centre_line, transform)
    left = _to_screen(geometry.left_edge, transform)
    right = _to_screen(geometry.right_edge, transform)
    width = geometry.track_width * transform.scale
    pygame.draw.lines(surface, TRACK_SURFACE, True, centre, max(1, round(width)))
    pygame.draw.lines(surface, edge_colour, True, left, 3 * render_scale)
    pygame.draw.lines(surface, edge_colour, True, right, 3 * render_scale)
    pygame.draw.aalines(surface, edge_colour, True, left)
    pygame.draw.aalines(surface, edge_colour, True, right)
    if show_corners:
        occupied = []
        for corner in sorted(
            geometry.corners, key=lambda c: _marker_track_distance(geometry, c.point)
        ):
            _draw_corner_marker(
                surface,
                geometry,
                corner.point,
                corner.label,
                transform,
                width,
                occupied,
                render_scale,
                fonts,
            )

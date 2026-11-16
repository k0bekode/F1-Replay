"""Interactive car-ahead/car-behind panel for Driver View."""

from __future__ import annotations

import math
from pathlib import Path
from typing import ClassVar

import pygame

from f1_replay.models.driver_view import (
    DriverContextKind,
    DriverContextState,
    PitTimingClass,
    QualifyingState,
    RivalSide,
    RivalState,
)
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
# - session_rail.py ("from f1_replay.ui.components.driver_view.rival_panel import RivalPanel")


TEAM_ASSET_NAMES = {
    "alpine": "Alpine",
    "aston martin": "Aston Martin",
    "aston martin aramco": "Aston Martin",
    "audi": "Audi",
    "cadillac": "Cadillac",
    "ferrari": "Ferrari",
    "haas": "Haas",
    "haas f1 team": "Haas",
    "mclaren": "McLaren",
    "mercedes": "Mercedes",
    "mercedes-amg petronas": "Mercedes",
    "racing bulls": "Racing Bulls",
    "red bull": "Red Bull",
    "red bull racing": "Red Bull",
    "stake": "Stake",
    "williams": "Williams",
    "williams racing": "Williams",
}


class RivalPanel:
    # Gap values are measured in seconds. At 0.65s the nearby-car card gains
    # an amber urgency treatment; a car behind within 0.30s is a red threat.
    CLOSE_BATTLE_THRESHOLD = 0.65
    CRITICAL_BEHIND_THRESHOLD = 0.30
    WARNING = (255, 218, 0)
    SESSION_BEST = (183, 92, 255)
    PIT_TIMING_COLOURS: ClassVar[dict[PitTimingClass, tuple[int, int, int]]] = {
        PitTimingClass.SESSION_BEST: SESSION_BEST,
        PitTimingClass.PERSONAL_BEST: GREEN,
        PitTimingClass.MATCHED_BEST: WHITE,
        PitTimingClass.SLOWER: WARNING,
        PitTimingClass.RUNNING: WHITE,
    }

    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()
        self._images: dict[Path, pygame.Surface] = {}
        self._scaled: dict[tuple[Path, int, int], pygame.Surface] = {}

    def draw(
        self,
        surface,
        rect,
        rival: RivalState,
        context: DriverContextState | None = None,
        qualifying: QualifyingState | None = None,
        scale=1.0,
    ) -> None:
        context = context or DriverContextState()
        if context.kind in {DriverContextKind.PIT_IN, DriverContextKind.PIT_OUT}:
            self._draw_pit(surface, rect, context, scale)
            return
        if context.kind is DriverContextKind.STATUS:
            self._draw_status(surface, rect, context, scale)
            return
        if (
            qualifying is not None
            and qualifying.enabled
            and not qualifying.traffic_relevant
        ):
            self._draw_qualifying_status(surface, rect, qualifying, scale)
            return
        gap = rival.gap_seconds
        close = gap is not None and gap <= self.CLOSE_BATTLE_THRESHOLD
        hover = rect.collidepoint(pygame.mouse.get_pos())
        pulse = (math.sin(pygame.time.get_ticks() / 170.0) + 1.0) / 2.0
        critical = (
            rival.side is RivalSide.BEHIND
            and gap is not None
            and gap <= self.CRITICAL_BEHIND_THRESHOLD
        )
        border_colour = rival.team_colour if rival.code else LINE
        border_width = max(1, round(scale))
        if close:
            urgency = RED if critical else self.WARNING
            border_colour = self._blend(urgency, WHITE, 0.18 + pulse * 0.25)
            border_width = max(2, round(2 * scale))
        elif hover:
            border_colour = self._blend(rival.team_colour, WHITE, 0.25)
        self._draw_card_frame(surface, rect, border_colour, border_width, scale)
        if qualifying is not None and qualifying.enabled:
            title = (
                "TRAFFIC AHEAD" if rival.side is RivalSide.AHEAD else "TRAFFIC BEHIND"
            )
        else:
            title = "CAR AHEAD" if rival.side is RivalSide.AHEAD else "CAR BEHIND"
        self._draw_title(surface, rect, title, scale)
        number = self.fonts.get(round(34 * scale)).render(
            value(rival.number), True, WHITE
        )
        surface.blit(
            number,
            number.get_rect(
                center=(rect.x + round(48 * scale), rect.y + round(69 * scale))
            ),
        )
        # A slight optical shift left keeps the code/gap block balanced
        # between the wide race number and the team logo.
        identity_x = rect.x + round(rect.width * 0.49)
        code = self.fonts.get(round(25 * scale)).render(
            value(rival.code), True, rival.team_colour
        )
        surface.blit(
            code, code.get_rect(midbottom=(identity_x, rect.y + round(67 * scale)))
        )
        colour = RED if critical else (self.WARNING if close else WHITE)
        sign = "-" if rival.side is RivalSide.AHEAD else "+"
        gap_text = "--" if gap is None else f"{sign}{abs(gap):.3f}s"
        gap_image = self.fonts.get(round(15 * scale)).render(gap_text, True, colour)
        surface.blit(
            gap_image,
            gap_image.get_rect(midtop=(identity_x, rect.y + round(72 * scale))),
        )
        logo = self._team_logo(rival.team_name, round(74 * scale), round(48 * scale))
        logo_center = (rect.right - round(50 * scale), rect.y + round(68 * scale))
        if logo is not None:
            surface.blit(logo, logo.get_rect(center=logo_center))
        else:
            missing = self.fonts.get(round(9 * scale)).render("TEAM", True, MUTED)
            surface.blit(missing, missing.get_rect(center=logo_center))
        if qualifying is not None and qualifying.enabled and rival.attempt_state:
            status_text = rival.attempt_state
            status_colour = self.WARNING if close else MUTED
        elif rival.transition_label or hover:
            status_text = rival.transition_label or "VIEW DRIVER"
            status_colour = rival.team_colour
        else:
            status_text, status_colour = self.status_style(
                rival.side, rival.gap_trend, critical=critical
            )
        status = self.fonts.get(round(9 * scale)).render(
            status_text, True, status_colour
        )
        surface.blit(
            status,
            status.get_rect(midbottom=(identity_x, rect.bottom - round(8 * scale))),
        )

    def _draw_qualifying_status(self, surface, rect, qualifying, scale):
        margin = qualifying.cutoff_margin_seconds
        danger = margin is not None and margin < 0
        close = margin is not None and abs(margin) <= 0.2
        colour = RED if danger else (self.WARNING if close else GREEN)
        self._draw_card_frame(surface, rect, LINE, max(1, round(scale)), scale)
        self._draw_title(surface, rect, "QUALIFYING STATUS", scale)
        phase = self.fonts.get(round(18 * scale)).render(
            qualifying.phase or "QUALIFYING", True, WHITE
        )
        remaining = self.fonts.get(round(15 * scale)).render(
            self._countdown(qualifying.time_remaining_seconds), True, WHITE
        )
        surface.blit(
            phase,
            phase.get_rect(
                midleft=(rect.x + round(15 * scale), rect.y + round(43 * scale))
            ),
        )
        surface.blit(
            remaining,
            remaining.get_rect(
                midright=(rect.right - round(15 * scale), rect.y + round(43 * scale))
            ),
        )
        position = "P--" if qualifying.position is None else f"P{qualifying.position}"
        if qualifying.cutoff_position is None:
            cutoff = "POLE FIGHT"
        else:
            cutoff = f"CUTOFF P{qualifying.cutoff_position}"
        placement = self.fonts.get(round(13 * scale)).render(
            f"{position}  ·  {cutoff}", True, colour
        )
        surface.blit(
            placement,
            placement.get_rect(center=(rect.centerx, rect.y + round(70 * scale))),
        )
        margin_text = "MARGIN --" if margin is None else f"MARGIN {margin:+.3f}s"
        font = self.fonts.get(round(9 * scale))
        margin_image = font.render(margin_text, True, colour)
        attempt_image = font.render(
            qualifying.attempt_state or "NO ATTEMPT", True, colour
        )
        baseline = rect.bottom - round(9 * scale)
        surface.blit(
            margin_image,
            margin_image.get_rect(bottomleft=(rect.x + round(15 * scale), baseline)),
        )
        surface.blit(
            attempt_image,
            attempt_image.get_rect(
                bottomright=(rect.right - round(15 * scale), baseline)
            ),
        )

    @staticmethod
    def _countdown(seconds: float | None) -> str:
        if seconds is None:
            return "--:--"
        total = max(0, round(seconds))
        return f"{total // 60}:{total % 60:02d}"

    def _draw_pit(self, surface, rect, context, scale):
        colour = self.pit_timing_colour(context.timing_class)
        self._draw_card_frame(
            surface,
            rect,
            colour if context.kind is DriverContextKind.PIT_OUT else LINE,
            max(1, round(2 * scale)),
            scale,
        )
        self._draw_title(surface, rect, "PIT", scale)

        centre_y = rect.y + round(55 * scale)
        pit = self.fonts.get(round(27 * scale)).render("PIT", True, WHITE)
        surface.blit(pit, pit.get_rect(center=(rect.centerx, centre_y)))
        if context.kind is DriverContextKind.PIT_IN:
            in_alpha, out_alpha = 255, 0
        else:
            progress = min(1.0, max(0.0, context.phase_elapsed_seconds / 0.45))
            in_alpha = round(255 * (1.0 - progress))
            out_alpha = round(255 * progress)
        self._phase_label(
            surface,
            rect.x + round(43 * scale),
            centre_y,
            "IN",
            in_alpha,
            scale,
        )
        self._phase_label(
            surface,
            rect.right - round(43 * scale),
            centre_y,
            "OUT",
            out_alpha,
            scale,
        )

        timer_text = (
            "--.---s"
            if context.timer_seconds is None
            else f"{max(0.0, context.timer_seconds):.3f}s"
        )
        timer = self.fonts.get(round(18 * scale)).render(timer_text, True, colour)
        surface.blit(
            timer,
            timer.get_rect(midtop=(rect.centerx, rect.y + round(76 * scale))),
        )
        result = self.fonts.get(round(9 * scale)).render(
            context.timing_label, True, colour if context.timing_label else MUTED
        )
        surface.blit(
            result,
            result.get_rect(midbottom=(rect.centerx, rect.bottom - round(7 * scale))),
        )

    def _draw_status(self, surface, rect, context, scale):
        danger = context.primary_status in {"OUT", "STOPPED"}
        colour = RED if danger else WHITE
        self._draw_card_frame(
            surface,
            rect,
            colour if danger else LINE,
            max(1, round(2 * scale)),
            scale,
        )
        self._draw_title(surface, rect, "DRIVER STATUS", scale)
        primary = self.fonts.get(round(27 * scale)).render(
            context.primary_status or "NO DATA", True, colour
        )
        surface.blit(
            primary,
            primary.get_rect(midtop=(rect.centerx, rect.y + round(35 * scale))),
        )
        secondary = self.fonts.get(round(11 * scale)).render(
            context.secondary_status, True, MUTED
        )
        surface.blit(
            secondary,
            secondary.get_rect(midtop=(rect.centerx, rect.y + round(70 * scale))),
        )
        position = (
            "LAST POSITION  --"
            if context.last_position is None
            else f"LAST POSITION  P{context.last_position}"
        )
        position_image = self.fonts.get(round(10 * scale)).render(position, True, MUTED)
        surface.blit(
            position_image,
            position_image.get_rect(
                midbottom=(rect.centerx, rect.bottom - round(8 * scale))
            ),
        )

    def _phase_label(self, surface, x, y, text, alpha, scale):
        if alpha <= 0:
            return
        image = self.fonts.get(round(16 * scale)).render(text, True, WHITE)
        image.set_alpha(alpha)
        surface.blit(image, image.get_rect(center=(x, y)))

    @staticmethod
    def _draw_card_frame(surface, rect, colour, width, scale):
        panel(surface, rect, border=False)
        pygame.draw.rect(
            surface,
            colour,
            rect,
            width,
            border_radius=max(5, round(10 * scale)),
        )

    def _draw_title(self, surface, rect, text, scale):
        title = self.fonts.get(round(10 * scale)).render(text, True, MUTED)
        surface.blit(
            title,
            (rect.x + round(12 * scale), rect.y + round(10 * scale)),
        )

    def _team_logo(
        self, team_name: str | None, maximum_width: int, maximum_height: int
    ) -> pygame.Surface | None:
        asset_name = TEAM_ASSET_NAMES.get((team_name or "").casefold().strip())
        if not asset_name:
            return None
        try:
            path = resolve_asset(
                Path("Logos") / "Teams" / asset_name / f"{asset_name} Logo.png"
            )
        except FileNotFoundError:
            return None
        key = (path, maximum_width, maximum_height)
        if key in self._scaled:
            return self._scaled[key]
        try:
            source = self._images.setdefault(path, pygame.image.load(str(path)))
        except (OSError, pygame.error):
            return None
        bounds = source.get_bounding_rect(min_alpha=10)
        cropped = source.subsurface(bounds).copy() if bounds.width else source
        ratio = min(
            maximum_width / cropped.get_width(), maximum_height / cropped.get_height()
        )
        result = pygame.transform.smoothscale(
            cropped,
            (
                max(1, round(cropped.get_width() * ratio)),
                max(1, round(cropped.get_height() * ratio)),
            ),
        )
        self._scaled[key] = result
        return result

    @staticmethod
    def _blend(first, second, amount):
        amount = max(0.0, min(amount, 1.0))
        return tuple(round(a + (b - a) * amount) for a, b in zip(first, second))

    @classmethod
    def pit_timing_colour(cls, timing_class: object) -> tuple[int, int, int]:
        """Resolve timing colour while keeping rendering safe for bad input."""
        return cls.PIT_TIMING_COLOURS.get(timing_class, WHITE)

    @classmethod
    def status_style(
        cls,
        side: RivalSide,
        trend: str,
        *,
        critical: bool = False,
    ) -> tuple[str, tuple[int, int, int]]:
        """Return display copy and colour from the same semantic decision."""
        if side is RivalSide.AHEAD and trend == "closing":
            return "CATCHING", GREEN
        if side is RivalSide.AHEAD and trend == "opening":
            return "PULLING AWAY", MUTED
        if side is RivalSide.BEHIND and trend == "closing":
            return "UNDER PRESSURE", RED if critical else cls.WARNING
        if side is RivalSide.BEHIND and trend == "opening":
            return "DROPPING BACK", MUTED
        return "STABLE", MUTED

    @classmethod
    def status(cls, side: RivalSide, trend: str) -> str:
        """Compatibility helper for callers that only need the copy."""
        return cls.status_style(side, trend)[0]

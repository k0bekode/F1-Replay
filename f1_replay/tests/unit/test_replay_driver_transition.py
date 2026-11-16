import pygame

from f1_replay.ui.replay_driver_transition import (
    ReplayDriverTransition,
    ReplayDriverTransitionDirection,
)


class _RaceReplayStub:
    def __init__(self) -> None:
        self.header_calls: list[tuple[bool, int, pygame.Rect]] = []

    @staticmethod
    def driver_summary_rect(_size):
        return pygame.Rect(20, 10, 100, 30)

    @staticmethod
    def render(surface):
        surface.fill((200, 0, 0))

    def draw_driver_header(self, surface, *, detail, final_metrics_alpha, rect):
        self.header_calls.append((detail, final_metrics_alpha, rect))
        pygame.draw.rect(surface, (0, 200, 0), rect)


class _DriverViewStub:
    @staticmethod
    def detail_header_rect(rect):
        return pygame.Rect(rect.x + 10, rect.y, rect.width - 20, rect.height - 6)

    @staticmethod
    def render(surface, header_rect=None):
        surface.fill((0, 0, 200))


def test_open_transition_keeps_header_visible_while_swapping_page_and_metrics() -> None:
    surface = pygame.Surface((160, 90))
    replay = _RaceReplayStub()
    detail = _DriverViewStub()
    transition = ReplayDriverTransition(ReplayDriverTransitionDirection.OPEN)

    transition.update(transition.DURATION_SECONDS * 0.25)
    transition.render(surface, replay, detail)
    assert replay.header_calls[-1][:2] == (False, 128)
    assert surface.get_at((30, 20))[:3] == (0, 200, 0)
    assert 95 <= surface.get_at((5, 5)).r <= 105

    transition.update(transition.DURATION_SECONDS * 0.5)
    transition.render(surface, replay, detail)
    assert replay.header_calls[-1][:2] == (True, 128)
    assert 95 <= surface.get_at((5, 5)).b <= 105


def test_transition_completion_is_clamped_and_direction_is_explicit() -> None:
    transition = ReplayDriverTransition(ReplayDriverTransitionDirection.CLOSE)
    transition.update(100.0)

    assert transition.complete is True
    assert transition.progress == 1.0
    assert transition.direction is ReplayDriverTransitionDirection.CLOSE

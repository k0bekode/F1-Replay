"""User-controlled podium boundary between replay sessions."""
from enum import Enum

from f1_replay.ui.components.replay_results.completion_scene import CompletionScene


class ReplayTransitionAction(str, Enum):
    CONTINUE = 'continue'
    RESTART = 'restart'
    MAIN_MENU = 'main_menu'


class ReplayTransitionScreen:
    def __init__(self, frame, fonts=None):
        self.frame = frame
        self.scene = CompletionScene(frame.completed, frame.next_session, fonts)

    def update(self, elapsed_seconds):
        pass

    def handle_event(self, event, window_size):
        action = self.scene.handle_event(event, window_size)
        return {'primary': ReplayTransitionAction.CONTINUE,
                'menu': ReplayTransitionAction.MAIN_MENU,
                'replay': ReplayTransitionAction.RESTART}.get(action)

    def render(self, surface):
        self.scene.render(surface)

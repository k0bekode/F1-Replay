"""Final session podium with replay and exit actions."""
from f1_replay.ui.components.replay_results.completion_scene import CompletionScene
from f1_replay.ui.components.replay_results.result_actions import ResultAction


class ReplayResultsScreen:
    def __init__(self, frame, fonts=None):
        self.frame = frame
        self.scene = CompletionScene(frame, fonts=fonts)

    def update(self, elapsed_seconds):
        pass

    def handle_event(self, event, window_size):
        action = self.scene.handle_event(event, window_size)
        return {'primary': ResultAction.MAIN_MENU, 'menu': ResultAction.MAIN_MENU,
                'replay': ResultAction.WATCH_AGAIN}.get(action)

    def render(self, surface):
        self.scene.render(surface)


__all__ = ['ReplayResultsScreen', 'ResultAction']

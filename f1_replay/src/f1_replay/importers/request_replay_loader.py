"""Adapt a replay request to FastF1 when PostgreSQL is not configured."""

from dataclasses import replace

from f1_replay.models.replay_loading import ReplayLoadError, ReplayRequest


# 
# - app.py ("from f1_replay.importers.request_replay_loader import OnlineRequestReplayLoader")


class OnlineRequestReplayLoader:
    def __init__(self, fallback_loader: object) -> None:
        self._fallback = fallback_loader

    def load(self, request: ReplayRequest, progress=None):
        if any(d.source == "local" for d in request.decisions):
            raise ReplayLoadError(
                "This saved replay requires PostgreSQL. Check Database settings."
            )
        loaded = self._fallback.load(request.plan, progress)
        if any(d.save_intent for d in request.decisions):
            return replace(loaded, storage_warnings=loaded.storage_warnings + (
                "Ready to watch; PostgreSQL is not configured, so this replay was not saved.",
            ))
        return loaded

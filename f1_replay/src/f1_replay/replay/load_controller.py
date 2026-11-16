"""Non-blocking orchestration for replay loading and UI progress snapshots."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from multiprocessing import get_context
from multiprocessing.process import BaseProcess
from queue import Empty, SimpleQueue
from threading import Lock
from typing import Any, Protocol
from tempfile import TemporaryDirectory
from secrets import token_bytes
from f1_replay.replay.result_artifact import read_result, write_result
from f1_replay.replay.commit_gate import CommitGate


from f1_replay.models.replay_loading import (
    LoadedWeekendReplay,
    ReplayLoadError,
    ReplayLoadOutcome,
    ReplayLoadPresentation,
    ReplayLoadProgress,
    ReplayLoadSnapshot,
    ReplayLoadStage,
    ReplayLoadStageState,
    ReplayRequest,
)
from f1_replay.models.replay_session import WeekendReplayPlan
from f1_replay.replay.loading_words import choose_loading_presentation


# 
# - __init__.py ("from f1_replay.replay.load_controller import ReplayLoadController")
# - app.py ("from f1_replay.replay.load_controller import ReplayLoadController")
# - replay_loading.py ("from f1_replay.replay.load_controller import ReplayLoadController")


class ReplayLoader(Protocol):
    def load(
        self,
        request: ReplayRequest,
        progress: Callable[[ReplayLoadProgress], None] | None = None,
    ) -> LoadedWeekendReplay: ...


PresentationFactory = Callable[[], ReplayLoadPresentation]


def _load_in_process(
    loader: ReplayLoader,
    request: ReplayRequest,
    operation_id: int,
    messages: Any,
    artifact_root: str,
    artifact_key: bytes,
    commit_replies: Any,
    cancelled: Any,
) -> None:
    """Run FastF1 outside the UI process so parsing cannot stall video frames."""

    try:
        progress = lambda update: messages.put(("progress", operation_id, update))
        if hasattr(loader, "load_with_commit_gate"):
            loaded = loader.load_with_commit_gate(request, progress,
                CommitGate(operation_id,messages,commit_replies,cancelled))
        else:
            loaded = loader.load(request, progress)
        signature = write_result(artifact_root, artifact_key, loaded)
    except ReplayLoadError as error:
        messages.put(("failure", operation_id, error.user_message))
    except Exception:  # noqa: BLE001 - defensive subprocess boundary
        messages.put(
            (
                "failure",
                operation_id,
                "The replay could not be prepared. Please try again.",
            )
        )
    else:
        # Only the authenticated artifact signature crosses the small queue.
        # The parent reads our result, without calling the loader again.
        messages.put(("ready", operation_id, signature))


class ReplayLoadController:
    """Run one loader operation at a time without blocking Pygame."""

    def __init__(
        self,
        loader: ReplayLoader,
        *,
        presentation_factory: PresentationFactory = choose_loading_presentation,
        isolate_loader: bool = False,
    ) -> None:
        self._loader = loader
        self._presentation_factory = presentation_factory
        self._isolate_loader = isolate_loader
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="f1-replay-loader",
        )
        self._process_context = get_context("spawn") if isolate_loader else None
        self._process: BaseProcess | None = None
        self._process_messages: Any = None
        self._process_terminal_received = False
        self._lock = Lock()
        self._updates: SimpleQueue[tuple[int, ReplayLoadProgress]] = SimpleQueue()
        self._operation_id = 0
        self._future: Future[LoadedWeekendReplay] | None = None
        self._snapshot = self._empty_snapshot()
        self._closed = False
        self._artifact: TemporaryDirectory | None = None
        self._artifact_key = b""
        self._commit_replies = None
        self._cancelled = None
        self._commit_in_flight = False

    @property
    def snapshot(self) -> ReplayLoadSnapshot:
        with self._lock:
            return self._snapshot

    def start(self, request: ReplayRequest) -> ReplayLoadSnapshot:
        """Cancel the visible operation and begin a new loading attempt."""

        if self._closed:
            raise RuntimeError("ReplayLoadController is closed")
        save_requested = any(d.save_intent for d in request.decisions)
        if save_requested and hasattr(self._loader, "load_with_commit_gate") and not self._isolate_loader:
            raise ValueError("Database saving requires an isolated replay worker")
        if self._future is not None:
            self._future.cancel()
        self._stop_process()
        self._release_artifact()
        self._future = None
        self._operation_id += 1
        self._commit_in_flight = False
        operation_id = self._operation_id
        presentation = self._presentation_factory()
        with self._lock:
            self._snapshot = ReplayLoadSnapshot(
                operation_id=operation_id,
                outcome=ReplayLoadOutcome.LOADING,
                presentation=presentation,
                stage_states=self._initial_states(),
            )
        if self._isolate_loader:
            if self._process_context is None:
                raise RuntimeError("Replay loader process context is unavailable")
            self._process_messages = self._process_context.Queue()
            self._commit_replies = self._process_context.Queue()
            self._cancelled = self._process_context.Event()
            self._artifact = TemporaryDirectory(prefix="f1-replay-handoff-")
            self._artifact_key = token_bytes(32)
            self._process_terminal_received = False
            self._process = self._process_context.Process(
                target=_load_in_process,
                args=(
                    self._loader,
                    request,
                    operation_id,
                    self._process_messages,
                    self._artifact.name,
                    self._artifact_key,
                    self._commit_replies,
                    self._cancelled,
                ),
                name="f1-replay-loader",
                daemon=True,
            )
            self._process.start()
        else:
            self._future = self._executor.submit(
                self._load_operation,
                operation_id,
                request,
            )
        return self.snapshot

    def poll(self) -> ReplayLoadSnapshot:
        """Apply queued worker updates and collect a completed result."""

        while True:
            try:
                operation_id, update = self._updates.get_nowait()
            except Empty:
                break
            if operation_id == self._operation_id:
                self._apply_progress(update)

        self._poll_process_messages()

        future = self._future
        if future is not None and future.done():
            self._future = None
            if self.snapshot.outcome is ReplayLoadOutcome.CANCELLED:
                return self.snapshot
            try:
                loaded = future.result()
            except ReplayLoadError as error:
                self._set_failure(error.user_message)
            except Exception:  # noqa: BLE001 - final defensive thread boundary
                self._set_failure("The replay could not be prepared. Please try again.")
            else:
                with self._lock:
                    self._snapshot = self._ready_snapshot(loaded)
        return self.snapshot

    def cancel(self) -> ReplayLoadSnapshot:
        """Hide the current operation and ignore any late worker result."""

        if self._cancelled is not None:
            self._cancelled.set()
        if self._future is not None:
            self._future.cancel()
        self._stop_process()
        self._release_artifact()
        self._operation_id += 1
        with self._lock:
            current = self._snapshot
            self._snapshot = ReplayLoadSnapshot(
                operation_id=self._operation_id,
                outcome=ReplayLoadOutcome.CANCELLED,
                presentation=current.presentation,
                stage_states=current.stage_states,
                detail=("Loading stopped. A save may already have committed; check Database settings."
                        if self._commit_in_flight else current.detail),
            )
        self._future = None
        return self.snapshot

    def close(self) -> None:
        if self._closed:
            return
        self.cancel()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self._closed = True

    def _load_operation(
        self,
        operation_id: int,
        request: ReplayRequest,
    ) -> LoadedWeekendReplay:
        return self._loader.load(
            request,
            lambda update: self._updates.put((operation_id, update)),
        )

    def _poll_process_messages(self) -> None:
        queue = self._process_messages
        if queue is None:
            return
        while True:
            try:
                kind, operation_id, payload = queue.get_nowait()
            except Empty:
                break
            if operation_id != self._operation_id:
                continue
            if kind == "progress":
                self._apply_progress(payload)
            elif kind == "commit_request":
                if self._commit_replies is not None:
                    self._commit_in_flight = True
                    self._commit_replies.put(True)
            elif kind == "commit_finished":
                self._commit_in_flight = False
            elif kind == "failure":
                self._process_terminal_received = True
                self._set_failure(str(payload))
            elif kind == "ready":
                self._process_terminal_received = True
                if self._artifact is None:
                    self._set_failure("The prepared replay result is missing.")
                else:
                    self._future = self._executor.submit(
                        read_result, self._artifact.name, self._artifact_key, payload
                    )

        process = self._process
        if (
            process is not None
            and not process.is_alive()
            and not self._process_terminal_received
            and process.exitcode not in (None, 0)
        ):
            self._process_terminal_received = True
            self._set_failure("The replay could not be prepared. Please try again.")
        if process is not None and not process.is_alive():
            process.join(timeout=0)
            self._process = None

    def _stop_process(self) -> None:
        process = self._process
        if process is not None:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1.0)
            self._process = None
        queue = self._process_messages
        if queue is not None:
            queue.close()
            queue.cancel_join_thread()
            self._process_messages = None
        if self._commit_replies is not None:
            self._commit_replies.close()
            self._commit_replies.cancel_join_thread()
            self._commit_replies = None

    def _release_artifact(self) -> None:
        artifact = self._artifact
        self._artifact = None
        if artifact is None:
            return
        future = self._future
        if future is not None and not future.done():
            future.add_done_callback(lambda _done: artifact.cleanup())
        else:
            artifact.cleanup()

    def _ready_snapshot(self, loaded: LoadedWeekendReplay) -> ReplayLoadSnapshot:
        current = self._snapshot
        return ReplayLoadSnapshot(
            operation_id=current.operation_id,
            outcome=ReplayLoadOutcome.READY,
            presentation=current.presentation,
            stage_states=tuple(
                (stage, ReplayLoadStageState.COMPLETE)
                for stage in ReplayLoadStage.ordered()
            ),
            detail=current.detail,
            loaded_replay=loaded,
        )

    def _apply_progress(self, update: ReplayLoadProgress) -> None:
        with self._lock:
            current = self._snapshot
            states = dict(current.stage_states)
            states[update.stage] = update.state
            self._snapshot = ReplayLoadSnapshot(
                operation_id=current.operation_id,
                outcome=current.outcome,
                presentation=current.presentation,
                stage_states=tuple(
                    (stage, states[stage]) for stage in ReplayLoadStage.ordered()
                ),
                detail=update.detail or current.detail,
                failure_reason=current.failure_reason,
                loaded_replay=current.loaded_replay,
            )

    def _set_failure(self, reason: str) -> None:
        with self._lock:
            current = self._snapshot
            states = dict(current.stage_states)
            active = next(
                (
                    stage
                    for stage in ReplayLoadStage.ordered()
                    if states[stage] is ReplayLoadStageState.ACTIVE
                ),
                None,
            )
            if active is not None:
                states[active] = ReplayLoadStageState.FAILED
            self._snapshot = ReplayLoadSnapshot(
                operation_id=current.operation_id,
                outcome=ReplayLoadOutcome.FAILED,
                presentation=current.presentation,
                stage_states=tuple(
                    (stage, states[stage]) for stage in ReplayLoadStage.ordered()
                ),
                detail=current.detail,
                failure_reason=reason,
            )

    def _empty_snapshot(self) -> ReplayLoadSnapshot:
        return ReplayLoadSnapshot(
            operation_id=0,
            outcome=ReplayLoadOutcome.IDLE,
            presentation=self._presentation_factory(),
            stage_states=self._initial_states(),
        )

    @staticmethod
    def _initial_states() -> tuple[tuple[ReplayLoadStage, ReplayLoadStageState], ...]:
        return tuple(
            (stage, ReplayLoadStageState.PENDING) for stage in ReplayLoadStage.ordered()
        )

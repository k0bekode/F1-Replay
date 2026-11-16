"""Seek-safe reconstruction of global Formula 1 race states."""

from __future__ import annotations

from dataclasses import dataclass

from f1_replay.models.replay_loading import LoadedReplaySession
from f1_replay.models.replay_page import RaceFlagState


# 
# - page_controller.py ("from f1_replay.replay.race_state_timeline import RaceStateSnapshot, RaceStateTimeline")
# - race_flag_presentation.py ("from f1_replay.replay.race_state_timeline import RaceStateSnapshot")


@dataclass(frozen=True, slots=True)
class RaceStateSnapshot:
    state: RaceFlagState
    started_at: float
    sector: int | None = None


@dataclass(frozen=True, slots=True)
class _Transition:
    timestamp: float
    state: RaceFlagState
    sector: int | None = None


class RaceStateTimeline:
    """Compile session, track and race-control feeds into one state timeline."""

    def __init__(self, session: LoadedReplaySession) -> None:
        transitions = [_Transition(0.0, RaceFlagState.GREEN)]
        transitions.extend(self._track_transitions(session))
        transitions.extend(self._control_transitions(session))
        ordered = sorted(
            enumerate(transitions), key=lambda item: (item[1].timestamp, item[0])
        )
        compact: list[_Transition] = []
        for _index, transition in ordered:
            if compact and (
                compact[-1].state,
                compact[-1].sector,
            ) == (transition.state, transition.sector):
                continue
            compact.append(transition)
        self._transitions = tuple(compact)
        self._session_events = session.session_status_events

    def at(self, timestamp: float) -> RaceStateSnapshot:
        current = self._transitions[0]
        for transition in self._transitions[1:]:
            if transition.timestamp > timestamp:
                break
            current = transition
        session_event = None
        for event in self._session_events:
            if event.timestamp > timestamp:
                break
            session_event = event
        if session_event is not None:
            status = session_event.status.strip().casefold()
            if status in {"aborted", "suspended"}:
                return RaceStateSnapshot(
                    RaceFlagState.RED_FLAG, session_event.timestamp
                )
            if status in {"finished", "finalised", "ends"}:
                return RaceStateSnapshot(
                    RaceFlagState.CHEQUERED, session_event.timestamp
                )
            if (
                status in {"started", "resumed"}
                and current.state is RaceFlagState.RED_FLAG
                and session_event.timestamp > current.timestamp
            ):
                return RaceStateSnapshot(RaceFlagState.GREEN, session_event.timestamp)
        return RaceStateSnapshot(current.state, current.timestamp, current.sector)

    @staticmethod
    def _track_transitions(session: LoadedReplaySession) -> list[_Transition]:
        # FastF1's stable TrackStatus codes: 1 clear, 2 yellow, 4 SC,
        # 5 red, 6 VSC and 7 VSC ending.
        states = {
            "1": RaceFlagState.GREEN,
            "2": RaceFlagState.YELLOW,
            "4": RaceFlagState.SAFETY_CAR,
            "5": RaceFlagState.RED_FLAG,
            "6": RaceFlagState.VIRTUAL_SAFETY_CAR,
            "7": RaceFlagState.VSC_ENDING,
        }
        return [
            _Transition(event.timestamp, states[event.status.strip()], None)
            for event in session.track_status_events
            if event.status.strip() in states
        ]

    @staticmethod
    def _control_transitions(session: LoadedReplaySession) -> list[_Transition]:
        transitions = []
        for event in session.race_control_events:
            message = event.message.upper()
            flag = event.flag.upper()
            if "CHEQUERED" in message or "CHEQUERED" in flag:
                state = RaceFlagState.CHEQUERED
            elif "RED FLAG" in message or flag == "RED":
                state = RaceFlagState.RED_FLAG
            elif "VSC ENDING" in message or "VIRTUAL SAFETY CAR ENDING" in message:
                state = RaceFlagState.VSC_ENDING
            elif "VIRTUAL SAFETY CAR" in message or "VSC" in message:
                if any(word in message for word in ("ENDING", "END IN")):
                    state = RaceFlagState.VSC_ENDING
                elif any(word in message for word in ("ENDED", "WITHDRAWN")):
                    state = RaceFlagState.GREEN
                else:
                    state = RaceFlagState.VIRTUAL_SAFETY_CAR
            elif "SAFETY CAR" in message:
                if any(
                    phrase in message
                    for phrase in ("SC IN THIS LAP", "SAFETY CAR IN THIS LAP")
                ):
                    state = RaceFlagState.SAFETY_CAR
                elif any(word in message for word in ("ENDING", "ENDED", "WITHDRAWN")):
                    state = RaceFlagState.GREEN
                else:
                    state = RaceFlagState.SAFETY_CAR
            elif "YELLOW" in message or "YELLOW" in flag:
                state = RaceFlagState.YELLOW
            elif flag in {"GREEN", "CLEAR"} or any(
                phrase in message
                for phrase in ("GREEN FLAG", "TRACK CLEAR", "CLEAR IN TRACK")
            ):
                state = RaceFlagState.GREEN
            else:
                continue
            transitions.append(_Transition(event.timestamp, state, event.sector))
        return transitions

"""Authenticated, bounded handoff between my own worker and UI process.

This is deliberately not a replay-file import API. The signing key lives only
in the controller and its spawned child; external pickle files are rejected.
"""

from hashlib import sha256
import hmac
import os
from pathlib import Path
import pickle

from f1_replay.models.replay_loading import LoadedWeekendReplay


# 
# - load_controller.py ("from f1_replay.replay.result_artifact import read_result, write_result")


MAX_ARTIFACT_BYTES = 1024 ** 3


def write_result(root: str, key: bytes, replay: LoadedWeekendReplay) -> str:
    directory = Path(root)
    temporary = directory / "result.partial"
    target = directory / "result.bin"
    with temporary.open("xb") as stream:
        pickle.dump(replay, stream, protocol=pickle.HIGHEST_PROTOCOL)
        stream.flush()
        os.fsync(stream.fileno())
    if temporary.stat().st_size > MAX_ARTIFACT_BYTES:
        raise ValueError("Prepared replay exceeds the handoff size limit")
    digest = _signature(temporary, key)
    temporary.replace(target)
    return digest


def read_result(root: str, key: bytes, signature: str) -> LoadedWeekendReplay:
    directory = Path(root).resolve(strict=True)
    target = directory / "result.bin"
    if target.is_symlink() or target.resolve(strict=True).parent != directory:
        raise ValueError("Invalid result path")
    if target.stat().st_size > MAX_ARTIFACT_BYTES:
        raise ValueError("Prepared replay exceeds the handoff size limit")
    if not hmac.compare_digest(_signature(target, key), signature):
        raise ValueError("Prepared replay authentication failed")
    with target.open("rb") as stream:
        result = pickle.load(stream)
    if not isinstance(result, LoadedWeekendReplay):
        raise ValueError("Unexpected replay result type")
    # Dataclass validation is not run by pickle.
    result.__post_init__()
    return result


def _signature(path: Path, key: bytes) -> str:
    digest = hmac.new(key, digestmod=sha256)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

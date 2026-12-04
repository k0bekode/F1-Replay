"""Deserialize only the exact bytes authenticated from a private local artifact."""

import hashlib
import hmac
import pickle
from tempfile import SpooledTemporaryFile


def load_authenticated(stream, key: bytes, signature: bytes, maximum: int):
    """Snapshot once, bound the payload, authenticate, then deserialize that snapshot.

    Reopening or seeking the source after verification would allow a concurrent
    writer to substitute unauthenticated pickle instructions. Spill large
    snapshots to a private temporary file rather than duplicating them in RAM.
    """
    digest = hmac.new(key, digestmod=hashlib.sha256)
    total = 0
    with SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b") as snapshot:
        while block := stream.read(min(1024 * 1024, maximum - total + 1)):
            total += len(block)
            if total > maximum:
                raise ValueError("Prepared replay exceeds the size limit")
            digest.update(block)
            snapshot.write(block)
        if not hmac.compare_digest(signature, digest.digest()):
            raise ValueError("Prepared replay authentication failed")
        snapshot.seek(0)
        return pickle.load(snapshot)

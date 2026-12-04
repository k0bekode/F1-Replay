"""Regression coverage for authenticating the exact deserialized bytes."""

import hashlib
import hmac
import io
import pickle

import pytest

from f1_replay.replay.authenticated_pickle import load_authenticated
from f1_replay.replay import cache_security


KEY = b"test-only-key"


class ChangingStream(io.BytesIO):
    """Substitute a different payload if a reader rewinds after verification."""

    def seek(self, offset, whence=0):
        if offset == 0 and whence == 0:
            self.truncate(0)
            self.write(pickle.dumps("substituted"))
        return super().seek(offset, whence)


def test_deserializes_authenticated_snapshot_without_rereading_source():
    payload = pickle.dumps("verified")
    signature = hmac.digest(KEY, payload, hashlib.sha256)
    assert load_authenticated(ChangingStream(payload), KEY, signature, 1024) == "verified"


def test_rejects_unauthenticated_pickle_before_deserializing(monkeypatch):
    def forbidden(*args):
        pytest.fail("Unauthenticated pickle must never be deserialized")

    monkeypatch.setattr(pickle, "load", forbidden)
    with pytest.raises(ValueError, match="authentication"):
        load_authenticated(io.BytesIO(b"untrusted"), KEY, b"wrong", 1024)


def test_enforces_limit_while_reading():
    payload = pickle.dumps("too large")
    with pytest.raises(ValueError, match="size limit"):
        load_authenticated(io.BytesIO(payload), KEY, hmac.digest(KEY, payload, "sha256"), 4)


def test_prepared_cache_remains_compatible_and_rejects_tampering(monkeypatch):
    monkeypatch.setattr(cache_security, "_key", lambda: KEY)
    stream = io.BytesIO()
    cache_security.dump_signed({"session": "synthetic"}, stream)
    assert cache_security.load_signed(stream) == {"session": "synthetic"}
    stream.seek(0, 2)
    stream.write(b"tampered")
    with pytest.raises(ValueError, match="Untrusted"):
        cache_security.load_signed(stream)

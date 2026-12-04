"""Authenticate our prepared caches before deserialisation."""

from hashlib import sha256
import hmac
from pathlib import Path
import pickle
import secrets
import os

from f1_replay.replay.authenticated_pickle import load_authenticated


# 
# - replay_session_loader.py ("from f1_replay.replay.cache_security import dump_signed, load_signed")


MAX_BYTES=1024**3


def _key():
    root=Path.home()/"AppData"/"Local"/"F1Replay"
    root.mkdir(parents=True,exist_ok=True)
    path=root/"prepared-cache.key"
    try:
        descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(secrets.token_bytes(32))
    key=path.read_bytes()
    if len(key)!=32:
        raise ValueError("Prepared cache key is invalid")
    return key


def dump_signed(value,stream):
    stream.write(b"\0"*32)
    pickle.dump(value,stream,protocol=pickle.HIGHEST_PROTOCOL)
    if stream.tell()>MAX_BYTES:
        raise ValueError("Prepared replay exceeds cache size limit")
    stream.flush()
    stream.seek(32)
    digest=hmac.new(_key(),digestmod=sha256)
    for block in iter(lambda:stream.read(1024*1024),b""):
        digest.update(block)
    stream.seek(0)
    stream.write(digest.digest())


def load_signed(stream):
    stream.seek(0, 2)
    if not 32 < stream.tell() <= MAX_BYTES:
        raise ValueError("Invalid prepared cache size")
    stream.seek(0)
    signature = stream.read(32)
    try:
        return load_authenticated(stream, _key(), signature, MAX_BYTES - 32)
    except ValueError as error:
        raise ValueError("Untrusted or damaged prepared cache") from error

"""Authenticate our prepared caches before deserialisation."""

from hashlib import sha256
import hmac
from pathlib import Path
import pickle
import secrets
import os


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
    stream.seek(0,2)
    if not 32<stream.tell()<=MAX_BYTES:
        raise ValueError("Invalid prepared cache size")
    stream.seek(0)
    signature=stream.read(32)
    digest=hmac.new(_key(),digestmod=sha256)
    for block in iter(lambda:stream.read(1024*1024),b""):
        digest.update(block)
    if not hmac.compare_digest(signature,digest.digest()):
        raise ValueError("Untrusted or damaged prepared cache")
    stream.seek(32)
    return pickle.load(stream)

"""
def load_signed_secure(stream):
    # 1. Read everything into memory immediately to prevent concurrent modification (TOCTOU)
    cache_data = stream.read(MAX_BYTES + 1)
    if len(cache_data) <= 32 or len(cache_data) > MAX_BYTES:
        raise ValueError("Invalid prepared cache size")
    
    # 2. Separate signature and payload completely in memory
    signature = cache_data[:32]
    payload = cache_data[32:]
    
    # 3. Calculate and verify the HMAC signature
    digest = hmac.new(_key(), payload, digestmod=sha256)
    if not hmac.compare_digest(signature, digest.digest()):
        raise ValueError("Untrusted or damaged prepared cache")
    
    # 4. Safely load the verified memory buffer
    return pickle.loads(payload)
"""
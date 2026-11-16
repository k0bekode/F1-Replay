from types import SimpleNamespace

import fastf1

from f1_replay.importers import fastf1_access
from f1_replay.importers.fastf1_access import (
    AuthState,
    auth_status,
    configure_cache,
    is_auth_error,
)


def test_is_auth_error_detects_http_401_and_chained_causes() -> None:
    assert is_auth_error(RuntimeError("401 Client Error: Unauthorized"))
    try:
        try:
            raise ValueError("Unauthorized")
        except ValueError as cause:
            raise RuntimeError("download failed") from cause
    except RuntimeError as wrapped:
        assert is_auth_error(wrapped)


def test_is_auth_error_ignores_other_failures() -> None:
    assert not is_auth_error(RuntimeError("connection reset"))


def test_configure_cache_prefers_configure_when_available(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(
        fastf1.Cache, "configure", lambda **kw: calls.append(kw), raising=False
    )
    configure_cache("somewhere")
    assert calls == [{"cache_dir": "somewhere"}]


def test_configure_cache_falls_back_to_enable_cache(monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(fastf1, "Cache", SimpleNamespace(enable_cache=calls.append))
    configure_cache("somewhere")
    assert calls == ["somewhere"]


def test_auth_status_reports_stored_token_state(monkeypatch) -> None:
    import sys

    def with_token(token):
        module = SimpleNamespace(
            token_manager=SimpleNamespace(get_stored=lambda: token)
        )
        monkeypatch.setitem(sys.modules, "fastf1.internals.f1account", module)
        return auth_status().state

    assert with_token(None) is AuthState.SIGNED_OUT
    assert with_token(SimpleNamespace(is_valid=lambda: False)) is AuthState.EXPIRED
    assert with_token(SimpleNamespace(is_valid=lambda: True)) is AuthState.SIGNED_IN
    assert fastf1_access.AuthStatus(AuthState.SIGNED_IN).ready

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


def _fake_browser_sign_in(monkeypatch):
    """Replace FastF1's token check and store with fakes; return the store."""
    from fastf1.internals.f1account import browser, token_manager

    stored = []
    monkeypatch.setattr(browser, "_verify_jwt", lambda token: {})
    monkeypatch.setattr(
        browser.SubscriptionToken, "from_jwt", classmethod(lambda cls, value: value)
    )
    monkeypatch.setattr(
        token_manager, "get", lambda force, auth: stored.append(auth())
    )
    return stored


def test_sign_in_browser_opens_page_and_stores_returned_token(monkeypatch) -> None:
    import json
    import threading
    import urllib.parse
    import urllib.request

    stored = _fake_browser_sign_in(monkeypatch)
    opened = []

    def open_url(url):
        opened.append(url)
        port = int(url.rsplit("port=", 1)[1])
        cookie = urllib.parse.quote(
            json.dumps({"data": {"subscriptionToken": "token-value"}})
        )
        body = json.dumps({"loginSession": cookie}).encode()

        def reply():
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/auth", data=body, method="POST"
            )
            urllib.request.urlopen(request, timeout=5).read()

        threading.Thread(target=reply, daemon=True).start()

    fastf1_access.sign_in_browser(timeout=10, open_url=open_url)

    assert opened and opened[0].startswith("https://f1login.fastf1.dev?port=")
    assert stored == ["token-value"]


def test_sign_in_browser_times_out_instead_of_waiting_forever(monkeypatch) -> None:
    import pytest
    from fastf1.exceptions import F1AuthError

    stored = _fake_browser_sign_in(monkeypatch)
    with pytest.raises(F1AuthError, match="timed out"):
        fastf1_access.sign_in_browser(timeout=0.3, open_url=lambda url: None)
    assert stored == []


def test_cancel_sign_in_stops_a_waiting_sign_in(monkeypatch) -> None:
    import pytest
    from fastf1.exceptions import F1AuthError

    _fake_browser_sign_in(monkeypatch)
    with pytest.raises(F1AuthError, match="cancelled"):
        fastf1_access.sign_in_browser(
            timeout=30, open_url=lambda url: fastf1_access.cancel_sign_in()
        )


def test_sign_in_browser_works_without_stderr(monkeypatch) -> None:
    """A windowed exe has sys.stderr = None; the reply server must not log."""
    import json
    import sys
    import threading
    import urllib.parse
    import urllib.request

    stored = _fake_browser_sign_in(monkeypatch)
    replies = []
    browser_threads = []

    def open_url(url):
        port = int(url.rsplit("port=", 1)[1])
        cookie = urllib.parse.quote(
            json.dumps({"data": {"subscriptionToken": "token-value"}})
        )
        body = json.dumps({"loginSession": cookie}).encode()

        def reply():
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/auth", data=body, method="POST"
            )
            replies.append(urllib.request.urlopen(request, timeout=5).status)

        thread = threading.Thread(target=reply, daemon=True)
        browser_threads.append(thread)
        thread.start()

    monkeypatch.setattr(sys, "stderr", None)
    fastf1_access.sign_in_browser(timeout=10, open_url=open_url)
    # Sign-in finishes as soon as the token arrives, which can be before the
    # fake browser thread has recorded the response, so wait for it.
    for thread in browser_threads:
        thread.join(timeout=5)

    assert stored == ["token-value"]
    assert replies == [200]

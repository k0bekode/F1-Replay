"""FastF1 cache set-up and F1 account (authentication) helpers.

FastF1 3.9 requires an F1 account token for the data archive. The token is
stored on disk by FastF1 itself, so the spawned loader process reuses a sign-in
made earlier with ``python -m fastf1 auth f1tv --authenticate``. This module
never reads, stores or logs credentials.
"""

from __future__ import annotations

import threading
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

import fastf1


class AuthState(Enum):
    UNSUPPORTED = "unsupported"  # installed FastF1 predates account sign-in
    SIGNED_OUT = "signed_out"
    EXPIRED = "expired"
    SIGNED_IN = "signed_in"


@dataclass(frozen=True)
class AuthStatus:
    state: AuthState
    account_name: str = ""
    subscription: str = ""
    subscription_status: str = ""
    expires_at: datetime | None = None

    @property
    def ready(self) -> bool:
        return self.state in (AuthState.SIGNED_IN, AuthState.UNSUPPORTED)

    @property
    def message(self) -> str:
        return {
            AuthState.UNSUPPORTED: "Sign-in is not required by this FastF1 version.",
            AuthState.SIGNED_OUT: "Not signed in to an F1 account.",
            AuthState.EXPIRED: "F1 account sign-in has expired.",
            AuthState.SIGNED_IN: "Signed in to an F1 account.",
        }[self.state]


AUTH_HELP = "Sign in from Settings, Account."


def configure_cache(directory: str) -> None:
    """Point FastF1 at the application cache on both old and new versions."""

    cache = fastf1.Cache
    if hasattr(cache, "configure"):
        cache.configure(cache_dir=directory)
    else:
        cache.enable_cache(directory)


def auth_status() -> AuthStatus:
    """Report the stored token's state without any network access."""

    try:
        from fastf1.internals.f1account import token_manager
    except ImportError:
        return AuthStatus(AuthState.UNSUPPORTED)
    token = token_manager.get_stored()
    if token is None:
        return AuthStatus(AuthState.SIGNED_OUT)
    try:
        claims = dict(token.claims)
    except (AttributeError, TypeError, ValueError):
        claims = {}
    name = " ".join(
        str(claims.get(key, "")).strip() for key in ("FirstName", "LastName")
    ).strip()
    try:
        expires_at = datetime.fromtimestamp(float(token.expires_at)).astimezone()
    except (AttributeError, TypeError, ValueError, OverflowError, OSError):
        expires_at = None
    return AuthStatus(
        AuthState.SIGNED_IN if token.is_valid() else AuthState.EXPIRED,
        account_name=name,
        subscription=str(claims.get("SubscribedProduct", "")).strip(),
        subscription_status=str(claims.get("SubscriptionStatus", "")).strip(),
        expires_at=expires_at,
    )


SIGN_IN_TIMEOUT_SECONDS = 300.0
_sign_in_cancelled = threading.Event()


def sign_in_browser(
    timeout: float = SIGN_IN_TIMEOUT_SECONDS,
    open_url: Callable[[str], object] = webbrowser.open,
) -> None:
    """Open the F1 sign-in page in the browser and store the new token.

    FastF1's own browser sign-in only prints the page address and then waits
    with no time limit. A packaged app has no console, so nobody sees the
    address and the wait never ends. This uses FastF1's local reply server and
    token check, but opens the page itself, stops after ``timeout`` seconds
    and can be cancelled with :func:`cancel_sign_in`.

    Blocks until the sign-in finishes, so call it from a worker thread. The
    password is typed into the F1 page only; this program never sees it.
    """

    from fastf1.exceptions import F1AuthError
    from fastf1.internals.f1account import token_manager
    from fastf1.internals.f1account import browser

    _sign_in_cancelled.clear()

    class QuietAuthHandler(browser._AuthHandler):
        # Python's web server logs every request to sys.stderr. A windowed
        # exe has no stderr (it is None), so logging crashed the reply and
        # the browser reported "Could not connect".
        def log_message(self, format, *args):  # noqa: A002 - stdlib signature
            pass

    def authenticate():
        with browser._AuthServer() as server:
            server.RequestHandlerClass = QuietAuthHandler
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                open_url(f"{browser.LOGIN_URL}?port={server.server_port}")
                deadline = time.monotonic() + timeout
                while not server.received.wait(0.25):
                    if _sign_in_cancelled.is_set():
                        raise F1AuthError("Sign-in was cancelled.")
                    if time.monotonic() >= deadline:
                        raise F1AuthError("Sign-in timed out.")
            finally:
                server.shutdown()
            token = server.token
        if not token:
            raise F1AuthError(
                "Sign-in returned no subscription token. "
                "An active F1 TV subscription is required."
            )
        try:
            browser._verify_jwt(token)
        except Exception as error:  # noqa: BLE001 - any failure is a bad token
            raise F1AuthError(f"Token verification failed: {error}") from error
        return browser.SubscriptionToken.from_jwt(token)

    token_manager.get(True, authenticate)


def cancel_sign_in() -> None:
    """Stop a sign-in that is still waiting for the browser."""

    _sign_in_cancelled.set()


def sign_out() -> None:
    """Forget the stored F1 account token."""

    from fastf1.internals.f1account import clear_token

    clear_token()


def is_auth_error(error: BaseException) -> bool:
    """True when ``error`` (or its cause) is an authentication failure."""

    auth_error = getattr(getattr(fastf1, "exceptions", None), "F1AuthError", None)
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if auth_error is not None and isinstance(current, auth_error):
            return True
        text = str(current).casefold()
        if "401" in text or "unauthorized" in text or "unauthorised" in text:
            return True
        current = current.__cause__ or current.__context__
    return False

"""Access control for the web server.

Every route is protected except a small public allowlist (the SPA shell and
its static assets, ``/health`` and ``POST /api/auth``).

* ``/api/*`` routes need the signed session cookie set by ``POST /api/auth``.
* Every other protected route (``/summarize*``, ``/providers``, ``/config``,
  ``/docs``...) accepts the cookie or ``Authorization: Bearer <SUMMARIZER_API_TOKEN>``.

Environment:
    SUMMARIZER_ACCESS_CODE      shared code typed in the web UI (required)
    SUMMARIZER_SESSION_SECRET   key used to sign the session cookie
    SUMMARIZER_API_TOKEN        bearer token for API clients (Raycast); empty = bearer refused
    SUMMARIZER_TRUSTED_PROXIES  comma separated CIDRs of reverse proxies (empty by default)
    SUMMARIZER_AUTH_DISABLED    "true" to turn all checks off (local development only)
"""

import hashlib
import hmac
import ipaddress
import json
import logging
import os
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Deque, Dict, List, Optional, Sequence, Union

logger = logging.getLogger(__name__)

COOKIE_NAME = "sv_session"
COOKIE_MAX_AGE = 30 * 24 * 3600
AUTH_ATTEMPTS_PER_MINUTE = 5
AUTH_WINDOW_SECONDS = 60.0

Network = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]


def _truthy(value: Optional[str]) -> bool:
    return (value or "").strip().lower() in ("1", "true", "yes", "on")


def parse_networks(raw: str) -> List[Network]:
    networks: List[Network] = []
    for item in (raw or "").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            logger.warning("Ignoring invalid SUMMARIZER_TRUSTED_PROXIES entry: %r", item)
    return networks


def _in_networks(address: str, networks: Sequence[Network]) -> bool:
    try:
        ip = ipaddress.ip_address(address.strip())
    except ValueError:
        return False
    return any(ip.version == net.version and ip in net for net in networks)


def client_ip(peer: Optional[str], forwarded_for: Optional[str], trusted: Sequence[Network]) -> str:
    """Resolve the real client IP.

    ``X-Forwarded-For`` is only read when the direct peer is a trusted proxy.
    It is walked right to left and the first address that is not a trusted
    proxy wins. The left-most entry is client controlled and never trusted as
    such. Falls back to the socket peer.
    """
    peer = peer or "unknown"
    if not trusted or not forwarded_for or not _in_networks(peer, trusted):
        return peer
    hops = [h.strip() for h in forwarded_for.split(",")]
    for hop in reversed(hops):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            # A malformed hop breaks the chain: stop trusting what lies left of it.
            return peer
        if not _in_networks(hop, trusted):
            return hop
    return peer


@dataclass
class AuthSettings:
    access_code: str = ""
    session_secret: str = ""
    api_token: str = ""
    trusted_proxies: List[Network] = field(default_factory=list)
    disabled: bool = False
    secret_generated: bool = False

    @classmethod
    def from_env(cls) -> "AuthSettings":
        secret = os.getenv("SUMMARIZER_SESSION_SECRET", "").strip()
        generated = False
        if not secret:
            secret = secrets.token_urlsafe(32)
            generated = True
        return cls(
            access_code=os.getenv("SUMMARIZER_ACCESS_CODE", "").strip(),
            session_secret=secret,
            api_token=os.getenv("SUMMARIZER_API_TOKEN", "").strip(),
            trusted_proxies=parse_networks(os.getenv("SUMMARIZER_TRUSTED_PROXIES", "")),
            disabled=_truthy(os.getenv("SUMMARIZER_AUTH_DISABLED")),
            secret_generated=generated,
        )

    @property
    def configured(self) -> bool:
        return self.disabled or bool(self.access_code)

    def startup_check(self) -> None:
        """Refuse to serve without an access code; warn about weak settings."""
        if self.disabled:
            logger.warning("SUMMARIZER_AUTH_DISABLED=true: the server is open to anyone who can reach it.")
            return
        if not self.access_code:
            raise RuntimeError(
                "SUMMARIZER_ACCESS_CODE is empty. Set it (or SUMMARIZER_AUTH_DISABLED=true for local development)."
            )
        if self.secret_generated:
            logger.warning(
                "SUMMARIZER_SESSION_SECRET is empty: a random secret was generated, sessions end at each restart."
            )
        if not self.trusted_proxies:
            logger.warning(
                "SUMMARIZER_TRUSTED_PROXIES is empty: behind Traefik every request will appear to come from "
                "the proxy IP, so the /api/auth attempt limit becomes global (shared by all users)."
            )


# ── Session cookie ───────────────────────────────────────────────────────────

def _signer(settings: AuthSettings):
    from itsdangerous import TimestampSigner

    return TimestampSigner(settings.session_secret, salt="summarizer-session")


def _code_fingerprint(code: str) -> str:
    # Changing the access code invalidates every existing session.
    return hashlib.sha256(("sv1:" + code).encode("utf-8")).hexdigest()[:24]


def make_session_token(settings: AuthSettings) -> str:
    return _signer(settings).sign(_code_fingerprint(settings.access_code)).decode("ascii")


def valid_session_token(settings: AuthSettings, token: Optional[str]) -> bool:
    if not token or not settings.access_code:
        return False
    from itsdangerous import BadSignature

    try:
        value = _signer(settings).unsign(token, max_age=COOKIE_MAX_AGE)
    except BadSignature:
        return False
    return hmac.compare_digest(value.decode("ascii", "replace"), _code_fingerprint(settings.access_code))


def check_access_code(settings: AuthSettings, code: str) -> bool:
    if not settings.access_code or not isinstance(code, str):
        return False
    return hmac.compare_digest(code.encode("utf-8"), settings.access_code.encode("utf-8"))


def valid_bearer(settings: AuthSettings, header: Optional[str]) -> bool:
    if not settings.api_token or not header:
        return False
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return False
    return hmac.compare_digest(token.strip().encode("utf-8"), settings.api_token.encode("utf-8"))


# ── Attempt limiter ──────────────────────────────────────────────────────────

class AttemptLimiter:
    """Sliding window limiter: ``limit`` attempts per ``window`` seconds per key."""

    def __init__(self, limit: int = AUTH_ATTEMPTS_PER_MINUTE, window: float = AUTH_WINDOW_SECONDS, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> Optional[int]:
        """Record an attempt. Returns None if allowed, else seconds to wait."""
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1, int(self.window - (now - hits[0])) + 1)
            hits.append(now)
            if len(self._hits) > 10_000:  # bound memory
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] >= self.window]:
                    self._hits.pop(k, None)
            return None


# ── Middleware ───────────────────────────────────────────────────────────────

def _is_public(method: str, path: str, static_dir: Optional[Path]) -> bool:
    if path == "/health":
        return True
    if path == "/api/auth" and method == "POST":
        return True
    if method not in ("GET", "HEAD"):
        return False
    if path in ("/", "/index.html") or path.startswith("/assets/"):
        return True
    # Top-level files shipped with the SPA (favicon, manifest, robots...).
    if static_dir is not None and path.count("/") == 1 and len(path) > 1:
        name = path[1:]
        if name not in (".", "..") and "\\" not in name:
            return (static_dir / name).is_file()
    return False


def _cookie_value(scope) -> Optional[str]:
    for key, value in scope.get("headers", []):
        if key == b"cookie":
            for part in value.decode("latin-1").split(";"):
                name, _, val = part.strip().partition("=")
                if name == COOKIE_NAME:
                    return val
    return None


def _header(scope, name: bytes) -> Optional[str]:
    for key, value in scope.get("headers", []):
        if key == name:
            return value.decode("latin-1")
    return None


class AuthMiddleware:
    """Pure ASGI middleware (keeps SSE streaming intact)."""

    def __init__(self, app, settings: AuthSettings, static_dir: Optional[Path] = None):
        self.app = app
        self.settings = settings
        self.static_dir = static_dir

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or self.settings.disabled:
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "GET")
        path = scope.get("path", "/")
        if method == "OPTIONS" or _is_public(method, path, self.static_dir):
            await self.app(scope, receive, send)
            return

        if not self.settings.access_code:
            await _json(send, 503, {"detail": "Serveur non configuré : code d'accès manquant."})
            return

        if valid_session_token(self.settings, _cookie_value(scope)):
            await self.app(scope, receive, send)
            return

        if not path.startswith("/api/") and valid_bearer(self.settings, _header(scope, b"authorization")):
            await self.app(scope, receive, send)
            return

        await _json(send, 401, {"detail": "Authentification requise."}, extra=[(b"www-authenticate", b"Bearer")])


async def _json(send, status: int, body: dict, extra=None):
    payload = json.dumps(body).encode("utf-8")
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(payload)).encode())]
    headers.extend(extra or [])
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": payload})

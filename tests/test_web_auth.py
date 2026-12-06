import ipaddress
import logging
from unittest.mock import patch

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from summarizer import quota, url_guard  # noqa: E402
from summarizer.server import create_app  # noqa: E402
from summarizer.web_auth import (  # noqa: E402
    COOKIE_NAME,
    AttemptLimiter,
    AuthSettings,
    client_ip,
    parse_networks,
)

pytestmark = pytest.mark.real_guards

CODE = "famille-2026"
TOKEN = "raycast-token-xyz"


def make_settings(**kw):
    base = dict(access_code=CODE, session_secret="s" * 32, api_token=TOKEN, trusted_proxies=[])
    base.update(kw)
    return AuthSettings(**base)


@pytest.fixture
def app_factory(tmp_path, monkeypatch):
    monkeypatch.delenv("SUMMARIZER_AUTH_DISABLED", raising=False)
    monkeypatch.setattr(url_guard, "_resolve", lambda host: ["93.184.216.34"])
    monkeypatch.setattr(quota, "probe_url_info", lambda url: (60.0, "Titre"))
    monkeypatch.setattr(quota, "probe_file_duration", lambda path: 60.0)
    quota.set_quota(quota.DailyQuota(tmp_path / "q.json", limit=0))

    def _make(**kw):
        return create_app(auth_settings=make_settings(**kw), static_dir=None, history_dir=tmp_path / "hist")

    yield _make
    quota.set_quota(None)


def login(client, code=CODE):
    return client.post("/api/auth", json={"code": code})


# ── Global protection ────────────────────────────────────────────────────────

PROTECTED = [
    ("GET", "/providers"),
    ("GET", "/prompts"),
    ("GET", "/config"),
    ("GET", "/docs"),
    ("GET", "/openapi.json"),
    ("POST", "/summarize"),
    ("POST", "/summarize/upload"),
    ("POST", "/summarize/batch"),
    ("GET", "/api/options"),
    ("POST", "/api/jobs"),
    ("GET", "/api/jobs/abc"),
    ("GET", "/api/history"),
    ("POST", "/api/logout"),
]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_routes_refuse_without_credentials(app_factory, method, path):
    client = TestClient(app_factory())
    response = client.request(method, path)
    assert response.status_code == 401


def test_public_allowlist(app_factory):
    client = TestClient(app_factory())
    assert client.get("/health").status_code == 200
    assert client.post("/api/auth", json={"code": "bad"}).status_code == 401


@pytest.mark.parametrize("method,path", PROTECTED)
def test_routes_open_with_cookie(app_factory, method, path):
    client = TestClient(app_factory(), base_url="https://testserver")
    assert login(client).status_code == 200
    response = client.request(method, path)
    assert response.status_code != 401


def test_bearer_opens_legacy_routes_but_not_api(app_factory):
    client = TestClient(app_factory())
    headers = {"Authorization": f"Bearer {TOKEN}"}
    assert client.get("/providers", headers=headers).status_code == 200
    assert client.get("/api/options", headers=headers).status_code == 401
    assert client.get("/providers", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_bearer_refused_when_token_empty(app_factory):
    client = TestClient(app_factory(api_token=""))
    assert client.get("/providers", headers={"Authorization": "Bearer "}).status_code == 401
    assert client.get("/providers", headers={"Authorization": "Bearer anything"}).status_code == 401


def test_service_unavailable_without_access_code(app_factory):
    client = TestClient(app_factory(access_code=""))
    assert client.get("/providers").status_code == 503
    assert client.get("/health").status_code == 200


def test_startup_refused_without_access_code():
    with pytest.raises(RuntimeError):
        AuthSettings(access_code="", session_secret="x").startup_check()
    AuthSettings(access_code="", disabled=True).startup_check()  # dev mode is allowed


def test_changing_access_code_invalidates_sessions(app_factory, tmp_path):
    client = TestClient(app_factory(), base_url="https://testserver")
    login(client)
    token = client.cookies.get(COOKIE_NAME)
    other = TestClient(app_factory(access_code="nouveau-code"), base_url="https://testserver")
    other.cookies.set(COOKIE_NAME, token)
    assert other.get("/api/options").status_code == 401


def test_tampered_cookie_refused(app_factory):
    client = TestClient(app_factory(), base_url="https://testserver")
    client.cookies.set(COOKIE_NAME, "fake.value.sig")
    assert client.get("/api/options").status_code == 401


# ── /api/auth ────────────────────────────────────────────────────────────────

def test_cookie_attributes(app_factory):
    client = TestClient(app_factory(), base_url="https://testserver")
    response = login(client)
    header = response.headers["set-cookie"]
    lower = header.lower()
    assert f"{COOKIE_NAME}=" in header
    assert "httponly" in lower
    assert "secure" in lower
    assert "samesite=lax" in lower
    assert "max-age=2592000" in lower


def test_wrong_code(app_factory):
    client = TestClient(app_factory())
    response = login(client, "nope")
    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_sixth_attempt_in_a_minute_is_limited(app_factory):
    client = TestClient(app_factory())
    for _ in range(5):
        assert login(client, "nope").status_code == 401
    response = login(client, CODE)
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1
    assert response.json()["retry_after"] >= 1


def test_limiter_window_slides():
    now = [0.0]
    limiter = AttemptLimiter(limit=5, window=60, clock=lambda: now[0])
    for _ in range(5):
        assert limiter.hit("a") is None
    assert limiter.hit("a") is not None
    assert limiter.hit("b") is None  # per key
    now[0] = 61
    assert limiter.hit("a") is None


def test_forwarded_for_spoofing_does_not_bypass_limit(app_factory):
    # Not behind a trusted proxy: a changing X-Forwarded-For must not reset the counter.
    client = TestClient(app_factory())
    for i in range(5):
        login(client, "nope")
    response = client.post("/api/auth", json={"code": "nope"}, headers={"X-Forwarded-For": "8.8.8.8"})
    assert response.status_code == 429


# ── Client IP resolution ─────────────────────────────────────────────────────

TRUSTED = parse_networks("172.18.0.0/16, 10.10.0.1/32")


def test_xff_ignored_when_peer_not_trusted():
    assert client_ip("203.0.113.9", "1.2.3.4", TRUSTED) == "203.0.113.9"


def test_xff_ignored_when_no_trusted_proxies():
    assert client_ip("172.18.0.2", "1.2.3.4", []) == "172.18.0.2"


def test_xff_spoofed_leftmost_entry_is_not_used():
    # Client sent "X-Forwarded-For: 1.2.3.4"; Traefik appended the real client IP.
    assert client_ip("172.18.0.2", "1.2.3.4, 198.51.100.7", TRUSTED) == "198.51.100.7"


def test_xff_walks_right_to_left_through_trusted_chain():
    assert client_ip("172.18.0.2", "1.2.3.4, 198.51.100.7, 10.10.0.1", TRUSTED) == "198.51.100.7"


def test_xff_all_trusted_or_invalid_falls_back_to_peer():
    assert client_ip("172.18.0.2", "172.18.0.9, 10.10.0.1", TRUSTED) == "172.18.0.2"
    assert client_ip("172.18.0.2", "1.2.3.4, garbage", TRUSTED) == "172.18.0.2"


def test_trusted_proxy_limit_is_per_real_client(app_factory):
    app = app_factory(trusted_proxies=[ipaddress.ip_network("127.0.0.0/8")])
    client = TestClient(app, client=("127.0.0.1", 5000))
    for _ in range(5):
        client.post("/api/auth", json={"code": "nope"}, headers={"X-Forwarded-For": "9.9.9.9, 198.51.100.1"})
    blocked = client.post("/api/auth", json={"code": "nope"}, headers={"X-Forwarded-For": "198.51.100.1"})
    assert blocked.status_code == 429
    other = client.post("/api/auth", json={"code": "nope"}, headers={"X-Forwarded-For": "198.51.100.2"})
    assert other.status_code == 401


def test_warning_when_trusted_proxies_empty(caplog):
    with caplog.at_level(logging.WARNING, logger="summarizer.web_auth"):
        make_settings().startup_check()
    assert any("SUMMARIZER_TRUSTED_PROXIES" in r.getMessage() for r in caplog.records)


def test_no_warning_when_trusted_proxies_set(caplog):
    with caplog.at_level(logging.WARNING, logger="summarizer.web_auth"):
        make_settings(trusted_proxies=TRUSTED).startup_check()
    assert not any("SUMMARIZER_TRUSTED_PROXIES" in r.getMessage() for r in caplog.records)


def test_env_trusted_proxies_empty_by_default(monkeypatch):
    monkeypatch.delenv("SUMMARIZER_TRUSTED_PROXIES", raising=False)
    assert AuthSettings.from_env().trusted_proxies == []


def test_legacy_summarize_needs_credentials_then_works_with_bearer(app_factory):
    client = TestClient(app_factory())
    payload = {"source": "https://example.com/v", "type": "Video URL"}
    assert client.post("/summarize", json=payload).status_code == 401
    file_config = {"default_provider": "p", "providers": {"p": {"base_url": "https://api.example.com/v1", "model": "m"}}}
    with patch("summarizer.server.main", return_value="ok"), \
         patch("summarizer.server.load_config_file", return_value=file_config):
        response = client.post("/summarize", json=payload, headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 200
    assert response.json()["success"] is True

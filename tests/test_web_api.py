import json
import os
import time
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from summarizer import jobs as jobs_mod, quota, url_guard  # noqa: E402
from summarizer.history_store import HistoryStore  # noqa: E402
from summarizer.quota import DailyQuota, QuotaExceeded  # noqa: E402
from summarizer.server import create_app  # noqa: E402
from summarizer.web_auth import AuthSettings  # noqa: E402

pytestmark = pytest.mark.real_guards

FILE_CONFIG = {
    "default_provider": "p",
    "providers": {"p": {"base_url": "https://api.example.com/v1", "model": "m"}},
    "defaults": {},
}


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.delenv("SUMMARIZER_AUTH_DISABLED", raising=False)
    monkeypatch.setattr(url_guard, "_resolve", lambda host: ["93.184.216.34"])
    durations = {"url": (60.0, "Ma vidéo"), "file": 60.0}
    monkeypatch.setattr(quota, "probe_url_info", lambda url: durations["url"])
    monkeypatch.setattr(quota, "probe_file_duration", lambda path: durations["file"])
    q = DailyQuota(tmp_path / "q.json", limit=3)
    quota.set_quota(q)
    settings = AuthSettings(access_code="code", session_secret="x" * 32, api_token="tok")
    app = create_app(auth_settings=settings, static_dir=None, history_dir=tmp_path / "hist")
    client = TestClient(app, base_url="https://testserver")
    assert client.post("/api/auth", json={"code": "code"}).status_code == 200
    seen_sources = []

    def fake_main(config):
        seen_sources.append(config["source_url_or_path"])
        from summarizer.progress import print_status

        print_status("Downloading audio", "PROCESSING")
        print_status("Summarizing chunk 1/1", "PROCESSING")
        return "# Titre\n\nUn résumé."

    patches = [
        patch("summarizer.web_api.load_config_file", return_value=FILE_CONFIG),
        patch("summarizer.core.main", side_effect=fake_main),
    ]
    for p in patches:
        p.start()
    yield {"client": client, "quota": q, "durations": durations, "tmp": tmp_path, "sources": seen_sources}
    for p in patches:
        p.stop()
    quota.set_quota(None)


def wait_job(client, job_id, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        snap = client.get(f"/api/jobs/{job_id}").json()
        if snap["status"] in ("done", "error"):
            return snap
        time.sleep(0.02)
    raise AssertionError("job did not finish")


# ── Options ──────────────────────────────────────────────────────────────────

def test_options_expose_quota_and_limits(env):
    data = env["client"].get("/api/options").json()
    assert data["daily_limit"] == 3
    assert data["quota_remaining"] == 3
    assert data["max_duration_min"] == 90
    assert data["max_upload_mb"] == 300
    assert ".mp4" in data["upload_extensions"]
    assert any(s["id"] == "Summarization" and s["label"] == "Résumé classique" for s in data["styles"])
    assert data["default_language"] == "fr"


# ── Job lifecycle ────────────────────────────────────────────────────────────

def test_url_job_runs_and_is_saved(env):
    client = env["client"]
    response = client.post("/api/jobs", json={"url": "https://www.youtube.com/watch?v=abc", "style": "Summarization", "language": "fr"})
    assert response.status_code == 202
    snap = wait_job(client, response.json()["id"])
    assert snap["status"] == "done", snap
    assert snap["result"]["summary"].startswith("# Titre")
    assert snap["result"]["title"] == "Ma vidéo"
    messages = [entry["message"] for entry in snap["logs"]]
    assert "Downloading audio" in messages and "Résumé prêt" in messages
    hist = client.get("/api/history").json()
    assert hist[0]["title"] == "Ma vidéo"
    entry = client.get(f"/api/history/{hist[0]['id']}").json()
    assert entry["summary"].startswith("# Titre")
    assert client.get("/api/options").json()["quota_remaining"] == 2


def test_sse_stream_replays_logs_and_ends(env):
    client = env["client"]
    job_id = client.post("/api/jobs", json={"url": "https://example.com/v.mp4"}).json()["id"]
    wait_job(client, job_id)
    with client.stream("GET", f"/api/jobs/{job_id}/events") as response:
        assert response.headers["cache-control"] == "no-cache"
        assert response.headers["x-accel-buffering"] == "no"
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join(response.iter_text())
    assert "event: log" in body
    assert "event: done" in body
    # since=N skips logs already received
    total = len(client.get(f"/api/jobs/{job_id}").json()["logs"])
    with client.stream("GET", f"/api/jobs/{job_id}/events?since={total}") as response:
        body = "".join(response.iter_text())
    assert "event: log" not in body and "event: done" in body


def test_sse_heartbeat(env, monkeypatch):
    import summarizer.web_api as web_api

    monkeypatch.setattr(web_api, "SSE_HEARTBEAT_SECONDS", 0.05)
    release = {"go": False}

    def slow_main(config):
        while not release["go"]:
            time.sleep(0.01)
        return "ok"

    with patch("summarizer.core.main", side_effect=slow_main):
        client = env["client"]
        job_id = client.post("/api/jobs", json={"url": "https://example.com/v.mp4"}).json()["id"]
        chunks = []
        with client.stream("GET", f"/api/jobs/{job_id}/events") as response:
            for text in response.iter_text():
                chunks.append(text)
                if ": ping" in "".join(chunks):
                    release["go"] = True
        assert ": ping" in "".join(chunks)
        assert "event: done" in "".join(chunks)


def test_unknown_job_is_404(env):
    assert env["client"].get("/api/jobs/nope").status_code == 404
    assert env["client"].get("/api/jobs/nope/events").status_code == 404


def test_internal_url_refused(env, monkeypatch):
    monkeypatch.setattr(url_guard, "_resolve", lambda host: ["169.254.169.254"])
    response = env["client"].post("/api/jobs", json={"url": "http://metadata.internal/latest"})
    assert response.status_code == 400
    for url in ("file:///etc/passwd", "http://127.0.0.1:8000/health"):
        assert env["client"].post("/api/jobs", json={"url": url}).status_code == 400
    assert env["quota"].remaining() == 3


def test_legacy_summarize_refuses_internal_urls(env, monkeypatch):
    monkeypatch.setattr(url_guard, "_resolve", lambda host: ["10.0.0.1"])
    client = TestClient(create_app(auth_settings=AuthSettings(access_code="c", session_secret="s", api_token="tok"), static_dir=None))
    headers = {"Authorization": "Bearer tok"}
    response = client.post("/summarize", json={"source": "http://intranet/v", "type": "Video URL"}, headers=headers)
    assert response.status_code == 400
    response = client.post("/summarize", json={"source": "https://ok.example/v", "type": "Video URL", "base_url": "http://10.0.0.1/v1", "model": "m"}, headers=headers)
    assert response.status_code == 400


def test_unknown_style_or_language_refused(env):
    client = env["client"]
    assert client.post("/api/jobs", json={"url": "https://example.com/v", "style": "Hack"}).status_code == 400
    assert client.post("/api/jobs", json={"url": "https://example.com/v", "language": "xx"}).status_code == 400


# ── Uploads ──────────────────────────────────────────────────────────────────

def _temp_uploads():
    import tempfile

    return set(Path(tempfile.gettempdir()).glob("sv-upload-*"))


def test_upload_job_cleans_temp_file_on_success(env):
    before = _temp_uploads()
    client = env["client"]
    response = client.post("/api/jobs", files={"file": ("notes.txt", b"bonjour", "text/plain")}, data={"style": "Summarization"})
    assert response.status_code == 202
    snap = wait_job(client, response.json()["id"])
    assert snap["status"] == "done"
    assert env["sources"] and not os.path.exists(env["sources"][-1])
    assert _temp_uploads() == before


def test_upload_job_cleans_temp_file_on_error(env):
    before = _temp_uploads()
    with patch("summarizer.core.main", side_effect=RuntimeError("boom")):
        client = env["client"]
        job_id = client.post("/api/jobs", files={"file": ("clip.mp4", b"\x00" * 10, "video/mp4")}).json()["id"]
        snap = wait_job(client, job_id)
    assert snap["status"] == "error" and "boom" in snap["error"]
    assert _temp_uploads() == before


def test_upload_extension_refused(env):
    response = env["client"].post("/api/jobs", files={"file": ("evil.exe", b"MZ", "application/octet-stream")})
    assert response.status_code == 400
    response = env["client"].post("/api/jobs", files={"file": ("page.html", b"<b>", "text/html")})
    assert response.status_code == 400


def test_upload_too_large_is_413(env, monkeypatch):
    monkeypatch.setenv("SUMMARIZER_MAX_UPLOAD_MB", "1")
    before = _temp_uploads()
    big = b"\x00" * (3 * 1024 * 1024)
    response = env["client"].post("/api/jobs", files={"file": ("clip.mp4", big, "video/mp4")})
    assert response.status_code == 413
    assert _temp_uploads() == before
    assert env["quota"].remaining() == 3


def test_legacy_upload_too_large_is_413(env, monkeypatch):
    monkeypatch.setenv("SUMMARIZER_MAX_UPLOAD_MB", "1")
    client = TestClient(create_app(auth_settings=AuthSettings(access_code="c", session_secret="s", api_token="tok"), static_dir=None))
    big = b"\x00" * (3 * 1024 * 1024)
    response = client.post("/summarize/upload", files={"file": ("clip.mp4", big, "video/mp4")}, headers={"Authorization": "Bearer tok"})
    assert response.status_code == 413


# ── Quota and duration ──────────────────────────────────────────────────────

def test_quota_429_after_limit(env):
    client = env["client"]
    for _ in range(3):
        job_id = client.post("/api/jobs", json={"url": "https://example.com/v"}).json()["id"]
        assert wait_job(client, job_id)["status"] == "done"
    response = client.post("/api/jobs", json={"url": "https://example.com/v"})
    assert response.status_code == 429
    assert response.json()["code"] == "daily_limit"
    assert "Limite du jour atteinte" in response.json()["detail"]


def test_quota_applies_to_legacy_routes_with_bearer(env):
    env["quota"].consume(); env["quota"].consume(); env["quota"].consume()
    client = TestClient(create_app(auth_settings=AuthSettings(access_code="c", session_secret="s", api_token="tok"), static_dir=None))
    headers = {"Authorization": "Bearer tok"}
    payload = {"source": "https://example.com/v", "type": "Video URL"}
    assert client.post("/summarize", json=payload, headers=headers).status_code == 429
    assert client.post("/summarize/batch", json={"sources": ["https://example.com/v"]}, headers=headers).status_code == 429
    response = client.post("/summarize/upload", files={"file": ("a.txt", b"x", "text/plain")}, headers=headers)
    assert response.status_code == 429


def test_legacy_summarize_consumes_quota(env):
    client = TestClient(create_app(auth_settings=AuthSettings(access_code="c", session_secret="s", api_token="tok"), static_dir=None))
    payload = {"source": "https://example.com/v", "type": "Video URL"}
    with patch("summarizer.server.main", return_value="ok"):
        assert client.post("/summarize", json=payload, headers={"Authorization": "Bearer tok"}).status_code == 200
    assert env["quota"].remaining() == 2


def test_too_long_video_refused_without_consuming_quota(env):
    env["durations"]["url"] = (91 * 60.0, "Long")
    client = env["client"]
    job_id = client.post("/api/jobs", json={"url": "https://example.com/long"}).json()["id"]
    snap = wait_job(client, job_id)
    assert snap["status"] == "error"
    assert snap["error_code"] == "too_long"
    assert "trop longue" in snap["error"]
    assert env["quota"].remaining() == 3
    assert env["sources"] == []  # engine never called


def test_too_long_legacy_refused_without_consuming_quota(env):
    env["durations"]["url"] = (200 * 60.0, None)
    client = TestClient(create_app(auth_settings=AuthSettings(access_code="c", session_secret="s", api_token="tok"), static_dir=None))
    payload = {"source": "https://example.com/v", "type": "Video URL"}
    with patch("summarizer.server.main", return_value="ok") as main:
        response = client.post("/summarize", json=payload, headers={"Authorization": "Bearer tok"})
    assert response.status_code == 400
    assert main.call_count == 0
    assert env["quota"].remaining() == 3


def test_unknown_duration_is_allowed(env):
    env["durations"]["url"] = (None, None)
    job_id = env["client"].post("/api/jobs", json={"url": "https://example.com/v"}).json()["id"]
    snap = wait_job(env["client"], job_id)
    assert snap["status"] == "done"
    assert any(e["status"] == "WARNING" for e in snap["logs"])


def test_quota_resets_on_new_day(tmp_path):
    day = [date(2026, 12, 1)]
    q = DailyQuota(tmp_path / "q.json", limit=2, today=lambda: day[0])
    q.consume(); q.consume()
    with pytest.raises(QuotaExceeded):
        q.consume()
    day[0] = date(2026, 12, 2)
    assert q.remaining() == 2
    q.consume()
    assert json.loads((tmp_path / "q.json").read_text()) == {"date": "2026-12-02", "count": 1}


def test_quota_survives_restart(tmp_path):
    q1 = DailyQuota(tmp_path / "q.json", limit=5)
    q1.consume(); q1.consume()
    q2 = DailyQuota(tmp_path / "q.json", limit=5)  # new process
    assert q2.remaining() == 3


def test_quota_unlimited_and_corrupt_file(tmp_path):
    (tmp_path / "q.json").write_text("{not json")
    q = DailyQuota(tmp_path / "q.json", limit=1)
    assert q.remaining() == 1
    assert DailyQuota(tmp_path / "x.json", limit=0).remaining() is None


def test_quota_is_thread_safe(tmp_path):
    import threading

    q = DailyQuota(tmp_path / "q.json", limit=10)
    ok = []

    def take():
        try:
            q.consume()
            ok.append(1)
        except QuotaExceeded:
            pass

    threads = [threading.Thread(target=take) for _ in range(40)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(ok) == 10
    assert q.remaining() == 0


def test_env_limits(monkeypatch):
    monkeypatch.setenv("SUMMARIZER_DAILY_LIMIT", "7")
    monkeypatch.setenv("SUMMARIZER_MAX_DURATION_MIN", "30")
    assert quota.daily_limit() == 7 and quota.max_duration_min() == 30
    monkeypatch.delenv("SUMMARIZER_DAILY_LIMIT")
    monkeypatch.delenv("SUMMARIZER_MAX_DURATION_MIN")
    assert quota.daily_limit() == 20 and quota.max_duration_min() == 90


# ── Concurrency and history safety ──────────────────────────────────────────

def test_job_manager_limits_concurrency():
    manager = jobs_mod.JobManager(max_concurrent=2)
    running = []
    peak = []
    gate = __import__("threading").Event()

    def runner(job):
        running.append(1)
        peak.append(len(running))
        gate.wait(2)
        running.pop()
        return {}

    created = [manager.submit(jobs_mod.Job("s", "x"), runner) for _ in range(4)]
    time.sleep(0.2)
    assert sorted(j.status for j in created).count("queued") == 2
    gate.set()
    for j in created:
        deadline = time.time() + 3
        while not j.finished and time.time() < deadline:
            time.sleep(0.01)
    assert max(peak) == 2


def test_history_rejects_path_traversal(tmp_path):
    store = HistoryStore(tmp_path / "h")
    store.save("https://x/y", "T", "body")
    (tmp_path / "secret.md").write_text("# Summary for: s\n\nGenerated on: 2026-01-01 00:00:00\n\nsecret")
    for bad in ("../secret", "..", ".quota", "a/b", "%2e%2e"):
        assert store.get(bad) is None


def _bearer_client():
    app = create_app(auth_settings=AuthSettings(access_code="c", session_secret="s", api_token="tok"), static_dir=None)
    return TestClient(app), {"Authorization": "Bearer tok"}


@pytest.mark.parametrize("source_type", ["TXT", "Local File"])
def test_json_routes_refuse_server_file_paths(env, source_type):
    client, headers = _bearer_client()
    with patch("summarizer.server.main") as main:
        response = client.post("/summarize", json={"source": "/app/.env", "type": source_type}, headers=headers)
        assert response.status_code == 400
        assert "/summarize/upload" in response.json()["detail"]
        response = client.post("/summarize/batch", json={"sources": ["/app/.env"], "type": source_type}, headers=headers)
        assert response.status_code == 400
    main.assert_not_called()
    assert env["quota"].remaining() == 3


@pytest.mark.parametrize("field, value", [
    ("base_url", "https://evil.example/openrouter.ai/v1"),
    ("api_key", "sk-attacker"),
    ("cobalt_url", "https://evil.example"),
])
def test_routes_refuse_client_endpoint_and_key_overrides(env, field, value):
    client, headers = _bearer_client()
    with patch("summarizer.server.main") as main:
        payload = {"source": "https://example.com/v", "type": "Video URL", field: value}
        response = client.post("/summarize", json=payload, headers=headers)
        assert response.status_code == 400
        assert field in response.json()["detail"]
        batch = {"sources": ["https://example.com/v"], "type": "Video URL", field: value}
        assert client.post("/summarize/batch", json=batch, headers=headers).status_code == 400
        upload = client.post("/summarize/upload", files={"file": ("a.txt", b"x", "text/plain")}, data={field: value}, headers=headers)
        assert upload.status_code == 400
    main.assert_not_called()
    assert env["quota"].remaining() == 3

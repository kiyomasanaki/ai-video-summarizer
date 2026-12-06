"""Shared fixtures.

The web server is locked down by default (access code, URL guard, daily
quota, duration probe). Legacy endpoint tests predate those protections, so by
default they run with authentication disabled, a URL guard that resolves every
host to a public address (no network), an unlimited quota and no duration
probe. Tests of the protections opt out with ``@pytest.mark.real_guards``.
"""

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "real_guards: keep auth, URL guard, quota and probes real")


@pytest.fixture(autouse=True)
def _relaxed_server_guards(request, monkeypatch, tmp_path):
    if request.node.get_closest_marker("real_guards"):
        yield
        return
    monkeypatch.setenv("SUMMARIZER_AUTH_DISABLED", "true")
    monkeypatch.setenv("SUMMARIZER_DAILY_LIMIT", "0")
    try:
        from summarizer import quota, url_guard
        from summarizer.web_auth import AuthSettings
    except ImportError:
        yield
        return
    monkeypatch.setattr(url_guard, "_resolve", lambda host: ["93.184.216.34"])
    monkeypatch.setattr(quota, "probe_url_info", lambda url: (None, None))
    monkeypatch.setattr(quota, "probe_file_duration", lambda path: None)
    quota.set_quota(quota.DailyQuota(tmp_path / "quota.json"))
    try:
        import summarizer.server as server

        # The module level app was built at import time: open it for legacy tests.
        server.app.state.auth_settings.disabled = True
    except ImportError:
        pass
    yield
    quota.set_quota(None)

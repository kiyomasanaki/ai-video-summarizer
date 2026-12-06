import pytest

from summarizer import url_guard
from summarizer.url_guard import UnsafeURLError, check_public_url

pytestmark = pytest.mark.real_guards


@pytest.fixture
def resolve_to(monkeypatch):
    def _set(*addresses):
        monkeypatch.setattr(url_guard, "_resolve", lambda host: list(addresses))
    return _set


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.5", "172.16.3.4", "192.168.1.10", "169.254.169.254", "0.0.0.0",
     "::1", "fc00::1", "fe80::1", "::ffff:127.0.0.1", "100.64.0.1"],
)
def test_internal_addresses_are_refused(resolve_to, address):
    resolve_to(address)
    with pytest.raises(UnsafeURLError):
        check_public_url("https://example.com/video")


def test_one_internal_address_among_public_ones_is_refused(resolve_to):
    resolve_to("93.184.216.34", "10.1.2.3")
    with pytest.raises(UnsafeURLError):
        check_public_url("https://example.com/video")


def test_public_address_is_accepted(resolve_to):
    resolve_to("93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946")
    assert check_public_url(" https://example.com/v ") == "https://example.com/v"


@pytest.mark.parametrize("url", ["http://localhost/", "http://127.0.0.1:8000/health", "http://[::1]/", "http://169.254.169.254/latest/meta-data"])
def test_literal_internal_hosts_are_refused_without_mock(url):
    with pytest.raises(UnsafeURLError):
        check_public_url(url)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/x", "gopher://x", "javascript:alert(1)", "", "https://"])
def test_bad_schemes_and_hosts_are_refused(url):
    with pytest.raises(UnsafeURLError):
        check_public_url(url)


def test_resolution_failure_is_refused(monkeypatch):
    import socket

    def boom(host):
        raise socket.gaierror("nope")

    monkeypatch.setattr(url_guard, "_resolve", boom)
    with pytest.raises(UnsafeURLError):
        check_public_url("https://does-not-exist.invalid/")

"""Tests for the agent skill client .agents/skills/video-summarizer/scripts/remote_summarize.py."""

import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / ".agents/skills/video-summarizer/scripts/remote_summarize.py"
_spec = importlib.util.spec_from_file_location("remote_summarize", SCRIPT)
rs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rs)

TOKEN = "tok-SECRET-123456"


@pytest.fixture
def server():
    """Local HTTP server answering with a configurable status, headers and body."""
    state = {"status": 200, "headers": {}, "body": b"{}", "requests": 0}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["requests"] += 1
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.send_response(state["status"])
            for key, value in state["headers"].items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(state["body"])))
            self.end_headers()
            self.wfile.write(state["body"])

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    state["url"] = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield state
    httpd.shutdown()
    httpd.server_close()


def _env(url):
    return {"SUMMARIZER_API_URL": url, "SUMMARIZER_API_TOKEN": TOKEN}


@pytest.mark.parametrize("url", ["http://127.0.0.1:8000", "http://localhost:8000", "https://summarizevideoai.com"])
def test_allowed_base_urls(url):
    assert rs.validate_base_url(url) == url


def test_plain_http_to_remote_host_is_refused(capsys):
    code = rs.main(["--source", "https://youtube.com/watch?v=x"], env=_env("http://exemple.com"))
    assert code == 2
    assert "https://" in capsys.readouterr().err


def test_token_is_masked_in_errors(server, capsys):
    server["status"] = 401
    server["body"] = json.dumps({"detail": f"Authentification requise. ({TOKEN})"}).encode()
    code = rs.main(["--source", "https://youtube.com/watch?v=x"], env=_env(server["url"]))
    err = capsys.readouterr().err
    assert code == 1
    assert "401" in err and "Authentification requise" in err
    assert TOKEN not in err


def test_redirect_is_not_followed(server, capsys):
    server["status"] = 301
    server["headers"] = {"Location": "https://ailleurs.example/summarize"}
    code = rs.main(["--source", "https://youtube.com/watch?v=x"], env=_env(server["url"]))
    err = capsys.readouterr().err
    assert code == 2
    assert "https://ailleurs.example/summarize" in err
    assert server["requests"] == 1


def test_success_writes_the_summary(server, tmp_path, capsys):
    server["body"] = json.dumps({"success": True, "summary": "# Summary for: x\n\nok"}).encode()
    out = tmp_path / "s.md"
    code = rs.main(["--source", "https://youtube.com/watch?v=x", "--out", str(out)], env=_env(server["url"]))
    assert code == 0
    assert out.read_text(encoding="utf-8").endswith("ok")
    assert str(out) in capsys.readouterr().out


def test_describe_error_string():
    assert rs.describe_error(401, b'{"detail": "Authentification requise."}') == "Authentification requise."


def test_describe_error_object_with_code():
    body = json.dumps({"detail": {"detail": "Limite du jour atteinte.", "code": "daily_limit"}})
    assert rs.describe_error(429, body) == "[daily_limit] Limite du jour atteinte."


def test_describe_error_pydantic_list():
    body = json.dumps({"detail": [{"loc": ["body", "speed"], "msg": "Input should be greater than 0", "type": "x"}]})
    assert rs.describe_error(422, body) == "speed: Input should be greater than 0"


def test_describe_error_raw_text():
    assert rs.describe_error(413, b"Request Entity Too Large") == "Request Entity Too Large"

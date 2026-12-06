#!/usr/bin/env python3
"""Summarize a video on an AI Video Summarizer server.

Reads SUMMARIZER_API_URL and SUMMARIZER_API_TOKEN from the environment.
Writes each summary to a file and prints its path.

Exit codes: 0 success, 1 API or summary failure, 2 setup problem
(missing variable, plain http to a remote host, redirect).
Standard library only. The token is never printed.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_TIMEOUT = 1200  # 20 minutes: a summary runs synchronously on the server
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MAX_RAW_BODY = 500


class SetupError(Exception):
    """Configuration problem the user must fix (exit code 2)."""


class RedirectRefused(Exception):
    def __init__(self, location: str):
        super().__init__(location)
        self.location = location


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse every 3xx so the token never follows a redirect."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        raise RedirectRefused(headers.get("Location") or newurl)


def build_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_NoRedirect)


def mask(text: str, token: Optional[str]) -> str:
    if token:
        text = text.replace(token, "***")
    return text


def validate_base_url(raw: str) -> str:
    url = (raw or "").strip().rstrip("/")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise SetupError(f"SUMMARIZER_API_URL invalide : {url or '(vide)'}. Exemple : https://summarizevideoai.com")
    if parsed.scheme == "http" and parsed.hostname not in LOCAL_HOSTS:
        raise SetupError(
            "SUMMARIZER_API_URL utilise http:// vers un serveur distant : le jeton passerait en clair. "
            "Utilise l'adresse en https:// (http:// est accepté seulement pour 127.0.0.1 et localhost)."
        )
    return url


def load_settings(env: Dict[str, str]) -> Tuple[str, str]:
    missing = [name for name in ("SUMMARIZER_API_URL", "SUMMARIZER_API_TOKEN") if not env.get(name, "").strip()]
    if missing:
        raise SetupError("Variable manquante : " + ", ".join(missing) + ".")
    return validate_base_url(env["SUMMARIZER_API_URL"]), env["SUMMARIZER_API_TOKEN"].strip()


def describe_error(status: int, body: Any) -> str:
    """Turn any error body into one readable line, prefixed with [code] when the server gives one."""
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="replace")
    data: Any
    try:
        data = json.loads(body) if isinstance(body, str) else body
    except (TypeError, ValueError):
        data = None
    if data is None:
        text = (body or "").strip() if isinstance(body, str) else ""
        return text[:MAX_RAW_BODY] or f"Erreur HTTP {status} sans détail."

    detail = data.get("detail", data) if isinstance(data, dict) else data
    code = None
    if isinstance(detail, dict):
        code = detail.get("code")
        message = detail.get("detail") or detail.get("message") or json.dumps(detail, ensure_ascii=False)
    elif isinstance(detail, list):
        parts = []
        for item in detail:
            if isinstance(item, dict):
                loc = ".".join(str(p) for p in item.get("loc", []) if p != "body")
                msg = item.get("msg", "")
                parts.append(f"{loc}: {msg}" if loc else str(msg))
            else:
                parts.append(str(item))
        message = "; ".join(parts) or f"Erreur HTTP {status}."
    else:
        message = str(detail)
    message = str(message).strip()
    return f"[{code}] {message}" if code else message


def _request(url: str, token: str, body: bytes, content_type: str) -> urllib.request.Request:
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", content_type)
    req.add_header("Accept", "application/json")
    req.add_unredirected_header("Authorization", f"Bearer {token}")
    return req


def json_request(url: str, token: str, payload: Dict[str, Any]) -> urllib.request.Request:
    return _request(url, token, json.dumps(payload).encode("utf-8"), "application/json")


def multipart_request(url: str, token: str, fields: Dict[str, Any], file_path: Path) -> urllib.request.Request:
    boundary = uuid.uuid4().hex
    chunks: List[bytes] = []
    for name, value in fields.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("utf-8")
        )
    mime = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks.append(
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        ).encode("utf-8")
    )
    chunks.append(file_path.read_bytes())
    chunks.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return _request(url, token, b"".join(chunks), f"multipart/form-data; boundary={boundary}")


def build_fields(args: argparse.Namespace) -> Dict[str, Any]:
    fields: Dict[str, Any] = {
        "type": args.type,
        "prompt_type": args.prompt_type,
        "output_language": args.output_language,
        "provider": args.provider,
        "speed": args.speed,
        "jev_include": args.jev_include,
        "jev_exclude": args.jev_exclude,
    }
    if args.visual:
        fields["visual"] = True
    if args.use_jev_prefiltering or args.jev_include or args.jev_exclude:
        fields["use_jev_prefiltering"] = True
    return {k: v for k, v in fields.items() if v is not None}


def _write(text: str, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def parse_args(argv: Optional[List[str]]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Summarize a video on an AI Video Summarizer server.")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", nargs="+", help="Video link(s)")
    src.add_argument("--file", type=Path, help="Local video, audio or text file to upload")
    p.add_argument("--batch", action="store_true", help="Send several --source links in one request")
    p.add_argument("--type", help="Source type, e.g. 'Video URL', 'Local File', 'TXT'")
    p.add_argument("--prompt-type", help="Summary style")
    p.add_argument("--output-language", help="French, English, ... or auto")
    p.add_argument("--provider", help="Provider name from the server config")
    p.add_argument("--speed", type=float, help="Preprocessing speed")
    p.add_argument("--visual", action="store_true", help="Visual mode")
    p.add_argument("--use-jev-prefiltering", action="store_true", help="Turn passage filtering on")
    p.add_argument("--jev-include", help="Keep passages about this subject")
    p.add_argument("--jev-exclude", help="Drop passages matching this")
    p.add_argument("--out", type=Path, help="Output file (a folder with --batch)")
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Timeout in seconds (default 1200)")
    args = p.parse_args(argv)
    if args.source and len(args.source) > 1 and not args.batch:
        p.error("several --source links need --batch")
    return args


def run(args: argparse.Namespace, env: Dict[str, str]) -> int:
    token: Optional[str] = None

    def err(message: str) -> None:
        print(mask(message, token), file=sys.stderr)

    try:
        base_url, token = load_settings(env)
        fields = build_fields(args)
        if args.file:
            if not args.file.is_file():
                raise SetupError(f"Fichier introuvable : {args.file}")
            req = multipart_request(f"{base_url}/summarize/upload", token, fields, args.file)
        elif args.batch:
            req = json_request(f"{base_url}/summarize/batch", token, {**fields, "sources": args.source})
        else:
            req = json_request(f"{base_url}/summarize", token, {**fields, "source": args.source[0]})

        with build_opener().open(req, timeout=args.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except SetupError as exc:
        err(str(exc))
        return 2
    except RedirectRefused as exc:
        err(f"Le serveur redirige vers {exc.location} : mets cette URL dans SUMMARIZER_API_URL")
        return 2
    except urllib.error.HTTPError as exc:
        body = exc.read() if exc.fp else b""
        err(f"Erreur HTTP {exc.code} : {describe_error(exc.code, body)}")
        return 1
    except urllib.error.URLError as exc:
        err(f"Serveur injoignable : {exc.reason}")
        return 1
    except TimeoutError:
        err(f"Pas de réponse après {args.timeout:.0f} s. Relance avec un --timeout plus grand si la vidéo est longue.")
        return 1
    except ValueError as exc:
        err(f"Réponse illisible du serveur : {exc}")
        return 1

    if "results" in data:
        out_dir = args.out or Path(tempfile.mkdtemp(prefix="video-summarizer-"))
        failed = 0
        for index, item in enumerate(data["results"], start=1):
            if item.get("success"):
                print(_write(item.get("summary") or "", out_dir / f"summary_{index}.md"))
            else:
                failed += 1
                err(f"{item.get('source')} : [{item.get('error_type')}] {item.get('error')}")
        return 1 if failed else 0

    if not data.get("success"):
        err(f"Échec du résumé : [{data.get('error_type')}] {data.get('error')}")
        return 1
    target = args.out or Path(tempfile.mkdtemp(prefix="video-summarizer-")) / "summary.md"
    print(_write(data.get("summary") or "", target))
    return 0


def main(argv: Optional[List[str]] = None, env: Optional[Dict[str, str]] = None) -> int:
    return run(parse_args(argv), dict(os.environ) if env is None else env)


if __name__ == "__main__":
    sys.exit(main())

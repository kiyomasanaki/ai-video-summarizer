"""Routes used by the web UI (``/api/*``) and shared request guards.

Jobs run in background threads (see ``summarizer.jobs``); progress is pushed
to the browser with Server-Sent Events.
"""

import asyncio
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, StreamingResponse

from summarizer import quota as quota_mod
from summarizer.config_file import load_config_file, merge_configs
from summarizer.history_store import HistoryStore, extract_label
from summarizer.jobs import Job, JobError, JobManager
from summarizer.url_guard import UnsafeURLError, check_public_url
from summarizer.web_auth import (
    COOKIE_MAX_AGE,
    COOKIE_NAME,
    AttemptLimiter,
    AuthSettings,
    check_access_code,
    client_ip,
    make_session_token,
)

DEFAULT_MAX_UPLOAD_MB = 300
SSE_HEARTBEAT_SECONDS = 15.0

MEDIA_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".mp3", ".wav", ".m4a", ".ogg", ".flac"}
TEXT_EXTENSIONS = {".txt", ".md", ".vtt", ".srt"}
UPLOAD_EXTENSIONS = MEDIA_EXTENSIONS | TEXT_EXTENSIONS

STYLE_LABELS: Dict[str, str] = {
    "Summarization": "Résumé classique",
    "Distill Wisdom": "L'essentiel",
    "Questions and answers": "Questions / réponses",
    "Tutorial": "Tutoriel pas à pas",
    "Research": "Recherche",
    "Fact Checker": "Vérif des faits",
    "Reflections": "Réflexions",
    "Essay Writing in Paul Graham Style": "Essai",
    "Mermaid Diagram": "Schéma",
    "Distill Wisdom with diagrams": "L'essentiel + schémas",
    "Only grammar correction with highlights": "Texte corrigé",
}

# code -> (label shown in the UI, language name given to the LLM prompt)
LANGUAGES: Dict[str, tuple] = {
    "fr": ("Français", "French"),
    "en": ("English", "English"),
    "es": ("Español", "Spanish"),
    "de": ("Deutsch", "German"),
    "it": ("Italiano", "Italian"),
    "pt": ("Português", "Portuguese"),
    "auto": ("Langue de la vidéo", "auto"),
}
DEFAULT_LANGUAGE = "fr"


# ── Shared guards (also used by the legacy /summarize routes) ───────────────

def max_upload_mb() -> int:
    raw = os.getenv("SUMMARIZER_MAX_UPLOAD_MB", "").strip()
    try:
        value = int(raw) if raw else DEFAULT_MAX_UPLOAD_MB
    except ValueError:
        value = DEFAULT_MAX_UPLOAD_MB
    return max(1, value)


def max_upload_bytes() -> int:
    return max_upload_mb() * 1024 * 1024


def upload_extension(filename: str) -> str:
    """Return the lower-case extension if allowed, else raise HTTP 400."""
    ext = Path(filename or "").suffix.lower()
    if ext not in UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(UPLOAD_EXTENSIONS))
        raise HTTPException(status_code=400, detail=f"Type de fichier non accepté. Formats acceptés : {allowed}.")
    return ext


def guard_url(url: str) -> str:
    try:
        return check_public_url(url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def check_duration_and_consume(source: str, is_url: bool, is_text: bool = False, log=None) -> Optional[str]:
    """Enforce the max duration, then take one unit of daily quota.

    Runs in a worker thread. Returns the media title when known. A media that
    is too long is refused BEFORE the quota is touched.
    """
    title = None
    duration = None
    if not is_text:
        if is_url:
            duration, title = quota_mod.probe_url_info(source)
        else:
            duration = quota_mod.probe_file_duration(source)
        if duration is None and log:
            log("Durée de la vidéo inconnue, on continue.", "WARNING")
        quota_mod.check_duration(duration)
    quota_mod.get_quota().consume()
    return title


class BodySizeLimitMiddleware:
    """Refuse request bodies above the upload limit on upload routes (HTTP 413).

    Checks Content-Length up front, then counts streamed bytes so that a
    chunked upload is cut as soon as it goes over.
    """

    MARGIN = 1024 * 1024  # multipart framing and form fields

    def __init__(self, app, paths: List[str]):
        self.app = app
        self.paths = set(paths)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST" or scope.get("path") not in self.paths:
            await self.app(scope, receive, send)
            return
        limit = max_upload_bytes() + self.MARGIN
        for key, value in scope.get("headers", []):
            if key == b"content-length":
                try:
                    if int(value) > limit:
                        await _too_large(send)
                        return
                except ValueError:
                    pass
        state = {"read": 0, "exceeded": False, "started": False}

        async def limited_receive():
            message = await receive()
            if message["type"] == "http.request":
                state["read"] += len(message.get("body", b""))
                if state["read"] > limit:
                    state["exceeded"] = True
                    raise _BodyTooLarge()
            return message

        async def guarded_send(message):
            if state["exceeded"]:
                return  # drop whatever the app tries to answer
            if message["type"] == "http.response.start":
                state["started"] = True
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except _BodyTooLarge:
            pass
        except Exception:
            if not state["exceeded"]:
                raise
        if state["exceeded"] and not state["started"]:
            await _too_large(send)


class _BodyTooLarge(Exception):
    pass


async def _too_large(send):
    body = json.dumps({"detail": f"Fichier trop lourd (maximum {max_upload_mb()} Mo)."}).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": 413,
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
    })
    await send({"type": "http.response.body", "body": body})


# ── Job runner ───────────────────────────────────────────────────────────────

def _build_job_config(source: str, source_type: str, style: str, language: str) -> Dict[str, Any]:
    from summarizer.api_utils import build_runtime_config
    from summarizer.exceptions import ConfigurationError

    file_config = load_config_file()
    overrides = {"prompt_type": style, "output_language": LANGUAGES[language][1]}
    merged = merge_configs(file_config, overrides)
    merged.update(overrides)
    if not merged.get("base_url") or not merged.get("model"):
        raise ConfigurationError("Le serveur n'a pas de fournisseur d'IA configuré.")
    return build_runtime_config(
        merged=merged,
        source=source,
        type_of_source=source_type,
        force_download=source_type == "Local File",
    )


def _make_runner(source: str, source_type: str, display_source: str, style: str, language: str, history: HistoryStore):
    is_url = source_type not in ("Local File", "TXT")
    is_text = source_type == "TXT"

    def runner(job: Job) -> Dict[str, Any]:
        from summarizer import core
        from summarizer.progress import clear_progress_callback, set_progress_callback
        from summarizer.transcript_cache import get_cached_transcript

        job.add_log("Vérification de la vidéo…", "PROCESSING")
        try:
            media_title = check_duration_and_consume(source, is_url=is_url, is_text=is_text, log=job.add_log)
        except quota_mod.MediaTooLong as exc:
            raise JobError(str(exc), code="too_long")
        except quota_mod.QuotaExceeded as exc:
            raise JobError(str(exc), code="daily_limit")

        config = _build_job_config(source, source_type, style, language)
        set_progress_callback(job.add_log)
        try:
            summary = core.main(config)
        finally:
            clear_progress_callback()

        transcript = None
        try:
            transcript, _, _ = get_cached_transcript(config)
        except Exception:
            transcript = None

        title = media_title or extract_label(summary, display_source) or display_source
        history_id = None
        try:
            history_id = history.save(display_source, title, summary)
        except OSError as exc:
            job.add_log(f"Historique non enregistré : {exc}", "WARNING")
        job.add_log("Résumé prêt", "SUCCESS")
        return {"summary": summary, "transcript": transcript, "title": title, "history_id": history_id}

    return runner


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ── Router ───────────────────────────────────────────────────────────────────

def build_router(settings: AuthSettings, jobs: JobManager, history: HistoryStore, limiter: Optional[AttemptLimiter] = None) -> APIRouter:
    router = APIRouter(prefix="/api")
    limiter = limiter or AttemptLimiter()

    @router.post("/auth")
    async def auth(request: Request):
        ip = client_ip(request.client.host if request.client else None, request.headers.get("x-forwarded-for"), settings.trusted_proxies)
        retry_after = limiter.hit(ip)
        if retry_after is not None:
            return JSONResponse(
                {"detail": f"Trop d'essais, réessaie dans {retry_after} s.", "retry_after": retry_after},
                status_code=429,
                headers={"Retry-After": str(retry_after)},
            )
        try:
            body = await request.json()
        except Exception:
            body = {}
        code = body.get("code") if isinstance(body, dict) else None
        if settings.disabled:
            return {"ok": True}
        if not isinstance(code, str) or not check_access_code(settings, code):
            return JSONResponse({"detail": "Code incorrect."}, status_code=401)
        response = JSONResponse({"ok": True})
        response.set_cookie(
            COOKIE_NAME,
            make_session_token(settings),
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            secure=True,
            samesite="lax",
            path="/",
        )
        return response

    @router.post("/logout")
    async def logout():
        response = JSONResponse({"ok": True})
        response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=True, samesite="lax")
        return response

    @router.get("/options")
    async def options():
        from summarizer.prompts import get_available_prompts

        prompts = get_available_prompts()
        ordered = [p for p in STYLE_LABELS if p in prompts] + [p for p in prompts if p not in STYLE_LABELS]
        styles = [{"id": p, "label": STYLE_LABELS.get(p, p)} for p in ordered]
        try:
            default_style = load_config_file().get("defaults", {}).get("prompt_type") or "Summarization"
        except Exception:
            default_style = "Summarization"
        if default_style not in prompts and prompts:
            default_style = "Summarization" if "Summarization" in prompts else prompts[0]
        q = quota_mod.get_quota()
        return {
            "styles": styles,
            "default_style": default_style,
            "languages": [{"code": c, "label": v[0]} for c, v in LANGUAGES.items()],
            "default_language": DEFAULT_LANGUAGE,
            "max_upload_mb": max_upload_mb(),
            "upload_extensions": sorted(UPLOAD_EXTENSIONS),
            "daily_limit": q.limit,
            "quota_remaining": await run_in_threadpool(q.remaining),
            "max_duration_min": quota_mod.max_duration_min(),
        }

    def _validate_choice(style: Optional[str], language: Optional[str]):
        from summarizer.prompts import get_available_prompts

        style = style or "Summarization"
        if style not in get_available_prompts():
            raise HTTPException(status_code=400, detail="Style de résumé inconnu.")
        language = language or DEFAULT_LANGUAGE
        if language not in LANGUAGES:
            raise HTTPException(status_code=400, detail="Langue inconnue.")
        return style, language

    def _quota_response():
        return JSONResponse({"detail": "Limite du jour atteinte, réessaie demain.", "code": "daily_limit"}, status_code=429)

    @router.post("/jobs", status_code=202)
    async def create_job(request: Request):
        content_type = request.headers.get("content-type", "")
        try:
            await run_in_threadpool(quota_mod.get_quota().ensure_available)
        except quota_mod.QuotaExceeded:
            return _quota_response()

        if content_type.startswith("multipart/form-data"):
            form = await request.form()
            try:
                upload = form.get("file")
                if upload is None or not hasattr(upload, "read"):
                    raise HTTPException(status_code=400, detail="Aucun fichier reçu.")
                ext = upload_extension(upload.filename or "")
                style, language = _validate_choice(form.get("style"), form.get("language"))
                fd, tmp_path = tempfile.mkstemp(suffix=ext, prefix="sv-upload-")
                total = 0
                limit = max_upload_bytes()
                try:
                    with os.fdopen(fd, "wb") as out:
                        while True:
                            chunk = await upload.read(1024 * 1024)
                            if not chunk:
                                break
                            total += len(chunk)
                            if total > limit:
                                raise HTTPException(status_code=413, detail=f"Fichier trop lourd (maximum {max_upload_mb()} Mo).")
                            out.write(chunk)
                except BaseException:
                    _unlink(tmp_path)
                    raise
            finally:
                await form.close()
            filename = Path(upload.filename or "fichier").name
            source_type = "TXT" if ext in TEXT_EXTENSIONS else "Local File"
            job = Job(source_label=filename, style=style)
            runner = _make_runner(tmp_path, source_type, filename, style, language, history)
            jobs.submit(job, runner, cleanup=lambda: _unlink(tmp_path))
            return JSONResponse({"id": job.id, "status": job.status}, status_code=202)

        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Requête invalide.")
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Requête invalide.")
        url = body.get("url")
        if not isinstance(url, str):
            raise HTTPException(status_code=400, detail="Lien manquant.")
        url = await run_in_threadpool(guard_url, url)
        style, language = _validate_choice(body.get("style"), body.get("language"))
        from summarizer.downloaders import is_youtube_url

        source_type = "YouTube Video" if is_youtube_url(url) else "Video URL"
        job = Job(source_label=url, style=style)
        jobs.submit(job, _make_runner(url, source_type, url, style, language, history))
        return JSONResponse({"id": job.id, "status": job.status}, status_code=202)

    def _job_or_404(job_id: str) -> Job:
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Ce résumé n'existe plus (le serveur a peut-être redémarré).")
        return job

    @router.get("/jobs/{job_id}")
    async def get_job(job_id: str):
        return _job_or_404(job_id).snapshot()

    @router.get("/jobs/{job_id}/events")
    async def job_events(job_id: str, request: Request, since: int = 0):
        job = _job_or_404(job_id)
        since = max(0, since)

        async def stream():
            sent = since
            last_status = None
            while True:
                snap = job.snapshot()
                for entry in snap["logs"][sent:]:
                    yield _sse("log", entry)
                sent = max(sent, len(snap["logs"]))
                if snap["status"] != last_status:
                    last_status = snap["status"]
                    yield _sse("status", {"status": last_status})
                if snap["status"] == "done":
                    yield _sse("done", snap["result"])
                    return
                if snap["status"] == "error":
                    yield _sse("error", {"error": snap["error"], "code": snap["error_code"]})
                    return
                if await request.is_disconnected():
                    return
                before = time.monotonic()
                await run_in_threadpool(job.wait_for_change, sent, last_status, SSE_HEARTBEAT_SECONDS)
                if time.monotonic() - before >= SSE_HEARTBEAT_SECONDS - 0.05:
                    yield ": ping\n\n"
                await asyncio.sleep(0)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
        )

    @router.get("/history")
    async def history_list():
        return await run_in_threadpool(history.list)

    @router.get("/history/{entry_id}")
    async def history_get(entry_id: str):
        entry = await run_in_threadpool(history.get, entry_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Résumé introuvable.")
        return entry

    return router


def _unlink(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass

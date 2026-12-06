"""FastAPI HTTP server for the summarizer package.

Exposes all CLI functionality via a REST API. Auto-generated docs at /docs.
"""

import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
try:
    from pydantic import BaseModel, Field, model_validator

    def _before_model_validator(func):
        return model_validator(mode="before")(classmethod(func))

except ImportError:
    from pydantic import BaseModel, Field, root_validator

    def _before_model_validator(func):
        return root_validator(pre=True)(func)

from summarizer.config_file import load_config_file, merge_configs, find_config_file
from summarizer.core import main
from summarizer.exceptions import SummarizerError, ConfigurationError
from summarizer.prompts import get_available_prompts
from summarizer.api_utils import (
    build_runtime_config,
    format_output,
    SOURCE_TYPES,
    OUTPUT_FORMATS,
    TRANSCRIPTION_METHODS,
    WHISPER_MODELS,
    redact_config_response,
)
from summarizer import quota as quota_mod
from summarizer.history_store import HistoryStore
from summarizer.jobs import JobManager
from summarizer.web_api import (
    BodySizeLimitMiddleware,
    build_router,
    check_duration_and_consume,
    guard_url,
    max_upload_bytes,
    max_upload_mb,
    upload_extension,
    TEXT_EXTENSIONS as WEB_TEXT_EXTENSIONS,
)
from summarizer.web_auth import AuthMiddleware, AuthSettings

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Pydantic models
# ──────────────────────────────────────────────────────────────────────────────

SourceType = Literal[tuple(SOURCE_TYPES)]  # type: ignore[misc]
OutputFormat = Literal[tuple(OUTPUT_FORMATS)]  # type: ignore[misc]
TranscriptionMethod = Literal[tuple(TRANSCRIPTION_METHODS)]  # type: ignore[misc]
WhisperModel = Literal[tuple(WHISPER_MODELS)]  # type: ignore[misc]


def _reject_legacy_audio_speed_field(data: Any) -> Any:
    if isinstance(data, dict) and "audio_speed" in data:
        raise ValueError("audio_speed is no longer supported; use speed instead")
    return data


class JevOptions(BaseModel):
    use_jev_prefiltering: Optional[bool] = None
    jev_provider: Optional[str] = None
    jev_include: Optional[str] = Field(None, max_length=2000)
    jev_exclude: Optional[str] = Field(None, max_length=2000)


class SummarizeRequest(JevOptions):
    source: str = Field(..., description="Video URL or file path")
    type: SourceType = Field("YouTube Video", description="Source type")
    provider: Optional[str] = Field(None, description="Provider name from config")
    prompt_type: Optional[str] = Field(None, description="Summary style")
    chunk_size: Optional[int] = Field(
        None, ge=100, le=500_000, description="Characters per chunk"
    )
    parallel_calls: Optional[int] = Field(
        None, ge=1, le=200, description="Concurrent API requests"
    )
    max_tokens: Optional[int] = Field(
        None, ge=1, le=1_000_000, description="Max output tokens per chunk"
    )
    language: Optional[str] = Field(None, description="Caption/transcription language")
    output_language: Optional[str] = Field(None, description="Summary output language")
    force_download: bool = Field(False, description="Skip captions, download audio")
    transcription: Optional[TranscriptionMethod] = Field(
        None, description="Cloud Whisper or Local Whisper"
    )
    whisper_model: Optional[WhisperModel] = Field(None, description="Whisper model size")
    speed: Optional[float] = Field(
        None, gt=0.0, le=10.0, description="Playback speed for audio preprocessing or visual-mode video"
    )
    output_format: OutputFormat = Field("markdown", description="markdown, json, or html")
    visual: bool = Field(False, description="Send video directly to vision model")
    use_proxy: Optional[bool] = Field(None, description="Route through the configured HTTP proxy")
    api_key: Optional[str] = Field(None, description="Override API key")
    base_url: Optional[str] = Field(None, description="Override API base URL")
    model: Optional[str] = Field(None, description="Override model name")
    cobalt_url: Optional[str] = Field(None, description="Cobalt base URL")
    verbose: bool = Field(False, description="Verbose progress output")

    @_before_model_validator
    def _reject_legacy_audio_speed(cls, data: Any) -> Any:
        return _reject_legacy_audio_speed_field(data)


class SummarizeResponse(BaseModel):
    success: bool
    source: str
    summary: str
    format: str
    model: Optional[str] = None
    prompt_type: Optional[str] = None
    processing_time_seconds: float
    error: Optional[str] = None
    error_type: Optional[str] = None


class BatchRequest(JevOptions):
    sources: List[str] = Field(..., min_length=1, description="List of URLs or file paths")
    type: SourceType = Field("YouTube Video", description="Source type for all items")
    provider: Optional[str] = Field(None, description="Provider name from config")
    prompt_type: Optional[str] = Field(None, description="Summary style")
    chunk_size: Optional[int] = Field(
        None, ge=100, le=500_000, description="Characters per chunk"
    )
    parallel_calls: Optional[int] = Field(
        None, ge=1, le=200, description="Concurrent API requests"
    )
    max_tokens: Optional[int] = Field(
        None, ge=1, le=1_000_000, description="Max output tokens per chunk"
    )
    language: Optional[str] = Field(None, description="Caption/transcription language")
    output_language: Optional[str] = Field(None, description="Summary output language")
    force_download: bool = Field(False, description="Skip captions, download audio")
    transcription: Optional[TranscriptionMethod] = Field(
        None, description="Cloud Whisper or Local Whisper"
    )
    whisper_model: Optional[WhisperModel] = Field(None, description="Whisper model size")
    speed: Optional[float] = Field(
        None, gt=0.0, le=10.0, description="Playback speed for audio preprocessing or visual-mode video"
    )
    output_format: OutputFormat = Field("markdown", description="markdown, json, or html")
    visual: bool = Field(False, description="Send video directly to vision model")
    use_proxy: Optional[bool] = Field(None, description="Route through the configured HTTP proxy")
    api_key: Optional[str] = Field(None, description="Override API key")
    base_url: Optional[str] = Field(None, description="Override API base URL")
    model: Optional[str] = Field(None, description="Override model name")
    cobalt_url: Optional[str] = Field(None, description="Cobalt base URL")
    verbose: bool = Field(False, description="Verbose progress output")

    @_before_model_validator
    def _reject_legacy_audio_speed(cls, data: Any) -> Any:
        return _reject_legacy_audio_speed_field(data)


class BatchResult(BaseModel):
    source: str
    success: bool
    summary: Optional[str] = None
    error: Optional[str] = None
    error_type: Optional[str] = None
    processing_time_seconds: float


class BatchResponse(BaseModel):
    success_count: int
    total_count: int
    results: List[BatchResult]
    overall_processing_time_seconds: float


class ProviderInfo(BaseModel):
    name: str
    base_url: Optional[str] = None
    model: Optional[str] = None
    chunk_size: Optional[int] = None


class ConfigResponse(BaseModel):
    default_provider: Optional[str] = None
    providers: Dict[str, Any]
    defaults: Dict[str, Any]
    config_file_path: Optional[str] = None


# ──────────────────────────────────────────────────────────────────────────────
# Config helpers
# ──────────────────────────────────────────────────────────────────────────────

SNAKE_OVERRIDES = {
    "provider": "provider",
    "api_key": "api_key",
    "base_url": "base_url",
    "model": "model",
    "prompt_type": "prompt_type",
    "chunk_size": "chunk_size",
    "parallel_calls": "parallel_api_calls",
    "max_tokens": "max_output_tokens",
    "language": "language",
    "output_language": "output_language",
    "transcription": "transcription_method",
    "whisper_model": "whisper_model",
    "speed": "speed",
    "cobalt_url": "cobalt_base_url",
    "use_proxy": "use_proxy",
    "visual": "visual",
    "use_jev_prefiltering": "use_jev_prefiltering",
    "jev_provider": "jev_provider",
    "jev_include": "jev_include",
    "jev_exclude": "jev_exclude",
}


def _build_overrides(req: SummarizeRequest) -> Dict[str, Any]:
    """Build a CLI-args-style dict from a request for merge_configs."""
    overrides: Dict[str, Any] = {}
    for field, target in SNAKE_OVERRIDES.items():
        value = getattr(req, field)
        if value is not None:
            overrides[target] = value
    return overrides


def _build_runtime_config_from_request(
    req: SummarizeRequest,
    source_override: Optional[str] = None,
    type_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Build runtime config from request, using the same merge path as CLI."""
    file_config = load_config_file()
    overrides = _build_overrides(req)
    merged = merge_configs(file_config, overrides)
    # Ensure per-request overrides win even when merge_configs is mocked in tests.
    merged.update(overrides)

    # Match the guard that exists in the CLI after merging (gives actionable errors
    # for Raycast / API users when they specify a provider name).
    if not merged.get("base_url") or not merged.get("model"):
        prov = overrides.get("provider")
        if prov:
            raise ConfigurationError(
                f"Provider '{prov}' not found in config file (or the provider section is missing base_url/model). "
                f"Check your summarizer.yaml or set base_url + model directly."
            )
        raise ConfigurationError(
            "base_url and model are required. Either use a named 'provider' that exists in summarizer.yaml, "
            "or provide base_url and model explicitly."
        )

    return build_runtime_config(
        merged=merged,
        source=source_override or req.source,
        type_of_source=type_override or req.type,
        verbose=req.verbose,
        force_download=req.force_download,
    )


def _error_response(
    source: str,
    output_format: str,
    elapsed: float,
    exc: Exception,
) -> SummarizeResponse:
    """Build a structured error response."""
    return SummarizeResponse(
        success=False,
        source=source,
        summary="",
        format=output_format,
        error=str(exc),
        error_type=exc.__class__.__name__,
        processing_time_seconds=round(elapsed, 2),
    )


URL_SOURCE_EXCLUDED_TYPES = ("Local File", "TXT")


CLIENT_FORBIDDEN_OVERRIDES = ("base_url", "api_key", "cobalt_url")


def _refuse_client_overrides(**values: Optional[str]) -> None:
    """The LLM endpoint, its key and the Cobalt URL come from the server config only.

    A client-chosen base_url would receive the server's own API key, matched
    from the URL text by get_api_key.
    """
    sent = [name for name in CLIENT_FORBIDDEN_OVERRIDES if values.get(name)]
    if sent:
        raise HTTPException(
            status_code=400,
            detail=f"{', '.join(sent)} cannot be set by the client: choose a provider from the server config.",
        )


def _refuse_server_paths(source_type: str) -> None:
    """JSON routes take links only: a path would read the server's own files."""
    if source_type in URL_SOURCE_EXCLUDED_TYPES:
        raise HTTPException(status_code=400, detail="Local files must be sent through /summarize/upload.")


def _guard_request_urls(source: str, source_type: str, base_url: Optional[str], cobalt_url: Optional[str]) -> None:
    """Refuse internal addresses for anything the server will fetch."""
    if source_type not in URL_SOURCE_EXCLUDED_TYPES:
        guard_url(source)
    for extra in (base_url, cobalt_url):
        if extra:
            guard_url(extra)


def _enforce_cost_caps(source: str, source_type: str) -> None:
    """Max duration first, then one unit of the daily quota (HTTP errors)."""
    try:
        check_duration_and_consume(
            source,
            is_url=source_type not in URL_SOURCE_EXCLUDED_TYPES,
            is_text=source_type == "TXT",
        )
    except quota_mod.MediaTooLong as exc:
        raise HTTPException(status_code=400, detail={"detail": str(exc), "code": "too_long"})
    except quota_mod.QuotaExceeded as exc:
        raise HTTPException(status_code=429, detail={"detail": str(exc), "code": "daily_limit"})


def _default_output_dir() -> Path:
    try:
        configured = load_config_file().get("defaults", {}).get("output_dir")
    except Exception:
        configured = None
    return Path(configured or "summaries")


def _default_static_dir() -> Optional[Path]:
    explicit = os.getenv("SUMMARIZER_STATIC_DIR", "").strip()
    candidates = [Path(explicit)] if explicit else [Path.cwd() / "frontend" / "dist", Path(__file__).resolve().parent.parent / "frontend" / "dist"]
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    return None


# ──────────────────────────────────────────────────────────────────────────────
# FastAPI app factory
# ──────────────────────────────────────────────────────────────────────────────

def create_app(
    allow_origins: Optional[List[str]] = None,
    auth_settings: Optional[AuthSettings] = None,
    static_dir: Optional[Path] = None,
    history_dir: Optional[Path] = None,
) -> FastAPI:
    """Create the FastAPI application.

    If ``allow_origins`` is not provided, origins are read from the
    ``SUMMARIZER_CORS_ORIGINS`` environment variable. Access control settings
    come from the environment (see ``summarizer.web_auth``).

    Jobs are kept in memory: run a single uvicorn worker.
    """
    settings = auth_settings or AuthSettings.from_env()
    static_root = static_dir if static_dir is not None else _default_static_dir()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        settings.startup_check()
        yield

    application = FastAPI(
        title="Summarize API",
        description="Transcribe and summarize videos from any source using any OpenAI-compatible LLM.",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.auth_settings = settings
    jobs = JobManager()
    history = HistoryStore(history_dir or _default_output_dir())
    application.state.jobs = jobs
    application.state.history = history

    # Middleware: the last added runs first. Order of execution:
    # CORS -> Auth -> body size limit -> routes.
    application.add_middleware(BodySizeLimitMiddleware, paths=["/api/jobs", "/summarize/upload"])
    application.add_middleware(AuthMiddleware, settings=settings, static_dir=static_root)

    if allow_origins is None:
        origins_env = os.getenv("SUMMARIZER_CORS_ORIGINS", "")
        if origins_env == "*":
            allow_origins = ["*"]
        else:
            allow_origins = [o.strip() for o in origins_env.split(",") if o.strip()]

    if allow_origins:
        # Credentials cannot be used with wildcard origins.
        allow_credentials = "*" not in allow_origins
        application.add_middleware(
            CORSMiddleware,
            allow_origins=allow_origins,
            allow_credentials=allow_credentials,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    application.include_router(build_router(settings, jobs, history))

    @application.get("/health")
    async def health() -> Dict[str, str]:
        """Health check endpoint."""
        return {"status": "ok", "service": "summarize"}

    @application.get("/providers")
    async def providers() -> List[ProviderInfo]:
        """List all configured providers from summarizer.yaml."""
        file_config = load_config_file()
        providers_cfg = file_config.get("providers", {})
        result = []
        for name, cfg in providers_cfg.items():
            result.append(ProviderInfo(
                name=name,
                base_url=cfg.get("base_url"),
                model=cfg.get("model"),
                chunk_size=cfg.get("chunk_size"),
            ))
        return result

    @application.get("/prompts")
    async def prompts() -> List[str]:
        """List all available summary prompt types."""
        return get_available_prompts()

    @application.get("/config")
    async def config() -> ConfigResponse:
        """Get the active merged configuration (sensitive keys redacted)."""
        file_config = load_config_file()
        safe_config = redact_config_response(file_config)
        defaults = safe_config.get("defaults", {})
        providers_cfg = safe_config.get("providers", {})
        default_provider = safe_config.get("default_provider")
        config_path = find_config_file()
        return ConfigResponse(
            default_provider=default_provider,
            providers=providers_cfg,
            defaults=defaults,
            config_file_path=config_path.as_posix() if config_path else None,
        )

    @application.post("/summarize", response_model=SummarizeResponse)
    async def summarize(req: SummarizeRequest) -> SummarizeResponse:
        """Summarize a video from a URL."""
        _refuse_client_overrides(base_url=req.base_url, api_key=req.api_key, cobalt_url=req.cobalt_url)
        _refuse_server_paths(req.type)
        await run_in_threadpool(_guard_request_urls, req.source, req.type, req.base_url, req.cobalt_url)
        await run_in_threadpool(_enforce_cost_caps, req.source, req.type)
        start_time = time.time()

        try:
            config = _build_runtime_config_from_request(req)
            summary = await run_in_threadpool(main, config)
            formatted = format_output(
                summary,
                req.source,
                req.output_format,
                {"prompt_type": config.get("prompt_type", ""), "model": config.get("model", "")},
            )
            elapsed = time.time() - start_time

            return SummarizeResponse(
                success=True,
                source=req.source,
                summary=formatted,
                format=req.output_format,
                model=config.get("model"),
                prompt_type=config.get("prompt_type"),
                processing_time_seconds=round(elapsed, 2),
            )

        except SummarizerError as e:
            elapsed = time.time() - start_time
            return _error_response(req.source, req.output_format, elapsed, e)
        except Exception as e:
            elapsed = time.time() - start_time
            return _error_response(req.source, req.output_format, elapsed, e)

    @application.post("/summarize/upload", response_model=SummarizeResponse)
    async def summarize_upload(
        file: UploadFile = File(..., description="Video or text file to summarize"),
        type: Optional[str] = Form(None, description="Source type (auto-detected if omitted)"),
        provider: Optional[str] = Form(None),
        prompt_type: Optional[str] = Form(None),
        chunk_size: Optional[int] = Form(None),
        parallel_calls: Optional[int] = Form(None),
        max_tokens: Optional[int] = Form(None),
        language: Optional[str] = Form(None),
        output_language: Optional[str] = Form(None),
        force_download: bool = Form(False),
        transcription: Optional[str] = Form(None),
        whisper_model: Optional[str] = Form(None),
        speed: Optional[float] = Form(None),
        output_format: str = Form("markdown"),
        visual: bool = Form(False),
        use_jev_prefiltering: Optional[bool] = Form(None),
        jev_provider: Optional[str] = Form(None),
        jev_include: Optional[str] = Form(None),
        jev_exclude: Optional[str] = Form(None),
        use_proxy: Optional[bool] = Form(None),
        api_key: Optional[str] = Form(None),
        base_url: Optional[str] = Form(None),
        model: Optional[str] = Form(None),
        cobalt_url: Optional[str] = Form(None),
        verbose: bool = Form(False),
    ) -> SummarizeResponse:
        """Summarize an uploaded file.

        Accepts video files (.mp4, .mp3, .wav, .m4a, .webm) or text files
        (.txt, .md, .vtt, .srt, .csv, .log, .rst, .html, .xml, .json).
        Text files bypass audio processing entirely.
        """
        _refuse_client_overrides(base_url=base_url, api_key=api_key, cobalt_url=cobalt_url)
        start_time = time.time()
        tmp_path: Optional[str] = None

        # Determine source type from extension if not provided
        filename = Path(file.filename or "upload").name
        ext = upload_extension(filename)
        detected_type = type or ("TXT" if ext in WEB_TEXT_EXTENSIONS else "Local File")
        if detected_type not in ("TXT", "Local File"):
            raise HTTPException(status_code=400, detail="type must be 'TXT' or 'Local File' for uploads")
        await run_in_threadpool(_guard_request_urls, "", "TXT", base_url, cobalt_url)
        try:
            await run_in_threadpool(quota_mod.get_quota().ensure_available)
        except quota_mod.QuotaExceeded as exc:
            raise HTTPException(status_code=429, detail={"detail": str(exc), "code": "daily_limit"})

        try:
            # Stream upload to temp file in chunks to avoid loading large files into memory
            upload_limit = max_upload_bytes()
            suffix = ext or ".bin"
            total_read = 0
            stream_chunk_size = 1024 * 1024  # 1 MB chunks

            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, mode="wb") as tmp:
                while True:
                    chunk = await file.read(stream_chunk_size)
                    if not chunk:
                        break
                    total_read += len(chunk)
                    if total_read > upload_limit:
                        raise HTTPException(
                            status_code=413,
                            detail=f"File exceeds maximum upload size of {max_upload_mb()} MB",
                        )
                    tmp.write(chunk)
                tmp_path = tmp.name

            # Build request and config
            req = SummarizeRequest(
                source=tmp_path,
                type=detected_type,  # type: ignore[arg-type]
                provider=provider,
                prompt_type=prompt_type,
                chunk_size=chunk_size,
                parallel_calls=parallel_calls,
                max_tokens=max_tokens,
                language=language,
                output_language=output_language,
                force_download=force_download,
                transcription=transcription,  # type: ignore[arg-type]
                whisper_model=whisper_model,  # type: ignore[arg-type]
                speed=speed,
                output_format=output_format,  # type: ignore[arg-type]
                visual=visual,
                use_jev_prefiltering=use_jev_prefiltering,
                jev_provider=jev_provider,
                jev_include=jev_include,
                jev_exclude=jev_exclude,
                use_proxy=use_proxy,
                api_key=api_key,
                base_url=base_url,
                model=model,
                cobalt_url=cobalt_url,
                verbose=verbose,
            )
            await run_in_threadpool(_enforce_cost_caps, tmp_path, detected_type)
            config = _build_runtime_config_from_request(req, source_override=tmp_path, type_override=detected_type)
            summary = await run_in_threadpool(main, config)
            formatted = format_output(
                summary,
                filename,
                output_format,
                {"prompt_type": config.get("prompt_type", ""), "model": config.get("model", "")},
            )
            elapsed = time.time() - start_time

            return SummarizeResponse(
                success=True,
                source=filename,
                summary=formatted,
                format=output_format,
                model=config.get("model"),
                prompt_type=config.get("prompt_type"),
                processing_time_seconds=round(elapsed, 2),
            )

        except HTTPException:
            raise
        except SummarizerError as e:
            elapsed = time.time() - start_time
            return _error_response(filename, output_format, elapsed, e)
        except Exception as e:
            elapsed = time.time() - start_time
            return _error_response(filename, output_format, elapsed, e)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    @application.post("/summarize/batch", response_model=BatchResponse)
    async def summarize_batch(req: BatchRequest) -> BatchResponse:
        """Summarize multiple sources in one request.

        Each source is processed sequentially. Results are returned in the same
        order as the input sources list.
        """
        _refuse_client_overrides(base_url=req.base_url, api_key=req.api_key, cobalt_url=req.cobalt_url)
        _refuse_server_paths(req.type)
        for source in req.sources:
            await run_in_threadpool(_guard_request_urls, source, req.type, req.base_url, req.cobalt_url)
        try:
            await run_in_threadpool(quota_mod.get_quota().ensure_available)
        except quota_mod.QuotaExceeded as exc:
            raise HTTPException(status_code=429, detail={"detail": str(exc), "code": "daily_limit"})
        overall_start = time.time()
        results: List[BatchResult] = []

        for source in req.sources:
            item_start = time.time()
            try:
                try:
                    await run_in_threadpool(_enforce_cost_caps, source, req.type)
                except HTTPException as cap:
                    detail = cap.detail if isinstance(cap.detail, dict) else {"detail": str(cap.detail)}
                    results.append(BatchResult(
                        source=source,
                        success=False,
                        error=detail.get("detail"),
                        error_type="QuotaExceeded" if cap.status_code == 429 else "MediaTooLong",
                        processing_time_seconds=round(time.time() - item_start, 2),
                    ))
                    continue
                single_req = SummarizeRequest(
                    source=source,
                    type=req.type,
                    provider=req.provider,
                    prompt_type=req.prompt_type,
                    chunk_size=req.chunk_size,
                    parallel_calls=req.parallel_calls,
                    max_tokens=req.max_tokens,
                    language=req.language,
                    output_language=req.output_language,
                    force_download=req.force_download,
                    transcription=req.transcription,
                    whisper_model=req.whisper_model,
                    speed=req.speed,
                    output_format=req.output_format,
                    visual=req.visual,
                    use_jev_prefiltering=req.use_jev_prefiltering,
                    jev_provider=req.jev_provider,
                    jev_include=req.jev_include,
                    jev_exclude=req.jev_exclude,
                    use_proxy=req.use_proxy,
                    api_key=req.api_key,
                    base_url=req.base_url,
                    model=req.model,
                    cobalt_url=req.cobalt_url,
                    verbose=req.verbose,
                )
                config = _build_runtime_config_from_request(single_req)
                summary = await run_in_threadpool(main, config)
                formatted = format_output(
                    summary,
                    source,
                    req.output_format,
                    {"prompt_type": config.get("prompt_type", ""), "model": config.get("model", "")},
                )
                elapsed = time.time() - item_start
                results.append(BatchResult(
                    source=source,
                    success=True,
                    summary=formatted,
                    processing_time_seconds=round(elapsed, 2),
                ))
            except SummarizerError as e:
                elapsed = time.time() - item_start
                results.append(BatchResult(
                    source=source,
                    success=False,
                    error=str(e),
                    error_type=e.__class__.__name__,
                    processing_time_seconds=round(elapsed, 2),
                ))
            except Exception as e:
                elapsed = time.time() - item_start
                results.append(BatchResult(
                    source=source,
                    success=False,
                    error=f"Unexpected error: {str(e)}",
                    error_type=e.__class__.__name__,
                    processing_time_seconds=round(elapsed, 2),
                ))

        success_count = sum(1 for r in results if r.success)
        overall_elapsed = time.time() - overall_start

        return BatchResponse(
            success_count=success_count,
            total_count=len(req.sources),
            results=results,
            overall_processing_time_seconds=round(overall_elapsed, 2),
        )

    if static_root is not None:
        assets = static_root / "assets"
        if assets.is_dir():
            application.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

        @application.get("/", include_in_schema=False)
        async def spa_index():
            return FileResponse(static_root / "index.html", headers={"Cache-Control": "no-cache"})

        @application.get("/{filename}", include_in_schema=False)
        async def spa_file(filename: str):
            candidate = (static_root / filename).resolve()
            if candidate.parent != static_root or not candidate.is_file():
                raise HTTPException(status_code=404, detail="Not Found")
            return FileResponse(candidate)

    return application


# Default app instance used by uvicorn and production imports.
app = create_app()

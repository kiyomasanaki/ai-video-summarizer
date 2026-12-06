# Server API

What `scripts/remote_summarize.py` calls. Line numbers point to the AI Video Summarizer repository.

## Contents

- Authentication
- Endpoints
- Request fields
- Responses
- Errors
- Server limits

## Authentication

Every endpoint below needs `Authorization: Bearer <SUMMARIZER_API_TOKEN>` (`summarizer/web_auth.py`). Without a valid token the server answers 401. The script sets the header with `add_unredirected_header` and follows no redirect, so the token never reaches another host.

## Endpoints

| Method | Path | Body | Use |
|---|---|---|---|
| `POST` | `/summarize` | JSON, `SummarizeRequest` (`summarizer/server.py:86-121`) | One link |
| `POST` | `/summarize/upload` | `multipart/form-data`: `file` plus the same fields as form fields (`summarizer/server.py:503-529`) | A local file |
| `POST` | `/summarize/batch` | JSON, `BatchRequest` with `sources: [...]` (`summarizer/server.py:136`) | Several links, processed one after the other |
| `GET` | `/prompts` | none | List the styles |
| `GET` | `/providers` | none | List the providers |
| `GET` | `/health` | none | Health check (no token needed) |

Upload accepts video and audio (`.mp4`, `.mp3`, `.wav`, `.m4a`, `.webm`) and text (`.txt`, `.md`, `.vtt`, `.srt`, `.csv`, `.log`, `.rst`, `.html`, `.xml`, `.json`); text skips audio processing. The type is detected from the extension when omitted.

## Request fields

| Field | Type | Notes |
|---|---|---|
| `source` | string | Required on `/summarize` |
| `sources` | list of strings | Required on `/summarize/batch` |
| `type` | string | Source type, default `YouTube Video` |
| `provider` | string | Provider name from the server config |
| `prompt_type` | string | Style name |
| `output_language` | string | `French`, `English`, ... or `auto` |
| `language` | string | Caption or transcription language |
| `force_download` | boolean | Skip captions |
| `transcription` | string | `Cloud Whisper` or `Local Whisper` |
| `whisper_model` | string | `tiny` to `large` |
| `speed` | number | Above 0, at most 10 |
| `visual` | boolean | Visual mode |
| `use_jev_prefiltering` | boolean | Filtering on |
| `jev_provider` | string | Provider for filtering |
| `jev_include`, `jev_exclude` | string | Free text, at most 2000 characters (`summarizer/server.py:82-83`) |
| `chunk_size` | integer | 100 to 500000 |
| `parallel_calls` | integer | 1 to 200 |
| `max_tokens` | integer | 1 to 1000000 |
| `output_format` | string | `markdown` (default), `json`, `html` |
| `use_proxy` | boolean | Route through the server's proxy |

The server refuses `base_url`, `api_key` and `cobalt_url` from clients: pick a `provider` from its config. `type` `Local File` and `TXT` are accepted only on `/summarize/upload`.

## Responses

`/summarize` and `/summarize/upload` return `SummarizeResponse` (`summarizer/server.py:124`):

```json
{"success": true, "source": "...", "summary": "# Summary for: ...", "format": "markdown",
 "model": "...", "prompt_type": "...", "processing_time_seconds": 42.1,
 "error": null, "error_type": null}
```

`/summarize/batch` returns `success_count`, `total_count`, `results` (one `BatchResult` per source: `source`, `success`, `summary`, `error`, `error_type`) and `overall_processing_time_seconds`.

## Errors

The `detail` field takes four shapes; the script turns each into one readable line, prefixed with `[code]` when there is one.

| Situation | Status | Body | Source |
|---|---|---|---|
| Token missing or invalid | 401 | `{"detail": "Authentification requise."}`, header `WWW-Authenticate: Bearer` | `summarizer/web_auth.py:278` |
| Server without an access code | 503 | `{"detail": "Serveur non configuré : code d'accès manquant."}` | `summarizer/web_auth.py:267` |
| Link refused (internal address, not http/https, unknown host, empty) | 400 | `{"detail": "<message>"}` | `summarizer/web_api.py:92-96`, messages `summarizer/url_guard.py:45-64` |
| Video too long | 400 | `{"detail": {"detail": "...", "code": "too_long"}}` | `summarizer/server.py:339` |
| Daily quota reached | 429 | `{"detail": {"detail": "...", "code": "daily_limit"}}` | `summarizer/server.py:341`, `:550`, `:651` |
| `base_url`, `api_key` or `cobalt_url` sent by the client | 400 | `{"detail": "<fields> cannot be set by the client: choose a provider from the server config."}` | `summarizer/server.py:301-312` |
| `type` `Local File` or `TXT` on `/summarize` or `/summarize/batch` | 400 | `{"detail": "Local files must be sent through /summarize/upload."}` | `summarizer/server.py:315-318` |
| Upload type other than `TXT` or `Local File` | 400 | `{"detail": "type must be 'TXT' or 'Local File' for uploads"}` | `summarizer/server.py:544-545` |
| Upload too large, while reading | 413 | `{"detail": "File exceeds maximum upload size of N MB"}` | `summarizer/server.py:566-569` |
| Upload too large, cut by the middleware | 413 | `{"detail": "Fichier trop lourd (maximum N Mo)."}` | `summarizer/web_api.py:177-184` |
| Field out of range | 422 | `{"detail": [{"loc": [...], "msg": "...", ...}]}` (FastAPI validation) | constraints `summarizer/server.py:86-121` |
| Summary failed (key, download, model) | 200 | `success: false`, `error`, `error_type` | `summarizer/server.py:277-291`, `:494-500` |
| Batch item over quota or duration | 200 | item with `success: false`, `error_type` `QuotaExceeded` or `MediaTooLong` | `summarizer/server.py:660-669` |

## Server limits

| Variable | Default | Source |
|---|---|---|
| `SUMMARIZER_DAILY_LIMIT` | 20 summaries per day for everyone (0 = no limit) | `summarizer/quota.py:19` |
| `SUMMARIZER_MAX_DURATION_MIN` | 90 minutes | `summarizer/quota.py:20` |
| `SUMMARIZER_MAX_UPLOAD_MB` | 300 MB | `summarizer/web_api.py:34`, read at `:70` |

A summary runs synchronously: the request stays open until it ends. The script waits up to 20 minutes by default.

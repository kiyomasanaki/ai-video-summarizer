# CLI options

Every option of `python -m summarizer`, as printed by `python -m summarizer --help`.

## Contents

- Files
- Source
- Provider
- Style and language
- Transcription
- Processing
- Filtering (JEV)
- Output
- Config
- Server

## Files

All paths are relative to the project root (the folder with `pyproject.toml`).

| File | Role |
|---|---|
| `summarizer.yaml` | Providers, default provider, defaults (style, JEV, cache) |
| `.env` | Provider API keys |
| `summarizer/prompts.json` | Summary style prompts |
| `summaries/` | Saved summaries (`watch_YYYYMMDD_HHMMSS.md` for links, `<file name>_YYYYMMDD_HHMMSS.md` for files) and transcript cache |

## Source

| Option | Description | Default |
|---|---|---|
| `--source SOURCE [SOURCE ...]` | One or more URLs or file paths | required |
| `--type TYPE` | `YouTube Video`, `Video URL`, `Google Drive Video Link`, `Dropbox Video Link`, `Local File`, `TXT` | `YouTube Video` |
| `--cobalt-url URL` | Cobalt base URL for non-YouTube platforms | `http://localhost:9000` |
| `--use-proxy` | Route supported requests through the configured HTTP proxy | off |

## Provider

| Option | Description | Default |
|---|---|---|
| `--provider NAME`, `-p NAME` | Provider name from `summarizer.yaml` | `default_provider` |
| `--base-url URL` | API base URL, overrides the provider | from config |
| `--model MODEL` | Model, overrides the provider | from config |
| `--api-key KEY` | API key, overrides `.env` lookup. Avoid it: it lands in shell history | from `.env` |

## Style and language

| Option | Description | Default |
|---|---|---|
| `--prompt-type STYLE` | One of the 11 styles in `reference/styles.md` | `defaults.prompt-type` |
| `--output-language LANG` | Language of the summary, as an English name (`French`), or `auto` | `auto` |
| `--language CODE` | Caption or transcription language, or `auto` | `auto` |

## Transcription

| Option | Description | Default |
|---|---|---|
| `--force-download` | Download audio instead of using YouTube captions | off |
| `--transcription METHOD` | `Cloud Whisper` (Groq key) or `Local Whisper` | `Cloud Whisper` |
| `--whisper-model SIZE` | `tiny`, `base`, `small`, `medium`, `large` (Local Whisper) | `tiny` |
| `--speed N` | Playback speed applied before transcription or visual mode | 1 |
| `--visual` / `--no-visual` | Send the video to a video-capable model, or force transcription even when the config sets `visual: true`. Ignored for `TXT` sources | config, else off |

## Processing

| Option | Description |
|---|---|
| `--chunk-size N` | Characters per text chunk |
| `--parallel-calls N` | Concurrent API calls |
| `--max-tokens N` | Max output tokens per chunk |

## Filtering (JEV)

| Option | Description |
|---|---|
| `--use-jev-prefiltering` / `--no-use-jev-prefiltering` | Turn passage filtering on or off for this run |
| `--jev-provider NAME` | Provider used to score passages, for example `openrouter` |
| `--jev-include TEXT` | Keep passages about this subject (free text) |
| `--jev-exclude TEXT` | Drop passages matching this (free text); takes priority over include |

## Output

| Option | Description | Default |
|---|---|---|
| `--output-dir DIR` | Where summaries are saved | `summaries` |
| `--output-format FMT`, `-f FMT` | `markdown`, `json`, `html` | `markdown` |
| `--no-save` | Print instead of saving. Never on Windows | off |
| `--verbose`, `-v` | Detailed progress | off |

## Config

| Option | Description |
|---|---|
| `--config PATH` | Config file to use (default: auto-detect) |
| `--no-config` | Ignore the config file, use CLI options only |
| `--init-config` | Write an example `summarizer.yaml` and exit |
| `--force` | With `--init-config`: overwrite the existing file |

## Server

`python -m summarizer serve` starts the HTTP server (port 8000). This skill does not start it; the remote route talks to an already running server.

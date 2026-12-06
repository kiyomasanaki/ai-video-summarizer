# Run the summary on the server

Run the bundled client. It reads `SUMMARIZER_API_URL` and `SUMMARIZER_API_TOKEN` from the environment, never prints the token, and follows no redirect.

```bash
python <skill-dir>/scripts/remote_summarize.py --source "URL" [options]
```

`<skill-dir>` is the folder holding this skill's `SKILL.md`.

| Option | Use |
|---|---|
| `--source URL [URL ...]` | One link, or several with `--batch` |
| `--file PATH` | A local video, audio or `.txt` file (upload) |
| `--batch` | Several sources in one request |
| `--type TYPE` | Source type, see `steps/map-request.md` |
| `--prompt-type STYLE` | Summary style |
| `--output-language LANG` | `French`, `English`, ... or `auto` |
| `--provider NAME` | Provider name from the server config |
| `--visual` | Visual mode |
| `--speed N` | Preprocessing speed |
| `--use-jev-prefiltering`, `--jev-include TEXT`, `--jev-exclude TEXT` | Filtering |
| `--out PATH` | Where to write the summary (default: a temporary file) |
| `--timeout SECONDS` | Request timeout, default 1200 (20 minutes) |

On success the script prints the path of each summary file. Read the file.

## Exit codes and errors

The script prints `[code] message` when the server gives a code, else the message alone. Exit code 2 means a setup problem, 1 an API or summary failure.

| Status | Meaning | Action | Source |
|---|---|---|---|
| exit 2, "http" message | `SUMMARIZER_API_URL` uses `http://` on a non-local host | Ask the user for the `https://` URL. | `scripts/remote_summarize.py` |
| exit 2, "redirige vers" | The server answered with a redirect | Tell the user to set `SUMMARIZER_API_URL` to the URL shown. | `scripts/remote_summarize.py` |
| exit 2, variable missing | `SUMMARIZER_API_URL` or `SUMMARIZER_API_TOKEN` not set | Ask the user to set it. | `scripts/remote_summarize.py` |
| 401 | Token missing or wrong | Ask the user to check `SUMMARIZER_API_TOKEN`. | `summarizer/web_auth.py:278` |
| 503 | Server has no access code configured | Report it to the server owner. | `summarizer/web_auth.py:267` |
| 400 `[too_long]` | Video longer than the server's maximum duration | Report the limit; suggest a shorter video. | `summarizer/server.py:339` |
| 400, link message | Link refused: internal address, not http/https, unknown host | Report the message as is. | `summarizer/web_api.py:92-96`, messages in `summarizer/url_guard.py:45-64` |
| 400, "cannot be set by the client" | A `base_url`, `api_key` or `cobalt_url` was sent | Remove it; pass `--provider <name>` instead. | `summarizer/server.py:301-312` |
| 400, "must be sent through /summarize/upload" | A local path was sent as `--source` | Use `--file PATH`. | `summarizer/server.py:315-318` |
| 400, upload type | Upload type other than `TXT` or `Local File` | Pass `--type "Local File"` or `--type TXT`. | `summarizer/server.py:544-545` |
| 413 | Upload over the server's size limit | Report the limit from the message. | `summarizer/server.py:566-569`, `summarizer/web_api.py:177-184` |
| 422 | A field is out of range | Fix the option named in the message and run once more. | constraints in `summarizer/server.py:86-121` |
| 429 `[daily_limit]` | Daily quota reached | Report it. Do not retry. | `summarizer/server.py:341`, `:550`, `:651` |
| 200, `success: false` | The summary failed on the server (key, download, model) | Report the `error_type` and message. | `summarizer/server.py:277-291`, `:494-500` |

Line numbers point to the AI Video Summarizer repository.

Detail of each error, with its source in the server code: `reference/api.md`.

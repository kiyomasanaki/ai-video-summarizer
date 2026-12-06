# Run the summary locally

Run from the project root (the folder with `pyproject.toml` and `summarizer.yaml`):

```bash
python -m summarizer --source "SOURCE" [options]
```

Use `.venv/bin/python` instead of `python` when a `.venv` folder exists and `python -m summarizer --help` fails with the plain interpreter.

Examples:

```bash
# Default style, French output
python -m summarizer --source "https://youtube.com/watch?v=VIDEO_ID" --no-visual --output-language French

# Tutorial without sponsor segments
python -m summarizer --source "URL" --no-visual --prompt-type "Tutorial" \
  --use-jev-prefiltering --jev-exclude "Sponsorship and self-promotion"

# Local file, visual mode with a named provider
python -m summarizer --type "Local File" --source "./talk.mp4" --visual --provider <video-capable provider>

# Several videos, same options
python -m summarizer --source "URL1" "URL2" --no-visual --prompt-type "Distill Wisdom"
```

Summaries can take several minutes. Allow up to 20 minutes before treating the command as stuck.

## Read the result

The CLI prints one line per saved file:

```
[+] Saved watch_20261202_095851.md
```

Read each file from `summaries/` (or the folder given with `--output-dir`). Use the file, not the console output.

## Errors

| Symptom | Action |
|---|---|
| Missing or rejected API key | Tell the user which provider needs a key in `.env`. Do not edit `.env`. |
| `ffmpeg` not found | Tell the user to install ffmpeg. |
| yt-dlp blocked or "unsupported URL" on a social video | Retry once with `--use-proxy` if a proxy is configured, otherwise report that Cobalt (`--cobalt-url`) or a proxy is needed. |
| No captions and Cloud Whisper fails | Report that Cloud Whisper needs a Groq key, or suggest `--transcription "Local Whisper"`. |
| YouTube says "Sign in to confirm you're not a bot" | YouTube blocks this machine's IP. Retry once with `--use-proxy` if a proxy is configured; otherwise report it and suggest the remote route. |
| Anything else | Rerun once with `--verbose` to get the detail, then report it. |

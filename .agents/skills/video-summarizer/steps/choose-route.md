# Choose the route

Pick where the summary runs. An explicit user wish ("on the server", "en local", "sur le serveur") wins over the checks below.

## Local route

Use it when all of these hold in the current working directory:

- `pyproject.toml` exists and declares `name = "ai-video-summarizer"`.
- `summarizer.yaml` exists (create it only if the user asks, with `python -m summarizer --init-config`).
- `python -m summarizer --help` runs without error.

Run every command from that directory. Config, keys and output live there: `summarizer.yaml`, `.env`, `summaries/`.

## Remote route

Use it when the local route is not available and both variables are set:

- `SUMMARIZER_API_URL`: base URL of the server, for example `https://summarizevideoai.com`.
- `SUMMARIZER_API_TOKEN`: the server's API token.

Check that they exist without printing them:

```bash
python -c "import os; print({k: bool(os.getenv(k)) for k in ('SUMMARIZER_API_URL', 'SUMMARIZER_API_TOKEN')})"
```

## Neither route

Stop and tell the user, in two lines, what is missing: either run from the project folder with a `summarizer.yaml`, or set `SUMMARIZER_API_URL` and `SUMMARIZER_API_TOKEN`.

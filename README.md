# AI Video Summarizer

https://github.com/user-attachments/assets/d59e4879-f527-47c0-bdcc-bc512a87ce94

> Turn any video — a lecture, TikTok, or Drive recording — into distilled markdown: Q&A, fact-checks, tutorials, Mermaid diagrams, essays, and more. 

- **11+ sources**: Local-first summarization for YouTube, Instagram, TikTok, X, Reddit, Facebook, Drive, Dropbox, local files
- **Bring your own API keys**: Works with any OpenAI-compatible LLM, Perplexity models, LiteLLM
- **CLI · Web interface · HTTP API · Docker · Raycast · Agent skill**
- **Transcript cache** + optional JEV prefiltering + optional Cobalt sidecar for yt-dlp fallbacks + optional vision mode

## Documentation

Developer docs live in [`site/src/content/docs`](site/src/content/docs). Browse them locally with `cd site && npm run dev`.

## Quick Start

Requires Python 3.10+, **ffmpeg** on `PATH`, and an OpenAI-compatible API key in `.env`. 
Recommended: install with `pipx` for an isolated environment.

[Groq](https://groq.com/) (`GROQ_API_KEY`) offers a free tier; `OPENAI_API_KEY` works with `--provider openai`.

```bash
pipx install ai-video-summarizer
summarizer --init-config
echo "GROQ_API_KEY=your_key_here" > .env
summarizer --source "https://www.youtube.com/watch?v=arj7oStGLkU"
```

Output: `summaries/watch_YYYYMMDD_HHMMSS.md`. 

Configuration lives in `summarizer.yaml` and `.env`. 

Prefer Docker? 

```bash
git clone https://github.com/kiyomasanaki/ai-video-summarizer.git && cd ai-video-summarizer
cp summarizer.docker.yaml summarizer.yaml
cp .env.example .env    # add an API key and SUMMARIZER_ACCESS_CODE
docker network create traefik    # once
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build    # → http://127.0.0.1:8000
```

Or pull the pre-built image: `docker pull ghcr.io/kiyomasanaki/ai-video-summarizer:latest`. 




## Contributing

```bash
git clone https://github.com/kiyomasanaki/ai-video-summarizer.git && cd ai-video-summarizer
pip install -e ".[all]" pytest && pytest tests/
```

See [CONTRIBUTING.md](CONTRIBUTING.md). License: [MIT](LICENSE).

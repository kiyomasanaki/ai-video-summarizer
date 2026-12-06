# ── Stage 1: build the web interface ─────────────────────────────────────────
FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python server ───────────────────────────────────────────────────
FROM python:3.12-slim

LABEL org.opencontainers.image.title="ai-video-summarizer"
LABEL org.opencontainers.image.description="AI Video Summarizer: video summaries for family and friends"
LABEL org.opencontainers.image.licenses="MIT"

# ffmpeg/ffprobe: audio/video processing and duration checks
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md ./
COPY summarizer/ summarizer/
RUN pip install --no-cache-dir ".[server]"

# Docker-optimized config (persist history + transcript cache by default)
COPY summarizer.docker.yaml ./summarizer.yaml

COPY --from=frontend /frontend/dist /app/frontend/dist

RUN mkdir -p /app/summaries/.cache/transcripts
VOLUME ["/app/summaries"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"

# ONE uvicorn worker on purpose: web UI jobs, the auth attempt limiter and the
# quota lock live in process memory. Do not add --workers or run several
# replicas. Jobs still running are lost when the container restarts.
CMD ["summarizer", "serve", "--host", "0.0.0.0", "--port", "8000"]

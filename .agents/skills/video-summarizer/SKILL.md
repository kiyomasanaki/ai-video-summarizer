---
name: video-summarizer
description: Summarize, transcribe, analyze or fact-check a video (YouTube, TikTok, Instagram, X, Reddit, Facebook, Google Drive, Dropbox, local video or text file) with AI Video Summarizer, locally through the project CLI or remotely through the deployed server API. Produces Q&A, key insights, tutorials, fact-checks, Mermaid diagrams, essays and more, in any output language. Use when the user shares a video link or file and says things like "résume cette vidéo", "fais-moi un tuto à partir de cette vidéo", "vérifie les affirmations de cette vidéo", "summarize this video", "extract the key ideas from this talk", "make a diagram of this lecture".
license: MIT
compatibility: Local route needs Python 3.10+, ffmpeg and an LLM API key in the project .env. Remote route needs SUMMARIZER_API_URL and SUMMARIZER_API_TOKEN in the environment.
metadata:
  author: kiyomasanaki
  version: "2.0"
---

# Video summarizer

Turn a video (or a transcript file) into a structured summary with AI Video Summarizer, then present it to the user.

## Hard rules

- Never download, fetch or scrape the video yourself (no WebFetch, curl, yt-dlp). Pass the source to the tool; it handles download, transcription and summarization.
- Never print, echo or write the API token or provider keys, in commands, files or answers.
- On Windows, never use `--no-save` (Unicode output crashes stdout). Let the tool save the file, then read it.
- Run each source once. On a quota (429) or duration error, explain it and stop: do not retry automatically.

This skill does not change the project config, prompts or code, and does not deploy anything.

## Process

Start every run by showing this numbered list (one short sentence per item), then begin item 1 without waiting.

1. **Choose the route**: local CLI or remote server. Read `steps/choose-route.md`.
2. **Map the request to options**: style, output language, filtering, source type, visual mode. Read `steps/map-request.md`.
3. **Run the summary**: on the local route read `steps/run-local.md`; on the remote route read `steps/run-remote.md`.
4. **Present the result** using `templates/result.md`.
5. **Check the run** against `steps/self-check.md` before answering.

## Files

- `steps/choose-route.md`: how to pick local or remote.
- `steps/map-request.md`: request wording to tool options.
- `steps/run-local.md`: run the CLI and read the saved file.
- `steps/run-remote.md`: run `scripts/remote_summarize.py` and handle API errors.
- `steps/self-check.md`: definition of done.
- `reference/styles.md`: the 11 summary styles, read while mapping the request.
- `reference/cli-options.md`: every CLI option, read on the local route when the request needs more than the basics.
- `reference/api.md`: endpoints, fields and error codes, read on the remote route.
- `scripts/remote_summarize.py`: the remote client (Python standard library only).
- `templates/result.md`: the answer format.

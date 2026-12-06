# Map the request to options

Derive every option from the user's words. Ask nothing: when the request is silent, use the defaults below.

## Style

Pick the style from `reference/styles.md` by matching the request's wording. When nothing matches, pass no style: the tool uses `defaults.prompt-type` from `summarizer.yaml` (local) or the server config (remote).

## Output language

Write the summary in the language of the user's request. Pass the language name in English, as the tool inserts it into the prompt:

| User writes in | Option |
|---|---|
| French | `--output-language French` |
| English | `--output-language English` |
| Spanish, German, Italian, Portuguese | `Spanish`, `German`, `Italian`, `Portuguese` |
| "dans la langue de la vidéo", "original language" | `--output-language auto` |

On the remote route the field is `output_language`, same values.

## Filtering (JEV prefiltering)

JEV has no fixed categories: `--jev-include` and `--jev-exclude` take free text that a model scores each passage against. Use them only when the request asks to keep or drop part of the video.

| Request | Options |
|---|---|
| "sans les sponsors", "skip the ads", "without self-promotion" | `--use-jev-prefiltering --jev-exclude "Sponsorship and self-promotion"` |
| "seulement la partie sur X", "only the part about X" | `--use-jev-prefiltering --jev-include "X"` (the user's own words) |
| "sauf la partie sur Y", "leave out Y" | `--use-jev-prefiltering --jev-exclude "Y"` (the user's own words) |

Keep each text under 2000 characters. Add `--jev-provider <name>` only if the user names a provider.

## Source type

| Source | Type |
|---|---|
| youtube.com, youtu.be | `YouTube Video` (default, no flag needed) |
| TikTok, Instagram, X, Reddit, Facebook, any other video page | `Video URL` |
| drive.google.com | `Google Drive Video Link` |
| dropbox.com | `Dropbox Video Link` |
| Local video or audio file | `Local File` |
| Local `.txt` transcript | `TXT` |

Several links in one request: summarize them in one call (several `--source` values locally, `--batch` remotely), with the same options.

## Visual mode

Add `--visual` only when the request is about what is shown, not said: "ce qui est écrit à l'écran", "the slides", "the code on screen", "a silent video". It needs a video-capable provider; pass `--provider <name>` if the user names one.

In every other case on the local route, pass `--no-visual`: a config with `visual: true` would otherwise send the whole video to the model, which costs far more. The remote route needs nothing: the API uses visual mode only when the request sets `visual`. A `TXT` source never uses visual mode.

## Other options

- "plus vite", "faster": `--speed 2` (audio preprocessing speed).
- "la vidéo n'a pas de sous-titres", "the captions are wrong": `--force-download`.
- A named provider or model ("avec gemini", "use groq"): `--provider <name>` locally, `provider` remotely.

For anything else, look up the option in `reference/cli-options.md` (local) or `reference/api.md` (remote).

## Remote route limits

- Local files go through upload (`--file`), not `--source`.
- The server refuses internal addresses and videos over its maximum duration, and counts each summary in a daily quota.

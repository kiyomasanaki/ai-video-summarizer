# Summary styles

The 11 styles defined in `summarizer/prompts.json`. Pass the exact name to `--prompt-type` (local) or `prompt_type` (remote).

| Style | What it produces | Request wording that points to it |
|---|---|---|
| `Summarization` | A title and a continuous summary | "résume", "fais un résumé", "summarize", "give me the gist" |
| `Questions and answers` | The essential questions with their answers | "les points clés en questions", "Q&A", "what are the main questions" |
| `Distill Wisdom` | Title, ideas, quotes, references | "les idées clés", "les citations", "key insights", "extract the wisdom" |
| `Distill Wisdom with diagrams` | Distill Wisdom plus Mermaid diagrams where they help | "idées clés avec des schémas", "insights with diagrams" |
| `Tutorial` | Title, numbered steps, tips | "fais-en un tuto", "étape par étape", "how-to", "step by step" |
| `Research` | Core insights plus wider context and connections | "approfondis", "remets en contexte", "deep dive", "research this" |
| `Fact Checker` | Each claim labeled TRUE, FALSE, MISLEADING or UNVERIFIABLE, with reasoning | "vérifie", "c'est vrai ?", "fact-check", "is this accurate" |
| `Reflections` | A reflective synthesis that goes beyond what is said | "qu'est-ce que ça inspire", "réflexion", "reflect on", "go further" |
| `Mermaid Diagram` | A Mermaid.js concept map | "schéma", "carte mentale", "diagram", "mind map" |
| `Essay Writing in Paul Graham Style` | A short essay in Paul Graham's style | "un essai", "à la Paul Graham", "write an essay" |
| `Only grammar correction with highlights` | The text corrected, key quotes in bold | "corrige la transcription", "clean transcript", "fix the grammar" |

## Provider hints

- `Fact Checker` and `Research` gain from a model with web search. If the config has a search-capable provider (for example one named `perplexity`), pass it with `--provider` when the user asks for a fact-check.
- Diagram styles render best with a strong model; keep the default unless the user names one.

## Useful chains

For "analyse complète", "full analysis" or "everything about this video", run several styles on the same source, one call each, in this order:

1. `Summarization`: quick overview.
2. `Distill Wisdom`: key ideas and quotes.
3. `Fact Checker`: verify the claims.
4. `Mermaid Diagram`: visual map.

The transcript cache makes the later calls faster: the video is transcribed once. On the remote route each call counts in the daily quota; say so before running a chain there.

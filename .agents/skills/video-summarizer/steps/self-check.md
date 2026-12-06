# Check the run

Before answering, confirm each point. Fix what fails, then check again.

- [ ] Every requested source produced a summary file that exists and is not empty, or its failure is explained.
- [ ] The style matches the request (or the config default when the request named none).
- [ ] The summary is in the requested language.
- [ ] Filtering and visual mode were used only if the request asked for them.
- [ ] The answer follows `templates/result.md`: header, summary unchanged, at most two style suggestions.
- [ ] No token, API key or `.env` content appears in commands shown, files written or the answer.
- [ ] No source was run twice, and no quota or duration error was retried.

# Answer format

Answer in the user's language. One block per source.

```markdown
**<Video title, or the source link when no title is known>**
Style: <style> · Language: <language> · Model: <model when known> · File: `<path to the summary file>`

<The summary, copied as is from the file, without its "# Summary for:" and "Generated on:" lines.
Keep headings, bold, timestamps and Mermaid code blocks unchanged.>

Other styles for this video: <style A> (<why, a few words>), <style B> (<why>).
```

Rules:

- Never shorten, rewrite or translate the summary itself: the tool already applied the style and language.
- A failed source gets one line instead of the block: `**<source>**: <readable error>` and what the user can do.
- Suggest at most two other styles, picked from `reference/styles.md` for what the video seems to be (a talk suggests `Distill Wisdom`, a how-to video suggests `Tutorial`, claims suggest `Fact Checker`).

## Example

Mined from a real file, `summaries/watch_20261202_095851.md`:

```markdown
**https://www.youtube.com/watch?v=vwdh_onCF44**
Language: French · File: `summaries/watch_20261202_095851.md`

00:00:00 - https://www.youtube.com/watch?v=vwdh_onCF44&t=0

**L'annonce du modèle Ergo par Jeff Bezos et son positionnement face à la concurrence**

Le transcript discute de la sortie du modèle Ergo, développé par Amazon, avec 1,1 trillion de paramètres et une approche *open weights*. [...]

Other styles for this video: Fact Checker (chiffres et comparaisons à vérifier), Distill Wisdom (idées clés et citations).
```

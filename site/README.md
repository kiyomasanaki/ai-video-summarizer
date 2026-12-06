# AI Video Summarizer site

Astro site for the AI Video Summarizer landing page and documentation, built on the
[Darkminimal](https://github.com/Gothsec/dark-minimal) theme (MIT).

```bash
cd site
npm install
npm run dev       # http://localhost:4321
npm run build     # astro check + static build into dist/ (+ Pagefind search index)
npm run preview
```

Search only works after `npm run build`; the dev server serves the last built index.

## Layout

- `src/pages/index.astro` — landing (sections in `src/components/landing/`)
- `src/content/help/**/*.mdx` — public client documentation, served at `/docs/<path>/`
- `src/content/docs/**/*.mdx` — internal documentation (self-hosting, CLI, configuration), served at
  `/internal/<path>/` by `npm run dev` only: it is never part of the production build
- `src/nav.ts` — sidebar order and labels (`helpNav` for client docs, `internalNav` for internal docs);
  add new pages here
- `src/components/mdx/` — components available in every MDX page without importing them:
  `Callout`, `Card`, `CardGroup`, `Tabs`/`Tab`, `Accordion`/`AccordionGroup` (same props as Fern), `Mermaid` and `Video`
- `public/videos`: the demo videos shown on the landing page and in the docs

Diagrams use `<Mermaid chart={`flowchart TD ...`} />` rather than a fenced ```` ```mermaid ```` block.

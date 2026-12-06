// @ts-check
import { defineConfig } from "astro/config";
import tailwind from "@astrojs/tailwind";
import react from "@astrojs/react";
import mdx from "@astrojs/mdx";
import expressiveCode from "astro-expressive-code";
import pagefind from "astro-pagefind";

// SITE_URL / BASE_PATH are set by the GitHub Pages workflow (e.g. https://user.github.io + /repo);
// locally and on a custom domain the site lives at the root.
const site = process.env.SITE_URL || "https://summarizevideoai.com";
const base = process.env.BASE_PATH || "/";

// https://astro.build/config
export default defineConfig({
  site,
  base,
  trailingSlash: "ignore",
  redirects: {
    "/docs": `${base.replace(/\/$/, "")}/docs/welcome/`,
  },
  integrations: [
    // Diagrams use <Mermaid chart={...} /> (src/components/mdx/Mermaid.astro): astro-mermaid's
    // raw-HTML output is rejected by the Astro 7 MDX compiler.
    expressiveCode({
      themes: ["vesper"],
      styleOverrides: {
        borderRadius: "0.75rem",
        borderColor: "#ffffff14",
        codeBackground: "#0b0b0b",
        codeFontFamily: "'JetBrains Mono Variable', ui-monospace, SFMono-Regular, Menlo, monospace",
        codeFontSize: "0.85rem",
        uiFontFamily: "'Montserrat Variable', system-ui, sans-serif",
        frames: {
          editorTabBarBackground: "#141414",
          terminalTitlebarBackground: "#141414",
          terminalBackground: "#0b0b0b",
          frameBoxShadowCssValue: "0 20px 40px -24px rgba(164, 118, 255, 0.25)",
          inlineButtonBackground: "#a476ff",
        },
      },
    }),
    mdx(),
    tailwind(),
    react(),
    pagefind(),
  ],
  vite: {
    resolve: {
      alias: {
        "@": "/src",
        "@components": "/src/components",
      },
    },
  },
  output: "static",
  build: {
    inlineStylesheets: "auto",
  },
  server: {
    host: true,
    port: 4321,
  },
});

import typography from "@tailwindcss/typography";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./src/**/*.{astro,html,js,jsx,md,mdx,svelte,ts,tsx,vue}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--background)",
        sec: "var(--sec)",
      },
      typography: () => ({
        summarize: {
          css: {
            "--tw-prose-body": "#c9c9c9",
            "--tw-prose-headings": "var(--white)",
            "--tw-prose-lead": "var(--white-icon)",
            "--tw-prose-links": "var(--white)",
            "--tw-prose-bold": "var(--white)",
            "--tw-prose-counters": "#8a8a8a",
            "--tw-prose-bullets": "#a476ff80",
            "--tw-prose-hr": "#ffffff14",
            "--tw-prose-quotes": "var(--white)",
            "--tw-prose-quote-borders": "var(--sec)",
            "--tw-prose-captions": "#8a8a8a",
            "--tw-prose-code": "#e6dcff",
            "--tw-prose-th-borders": "#ffffff1f",
            "--tw-prose-td-borders": "#ffffff10",
            maxWidth: "none",
            lineHeight: "1.75",
            a: {
              textDecoration: "none",
              borderBottom: "1px solid #a476ff80",
              transition: "color .2s, border-color .2s",
              "&:hover": { color: "var(--sec)", borderColor: "var(--sec)" },
            },
            h2: { fontWeight: "500", letterSpacing: "-0.01em", scrollMarginTop: "6rem" },
            h3: { fontWeight: "500", scrollMarginTop: "6rem" },
            h4: { scrollMarginTop: "6rem" },
            "code::before": { content: "none" },
            "code::after": { content: "none" },
            ":not(pre) > code": {
              fontWeight: "500",
              fontSize: "0.85em",
              padding: "0.15em 0.4em",
              borderRadius: "0.375rem",
              background: "#a476ff14",
              border: "1px solid #a476ff26",
            },
            table: { fontSize: "0.9em" },
            thead: { borderBottomWidth: "1px" },
            "thead th": { color: "var(--white)", fontWeight: "500" },
            "tbody tr": { transition: "background .2s" },
            "tbody tr:hover": { background: "#ffffff06" },
          },
        },
      }),
    },
  },
  plugins: [typography],
};

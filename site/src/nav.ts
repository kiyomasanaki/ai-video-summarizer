import { withBase } from "./url";

export interface NavSection {
  label: string;
  items: { label: string; slug: string }[];
}

// Public client documentation (src/content/help), served at /docs/.
export const helpNav: NavSection[] = [
  {
    label: "Overview",
    items: [{ label: "Welcome", slug: "welcome" }],
  },
  {
    label: "Using the App",
    items: [
      { label: "Summary Styles", slug: "usage/summary-styles" },
    ],
  },
  {
    label: "Features",
    items: [
      { label: "Visual Mode", slug: "features/visual-mode" },
      { label: "JEV Prefiltering", slug: "features/jev-prefiltering" },
      { label: "Transcription", slug: "features/transcription" },
      { label: "Transcript Cache", slug: "features/caching" },
    ],
  },
  {
    label: "Help",
    items: [{ label: "Errors and Troubleshooting", slug: "usage/errors-and-troubleshooting" }],
  },
];

// Internal documentation (src/content/docs), served at /internal/ by the dev server only.
// Sidebar navigation of the internal docs.
export const internalNav: NavSection[] = [
  {
    label: "Overview",
    items: [
      { label: "Welcome", slug: "welcome" },
      { label: "How It Works", slug: "how-it-works" },
    ],
  },
  {
    label: "Getting Started",
    items: [
      { label: "Installation", slug: "getting-started/installation" },
      { label: "Configuration", slug: "getting-started/configuration" },
    ],
  },
  {
    label: "Usage",
    items: [
      { label: "CLI Reference", slug: "usage/cli-reference" },
      { label: "HTTP API", slug: "api-reference/http-api" },
      { label: "Summary Styles", slug: "usage/summary-styles" },
      { label: "Batch Processing", slug: "usage/batch-processing" },
      { label: "Config Management", slug: "usage/config-management" },
      { label: "Retry Behavior", slug: "usage/retry-behavior" },
      { label: "Errors and Troubleshooting", slug: "usage/errors-and-troubleshooting" },
    ],
  },
  {
    label: "Features",
    items: [
      { label: "Web Interface", slug: "features/web-interface" },
      { label: "Visual Mode", slug: "features/visual-mode" },
      { label: "Transcription", slug: "features/transcription" },
      { label: "Caching", slug: "features/caching" },
      { label: "JEV Prefiltering", slug: "features/jev-prefiltering" },
    ],
  },
  {
    label: "Integrations",
    items: [
      { label: "Raycast", slug: "integrations/raycast" },
      { label: "Cobalt", slug: "integrations/cobalt" },
      { label: "Proxy", slug: "integrations/proxy" },
      { label: "Agent Skill", slug: "integrations/agent-skill" },
    ],
  },
  {
    label: "Community",
    items: [{ label: "Contributing", slug: "contributing" }],
  },
];

export const docHref = (slug: string) => withBase(`/docs/${slug}/`);
export const internalHref = (slug: string) => withBase(`/internal/${slug}/`);

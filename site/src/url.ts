// Prefixes a root-relative path with the configured `base`, so the site works both at a domain
// root and under a GitHub Pages project path (e.g. /video-summarize/).
const BASE = import.meta.env.BASE_URL.replace(/\/$/, "");

export const withBase = (path: string) => (path.startsWith("/") && !path.startsWith("//") ? `${BASE}${path}` : path);

// Prefixes root-relative href/src/poster in MDX content with Astro's `base`: covers both Markdown
// links (`element` nodes) and raw JSX tags such as <source src="/videos/..."> (`mdxJsx*` nodes).
const ATTRS = new Set(["href", "src", "poster"]);

export default function rehypeBase(base) {
  const prefix = base.replace(/\/$/, "");
  const fix = (v) => (typeof v === "string" && v.startsWith("/") && !v.startsWith("//") ? prefix + v : v);

  return () => (tree) => {
    if (!prefix) return;
    const walk = (node) => {
      if (node.type === "element" && node.properties) {
        for (const key of ATTRS) if (key in node.properties) node.properties[key] = fix(node.properties[key]);
      } else if (node.type === "mdxJsxFlowElement" || node.type === "mdxJsxTextElement") {
        for (const attr of node.attributes ?? []) if (ATTRS.has(attr.name)) attr.value = fix(attr.value);
      }
      node.children?.forEach(walk);
    };
    walk(tree);
  };
}

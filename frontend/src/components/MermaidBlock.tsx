import { useEffect, useId, useState } from "react";
import type { Theme } from "../types";

type MermaidModule = typeof import("mermaid");

let mermaidPromise: Promise<MermaidModule> | null = null;
function loadMermaid(): Promise<MermaidModule> {
  if (!mermaidPromise) mermaidPromise = import("mermaid");
  return mermaidPromise;
}

interface MermaidBlockProps {
  code: string;
  theme: Theme;
}

// Rendu paresseux des diagrammes ```mermaid, avec securityLevel "strict" (pas de
// clic, pas de script dans le diagramme). Le SVG produit vient de la librairie
// mermaid elle-même, jamais du contenu Markdown brut de l'utilisateur.
export function MermaidBlock({ code, theme }: MermaidBlockProps) {
  const id = useId().replace(/:/g, "");
  const [svg, setSvg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setSvg(null);
    setError(null);
    loadMermaid()
      .then(async (mod) => {
        const mermaid = mod.default;
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: "strict",
          theme: theme === "dark" ? "dark" : "default",
          fontFamily: "inherit",
        });
        const { svg: rendered } = await mermaid.render(`mermaid-${id}`, code);
        if (!cancelled) setSvg(rendered);
      })
      .catch(() => {
        if (!cancelled) setError("Ce diagramme n'a pas pu être affiché.");
      });
    return () => {
      cancelled = true;
    };
  }, [code, theme, id]);

  if (error) return <p className="mermaid-error">{error}</p>;
  if (!svg) return <div className="mermaid-loading">Préparation du diagramme…</div>;
  // eslint-disable-next-line react/no-danger
  return <div className="mermaid-render" dangerouslySetInnerHTML={{ __html: svg }} />;
}

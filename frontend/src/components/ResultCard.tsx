import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Check, Copy, Download, Share2 } from "lucide-react";
import type { Theme } from "../types";
import { MermaidBlock } from "./MermaidBlock";

interface ResultCardProps {
  title: string;
  summary: string;
  transcript: string | null;
  theme: Theme;
}

type CodeChild = {
  props?: { className?: string; children?: unknown };
};

// Évite d'afficher le titre deux fois quand le contenu commence par un titre
// Markdown identique (fréquent quand le moteur reprend le titre de la vidéo).
function stripLeadingDuplicateHeading(text: string, title: string): string {
  const lines = text.replace(/^﻿/, "").split("\n");
  let i = 0;
  while (i < lines.length && lines[i].trim() === "") i += 1;
  const first = lines[i]?.trim() ?? "";
  const heading = first.replace(/^#+\s*/, "").trim();
  if (heading && heading.toLowerCase() === title.trim().toLowerCase()) {
    return lines.slice(i + 1).join("\n").replace(/^\n+/, "");
  }
  return text;
}

function slugify(title: string): string {
  return (
    title
      .toLowerCase()
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "resume"
  );
}

export function ResultCard({ title, summary, transcript, theme }: ResultCardProps) {
  const [tab, setTab] = useState<"summary" | "transcript">("summary");
  const [copied, setCopied] = useState(false);
  const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";
  const rawContent = tab === "summary" ? summary : (transcript ?? "");
  const content = tab === "summary" ? stripLeadingDuplicateHeading(rawContent, title) : rawContent;

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(rawContent);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Presse-papiers indisponible (contexte non sécurisé, permission refusée...)
    }
  }

  function handleDownload() {
    const blob = new Blob([rawContent], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${slugify(title)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleShare() {
    try {
      await navigator.share({ title, text: rawContent });
    } catch {
      // partage annulé par la personne ou non disponible : pas d'erreur à afficher
    }
  }

  return (
    <section className="card result-card" aria-label="Résultat">
      <header className="result-card__header">
        <h2 className="result-card__title">{title}</h2>
        <div className="result-card__tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "summary"}
            className={`result-card__tab ${tab === "summary" ? "is-active" : ""}`}
            onClick={() => setTab("summary")}
          >
            Résumé
          </button>
          {transcript && (
            <button
              type="button"
              role="tab"
              aria-selected={tab === "transcript"}
              className={`result-card__tab ${tab === "transcript" ? "is-active" : ""}`}
              onClick={() => setTab("transcript")}
            >
              Transcription
            </button>
          )}
        </div>
      </header>

      <div className="result-card__body markdown-body">
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            pre(props) {
              const children = props.children as CodeChild | CodeChild[] | undefined;
              const child = Array.isArray(children) ? children[0] : children;
              const className = child?.props?.className ?? "";
              const match = /language-(\w+)/.exec(className);
              if (match && match[1] === "mermaid") {
                const raw = child?.props?.children;
                const code = String(Array.isArray(raw) ? raw.join("") : (raw ?? "")).replace(/\n$/, "");
                return <MermaidBlock code={code} theme={theme} />;
              }
              return <pre>{props.children}</pre>;
            },
          }}
        >
          {content}
        </ReactMarkdown>
      </div>

      <div className="result-card__actions">
        <button type="button" className="btn btn--ghost" onClick={handleCopy}>
          {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
          {copied ? "Copié" : "Copier"}
        </button>
        <button type="button" className="btn btn--ghost" onClick={handleDownload}>
          <Download size={16} aria-hidden="true" />
          Télécharger
        </button>
        {canShare && (
          <button type="button" className="btn btn--ghost" onClick={handleShare}>
            <Share2 size={16} aria-hidden="true" />
            Partager
          </button>
        )}
      </div>
    </section>
  );
}

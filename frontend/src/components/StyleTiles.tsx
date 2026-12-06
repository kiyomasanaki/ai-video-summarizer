import {
  BrainCircuit,
  FileText,
  GraduationCap,
  HelpCircle,
  Highlighter,
  Microscope,
  Network,
  PenLine,
  ShieldCheck,
  Sparkle,
  Sparkles,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import type { LanguageOption, StyleOption } from "../types";

const ICONS: Record<string, LucideIcon> = {
  "Distill Wisdom": Sparkles,
  Summarization: FileText,
  "Only grammar correction with highlights": Highlighter,
  "Questions and answers": HelpCircle,
  "Essay Writing in Paul Graham Style": PenLine,
  Research: Microscope,
  "Fact Checker": ShieldCheck,
  Tutorial: GraduationCap,
  Reflections: BrainCircuit,
  "Mermaid Diagram": Network,
  "Distill Wisdom with diagrams": Workflow,
};

interface StyleTilesProps {
  styles: StyleOption[];
  selected: string;
  onSelect: (id: string) => void;
  languages: LanguageOption[];
  language: string;
  onLanguageChange: (code: string) => void;
}

export function StyleTiles({
  styles,
  selected,
  onSelect,
  languages,
  language,
  onLanguageChange,
}: StyleTilesProps) {
  function cycleLanguage() {
    if (languages.length === 0) return;
    const idx = languages.findIndex((l) => l.code === language);
    const next = languages[(idx + 1) % languages.length];
    onLanguageChange(next.code);
  }

  return (
    <section className="card style-tiles" aria-label="Styles de résumé">
      <div className="style-tiles__header">
        <h2>Style de résumé</h2>
        <button
          type="button"
          className="language-pill"
          onClick={cycleLanguage}
          aria-label={`Langue de sortie : ${language}, cliquer pour changer`}
        >
          {language.toUpperCase()}
        </button>
      </div>
      <div className="style-tiles__grid">
        {styles.map((style) => {
          const Icon = ICONS[style.id] ?? Sparkle;
          const active = style.id === selected;
          return (
            <button
              key={style.id}
              type="button"
              className={`style-tile ${active ? "is-active" : ""}`}
              onClick={() => onSelect(style.id)}
              aria-pressed={active}
            >
              <Icon size={22} aria-hidden="true" />
              <span>{style.label}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

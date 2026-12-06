import { Home, History } from "lucide-react";
import type { Theme } from "../types";
import { ThemeSwitch } from "./ThemeSwitch";

interface IconRailProps {
  view: "home" | "history";
  onNavigate: (view: "home" | "history") => void;
  theme: Theme;
  applyTheme: (t: Theme) => void;
}

// Rail d'icônes à gauche sur desktop, barre basse sur mobile (géré en CSS).
export function IconRail({ view, onNavigate, theme, applyTheme }: IconRailProps) {
  return (
    <nav className="icon-rail" aria-label="Navigation principale">
      <button
        type="button"
        className={`icon-rail__item ${view === "home" ? "is-active" : ""}`}
        onClick={() => onNavigate("home")}
        aria-current={view === "home" ? "page" : undefined}
      >
        <Home size={20} aria-hidden="true" />
        <span>Accueil</span>
      </button>
      <button
        type="button"
        className={`icon-rail__item ${view === "history" ? "is-active" : ""}`}
        onClick={() => onNavigate("history")}
        aria-current={view === "history" ? "page" : undefined}
      >
        <History size={20} aria-hidden="true" />
        <span>Historique</span>
      </button>
      <div className="icon-rail__spacer" />
      <ThemeSwitch theme={theme} applyTheme={applyTheme} variant="compact" />
    </nav>
  );
}

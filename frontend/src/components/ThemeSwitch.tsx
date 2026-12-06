import { useId, useRef } from "react";
import type { Theme } from "../types";
import { useThemeTransition } from "../hooks/useThemeTransition";

interface ThemeSwitchProps {
  theme: Theme;
  applyTheme: (t: Theme) => void;
  variant?: "full" | "compact";
}

// Interrupteur clair/sombre : pilule vitrée, bouton lumineux qui glisse, soleil
// qui se transforme en lune (masque SVG), étoiles côté sombre, rayons côté clair.
// Le déclic déclenche en plus l'effet "cercle qui grandit" via useThemeTransition.
export function ThemeSwitch({ theme, applyTheme, variant = "full" }: ThemeSwitchProps) {
  const buttonRef = useRef<HTMLButtonElement>(null);
  const { triggerThemeChange } = useThemeTransition();
  const isDark = theme === "dark";
  const maskId = useId();

  function handleClick() {
    const next: Theme = isDark ? "light" : "dark";
    triggerThemeChange(buttonRef.current, next, applyTheme);
  }

  return (
    <button
      ref={buttonRef}
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label={isDark ? "Passer au thème clair" : "Passer au thème sombre"}
      className={`theme-switch theme-switch--${variant}`}
      data-state={isDark ? "dark" : "light"}
      onClick={handleClick}
    >
      <span className="theme-switch__track">
        <span className="theme-switch__ray" style={{ "--i": 0 } as React.CSSProperties} />
        <span className="theme-switch__ray" style={{ "--i": 1 } as React.CSSProperties} />
        <span className="theme-switch__ray" style={{ "--i": 2 } as React.CSSProperties} />
        <span className="theme-switch__star theme-switch__star--a" />
        <span className="theme-switch__star theme-switch__star--b" />
        <span className="theme-switch__star theme-switch__star--c" />
      </span>
      <span className="theme-switch__knob">
        <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true">
          <mask id={maskId}>
            <rect x="0" y="0" width="24" height="24" fill="white" />
            <circle className="theme-switch__cutout" cx={isDark ? "9" : "34"} cy="6" r="8" fill="black" />
          </mask>
          <circle cx="12" cy="12" r="8" fill="currentColor" mask={`url(#${maskId})`} />
        </svg>
      </span>
    </button>
  );
}

import { Check } from "lucide-react";
import type { ProgressStep } from "../types";

const STEPS: Array<{ n: ProgressStep; label: string }> = [
  { n: 1, label: "Récupération" },
  { n: 2, label: "Transcription" },
  { n: 3, label: "Résumé" },
  { n: 4, label: "Prêt" },
];

interface ProgressHexProps {
  step: ProgressStep;
  message: string | null;
}

// Quatre hexagones lumineux façon VRX, avec un anneau de progression et le
// dernier message du moteur en clair.
export function ProgressHex({ step, message }: ProgressHexProps) {
  const percent = (step / 4) * 100;
  const circumference = 2 * Math.PI * 26;
  const offset = circumference * (1 - percent / 100);

  return (
    <section className="card progress-card" aria-live="polite">
      <div className="progress-card__ring-row">
        <svg className="progress-ring" viewBox="0 0 60 60" width="60" height="60" aria-hidden="true">
          <circle cx="30" cy="30" r="26" className="progress-ring__track" />
          <circle
            cx="30"
            cy="30"
            r="26"
            className="progress-ring__value"
            style={{ strokeDasharray: circumference, strokeDashoffset: offset }}
          />
        </svg>
        <div className="progress-card__hexagons">
          {STEPS.map((s) => {
            const state = s.n < step ? "done" : s.n === step ? "active" : "pending";
            return (
              <div key={s.n} className={`hexagon hexagon--${state}`}>
                <span className="hexagon__shape">
                  {state === "done" ? <Check size={16} aria-hidden="true" /> : s.n}
                </span>
                <span className="hexagon__label">{s.label}</span>
              </div>
            );
          })}
        </div>
      </div>
      <p className="progress-card__message">{message ?? "Préparation en cours…"}</p>
    </section>
  );
}

import { useMemo } from "react";
import { greeting } from "../utils/format";

const PHRASES = [
  "Colle un lien ou dépose un fichier : le résumé arrive en quelques minutes.",
  "Une vidéo trop longue à regarder ? On s'en occupe pour toi.",
  "Gagne du temps : l'essentiel d'une vidéo, en lecture rapide.",
  "Nouvelle vidéo à résumer ? C'est par ici.",
];

export function GreetingCard() {
  const text = useMemo(() => greeting(), []);
  const phrase = useMemo(() => PHRASES[new Date().getDate() % PHRASES.length], []);

  return (
    <section className="card greeting-card" aria-label="Accueil">
      <div className="greeting-card__text">
        <p className="greeting-card__hello">{text}</p>
        <p className="greeting-card__phrase">{phrase}</p>
      </div>
      <svg
        className="greeting-card__curve"
        viewBox="0 0 220 60"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path
          d="M0 40 C 30 10, 55 55, 85 30 S 150 5, 180 35 S 210 45, 220 25"
          fill="none"
          stroke="url(#greeting-gradient)"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <defs>
          <linearGradient id="greeting-gradient" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.2" />
            <stop offset="50%" stopColor="var(--accent-2)" stopOpacity="1" />
            <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.2" />
          </linearGradient>
        </defs>
      </svg>
    </section>
  );
}

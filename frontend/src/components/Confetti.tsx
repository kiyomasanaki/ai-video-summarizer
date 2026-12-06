import { useEffect, useState } from "react";

interface Particle {
  id: number;
  left: number;
  color: string;
  delay: number;
  duration: number;
  rotate: number;
  drift: number;
}

const COLORS = ["#60a5fa", "#3b82f6", "#a78bfa", "#34d399", "#fbbf24", "#f472b6"];

// Petits confettis faits main (pas de librairie), déclenchés à la fin du
// premier résumé de la session.
export function Confetti({ trigger }: { trigger: number }) {
  const [particles, setParticles] = useState<Particle[]>([]);

  useEffect(() => {
    if (trigger === 0) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const next: Particle[] = Array.from({ length: 36 }, (_, i) => ({
      id: trigger * 1000 + i,
      left: Math.random() * 100,
      color: COLORS[i % COLORS.length],
      delay: Math.random() * 0.4,
      duration: 2.2 + Math.random() * 1.2,
      rotate: Math.round(Math.random() * 360),
      drift: Math.round((Math.random() - 0.5) * 140),
    }));
    setParticles(next);
    const t = setTimeout(() => setParticles([]), 3600);
    return () => clearTimeout(t);
  }, [trigger]);

  if (particles.length === 0) return null;

  return (
    <div className="confetti-layer" aria-hidden="true">
      {particles.map((p) => (
        <span
          key={p.id}
          className="confetti-piece"
          style={
            {
              left: `${p.left}%`,
              background: p.color,
              animationDelay: `${p.delay}s`,
              animationDuration: `${p.duration}s`,
              "--rotate": `${p.rotate}deg`,
              "--drift": `${p.drift}px`,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}

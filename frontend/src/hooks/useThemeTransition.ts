import { flushSync } from "react-dom";
import type { Theme } from "../types";

// Déclenche le changement de thème avec l'effet "cercle qui grandit depuis le
// bouton, bord flou". Repli en simple changement d'état (fondu CSS) si
// l'API View Transitions est absente ou si l'utilisateur préfère moins
// d'animations.
export function useThemeTransition() {
  function triggerThemeChange(
    origin: HTMLElement | null,
    nextTheme: Theme,
    applyTheme: (t: Theme) => void,
  ) {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (typeof document.startViewTransition !== "function" || prefersReduced) {
      applyTheme(nextTheme);
      return;
    }

    const root = document.documentElement;
    let x = window.innerWidth / 2;
    let y = window.innerHeight / 2;
    if (origin) {
      const rect = origin.getBoundingClientRect();
      x = rect.left + rect.width / 2;
      y = rect.top + rect.height / 2;
    }
    const endRadius =
      Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y)) + 60;

    root.style.setProperty("--x", `${x}px`);
    root.style.setProperty("--y", `${y}px`);
    root.style.setProperty("--r", "0px");

    const transition = document.startViewTransition(() => {
      flushSync(() => applyTheme(nextTheme));
    });

    transition.ready
      .then(() => {
        const keyframes = [{ "--r": "0px" }, { "--r": `${endRadius}px` }] as unknown as Keyframe[];
        const animation = root.animate(keyframes, {
          duration: 700,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          fill: "forwards",
        });
        // Fige la valeur finale dans le style inline puis libère l'animation,
        // sinon --r reviendrait à 0 dès la fin de l'anim (perte du "cercle ouvert").
        animation.finished
          .then(() => {
            try {
              animation.commitStyles();
            } catch {
              // navigateur sans commitStyles : --r reste au minimum à la valeur finale de fill: forwards
            }
            animation.cancel();
          })
          .catch(() => {
            // animation annulée avant la fin (ex. nouveau clic rapide) : rien à faire
          });
      })
      .catch(() => {
        // transition annulée (ex. nouvelle navigation) : pas d'action nécessaire
      });

    transition.finished
      .then(() => {
        root.style.removeProperty("--r");
        root.style.removeProperty("--x");
        root.style.removeProperty("--y");
      })
      .catch(() => {
        // transition déjà nettoyée
      });
  }

  return { triggerThemeChange };
}

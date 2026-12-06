import type { ProgressStep } from "../types";

// Associe un message de log du moteur à une étape de la progression, par mots-clés
// (insensible à la casse). L'ordre compte : "caption found" doit être détecté comme
// une étape de transcription avant la règle plus générique "caption" de récupération.
const RULES: Array<{ pattern: RegExp; step: ProgressStep }> = [
  { pattern: /transcri|whisper|audio|caption found/i, step: 2 },
  { pattern: /download|fetch|cobalt|caption|youtube|récup/i, step: 1 },
  { pattern: /summar|chunk|llm|model|prompt|résum/i, step: 3 },
  { pattern: /done|result/i, step: 4 },
];

export function stepFromMessage(message: string): ProgressStep | null {
  for (const rule of RULES) {
    if (rule.pattern.test(message)) return rule.step;
  }
  return null;
}

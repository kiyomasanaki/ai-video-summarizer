// Message convivial pour une erreur de job, en tenant compte du code machine
// éventuel (ex. "too_long") plutôt que du texte brut renvoyé par le moteur.
export function describeJobError(
  error: string | null | undefined,
  code: string | null | undefined,
  maxDurationMin: number | undefined,
): string {
  if (code === "too_long" && maxDurationMin) {
    return `Vidéo trop longue (plus de ${maxDurationMin} min).`;
  }
  return error ?? "Le résumé a échoué.";
}

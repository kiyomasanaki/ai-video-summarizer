// Cherche la première URL http(s) dans un texte collé.
export function extractUrl(text: string): string | null {
  const match = text.match(/https?:\/\/\S+/i);
  if (!match) return null;
  // Retire une ponctuation finale accidentelle (parenthèse, point, virgule...).
  return match[0].replace(/[),.;!?]+$/, "");
}

export function fileExtension(filename: string): string {
  const idx = filename.lastIndexOf(".");
  if (idx === -1) return "";
  return filename.slice(idx).toLowerCase();
}

export function formatMb(bytes: number): string {
  return (bytes / (1024 * 1024)).toFixed(1);
}

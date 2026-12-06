// Erreur typée renvoyée par les appels à l'API. `status` permet de distinguer
// 401 (code d'accès requis), 429 (trop d'essais) et 413 (fichier trop lourd).
export class ApiError extends Error {
  status: number;
  detail?: string;
  retryAfter?: number;
  // Code machine optionnel renvoyé par l'API (ex. "daily_limit", "too_long").
  code?: string;

  constructor(status: number, detail?: string, retryAfter?: number, code?: string) {
    super(detail || `Erreur ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.retryAfter = retryAfter;
    this.code = code;
  }
}

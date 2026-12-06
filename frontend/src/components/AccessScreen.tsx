import { useEffect, useState, type FormEvent } from "react";
import { KeyRound } from "lucide-react";
import { login } from "../api";
import { ApiError } from "../apiError";

interface AccessScreenProps {
  onSuccess: () => void;
}

export function AccessScreen({ onSuccess }: AccessScreenProps) {
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [retryAfter, setRetryAfter] = useState<number | null>(null);

  useEffect(() => {
    if (retryAfter === null) return;
    if (retryAfter <= 0) {
      setRetryAfter(null);
      setError(null);
      return;
    }
    const t = setTimeout(() => setRetryAfter((r) => (r === null ? null : r - 1)), 1000);
    return () => clearTimeout(t);
  }, [retryAfter]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy || retryAfter) return;
    setBusy(true);
    setError(null);
    try {
      await login(code);
      onSuccess();
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          setError("Code incorrect");
        } else if (err.status === 429) {
          const seconds = err.retryAfter ?? 60;
          setRetryAfter(seconds);
          setError(`Trop d'essais, réessaie dans ${seconds} s`);
        } else {
          setError("Une erreur est survenue, réessaie plus tard.");
        }
      } else {
        setError("Impossible de contacter le serveur.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="access-screen">
      <form className="card access-card" onSubmit={handleSubmit}>
        <div className="access-card__icon">
          <KeyRound size={28} aria-hidden="true" />
        </div>
        <h1>AI Video Summarizer</h1>
        <p className="access-card__hint">Entre le code d'accès pour continuer.</p>
        <input
          type="password"
          className="access-card__input"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          placeholder="Code d'accès"
          autoFocus
          autoComplete="off"
          disabled={busy || retryAfter !== null}
        />
        {error && (
          <p className="access-card__error" role="alert">
            {retryAfter !== null ? `Trop d'essais, réessaie dans ${retryAfter} s` : error}
          </p>
        )}
        <button
          type="submit"
          className="btn btn--glow"
          disabled={busy || retryAfter !== null || code.length === 0}
        >
          Entrer
        </button>
      </form>
    </div>
  );
}

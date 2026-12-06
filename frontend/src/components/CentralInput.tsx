import { useRef } from "react";
import { Paperclip, Sparkles, X } from "lucide-react";

interface CentralInputProps {
  url: string;
  onUrlChange: (value: string) => void;
  file: File | null;
  onFileChange: (file: File | null) => void;
  onSubmit: () => void;
  busy: boolean;
  acceptExtensions: string[];
  dailyLimit: number;
  quotaRemaining: number | null;
  maxDurationMin: number;
}

function quotaLabel(remaining: number): string {
  if (remaining <= 0) return "Plus de résumé disponible aujourd'hui";
  if (remaining === 1) return "1 résumé restant aujourd'hui";
  return `${remaining} résumés restants aujourd'hui`;
}

export function CentralInput({
  url,
  onUrlChange,
  file,
  onFileChange,
  onSubmit,
  busy,
  acceptExtensions,
  dailyLimit,
  quotaRemaining,
  maxDurationMin,
}: CentralInputProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const canSubmit = !busy && (file !== null || url.trim().length > 0);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (canSubmit) onSubmit();
  }

  return (
    <section className="card central-input" aria-label="Lancer un résumé">
      <form onSubmit={handleSubmit}>
        <div className="central-input__glow" aria-hidden="true" />
        {file ? (
          <div className="central-input__file-chip">
            <Paperclip size={16} aria-hidden="true" />
            <span className="central-input__file-name">{file.name}</span>
            <button
              type="button"
              className="central-input__file-remove"
              onClick={() => onFileChange(null)}
              aria-label="Retirer le fichier"
            >
              <X size={14} aria-hidden="true" />
            </button>
          </div>
        ) : (
          <input
            type="text"
            className="central-input__field"
            placeholder="Colle un lien YouTube ou une vidéo…"
            value={url}
            onChange={(e) => onUrlChange(e.target.value)}
            disabled={busy}
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
          />
        )}
        <button
          type="button"
          className="central-input__picker"
          onClick={() => fileInputRef.current?.click()}
          aria-label="Choisir un fichier"
          disabled={busy}
        >
          <Paperclip size={18} aria-hidden="true" />
        </button>
        <input
          ref={fileInputRef}
          type="file"
          className="sr-only"
          accept={acceptExtensions.join(",")}
          onChange={(e) => {
            const picked = e.target.files?.[0] ?? null;
            if (picked) onUrlChange("");
            onFileChange(picked);
            e.target.value = "";
          }}
        />
        <button type="submit" className="btn btn--glow central-input__submit" disabled={!canSubmit}>
          <Sparkles size={18} aria-hidden="true" />
          Résumer
        </button>
      </form>
      {(dailyLimit > 0 && quotaRemaining !== null) || maxDurationMin > 0 ? (
        <div className="quota-row">
          {dailyLimit > 0 && quotaRemaining !== null && (
            <span className="quota-pill">{quotaLabel(quotaRemaining)}</span>
          )}
          {maxDurationMin > 0 && <span className="quota-pill">Vidéos de {maxDurationMin} min max</span>}
        </div>
      ) : null}
    </section>
  );
}

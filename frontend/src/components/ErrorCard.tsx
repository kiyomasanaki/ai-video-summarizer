import { AlertTriangle, RotateCcw } from "lucide-react";

interface ErrorCardProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorCard({ message, onRetry }: ErrorCardProps) {
  return (
    <section className="card error-card" role="alert">
      <AlertTriangle size={28} aria-hidden="true" />
      <div>
        <p className="error-card__title">Un souci est survenu</p>
        <p className="error-card__message">{message}</p>
      </div>
      {onRetry && (
        <button type="button" className="btn btn--ghost" onClick={onRetry}>
          <RotateCcw size={16} aria-hidden="true" />
          Réessayer
        </button>
      )}
    </section>
  );
}

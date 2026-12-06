import { Info } from "lucide-react";

export function Toast({ message, onDismiss }: { message: string; onDismiss: () => void }) {
  return (
    <div className="toast" role="status" onClick={onDismiss}>
      <Info size={16} aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}

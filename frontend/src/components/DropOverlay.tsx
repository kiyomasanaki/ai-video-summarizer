import { UploadCloud } from "lucide-react";

export function DropOverlay({ visible }: { visible: boolean }) {
  if (!visible) return null;
  return (
    <div className="drop-overlay" aria-hidden="true">
      <div className="drop-overlay__card">
        <UploadCloud size={40} aria-hidden="true" />
        <p>Dépose ton fichier pour lancer le résumé</p>
      </div>
    </div>
  );
}

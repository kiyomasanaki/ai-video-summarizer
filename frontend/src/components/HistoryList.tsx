import { Inbox } from "lucide-react";
import type { HistoryItem } from "../types";
import { dateBlock, relativeTime } from "../utils/format";

interface HistoryListProps {
  items: HistoryItem[] | null;
  onOpen: (id: string) => void;
}

export function HistoryList({ items, onOpen }: HistoryListProps) {
  if (items === null) {
    return (
      <section className="card history-list" aria-label="Historique">
        <h2>Historique</h2>
        <p className="history-list__empty">Chargement…</p>
      </section>
    );
  }

  if (items.length === 0) {
    return (
      <section className="card history-list" aria-label="Historique">
        <h2>Historique</h2>
        <div className="history-list__empty">
          <Inbox size={28} aria-hidden="true" />
          <p>Aucun résumé pour l'instant. Lance ton premier résumé depuis l'accueil.</p>
        </div>
      </section>
    );
  }

  return (
    <section className="card history-list" aria-label="Historique">
      <h2>Historique</h2>
      <ul>
        {items.map((item) => {
          const { day, month } = dateBlock(item.created_at);
          return (
            <li key={item.id}>
              <button type="button" className="history-list__row" onClick={() => onOpen(item.id)}>
                <span className="history-list__date">
                  <span className="history-list__day">{day}</span>
                  <span className="history-list__month">{month}</span>
                </span>
                <span className="history-list__content">
                  <span className="history-list__title">{item.title}</span>
                  <span className="history-list__preview">{item.preview}</span>
                </span>
                <span className="history-list__relative">{relativeTime(item.created_at)}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

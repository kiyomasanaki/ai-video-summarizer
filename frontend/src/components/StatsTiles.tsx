import { useMemo } from "react";
import { CalendarClock, Hash, TrendingUp } from "lucide-react";
import type { HistoryItem } from "../types";
import { formatFullDate, isSameWeek } from "../utils/format";

interface StatsTilesProps {
  history: HistoryItem[] | null;
}

export function StatsTiles({ history }: StatsTilesProps) {
  const stats = useMemo(() => {
    if (!history) return null;
    const total = history.length;
    const thisWeek = history.filter((h) => isSameWeek(h.created_at)).length;
    const last = history[0]?.created_at ?? null;
    return { total, thisWeek, last };
  }, [history]);

  return (
    <section className="stats-tiles" aria-label="Statistiques">
      <div className="card stat-tile">
        <Hash size={20} aria-hidden="true" />
        <div>
          <p className="stat-tile__value">{stats ? stats.total : "0"}</p>
          <p className="stat-tile__label">résumés au total</p>
        </div>
      </div>
      <div className="card stat-tile">
        <TrendingUp size={20} aria-hidden="true" />
        <div>
          <p className="stat-tile__value">{stats ? stats.thisWeek : "0"}</p>
          <p className="stat-tile__label">cette semaine</p>
        </div>
      </div>
      <div className="card stat-tile">
        <CalendarClock size={20} aria-hidden="true" />
        <div>
          <p className="stat-tile__value stat-tile__value--small">
            {stats?.last ? formatFullDate(stats.last) : "Aucun pour l'instant"}
          </p>
          <p className="stat-tile__label">dernier résumé</p>
        </div>
      </div>
    </section>
  );
}

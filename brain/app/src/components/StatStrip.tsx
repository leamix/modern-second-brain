import type { Home } from "../api";
import type { AttTab } from "../App";
import { n, plural } from "../format";

export function StatStrip({ home, tab, onTab, onWeek }: {
  home: Home; tab: AttTab; onTab: (tab: AttTab) => void; onWeek: () => void;
}) {
  const a = home.attention;
  const stats: { id: AttTab | "week"; value: number; label: string; bad?: boolean }[] = [
    { id: "overdue", value: a.overdue.length, bad: a.overdue.length > 0,
      label: plural(a.overdue.length, ["задача просрочена", "задачи просрочены", "задач просрочено"]) },
    { id: "open", value: a.open.length, label: "в работе" },
    { id: "priorities", value: a.priorities.length, label: plural(a.priorities.length, ["приоритет", "приоритета", "приоритетов"]) },
    { id: "week", value: home.changes.total,
      label: `${plural(home.changes.total, ["изменение", "изменения", "изменений"])} за неделю` },
  ];
  return (
    <div className="stats glass rise" id="stats">
      {stats.map((s) => (
        <button key={s.id} type="button" className={s.bad ? "bad" : ""} aria-pressed={s.id === tab}
          onClick={() => (s.id === "week" ? onWeek() : onTab(s.id))}>
          <strong>{n(s.value)}</strong><span>{s.label}</span>
        </button>
      ))}
    </div>
  );
}

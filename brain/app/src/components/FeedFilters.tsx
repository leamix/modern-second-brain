import { useEffect, useRef, useState } from "react";
import type { SourceRow } from "../api";
import { n, sourceColor } from "../format";
import type { BaseFilters } from "../route";
import { SegmentedControl } from "glisse";

const TYPES: [string, string][] = [["", "Все"], ["decision", "Решения"], ["todo", "Задачи"], ["fix", "Исправления"],
  ["command", "Команды"], ["error", "Ошибки"], ["fact", "Факты"]];
const DAYS: [number, string][] = [[0, "Всё время"], [7, "Неделя"], [30, "Месяц"], [365, "Год"]];
const STATUSES: [string, string][] = [["", "Любой статус"], ["wait", "Без карточки"], ["err", "Ошибка пересказа"]];
const DELAY = 250;

// Фильтры ленты. Слово уходит через 250 мс после последнего нажатия и не копит историю браузера.
export function FeedFilters({ filters, types, topics, sources, onChange }: {
  filters: BaseFilters; types: Record<string, number> | null; topics: { name: string; depth: number }[];
  sources: SourceRow[]; onChange: (next: Partial<BaseFilters>, replace?: boolean) => void;
}) {
  const [q, setQ] = useState(filters.q);
  const sent = useRef(filters.q);
  useEffect(() => { if (filters.q !== sent.current) { sent.current = filters.q; setQ(filters.q); } }, [filters.q]);
  useEffect(() => {
    if (q === sent.current) return;
    const id = setTimeout(() => { sent.current = q; onChange({ q }, true); }, DELAY);
    return () => clearTimeout(id);
  }, [q, onChange]);
  const all = types ? Object.values(types).reduce((a, b) => a + b, 0) : 0;
  const keys = sources.map((s) => ({ source: s.source }));

  return (
    <div className="bfilters">
      <div className="row1">
        <input type="search" id="bq" placeholder="Слово в записи или знании" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Слово в записи или знании" />
        <select id="btopic" aria-label="Тема" value={filters.topic} onChange={(e) => onChange({ topic: e.target.value })}>
          <option value="">Все темы</option>
          {topics.map((t) => <option key={t.name} value={t.name}>{"  ".repeat(t.depth)}{t.name}</option>)}
        </select>
        <SegmentedControl className="gseg" size="md" aria-label="Период" value={String(filters.days)}
          onValueChange={(v) => onChange({ days: Number(v) })}
          items={DAYS.map(([v, t]) => ({ value: String(v), label: t }))} />
      </div>
      <div className="chips" role="group" aria-label="Тип знания">
        {TYPES.map(([v, t]) => (
          <button key={v} type="button" data-type={v} aria-pressed={filters.type === v} onClick={() => onChange({ type: v })}>
            {t}{types && <span className="num">{n(v ? types[v] ?? 0 : all)}</span>}
          </button>
        ))}
      </div>
      <div className="chips" role="group" aria-label="Источник и статус">
        <button type="button" aria-pressed={!filters.source} onClick={() => onChange({ source: "" })}>Все источники</button>
        {sources.filter((s) => s.records > 0).map((s) => (
          <button key={s.source} type="button" data-src={s.source} aria-pressed={filters.source === s.source} onClick={() => onChange({ source: s.source })}>
            <i style={{ background: sourceColor(keys, s.source) }} />{s.title}
          </button>
        ))}
        <span className="gap" />
        {STATUSES.map(([v, t]) => (
          <button key={v} type="button" data-st={v} aria-pressed={filters.status === v} onClick={() => onChange({ status: v })}>{t}</button>
        ))}
      </div>
    </div>
  );
}

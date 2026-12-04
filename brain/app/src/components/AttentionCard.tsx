import { useEffect, useState } from "react";
import type { Fact, Home } from "../api";
import type { AttTab } from "../App";
import { dm } from "../format";
import { Icon } from "./Icon";
import { SegmentedControl } from "glisse";

const TABS: [AttTab, string][] = [["overdue", "Просрочено"], ["open", "В работе"], ["stale", "Без движения"], ["priorities", "Приоритеты"]];
const EMPTY: Record<AttTab, string> = {
  overdue: "Просроченного нет.", open: "Открытых задач нет.", stale: "Залежавшихся задач нет.", priorities: "Приоритеты не заданы.",
};
const LIMIT = 4;

function Due({ fact }: { fact: Fact }) {
  if (!fact.due) return null;
  return fact.overdue_days
    ? <span className="pill bad">срок {dm(fact.due)}, на {fact.overdue_days} дн.</span>
    : <span className="pill">срок {dm(fact.due)}</span>;
}

export function AttentionCard({ attention, tab, onTab, onDone }: {
  attention: Home["attention"]; tab: AttTab; onTab: (tab: AttTab) => void; onDone: (fact: Fact) => void;
}) {
  const [all, setAll] = useState(false);
  useEffect(() => setAll(false), [tab]);

  const list = attention[tab];
  const shown = all ? list : list.slice(0, LIMIT);
  // «Без движения» показываем, только если там что-то есть.
  const tabs = TABS.filter(([id]) => id !== "stale" || attention.stale.length > 0);

  return (
    <div className="card glass" id="attention">
      <div className="card-head">
        <h3>Требует внимания</h3>
        <SegmentedControl className="gseg" size="sm" aria-label="Что показать" value={tab}
          onValueChange={(v) => onTab(v as typeof tab)}
          items={tabs.map(([id, name]) => ({ value: id, label: <>{name}<span className="num">{attention[id].length}</span></> }))} />
      </div>
      <div id="att-list">
        {shown.length === 0 && <p className="empty">{EMPTY[tab]}</p>}
        {shown.map((fact) => (
          <div className="item" key={fact.id}>
            <div>
              <p>{fact.text}</p>
              <div className="meta">
                <span className="topic">{fact.topic}</span>
                <Due fact={fact} />
                {tab !== "priorities" && <span>висит {fact.age_days} дн.</span>}
              </div>
            </div>
            {tab !== "priorities" && (
              <button className="check" type="button" data-done={fact.id} aria-label="Готово" title="Готово" onClick={() => onDone(fact)}>
                <Icon name="check" />
              </button>
            )}
          </div>
        ))}
        {list.length > shown.length && (
          <button className="more" type="button" onClick={() => setAll(true)}>Показать ещё {list.length - shown.length}</button>
        )}
      </div>
    </div>
  );
}

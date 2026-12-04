import type { TopicFact } from "../api";
import { dm } from "../format";
import { Icon } from "./Icon";
import { Menu } from "./Menu";

export type FactActions = {
  onDone: (fact: TopicFact) => void; onMove: (fact: TopicFact) => void;
  onWrong: (fact: TopicFact) => void; onNoise: (fact: TopicFact) => void; openRecord: (id: number) => void;
};

function Due({ fact }: { fact: TopicFact }) {
  if (!fact.due) return null;
  return fact.overdue_days
    ? <span className="pill bad">срок {dm(fact.due)}, на {fact.overdue_days} дн.</span>
    : <span className="pill">срок {dm(fact.due)}</span>;
}

// Факт на странице темы: пометка части, срок, «Готово» у задач и договорённостей, меню правки.
export function FactRow({ fact, done, actions }: { fact: TopicFact; done: boolean; actions: FactActions }) {
  return (
    <div className="fact" data-fact={fact.id}>
      <div>
        <p>{fact.text}</p>
        <div className="meta">
          {fact.part && <span className="part">{fact.part}</span>}
          <Due fact={fact} />
          {fact.stale && <span className="pill">давно без движения</span>}
          <span>№{fact.id} · {dm(fact.valid_from)}</span>
          {fact.records.length > 0 && (
            <button className="more inline" type="button" onClick={() => actions.openRecord(fact.records[0])}>запись</button>
          )}
        </div>
      </div>
      {done ? (
        <button className="check" type="button" data-done={fact.id} aria-label="Готово" title="Готово" onClick={() => actions.onDone(fact)}>
          <Icon name="check" />
        </button>
      ) : <span />}
      <Menu label="⋯" title="Действия с фактом" className="dots" items={[
        { label: "Перенести в другую тему…", run: () => actions.onMove(fact) },
        { label: "Это ошибка…", run: () => actions.onWrong(fact) },
        { label: "Это шум — убрать", run: () => actions.onNoise(fact) },
      ]} />
    </div>
  );
}

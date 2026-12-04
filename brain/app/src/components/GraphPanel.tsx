import { forwardRef, useEffect, useState } from "react";
import { api } from "../api";
import { dm, n, plural, RECORDS, words } from "../format";
import { isHub, type GNode, type Hub, type Model, type Mode, type Rec, type View } from "../graph/data";
import { NO_FILTERS, toHash, topicHref } from "../route";
import { Icon } from "./Icon";

const KIND: Record<string, string> = {
  project: "Тема · проект", person: "Тема · человек", area: "Тема · область", self: "Тема · о тебе", source: "Записи без темы",
};
const FACTS: [string, string, string] = ["факт", "факта", "фактов"];
const SHOWN = 8, SIMILAR = 6, RELATED = 8;

type Props = {
  node: GNode; data: Model; view: View; mode: Mode; expanded: Set<string>;
  pass: (r: Rec) => boolean; srcColor: (src: number) => string;
  onPick: (id: string) => void; onToggle: (id: string) => void; onCard: (rid: number) => void; onClose: () => void;
};

function RecList({ items, srcColor, onPick }: { items: Rec[]; srcColor: Props["srcColor"]; onPick: Props["onPick"] }) {
  return (
    <ul className="glist">
      {items.map((r) => (
        <li key={r.id}>
          <button type="button" onClick={() => onPick(r.id)}>
            <span className="dot" style={{ background: srcColor(r.src) }} /><span className="t">{r.label}</span><small>{dm(r.date)}</small>
          </button>
        </li>
      ))}
    </ul>
  );
}

// Панель выбранного узла: тема или серый центр — сводка и последние записи, запись — пересказ и похожие.
export const GraphPanel = forwardRef<HTMLElement, Props>(function GraphPanel(props, ref) {
  const { node, onClose } = props;
  return (
    <aside className="gpanel glass" ref={ref} aria-label="Выбранный узел">
      <div className="gp-head">
        <div>
          <div className="kind">{isHub(node) ? KIND[node.tkind] ?? "Тема" : "Запись"}</div>
          <h2>{node.label}</h2>
        </div>
        <button className="check" type="button" aria-label="Снять выбор" title="Снять выбор (Esc)" onClick={onClose}><Icon name="x" /></button>
      </div>
      <div className="gp-body">{isHub(node) ? <HubBody {...props} node={node} /> : <RecBody {...props} node={node} />}</div>
    </aside>
  );
});

function HubBody({ node, data, view, mode, expanded, pass, srcColor, onPick, onToggle }: Props & { node: Hub }) {
  const kids = node.kids.filter(pass).sort((a, b) => b.date.localeCompare(a.date));
  const related = (view.adj.get(node.id) ?? []).filter((l) => l.kind === "shared" || l.kind === "similar")
    .map((l) => ({ hub: data.byId.get(l.s === node.id ? l.t : l.s) as Hub, l }))
    .sort((a, b) => b.l.shared - a.l.shared || b.l.similar - a.l.similar).slice(0, RELATED);
  const split = node.bySource.map(([s]) => [s, kids.filter((r) => r.src === s).length] as const).filter(([, c]) => c > 0);
  const open = expanded.has(node.id);
  const topic = node.kind === "topic";
  return (
    <>
      <p className="nums">
        <span><b>{n(node.count)}</b> {plural(node.count, RECORDS)}{node.count !== node.total && ` из ${n(node.total)}`}</span>
        {topic && <span><b>{n(node.facts)}</b> {plural(node.facts, FACTS)}</span>}
        {node.last && <span>последняя {dm(node.last)}</span>}
      </p>
      <div className="gsplit">{split.map(([s, c]) => <i key={s} style={{ flex: c, background: srcColor(s) }} title={`${data.sources[s].title}: ${n(c)}`} />)}</div>
      <p className="gslegend">{split.slice(0, 5).map(([s, c]) => <span key={s}><i style={{ background: srcColor(s) }} />{data.sources[s].title} {n(c)}</span>)}</p>
      {!topic && (
        <p className="hint">Эти записи пока не отнесены ни к одной теме: из них не извлекли фактов, и их папка не привязана к теме. Привязать папку можно на странице темы в «Проектах».</p>
      )}
      <div className="gp-acts">
        {topic
          ? <a className="btn primary sm" href={topicHref(node.label)}>Открыть тему</a>
          : <a className="btn primary sm" href={toHash({ page: "base", filters: { ...NO_FILTERS, source: node.id.slice(2) } })}>Открыть в «Базе»</a>}
        {mode === "map" && <button className="btn sm" type="button" onClick={() => onToggle(node.id)}>{open ? "Свернуть записи" : "Показать записи"}</button>}
      </div>
      {related.length > 0 && (
        <>
          <h3>Связана с</h3>
          <ul className="glist">
            {related.map(({ hub, l }) => (
              <li key={hub.id}>
                <button type="button" onClick={() => onPick(hub.id)}>
                  <span className={`dot ${hub.kind}`} /><span className="t">{hub.label}</span>
                  <small>{l.shared ? `${n(l.shared)} общ.` : `${n(l.similar)} похож.`}</small>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      <h3>Последние записи</h3>
      <RecList items={kids.slice(0, SHOWN)} srcColor={srcColor} onPick={onPick} />
      {kids.length > SHOWN && <p className="hint">и ещё {words(kids.length - SHOWN, RECORDS)}</p>}
    </>
  );
}

function RecBody({ node, data, pass, srcColor, onPick, onCard }: Props & { node: Rec }) {
  const [summary, setSummary] = useState<string | null | undefined>(undefined);
  useEffect(() => {
    let alive = true;
    setSummary(undefined);
    api.record(node.rid).then((r) => { if (alive) setSummary(r.summary); }, () => { if (alive) setSummary(null); });
    return () => { alive = false; };
  }, [node.rid]);
  const similar = (data.near.get(node.id) ?? []).filter(([id]) => pass(data.byId.get(id) as Rec))
    .sort((a, b) => b[1] - a[1]).slice(0, SIMILAR).map(([id]) => data.byId.get(id) as Rec);
  return (
    <>
      <p className="nums"><span><span className="dot" style={{ background: srcColor(node.src) }} />{data.sources[node.src].title}</span><span>{dm(node.date)}</span></p>
      <div className="gchips">
        {node.hubs.map((id) => {
          const hub = data.byId.get(id) as Hub;
          return <button key={id} type="button" className={hub.kind} onClick={() => onPick(id)}>{hub.kind === "source" ? "Без темы" : hub.label}</button>;
        })}
      </div>
      <h3>Кратко</h3>
      <p className="gsum">{summary === undefined ? "Загружаю…" : summary || "Пересказа пока нет."}</p>
      <div className="gp-acts"><button className="btn primary sm" type="button" onClick={() => onCard(node.rid)}>Открыть карточку</button></div>
      {similar.length > 0 && (
        <>
          <h3>Похожие записи · {similar.length}</h3>
          <RecList items={similar} srcColor={srcColor} onPick={onPick} />
        </>
      )}
    </>
  );
}

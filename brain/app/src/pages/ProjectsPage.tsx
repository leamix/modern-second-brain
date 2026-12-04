import { useEffect, useState } from "react";
import { api, type TopicCard, type TopicList } from "../api";
import { dm, message, n, plural, RECORDS, words } from "../format";
import { FACT_TYPES, FACTS, KIND, PARTS } from "../labels";
import { go, topicHref } from "../route";
import { SegmentedControl } from "glisse";

const FILTERS: [string, string][] = [["all", "Все"], ["project", "Проекты"], ["person", "Люди"], ["area", "Области"]];
const norm = (s: string) => s.toLowerCase().replace(/ё/g, "е");

function Split({ types }: { types: Record<string, number> }) {
  return (
    <div className="split">
      {FACT_TYPES.filter((t) => types[t.type]).map((t) => (
        <i key={t.type} style={{ flex: types[t.type], background: `var(${t.color})` }} title={`${t.title}: ${types[t.type]}`} />
      ))}
    </div>
  );
}

function Card({ topic }: { topic: TopicCard }) {
  return (
    <button type="button" className={`pcard glass${topic.kind === "self" ? " self" : ""}`} onClick={() => go(topicHref(topic.name))}>
      <div>
        <span className="kind">{KIND[topic.kind]?.[0] ?? topic.kind}{topic.parts > 0 && ` · ${words(topic.parts, PARTS)}`}</span>
        <h3>{topic.name}</h3>
      </div>
      <div className="nums">
        <span><b>{n(topic.facts)}</b> {plural(topic.facts, FACTS)}</span>
        {topic.open > 0 && <span><b>{topic.open}</b> в работе</span>}
        {topic.overdue > 0 && <span className="pill bad">{topic.overdue} просрочено</span>}
        {topic.records > 0 && <span><b>{n(topic.records)}</b> {plural(topic.records, RECORDS)}</span>}
      </div>
      <Split types={topic.types} />
      <div className="foot"><span>последнее — {dm(topic.last)}</span></div>
    </button>
  );
}

// «Проекты»: верхние темы фактов — проекты, люди, области; тема «о тебе» первой.
export function ProjectsPage() {
  const [data, setData] = useState<TopicList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [kind, setKind] = useState("all");
  const [q, setQ] = useState("");

  useEffect(() => {
    api.topics().then((d) => { setData(d); setError(null); }).catch((e) => setError(message(e)));
  }, []);

  if (error) return <p className="banner" role="alert">{error}</p>;
  if (!data) return <div className="skel" style={{ height: 320, marginTop: 44 }} aria-busy="true" aria-label="Загрузка" />;
  const count = (k: string) => data.topics.filter((t) => k === "all" || t.kind === k).length;
  const shown = data.topics.filter((t) => (kind === "all" || t.kind === kind) && (!q || norm(t.name).includes(norm(q))));
  const f = data.folders;

  return (
    <>
      <header className="phead rise">
        <p className="crumbs">02 / Проекты</p>
        <h1>Проекты</h1>
        <p className="lede">
          {words(data.topics.length, ["тема", "темы", "тем"])} с актуальными фактами: проекты, люди и области.
          К темам привязано {f.linked} из {words(f.total, ["папки", "папок", "папок"])} — {words(f.linked_records, RECORDS)}.
        </p>
      </header>
      <div className="ptools">
        <SegmentedControl className="gseg" size="md" aria-label="Вид темы" value={kind}
          onValueChange={(v) => setKind(v as typeof kind)}
          items={FILTERS.map(([k, name]) => ({ value: k, label: <>{name}<span className="num">{count(k)}</span></> }))} />
        <input type="search" id="pq" placeholder="Найти тему" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Найти тему" />
        <span className="hint">свежие сверху</span>
      </div>
      <div className="tlegend">
        {FACT_TYPES.map((t) => <span key={t.type}><i style={{ background: `var(${t.color})` }} />{t.title}</span>)}
      </div>
      <div className="pgrid" id="pgrid">
        {shown.map((t) => <Card key={t.name} topic={t} />)}
        {shown.length === 0 && <p className="empty">Таких тем нет.</p>}
      </div>
      <footer />
    </>
  );
}

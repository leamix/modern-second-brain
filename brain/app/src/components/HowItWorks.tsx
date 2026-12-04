import { useEffect, useRef, type ReactNode } from "react";
import type { Home } from "../api";
import type { Step } from "../App";
import { n, plural, words, type Forms } from "../format";
import { Icon } from "./Icon";

export type HowState = { open: boolean; step: Step | null };

const TYPE_COLOR = ["--s1", "--s2", "--s3", "--s4", "--s6", "--s5"];
const FORMS: Record<Step, Forms> = {
  sources: ["источник", "источника", "источников"], records: ["запись", "записи", "записей"],
  facts: ["факт", "факта", "фактов"], topics: ["тема", "темы", "тем"],
};
const dotClass = (s: Home["sources"][number]) => `dot ${s.error ? "err" : s.records ? "" : "off"}`.trim();

function sourceNote(s: Home["sources"][number]): string {
  if (s.error) return "ошибка синхронизации";
  if (!s.records) return "не подключён";
  return s.week ? `+${s.week} за неделю` : `тихо ${s.silent_days ?? "?"} дн.`;
}

function Bars({ rows }: { rows: { key: string; name: ReactNode; value: number; note: string; err?: boolean }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul>
      {rows.map((r) => (
        <li className="brow" key={r.key}>
          <span className="name">{r.name}</span>
          <div className="bar"><i style={{ width: `${Math.round((r.value / max) * 100)}%` }} /></div>
          <span className="num">{n(r.value)}</span>
          <span className={`note${r.err ? " err" : ""}`}>{r.note}</span>
        </li>
      ))}
    </ul>
  );
}

function Detail({ home, step }: { home: Home; step: Step }) {
  const c = home.counts;
  if (step === "sources") {
    return (
      <>
        <h4>Источники</h4>
        <p>База сама забирает новое из подключённых источников. Здесь видно, сколько записей дал каждый и всё ли в порядке.</p>
        <Bars rows={home.sources.map((s) => ({
          key: s.source, name: <><span className={dotClass(s)} />{s.title}</>, value: s.records, note: sourceNote(s), err: !!s.error,
        }))} />
      </>
    );
  }
  if (step === "records") {
    return (
      <>
        <h4>Записи и знания</h4>
        <p>Запись — один разговор, письмо, страница или ролик с коротким пересказом. Из {words(c.records, ["записи", "записей", "записей"])} модель
          извлекла {words(c.knowledge, ["знание", "знания", "знаний"])}: решения, задачи, команды, ошибки. По ним и работает поиск наверху.</p>
      </>
    );
  }
  if (step === "facts") {
    return (
      <>
        <h4>Факты по типам</h4>
        <p>Факт — короткое утверждение, которое верно сейчас. Когда что-то меняется, старый факт заменяется новым, а не копится рядом.</p>
        <div className="split-big">
          {home.fact_types.map((t, i) => <i key={t.type} style={{ flex: t.count, background: `var(${TYPE_COLOR[i % 6]})` }} />)}
        </div>
        <ul className="legend">
          {home.fact_types.map((t, i) => (
            <li key={t.type}><i style={{ background: `var(${TYPE_COLOR[i % 6]})` }} />{t.title}<span className="num">{n(t.count)}</span></li>
          ))}
        </ul>
      </>
    );
  }
  return (
    <>
      <h4>Самые наполненные темы</h4>
      <p>Тема — проект, человек или область. У каждой своя страница с актуальными фактами и задачами.</p>
      <Bars rows={home.topics.top.map((t) => ({ key: t.name, name: t.name, value: t.total, note: words(t.total, FORMS.facts) }))} />
    </>
  );
}

export function HowItWorks({ home, open, step, onChange }: {
  home: Home; open: boolean; step: Step | null; onChange: (state: HowState) => void;
}) {
  const ref = useRef<HTMLDetailsElement>(null);
  // Открыли снаружи (клик по метке синхронизации) — подводим блок в поле зрения.
  useEffect(() => {
    if (open && step) ref.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [open, step]);

  const c = home.counts;
  const wmax = Math.max(1, ...home.weekly.map((w) => w.count));
  const chain: [Step, number][] = [["sources", c.sources_on], ["records", c.records], ["facts", c.facts], ["topics", c.topics]];
  const steps: { id: Step; label: string; value: string; text: string; mini: ReactNode }[] = [
    { id: "sources", label: "Источники", value: `${c.sources_on} из ${c.sources_all}`,
      text: "Откуда берётся: разговоры с ИИ, почта, GitHub, Notion, YouTube, Telegram",
      mini: <div className="mini dots">{home.sources.map((s) => <span key={s.source} className={dotClass(s)} />)}</div> },
    { id: "records", label: "Записи", value: n(c.records), text: "Каждый разговор, письмо или страница — одна запись с пересказом",
      mini: <div className="mini bars">{home.weekly.map((w) => <i key={w.week} style={{ height: `${Math.max(8, Math.round((w.count / wmax) * 100))}%` }} />)}</div> },
    { id: "facts", label: "Факты", value: n(c.facts), text: "Что из этого верно сейчас: состояние дел, решения, задачи",
      mini: <div className="mini split">{home.fact_types.map((t, i) => <i key={t.type} style={{ flex: t.count, background: `var(${TYPE_COLOR[i % 6]})` }} />)}</div> },
    { id: "topics", label: "Темы", value: n(c.topics), text: "Факты разложены по проектам, людям и областям",
      mini: <div className="mini text">{words(home.topics.kinds.project ?? 0, ["проект", "проекта", "проектов"])} · {words(home.topics.kinds.person ?? 0, ["человек", "человека", "человек"])}</div> },
  ];

  return (
    <div className="section rise">
      <div className="sec-head"><h2>Как это устроено</h2></div>
      <details className="card glass fold" id="how" ref={ref} open={open}
        onToggle={(e) => { if (e.currentTarget.open !== open) onChange({ open: e.currentTarget.open, step }); }}>
        <summary>
          <Icon name="chev" className="chev" />
          <div className="chain" id="chain">
            {chain.map(([id, value], i) => (
              <span key={id}>{i > 0 && <span className="ar">→ </span>}<b>{n(value)}</b>{plural(value, FORMS[id])}</span>
            ))}
          </div>
          <span className="hint">ИИ получает тот же срез</span>
        </summary>
        <div className="fold-body">
          <div className="flow" id="flow">
            {steps.map((s) => (
              <button key={s.id} className="step" type="button" data-step={s.id} aria-expanded={s.id === step}
                onClick={() => onChange({ open: true, step: s.id === step ? null : s.id })}>
                <span className="lab">{s.label}</span><strong>{s.value}</strong><p>{s.text}</p>{s.mini}
              </button>
            ))}
          </div>
          {step && <div className="detail" id="detail"><Detail home={home} step={step} /></div>}
        </div>
      </details>
    </div>
  );
}

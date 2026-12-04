import { useEffect, useRef, useState } from "react";
import { api, type RecordCard } from "../api";
import { dm, message, n, sourceColor } from "../format";
import { STATUS_WORD } from "../labels";
import { topicHref } from "../route";
import { turns } from "../turns";
import { Icon } from "./Icon";

// Знания группами — в том же порядке, что фильтр типов в «Базе».
const GROUPS: [string, string][] = [
  ["decision", "Решения"], ["todo", "Задачи"], ["fix", "Исправления"], ["command", "Команды"], ["error", "Ошибки"], ["fact", "Факты"],
];

function Copy({ text, label = "Копировать", className = "copy" }: { text: string; label?: string; className?: string }) {
  const [done, setDone] = useState(false);
  const copy = () => {
    void navigator.clipboard?.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1200); }, () => {});
  };
  return <button className={className} type="button" onClick={copy}>{done ? "Скопировано" : label}</button>;
}

type Section = { key: string; title: string; count?: number };

// Карточка записи боковой панелью: оглавление разделов, кратко, знания по типам, артефакты, разговор, похожие.
export function RecordPanel({ id, sources, onClose, onOpen }: {
  id: number; sources: { source: string }[]; onClose: () => void; onOpen: (id: number) => void;
}) {
  const [rec, setRec] = useState<RecordCard | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [full, setFull] = useState<string | null>(null);
  const [loadingFull, setLoadingFull] = useState(false);
  const [current, setCurrent] = useState("sum");
  const box = useRef<HTMLElement>(null);
  const nav = useRef<HTMLElement>(null);

  useEffect(() => {
    let alive = true;
    setRec(null);
    setFailed(null);
    setFull(null);
    setCurrent("sum");
    box.current?.scrollTo({ top: 0 });
    api.record(id).then((r) => { if (alive) setRec(r); }).catch((e: Error) => { if (alive) setFailed(e.message); });
    return () => { alive = false; };
  }, [id]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [onClose]);

  // На узком экране оглавление шире карточки: держим текущий раздел в поле зрения.
  useEffect(() => {
    const strip = nav.current, btn = strip?.querySelector<HTMLElement>('[aria-current="true"]');
    if (strip && btn) strip.scrollTo({ left: btn.offsetLeft - strip.clientWidth / 2 + btn.offsetWidth / 2, behavior: "smooth" });
  }, [current]);

  const showFull = () => {
    setLoadingFull(true);
    api.recordBody(id).then((b) => setFull(b.body), (e) => setFailed(message(e))).finally(() => setLoadingFull(false));
  };

  // Оглавление прилипает к верху карточки и подсвечивает раздел, который сейчас под ним.
  // Положение раздела считаем от рамки карточки: у прилипшего оглавления offsetTop меняется при прокрутке.
  const below = (sec: HTMLElement) => sec.getBoundingClientRect().top - box.current!.getBoundingClientRect().top;
  const navHeight = () => nav.current?.offsetHeight ?? 0;
  const spy = () => {
    const el = box.current;
    if (!el) return;
    let on = "sum";
    for (const sec of el.querySelectorAll<HTMLElement>("[data-sec]")) if (below(sec) <= navHeight() + 24) on = sec.dataset.sec!;
    // В самом низу последний раздел может не дойти до оглавления — тогда подсвечиваем его.
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 2) on = [...el.querySelectorAll<HTMLElement>("[data-sec]")].pop()?.dataset.sec ?? on;
    setCurrent(on);
  };
  const jump = (key: string) => {
    const el = box.current, sec = el?.querySelector<HTMLElement>(`[data-sec="${key}"]`);
    if (el && sec) el.scrollTo({ top: el.scrollTop + below(sec) - navHeight() - 4, behavior: "smooth" });
  };

  const text = full ?? rec?.preview ?? "";
  const cut = rec !== null && full === null && rec.body_len > rec.preview.length;
  const talk = rec ? turns(text) : null;
  const groups = rec ? [...GROUPS, ...[...new Set(rec.atoms.map((a) => a.type))].filter((t) => !GROUPS.some(([g]) => g === t)).map((t) => [t, t || "Прочее"] as [string, string])]
    .map(([type, title]) => ({ type, title, items: rec.atoms.filter((a) => a.type === type).map((a) => a.text) }))
    .filter((g) => g.items.length > 0) : [];
  const art = rec?.artifacts;
  const artCount = art ? art.links.length + art.files.length + art.commands.length : 0;
  const sections: Section[] = rec ? [
    { key: "sum", title: "Кратко" },
    ...(rec.atoms.length ? [{ key: "atoms", title: "Знания", count: rec.atoms.length }] : []),
    ...(artCount ? [{ key: "art", title: "Артефакты", count: artCount }] : []),
    { key: "talk", title: talk ? "Разговор" : "Текст" },
    ...(rec.similar.length ? [{ key: "sim", title: "Похожие", count: rec.similar.length }] : []),
  ] : [];

  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="rp" ref={box} onScroll={spy} role="dialog" aria-modal="true" aria-label="Карточка записи">
        <div className="rp-head">
          <div>
            {rec && (
              <div className="meta">
                <span className="dot" style={{ background: sourceColor(sources, rec.source) }} />
                <span>{rec.source_title}</span>
                {rec.project && <span className="topic">{rec.project.name}</span>}
                <span>{dm(rec.updated_at)}</span>
              </div>
            )}
            <h2>{rec ? rec.title : failed ? "Запись не открылась" : "Загрузка…"}</h2>
          </div>
          <button className="check" type="button" aria-label="Закрыть" title="Закрыть (Esc)" onClick={onClose}><Icon name="x" /></button>
        </div>
        {failed && <p className="banner">{failed}</p>}
        {rec && (
          <>
            <div className="rp-acts">
              {rec.source_url
                ? <a className="btn sm" href={rec.source_url} target="_blank" rel="noopener noreferrer">Открыть источник<Icon name="out" /></a>
                : rec.location && <Copy text={rec.location} label="Копировать путь к файлу" className="btn sm" />}
            </div>
            <nav className="rp-tabs" ref={nav} aria-label="Разделы карточки">
              {sections.map((s) => (
                <button key={s.key} type="button" aria-current={current === s.key} onClick={() => jump(s.key)}>
                  {s.title}{s.count ? <span className="num">{n(s.count)}</span> : null}
                </button>
              ))}
            </nav>

            <section data-sec="sum">
              {rec.status === "wait" && <p className="notice">Карточки пока нет: запись в очереди на пересказ.</p>}
              {rec.status === "err" && <p className="notice err">Модель не смогла пересказать эту запись: {rec.error}. Попробует ещё раз в одном из следующих прогонов.</p>}
              <h3>Кратко</h3>
              {rec.summary ? <p>{rec.summary}</p> : <p className="hint">Пересказа нет.</p>}
              {rec.facts.length > 0 && (
                <>
                  <h4>Факты из этой записи</h4>
                  <ul>{rec.facts.map((f) => (
                    <li key={f.id}><a className="ty tlink" href={topicHref(f.topic)}>{f.topic}</a>{f.text}{STATUS_WORD[f.status] && <span className="hint"> — {STATUS_WORD[f.status]}</span>}</li>
                  ))}</ul>
                </>
              )}
              {rec.questions.length > 0 && (<><h4>Как это будут искать</h4><ul>{rec.questions.map((q) => <li key={q}>{q}</li>)}</ul></>)}
            </section>

            {groups.length > 0 && (
              <section data-sec="atoms">
                <h3>Знания · {n(rec.atoms.length)}</h3>
                {groups.map((g) => (
                  <div key={g.type} className="grp">
                    <h4>{g.title} <span className="num">{g.items.length}</span></h4>
                    <ul>{g.items.map((x, i) => <li key={i}>{x}</li>)}</ul>
                  </div>
                ))}
              </section>
            )}

            {art && artCount > 0 && (
              <section data-sec="art">
                <h3>Артефакты · {n(artCount)}</h3>
                {art.links.length > 0 && (
                  <>
                    <h4>Ссылки <span className="num">{art.links.length}</span></h4>
                    <ul className="arts">{art.links.map((l) => (
                      <li key={l.url}>
                        <a href={l.url} target="_blank" rel="noopener noreferrer"><span className="host">{l.host}</span><span className="path">{l.path}</span></a>
                        <Copy text={l.url} />
                      </li>
                    ))}</ul>
                  </>
                )}
                {art.files.length > 0 && (
                  <>
                    <h4>Файлы <span className="num">{art.files.length}</span></h4>
                    <ul className="arts">{art.files.map((f) => <li key={f}><code>{f}</code><Copy text={f} /></li>)}</ul>
                  </>
                )}
                {art.commands.length > 0 && (
                  <>
                    <h4>Команды <span className="num">{art.commands.length}</span></h4>
                    <ul className="arts">{art.commands.map((c) => <li key={c}><code>{c}</code><Copy text={c} /></li>)}</ul>
                  </>
                )}
                <p className="hint">Собраны по всему тексту записи и её знаниям.</p>
              </section>
            )}

            <section data-sec="talk">
              <h3>{talk ? "Разговор" : "Текст"} · {n(rec.body_len)} знаков</h3>
              {cut && (
                <p className="hint">
                  Здесь первые {n(rec.preview.length)} знаков.{" "}
                  <button className="link" type="button" disabled={loadingFull} onClick={showFull}>{loadingFull ? "Загружаю…" : "Показать целиком"}</button>
                </p>
              )}
              {talk
                ? talk.map((t, i) => (
                  <div key={i} className={"turn" + (t.me ? " me" : "") + (t.who ? "" : " pre")}>
                    {t.who && <p className="who">{t.me ? "Ты" : t.who}{t.when && <span>{t.when}</span>}</p>}
                    <div className="txt">{t.text}</div>
                  </div>
                ))
                : <pre>{text}{cut && "…"}</pre>}
              {cut && talk && <p className="hint">…дальше — по кнопке «Показать целиком» выше.</p>}
            </section>

            {rec.similar.length > 0 && (
              <section data-sec="sim">
                <h3>Похожие записи</h3>
                <ul>{rec.similar.map((s) => <li key={s.id}><button className="sim" type="button" onClick={() => onOpen(s.id)}>{s.title}</button></li>)}</ul>
              </section>
            )}
          </>
        )}
      </aside>
    </>
  );
}

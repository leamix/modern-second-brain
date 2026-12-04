import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, type Home, type SearchResult } from "../api";
import { dm, n, RECORDS, sourceColor, words } from "../format";
import { Icon } from "./Icon";

const TYPES: [string, string][] = [["", "Всё"], ["decision", "Решения"], ["todo", "Задачи"], ["fix", "Исправления"],
  ["command", "Команды"], ["error", "Ошибки"], ["fact", "Факты"]];
const DAYS: [number, string][] = [[0, "Любое время"], [7, "Неделя"], [30, "Месяц"], [365, "Год"]];
export const TYPE_WORD: Record<string, string> = {
  decision: "решение", todo: "задача", fix: "исправление", command: "команда", error: "ошибка", fact: "факт",
};
const DELAY = 150;

// Подсветка: те же усечённые формы слов, по которым ищет сервер (search.query_terms).
function highlight(text: string, query: string): ReactNode {
  const terms = query.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter((w) => w.length >= 3)
    .map((w) => (w.length >= 6 ? w.slice(0, -2) : w.length >= 4 ? w.slice(0, -1) : w));
  if (!terms.length) return text;
  const re = new RegExp(`(${terms.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})[\\p{L}\\p{N}-]*`, "giu");
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(re)) {
    const at = m.index ?? 0;
    out.push(text.slice(last, at), <mark key={at}>{m[0]}</mark>);
    last = at + m[0].length;
  }
  out.push(text.slice(last));
  return out;
}

export function SearchHero({ home, query = "", onOpen }: { home: Home; query?: string; onOpen: (id: number) => void }) {
  const [q, setQ] = useState(query);
  const [type, setType] = useState("");
  const [days, setDays] = useState(0);
  const [source, setSource] = useState("");
  const [open, setOpen] = useState(false);
  const [found, setFound] = useState<SearchResult | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [cur, setCur] = useState(-1);
  const input = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const text = q.trim();

  // Запрос пришёл из адреса (#?q=…, кнопка «Найти упоминания» на странице темы) — сразу ищем.
  useEffect(() => {
    if (!query) return;
    setQ(query);
    setOpen(true);
    input.current?.focus();
  }, [query]);

  // Запрос уходит через 150 мс после последнего нажатия; ответ на устаревший запрос отменяется.
  useEffect(() => {
    if (!text) { setFound(null); setFailed(null); return; }
    const ctl = new AbortController();
    const timer = setTimeout(() => {
      api.search({ q: text, type, days, source }, ctl.signal)
        .then((r) => { setFound(r); setFailed(null); setCur(-1); })
        .catch((e: Error) => { if (e.name !== "AbortError") setFailed(e.message); });
    }, DELAY);
    return () => { clearTimeout(timer); ctl.abort(); };
  }, [text, type, days, source]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const typing = document.activeElement instanceof HTMLInputElement || document.activeElement instanceof HTMLTextAreaElement;
      if ((e.key === "/" && !typing) || (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey))) {
        e.preventDefault();
        input.current?.focus();
      }
      if (e.key === "Escape") { setOpen(false); input.current?.blur(); }
    };
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", key);
    document.addEventListener("mousedown", outside);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("mousedown", outside); };
  }, []);

  const items = found?.items ?? [];
  const pick = (id: number) => { setOpen(false); onOpen(id); };
  const onKey = (e: React.KeyboardEvent) => {
    if (!items.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setCur((cur + 1) % items.length); }
    if (e.key === "ArrowUp") { e.preventDefault(); setCur((cur - 1 + items.length) % items.length); }
    if (e.key === "Enter") pick(items[Math.max(cur, 0)].id);
  };
  const connected = home.sources.filter((s) => s.records > 0);
  const c = home.counts;

  return (
    <div className="hero rise">
      <h1>Что вспомнить?</h1>
      <p className="sub">
        {words(c.records, RECORDS)} из {words(c.sources_on, ["источника", "источников", "источников"])}: разговоры с ИИ, почта, GitHub, Notion, YouTube, Telegram
      </p>
      <div className="finder" id="finder" role="search" ref={box}>
        <Icon name="search" />
        <input id="q" ref={input} type="search" autoComplete="off" placeholder="Например: рилс субтитры" aria-label="Поиск по базе"
          value={q} onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} onKeyDown={onKey} />
        <kbd>/</kbd>
        {open && text && (
          <div className="panel" id="panel">
            <div className="sf" id="sf">
              <div>{TYPES.map(([v, name]) => <button key={v} type="button" data-f="type" data-v={v} aria-pressed={type === v} onClick={() => setType(v)}>{name}</button>)}</div>
              <div>{DAYS.map(([v, name]) => <button key={v} type="button" data-f="days" data-v={v} aria-pressed={days === v} onClick={() => setDays(v)}>{name}</button>)}</div>
              <div>
                <button type="button" data-f="source" data-v="" aria-pressed={source === ""} onClick={() => setSource("")}>Все источники</button>
                {connected.map((s) => (
                  <button key={s.source} type="button" data-f="source" data-v={s.source} aria-pressed={source === s.source} onClick={() => setSource(s.source)}>
                    <i style={{ background: sourceColor(home.sources, s.source) }} />{s.title}
                  </button>
                ))}
              </div>
            </div>
            <ul className="res" id="res">
              {failed && <li className="none">{failed}</li>}
              {!failed && found && items.length === 0 && <li className="none">Ничего не нашлось. Попробуй убрать фильтры или изменить запрос.</li>}
              {!failed && items.map((r, i) => (
                <li key={r.id}>
                  <button type="button" data-id={r.id} className={i === cur ? "cur" : ""} onClick={() => pick(r.id)}>
                    <b><i style={{ background: sourceColor(home.sources, r.source) }} /><span>{highlight(r.title, text)}</span></b>
                    {r.atom && <p><span className="ty">{TYPE_WORD[r.atom.type] ?? r.atom.type}</span>{highlight(r.atom.text, text)}</p>}
                    <small>{r.source_title}{r.project && ` · ${r.project}`} · {dm(r.updated_at)}</small>
                  </button>
                </li>
              ))}
            </ul>
            <div className="pfoot">
              <span id="pcount">
                {found && found.total > items.length ? `показано ${items.length} из ${n(found.total)}${found.capped ? "+" : ""}` : found && found.total ? words(found.total, RECORDS) : ""}
              </span>
              <span>↑↓ выбрать · Enter открыть · Esc закрыть</span>
            </div>
          </div>
        )}
      </div>
      {home.week_topics.length > 0 && (
        <div className="quick" id="quick">
          <span>Темы недели</span>
          {home.week_topics.map((t) => (
            <button key={t} type="button" onClick={() => { setQ(t); setOpen(true); input.current?.focus(); }}>{t}</button>
          ))}
        </div>
      )}
    </div>
  );
}

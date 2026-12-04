import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Feed, type Sources, type Sync, type TopicList } from "../api";
import { FeedCard } from "../components/FeedCard";
import { FeedFilters } from "../components/FeedFilters";
import { SourcesCard } from "../components/SourcesCard";
import type { ToastState } from "../components/Toast";
import { message, n, plural, RECORDS, words } from "../format";
import { toHash, type BaseFilters } from "../route";

const POLL = 3000, START_LIMIT = 20000, WATCH_LIMIT = 30 * 60 * 1000;
const KNOWLEDGE: [string, string, string] = ["знание", "знания", "знаний"];
const running = (s: Sync | null) => s?.state === "sync" || s?.state === "summarize";

function dayLabel(iso: string): string {
  const d = new Date(iso), today = new Date();
  today.setHours(0, 0, 0, 0);
  const day = new Date(d);
  day.setHours(0, 0, 0, 0);
  const diff = Math.round((today.getTime() - day.getTime()) / 864e5);
  if (diff === 0) return "Сегодня";
  if (diff === 1) return "Вчера";
  return d.toLocaleDateString("ru-RU", { day: "numeric", month: "long", ...(d.getFullYear() !== today.getFullYear() && { year: "numeric" }) }).replace(" г.", "");
}

// «База»: источники с синхронизацией и лента всех записей со знаниями, фильтры — в адресе.
export function BasePage({ filters, notify, openRecord }: {
  filters: BaseFilters; notify: (t: ToastState) => void; openRecord: (id: number) => void;
}) {
  const [feed, setFeed] = useState<Feed | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [more, setMore] = useState(false);
  const [types, setTypes] = useState<Record<string, number> | null>(null);
  const [topics, setTopics] = useState<TopicList["all"]>([]);
  const [sources, setSources] = useState<Sources | null>(null);
  const [run, setRun] = useState<Sync | null>(null);
  const [starting, setStarting] = useState(false);
  const watch = useRef<{ baseline: string | null; since: number; saw: boolean } | null>(null);

  const apply = useCallback((next: Partial<BaseFilters>, replace = false) => {
    const hash = toHash({ page: "base", filters: { ...filters, ...next } });
    if (replace) location.replace(hash); else location.hash = hash;
  }, [filters]);

  const loadFeed = useCallback(async (signal?: AbortSignal) => {
    try {
      setFeed(await api.feed(filters, 0, signal));
      setError(null);
    } catch (e) {
      if ((e as Error).name === "AbortError") return;
      // Тема из адреса пропала (переименовали, слили) — сбрасываем её и говорим об этом.
      if (e instanceof ApiError && e.status === 400 && filters.topic && e.message.startsWith("темы")) {
        notify({ text: `Темы «${filters.topic}» нет` });
        location.replace(toHash({ page: "base", filters: { ...filters, topic: "" } }));
        return;
      }
      setError(message(e));
    }
  }, [filters, notify]);
  const loadSources = useCallback(() => api.sources().then(setSources).catch((e) => setError(message(e))), []);

  useEffect(() => {
    const ctl = new AbortController();
    void loadFeed(ctl.signal);
    return () => ctl.abort();
  }, [loadFeed]);
  useEffect(() => {
    void loadSources();
    api.feedTypes().then(setTypes).catch(() => undefined);
    api.topics().then((d) => setTopics(d.all)).catch(() => undefined);
    api.status().then(setRun).catch(() => undefined);
  }, [loadSources]);

  // Пока идёт синхронизация — спрашиваем состояние раз в 3 секунды; закончилась — перечитываем ленту и источники.
  useEffect(() => {
    if (!starting && !running(run)) return;
    const id = setInterval(async () => {
      try {
        const s = await api.status();
        setRun(s);
        const w = watch.current;
        if (w && running(s)) w.saw = true;
        // Задача запустилась, но синхронизация так и не началась — не ждём её полчаса.
        if (w && !w.saw && !running(s) && s.finished_at === w.baseline && Date.now() - w.since > START_LIMIT) {
          watch.current = null;
          setStarting(false);
          notify({ text: "Синхронизация не началась. Проверь задачу расписания или запусти в терминале: brain sync" });
          return;
        }
        if (!running(s) && (!w || s.finished_at !== w.baseline || Date.now() - w.since > WATCH_LIMIT)) {
          watch.current = null;
          setStarting(false);
          void loadSources();
          void loadFeed();
          api.feedTypes().then(setTypes).catch(() => undefined);
        }
      } catch { /* сервер недоступен — повторим на следующем шаге */ }
    }, POLL);
    return () => clearInterval(id);
  }, [starting, run, loadSources, loadFeed, notify]);

  const sync = async () => {
    setStarting(true);
    watch.current = { baseline: run?.finished_at ?? null, since: Date.now(), saw: false };
    try {
      notify({ text: (await api.startSync()).message });
    } catch (e) {
      setStarting(false);
      watch.current = null;
      notify({ text: message(e) });
    }
  };
  const loadMore = async () => {
    if (!feed) return;
    setMore(true);
    try {
      const next = await api.feed(filters, feed.items.length);
      setFeed({ ...feed, items: [...feed.items, ...next.items] });
    } catch (e) {
      notify({ text: `Не получилось догрузить: ${message(e)}` });
    } finally {
      setMore(false);
    }
  };
  const copy = async () => {
    try {
      const md = await api.feedMarkdown(filters);
      await navigator.clipboard.writeText(md.markdown);
      notify({ text: md.truncated ? `Скопированы первые 200 из ${n(md.total)} записей` : `Скопировано: ${words(md.total, RECORDS)}` });
    } catch (e) {
      notify({ text: `Не получилось скопировать: ${message(e)}` });
    }
  };

  const days: [string, Feed["items"]][] = [];
  for (const item of feed?.items ?? []) {
    const label = dayLabel(item.updated_at);
    if (days.length && days[days.length - 1][0] === label) days[days.length - 1][1].push(item);
    else days.push([label, [item]]);
  }
  const keys = (sources?.items ?? []).map((s) => ({ source: s.source }));
  const full = Boolean(filters.type || filters.q);
  const filtered = Object.values(filters).some(Boolean);
  const connected = sources?.items.filter((s) => s.records > 0).length ?? 0;

  return (
    <>
      <header className="phead rise">
        <p className="crumbs">03 / База</p>
        <h1>База</h1>
        <p className="lede">
          {sources ? `${words(sources.items.reduce((s, x) => s + x.records, 0), RECORDS)} из ${words(connected, ["источника", "источников", "источников"])} — весь архив. ` : ""}
          У каждой записи — знания, которые модель из неё вынесла: решения, задачи, исправления, команды.
        </p>
      </header>
      {error && <p className="banner" role="alert">{error}</p>}
      {sources && <SourcesCard data={sources} run={run} starting={starting} onSync={() => void sync()} />}
      <FeedFilters filters={filters} types={types} topics={topics} sources={sources?.items ?? []} onChange={apply} />
      {feed ? (
        <div id="feed">
          <div className="bcount">
            <span>{words(feed.total, RECORDS)}, {words(feed.knowledge, KNOWLEDGE)} — свежие сверху</span>
            {feed.total > 0 && <button className="btn" type="button" id="copy" onClick={() => void copy()}>Скопировать как Markdown</button>}
          </div>
          {days.map(([label, list]) => (
            <div className="day" key={label}>
              <h3>{label}</h3>
              {list.map((item) => <FeedCard key={item.id} item={item} full={full} sources={keys} openRecord={openRecord} />)}
            </div>
          ))}
          {feed.total === 0 && (
            <p className="empty">
              Ничего не нашлось.{" "}
              {filtered && <button className="more inline" type="button" onClick={() => apply({ q: "", topic: "", days: 0, type: "", source: "", status: "" })}>Сбросить фильтры</button>}
            </p>
          )}
          {feed.items.length < feed.total && (
            <button className="more" type="button" id="more" disabled={more} onClick={() => void loadMore()}>
              Показать ещё {Math.min(40, feed.total - feed.items.length)} {plural(Math.min(40, feed.total - feed.items.length), RECORDS)}
            </button>
          )}
        </div>
      ) : !error && <div className="skel" style={{ height: 320, marginTop: 20 }} aria-busy="true" aria-label="Загрузка" />}
      <footer />
    </>
  );
}

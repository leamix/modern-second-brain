import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { GraphPanel } from "../components/GraphPanel";
import { Icon } from "../components/Icon";
import type { ToastState } from "../components/Toast";
import { dm, message, n, RECORDS, sourceVar, words } from "../format";
import { find, isHub, model, passer, unplace, visible, type GNode, type Mode, type Model, type View } from "../graph/data";
import { createScene, webglOk, type Labels, type Scene } from "../graph/scene";
import { toHash, type GraphState } from "../route";
import { SegmentedControl } from "glisse";

const STORE = "brain.graph.v2";
const PERIODS: [number, string][] = [[0, "Всё время"], [365, "Год"], [91, "3 месяца"], [31, "Месяц"]];
const TOPICS: [string, string, string] = ["тема", "темы", "тем"];
const GROUPS: [string, string, string] = ["группа", "группы", "групп"];
const LINKS: [string, string, string] = ["связь", "связи", "связей"];
const RESULTS = 9;

type Handlers = {
  click: (x: GNode) => void; select: (id: string | null) => void; hover: (x: GNode | null) => void; save: () => void;
  colorVar: (x: GNode) => string; inset: () => { right: number; bottom: number };
};
type Saved = { expanded: string[]; labels: Labels; pos: Partial<Record<Mode, Record<string, number[]>>> };
function load(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(STORE) ?? "null");
    if (s && typeof s === "object") return { expanded: Array.isArray(s.expanded) ? s.expanded : [], labels: s.labels === "all" ? "all" : "big", pos: s.pos ?? {} };
  } catch { /* повреждённое сохранение — начинаем заново */ }
  return { expanded: [], labels: "big", pos: {} };
}

// «Граф»: темы фактов и записи вокруг них в 3D. Режим, выбор и фильтры — в адресе; раскрытые темы и раскладка — в браузере.
export default function GraphPage({ graph, sources, notify, openRecord }: {
  graph: GraphState; sources: string[]; notify: (t: ToastState) => void; openRecord: (id: number) => void;
}) {
  const gl = useMemo(webglOk, []);
  const [data, setData] = useState<Model | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [lost, setLost] = useState(false);
  const [ready, setReady] = useState(0);
  const [view, setView] = useState<View | null>(null);
  const saved = useRef<Saved>(load());
  const [expanded, setExpanded] = useState(() => new Set(saved.current.expanded));
  const [labels, setLabels] = useState<Labels>(saved.current.labels);
  const [q, setQ] = useState("");
  const [cur, setCur] = useState(0);
  const [qOpen, setQOpen] = useState(false);
  const [fOpen, setFOpen] = useState(false);
  const stage = useRef<HTMLElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  const scene = useRef<Scene | null>(null);
  const shown = useRef<{ mode: Mode | null; filter: string; fly: string }>({ mode: null, filter: "", fly: "" });

  useEffect(() => {
    let alive = true;
    setError(null);
    api.graph().then((d) => { if (alive) setData(model(d)); }, (e) => { if (alive) setError(message(e)); });
    return () => { alive = false; };
  }, [attempt]);
  useEffect(() => {
    document.body.classList.add("graph-on");
    return () => document.body.classList.remove("graph-on");
  }, []);

  // Адрес разбирается заново при каждом переходе: сравниваем фильтр строкой, иначе граф пересобирался бы на каждый выбор.
  const offKey = graph.off.join(",");
  const off = useMemo(() => new Set(offKey.split(",").map((k) => data?.sources.findIndex((s) => s.source === k) ?? -1).filter((i) => i >= 0)), [data, offKey]);
  const pass = useMemo(() => passer(graph.days, off), [graph.days, off]);
  const nav = useCallback((next: Partial<GraphState>, replace = false) => {
    const hash = toHash({ page: "graph", graph: { ...graph, ...next } });
    if (replace) location.replace(hash); else location.hash = hash;
  }, [graph]);
  const srcColor = useCallback((src: number) => `var(${sourceVar(sources.map((source) => ({ source })), data?.sources[src]?.source ?? "")})`, [sources, data]);

  // Обработчики сцены читают свежее состояние страницы через ссылку: сцена создаётся один раз.
  const handlers = useRef<Handlers>({
    click: () => {}, select: () => {}, hover: () => {}, save: () => {}, colorVar: () => "--color-ink-subtle", inset: () => ({ right: 0, bottom: 0 }),
  });
  handlers.current = {
    click: (x) => {
      if (isHub(x) && graph.mode === "map" && !expanded.has(x.id)) setExpanded((e) => new Set(e).add(x.id));
      if (x.id !== graph.node) nav({ node: x.id });
    },
    select: (id) => { if ((id ?? "") !== graph.node) nav({ node: id ?? "" }, id === null); },
    hover: (x) => {
      const t = tip.current;
      if (!t) return;
      t.hidden = !x;
      if (!x) return;
      const more = isHub(x) && graph.mode === "map" && !expanded.has(x.id) ? " · нажми, чтобы раскрыть" : "";
      t.replaceChildren(x.label, Object.assign(document.createElement("small"), {
        textContent: isHub(x) ? `${words(x.count, RECORDS)}${more}` : `${data?.sources[x.src].title ?? ""} · ${dm(x.date)}`,
      }));
    },
    save: () => {
      if (!scene.current || !shown.current.mode) return;
      const mode = shown.current.mode;
      saved.current.pos[mode] = { ...saved.current.pos[mode], ...scene.current.positions() };
      saved.current.expanded = [...expanded];
      saved.current.labels = labels;
      try { localStorage.setItem(STORE, JSON.stringify(saved.current)); } catch { /* квота или приватный режим */ }
    },
    colorVar: (x) => (isHub(x) ? (x.kind === "topic" ? "--color-accent" : "--color-ink-subtle")
      : sourceVar(sources.map((source) => ({ source })), data?.sources[x.src]?.source ?? "")),
    inset: () => {
      const p = panel.current;
      if (!p) return { right: 0, bottom: 0 };
      return innerWidth > 760 ? { right: p.offsetWidth + 14, bottom: 0 } : { right: 0, bottom: p.offsetHeight + 8 };
    },
  };

  // Сцена: одна на страницу, заново — после потери WebGL-контекста.
  useEffect(() => {
    if (!data || !gl || lost || !host.current) return;
    const s = createScene(host.current, {
      onClick: (x) => handlers.current.click(x),
      onBackground: () => handlers.current.select(null),
      onHover: (x) => handlers.current.hover(x),
      onStop: () => handlers.current.save(),
      onLost: () => setLost(true),
      colorVar: (x) => handlers.current.colorVar(x),
      inset: () => handlers.current.inset(),
    });
    scene.current = s;
    shown.current = { mode: null, filter: "", fly: "" };
    setReady((r) => r + 1);
    const onHide = () => handlers.current.save();
    addEventListener("pagehide", onHide);
    return () => {
      handlers.current.save();
      removeEventListener("pagehide", onHide);
      s.dispose();
      scene.current = null;
    };
  }, [data, gl, lost]);

  // Видимый граф: режим, фильтры, раскрытые темы. Новый режим — новая раскладка, новый фильтр — вписать заново.
  useEffect(() => {
    const s = scene.current;
    if (!data || !s) return;
    const filter = `${graph.days}|${offKey}`;
    const was = shown.current;
    if (was.mode && was.mode !== graph.mode) { handlers.current.save(); unplace(data); }
    const v = visible(data, graph.mode, expanded, pass);
    s.setData(v, { mode: graph.mode, saved: saved.current.pos[graph.mode] ?? {}, fit: was.mode !== graph.mode || was.filter !== filter });
    shown.current = { ...was, mode: graph.mode, filter };
    setView(v);
  }, [data, ready, graph.mode, graph.days, offKey, expanded, pass]);

  useEffect(() => { scene.current?.setLabels(labels); handlers.current.save(); }, [labels, ready]);
  useEffect(() => { handlers.current.save(); }, [expanded]);

  const found = useMemo(() => (data && view ? find(data, q, pass) : []), [data, view, q, pass]);
  const marked = useMemo(() => (found.length ? new Set(found.map((x) => x.id).filter((id) => view?.adj.has(id))) : null), [found, view]);

  // Выбор из адреса: скрытую на карте запись раскрываем, пропавший или отфильтрованный узел снимаем.
  useEffect(() => {
    if (!data || !view || !scene.current) return;
    const id = graph.node;
    if (id && !view.adj.has(id)) {
      const x = data.byId.get(id);
      if (x && !isHub(x) && graph.mode === "map" && pass(x)) {
        setExpanded((e) => new Set(e).add(x.hubs[0]));
        return;
      }
      if (!x) notify({ text: `Узла «${id.slice(2)}» на графе нет` });
      nav({ node: "" }, true);
      return;
    }
    scene.current.focus({ sel: id || null, marked, fly: !!id && shown.current.fly !== id });
    shown.current.fly = id;
  }, [data, view, graph.node, graph.mode, marked, pass, nav, notify]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape" && graph.node && !document.querySelector(".rp")) nav({ node: "" }, true); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [graph.node, nav]);
  useEffect(() => {
    const onFull = () => setTimeout(() => scene.current?.fit(), 50);
    document.addEventListener("fullscreenchange", onFull);
    return () => document.removeEventListener("fullscreenchange", onFull);
  }, []);
  useEffect(() => {
    const close = (e: MouseEvent) => {
      const t = e.target as Element;
      if (t.isConnected && !t.closest(".gfilters")) setFOpen(false);
      if (!t.closest(".gsearch")) setQOpen(false);
    };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, []);

  const pick = (x: GNode | undefined) => {
    if (!x) return;
    setQOpen(false);
    handlers.current.click(x);
  };
  const toggleSource = (key: string) => nav({ off: graph.off.includes(key) ? graph.off.filter((k) => k !== key) : [...graph.off, key] });
  const relayout = () => {
    if (!data || !scene.current) return;
    delete saved.current.pos[graph.mode];
    unplace(data);
    scene.current.setData(visible(data, graph.mode, expanded, pass), { mode: graph.mode, saved: {}, fit: true });
  };

  if (!gl || lost) {
    return (
      <section className="gstage">
        <div className="gmsg">
          <h2>3D недоступен в этом браузере</h2>
          <p>Граф рисуется через WebGL: включи аппаратное ускорение или открой панель в Chrome или Safari.</p>
          {lost && <button className="btn" type="button" onClick={() => setLost(false)}>Перезагрузить граф</button>}
        </div>
      </section>
    );
  }

  const node = graph.node && view?.adj.has(graph.node) ? data!.byId.get(graph.node)! : null;
  const hubsShown = view?.nodes.filter(isHub) ?? [];
  const topicsShown = hubsShown.filter((h) => h.kind === "topic").length;
  const recsShown = (view?.nodes.length ?? 0) - hubsShown.length;
  const usedSources = [...new Set(view?.nodes.filter((x) => !isHub(x)).map((x) => (x as { src: number }).src))];
  const perSource = data ? data.sources.map((_, i) => data.recs.filter((r) => r.src === i).length) : [];
  const filters = (graph.days ? 1 : 0) + (graph.off.length ? 1 : 0);

  return (
    <section className="gstage" ref={stage}>
      <div className="gcanvas" ref={host} role="img" aria-label="Граф тем и записей"
        onPointerMove={(e) => { const t = tip.current; if (t && !t.hidden) { t.style.left = `${Math.min(innerWidth - t.offsetWidth - 8, e.clientX + 14)}px`; t.style.top = `${e.clientY + 16}px`; } }}
        onPointerLeave={() => { if (tip.current) tip.current.hidden = true; }} />
      <div className="gbar">
        <div className="gsearch">
          <Icon name="search" />
          <input id="gq" type="search" placeholder="Найти тему или запись" autoComplete="off" aria-label="Поиск по графу" value={q}
            onChange={(e) => { setQ(e.target.value); setCur(0); setQOpen(true); }} onFocus={() => setQOpen(true)}
            onKeyDown={(e) => {
              if (e.key === "Enter") pick(found[cur]);
              if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                setCur((c) => Math.max(0, Math.min(Math.min(found.length, RESULTS) - 1, c + (e.key === "ArrowDown" ? 1 : -1))));
              }
              if (e.key === "Escape") { e.stopPropagation(); setQ(""); e.currentTarget.blur(); }
            }} />
          {qOpen && q.trim().length >= 2 && (
            <ul className="gres glass" id="gres">
              {found.slice(0, RESULTS).map((x, i) => (
                <li key={x.id}>
                  <button type="button" className={i === cur ? "on" : ""} onClick={() => pick(x)}>
                    <span className={`dot ${x.kind}`} style={isHub(x) ? undefined : { background: srcColor(x.src) }} />
                    <span className="t">{x.label}</span><small>{isHub(x) ? words(x.count, RECORDS) : dm(x.date)}</small>
                  </button>
                </li>
              ))}
              {found.length > RESULTS && <li className="hint">Всего совпадений: {n(found.length)} — подсвечены на графе</li>}
              {!found.length && <li className="hint">Ничего не нашлось{filters ? " — попробуй снять фильтры" : ""}</li>}
            </ul>
          )}
        </div>
        <SegmentedControl className="gseg" size="md" aria-label="Что показать" value={graph.mode}
          onValueChange={(v) => nav({ mode: v as typeof graph.mode })}
          items={[
            { value: "map", label: <span title="Темы и записи без темы, сгруппированные по источнику">Карта</span> },
            { value: "all", label: <span title="Каждая запись отдельной точкой">Все записи</span> },
          ]} />
        <div className="gfilters">
          <button className="gbtn glass" type="button" id="gfbtn" aria-expanded={fOpen} onClick={() => setFOpen(!fOpen)}>
            Фильтры{filters > 0 && <span className="num">{filters}</span>}
          </button>
          {fOpen && data && (
            <div className="gpop glass">
              <h4>Период</h4>
              <div className="gperiods">
                {PERIODS.map(([d, t]) => <button key={d} type="button" aria-pressed={graph.days === d} onClick={() => nav({ days: d })}>{t}</button>)}
              </div>
              <h4>Источники</h4>
              {data.sources.map((s, i) => (
                <label key={s.source}>
                  <input type="checkbox" checked={!graph.off.includes(s.source)} onChange={() => toggleSource(s.source)} />
                  <i style={{ background: srcColor(i) }} />{s.title}<small>{n(perSource[i])}</small>
                </label>
              ))}
              <button className="link" type="button" onClick={() => nav({ days: 0, off: [] })}>Сбросить фильтры</button>
            </div>
          )}
        </div>
        <span className="sp" />
        <button className="gbtn glass" type="button" onClick={() => setLabels(labels === "big" ? "all" : "big")} title="Подписи у всех тем или только у крупных">
          Подписи: {labels === "big" ? "крупные" : "все темы"}
        </button>
        <button className="gbtn glass" type="button" onClick={() => scene.current?.fit()} title="Показать весь граф">Вписать</button>
        <button className="gbtn glass" type="button" aria-label="Во весь экран" title="Во весь экран"
          onClick={() => (document.fullscreenElement ? document.exitFullscreen() : stage.current?.requestFullscreen?.())}>
          <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4H4v5M15 4h5v5M20 15v5h-5M4 15v5h5" /></svg>
        </button>
      </div>

      {node && data && view && (
        <GraphPanel ref={panel} node={node} data={data} view={view} mode={graph.mode} expanded={expanded} pass={pass} srcColor={srcColor}
          onPick={(id) => pick(data.byId.get(id))}
          onToggle={(id) => setExpanded((e) => { const next = new Set(e); if (!next.delete(id)) next.add(id); return next; })}
          onCard={openRecord} onClose={() => nav({ node: "" }, true)} />
      )}

      <div className="gfoot">
        {view && (
          <p className="glegend glass">
            <span><i className="topic" />тема</span><span><i className="source" />записи без темы</span>
            {graph.mode === "map" && <><span><i className="line shared" />общие записи</span><span><i className="line similar" />похожие записи</span></>}
            {usedSources.map((s) => <span key={s}><i style={{ background: srcColor(s) }} />{data!.sources[s].title}</span>)}
          </p>
        )}
        {data && !data.hubs.some((h) => h.kind === "topic") && <p className="glegend glass">Тем пока нет: они появятся, когда из записей извлекутся факты.</p>}
        {view && (
          <p className="gstat glass" id="gstat">
            {graph.mode === "map"
              ? <><b>{words(topicsShown, TOPICS)}</b> и {words(hubsShown.length - topicsShown, GROUPS)} без темы{recsShown > 0 && ` · раскрыто ${words(recsShown, RECORDS)}`}</>
              : <><b>{words(recsShown, RECORDS)}</b> · {words(view.links.filter((l) => l.kind === "kw").length, LINKS)} по ключевым словам</>}
            <button className="link" type="button" onClick={relayout}>Разложить заново</button>
          </p>
        )}
      </div>

      {error && (
        <div className="gmsg"><p className="banner">{error}</p><button className="btn" type="button" onClick={() => setAttempt((a) => a + 1)}>Повторить</button></div>
      )}
      {!data && !error && <p className="gmsg hint">Загружаю граф…</p>}
      {view && view.nodes.length === 0 && (
        <div className="gmsg"><p>Ничего не нашлось. Сбрось фильтры</p><button className="btn" type="button" onClick={() => nav({ days: 0, off: [] })}>Сбросить фильтры</button></div>
      )}
      <div className="gtip glass" ref={tip} hidden />
    </section>
  );
}

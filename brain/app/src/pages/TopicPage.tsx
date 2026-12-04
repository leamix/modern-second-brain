import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type TopicFact, type TopicPage as Page } from "../api";
import { Confirm, Dialog, Prompt } from "../components/Dialog";
import { FactRow, type FactActions } from "../components/FactRow";
import { Menu, type MenuItem } from "../components/Menu";
import type { ToastState } from "../components/Toast";
import { TopicPicker } from "../components/TopicPicker";
import { TopicRecords } from "../components/TopicRecords";
import { dm, message, n, plural, RECORDS, words } from "../format";
import { FACTS, KIND, STATUS_WORD } from "../labels";
import { go, topicHref } from "../route";

type Modal =
  | { kind: "rename" } | { kind: "parent" } | { kind: "type" } | { kind: "merge" }
  | { kind: "move"; fact: TopicFact } | { kind: "wrong"; fact: TopicFact } | null;

const BLOCKS: { type: string; title: string; done: boolean; limit: number }[] = [
  { type: "state", title: "Состояние", done: false, limit: 6 }, { type: "decision", title: "Решения", done: false, limit: 5 },
  { type: "task", title: "Задачи", done: true, limit: 5 }, { type: "agreement", title: "Договорённости", done: true, limit: 5 },
  { type: "priority", title: "Приоритеты", done: false, limit: 5 }, { type: "idea", title: "Идеи", done: false, limit: 4 },
];
const LEFT = ["state", "decision"];

function Block({ list, title, done, limit, type, actions }: {
  list: TopicFact[]; title: string; done: boolean; limit: number; type: string; actions: FactActions;
}) {
  const [all, setAll] = useState(false);
  const shown = all ? list : list.slice(0, limit);
  return (
    <div className="card glass" id={`t-${type}`}>
      <div className="card-head"><h3>{title}</h3><span className="hint">{list.length}</span></div>
      {shown.map((f) => <FactRow key={f.id} fact={f} done={done} actions={actions} />)}
      {list.length > shown.length && <button className="more" type="button" onClick={() => setAll(true)}>Показать ещё {list.length - shown.length}</button>}
    </div>
  );
}

// Страница темы: что верно сейчас, записи и история; правка темы и фактов с «Вернуть», где это возможно.
export function TopicPage({ name, sources, notify, openRecord }: {
  name: string; sources: string[]; notify: (t: ToastState) => void; openRecord: (id: number) => void;
}) {
  const [page, setPage] = useState<Page | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);
  const [modal, setModal] = useState<Modal>(null);

  const load = useCallback(async () => {
    try {
      const p = await api.topic(name);
      setPage(p);
      setError(null);
      // Открыли по синониму — в адресе каноническое имя.
      if (p.name !== name) history.replaceState(null, "", location.pathname + location.search + topicHref(p.name));
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) setMissing(true);
      else setError(message(e));
    }
  }, [name]);
  useEffect(() => { void load(); }, [load]);

  if (missing) {
    return (
      <header className="phead rise">
        <p className="crumbs"><a href="#projects">Проекты</a></p>
        <h1>Такой темы нет</h1>
        <p className="lede">Возможно, её переименовали или слили с другой. <a href="#projects">Все темы</a></p>
      </header>
    );
  }
  if (error) return <p className="banner" role="alert">{error}</p>;
  if (!page) return <div className="skel" style={{ height: 320, marginTop: 44 }} aria-busy="true" aria-label="Загрузка" />;

  const close = () => setModal(null);
  // Действие → перечитать страницу (или перейти к теме follow) → уведомление; undo — обратное действие для «Вернуть».
  const run = async (action: () => Promise<unknown>, text: string, undo?: () => Promise<unknown>, follow?: string) => {
    try {
      await action();
      if (follow && follow !== page.name) go(topicHref(follow));
      else await load();
      notify({
        text,
        action: undo && {
          label: "Вернуть",
          run: () => { undo().then(() => load()).catch((e) => notify({ text: `Не получилось вернуть: ${message(e)}` })); },
        },
      });
    } catch (e) {
      notify({ text: `Не получилось: ${message(e)}` });
    }
  };

  const actions: FactActions = {
    openRecord,
    onDone: (f) => run(() => api.setStatus(f.id, "done"), "Задача закрыта", () => api.setStatus(f.id, "active")),
    onNoise: (f) => run(() => api.setStatus(f.id, "dropped"), `Факт №${f.id} убран как шум`, () => api.setStatus(f.id, "active")),
    onWrong: (f) => setModal({ kind: "wrong", fact: f }),
    onMove: (f) => setModal({ kind: "move", fact: f }),
  };
  const items: MenuItem[] = [
    { label: "Переименовать…", run: () => setModal({ kind: "rename" }) },
    { label: "Сделать частью другой темы…", run: () => setModal({ kind: "parent" }) },
    ...(page.parent ? [{ label: `Отделить от «${page.parent}»`, run: () => void run(
      () => api.setParent(page.name, null), `«${page.name}» теперь самостоятельная тема`, () => api.setParent(page.name, page.parent)) }] : []),
    ...(page.kind !== "self" ? [{ label: "Сменить вид…", run: () => setModal({ kind: "type" }) }] : []),
    "sep",
    { label: "Слить с другой темой…", run: () => setModal({ kind: "merge" }), danger: true },
  ];
  const open = [...(page.facts.task ?? []), ...(page.facts.agreement ?? [])];
  const over = open.filter((f) => f.overdue_days).length;
  const decisions = page.facts.decision?.length ?? 0;
  const active = Object.values(page.facts).reduce((sum, list) => sum + list.length, 0);
  const scroll = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  const block = (b: typeof BLOCKS[number]) => page.facts[b.type]?.length
    ? <Block key={b.type} list={page.facts[b.type]} title={b.title} done={b.done} limit={b.limit} type={b.type} actions={actions} />
    : null;

  return (
    <>
      <header className="phead rise">
        <p className="crumbs">
          <a href="#projects">Проекты</a>
          {page.parent && <> / <a href={topicHref(page.parent)}>{page.parent}</a></>} / {KIND[page.kind]?.[0] ?? page.kind}
        </p>
        <div className="thead">
          <div>
            <h1>{page.name}</h1>
            <div className="tmeta">
              {page.aliases.length > 0 && <span>Синонимы: {page.aliases.join(", ")}</span>}
              {page.last && <span>Последнее — <b>{dm(page.last)}</b></span>}
            </div>
          </div>
          <Menu label="Править тему ▾" title="Править тему" items={items} />
        </div>
        {page.parts.length > 0 && (
          <div className="parts">
            {page.parts.map((p) => <button key={p.name} type="button" onClick={() => go(topicHref(p.name))}>{p.name}<span>{p.facts}</span></button>)}
          </div>
        )}
      </header>

      <div className="stats glass rise" id="tstats">
        <button type="button" className={over ? "bad" : ""} onClick={() => scroll("t-task")}><strong>{over}</strong><span>{plural(over, ["задача просрочена", "задачи просрочены", "задач просрочено"])}</span></button>
        <button type="button" onClick={() => scroll("t-task")}><strong>{open.length}</strong><span>в работе</span></button>
        <button type="button" onClick={() => scroll("t-decision")}><strong>{decisions}</strong><span>{plural(decisions, ["решение", "решения", "решений"])}</span></button>
        <button type="button" onClick={() => scroll("t-records")}><strong>{n(page.records.total)}</strong><span>{plural(page.records.total, RECORDS)}</span></button>
      </div>

      <div className="section rise">
        <div className="sec-head"><h2>Что верно сейчас</h2></div>
        {active === 0 ? <p className="empty">Актуальных фактов нет.</p> : (
          <div className="cols-1-1">
            <div className="stack">{BLOCKS.filter((b) => LEFT.includes(b.type)).map(block)}</div>
            <div className="stack">{BLOCKS.filter((b) => !LEFT.includes(b.type)).map(block)}</div>
          </div>
        )}
      </div>

      <TopicRecords page={page} sources={sources} notify={notify} openRecord={openRecord} reload={load} />

      {page.history.length > 0 && (
        <div className="section rise">
          <div className="sec-head"><h2>История</h2></div>
          <details className="card glass fold">
            <summary><span className="chain">{words(page.history.length, ["факт закрыт или заменён", "факта закрыты или заменены", "фактов закрыты или заменены"])}</span></summary>
            <div className="fold-body">
              {page.history.map((f) => (
                <div className="fact" key={f.id}>
                  <div>
                    <p>{f.text}</p>
                    <div className="meta">
                      {f.part && <span className="part">{f.part}</span>}
                      <span className={`pill ${f.status === "done" ? "ok" : ""}`.trim()}>{STATUS_WORD[f.status] ?? f.status}</span>
                      <span>№{f.id} · {dm(f.closed_at ?? f.valid_from)}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </details>
        </div>
      )}
      <footer />

      {modal?.kind === "rename" && (
        <Prompt title="Переименовать тему" text="Старое имя останется синонимом: ИИ и поиск по-прежнему найдут тему по нему."
          value={page.name} ok="Переименовать" onClose={close}
          onOk={async (to) => {
            const res = await api.renameTopic(page.name, to);
            const from = page.name, now = res.name ?? to;
            close();
            go(topicHref(now));
            notify({ text: `Тема переименована в «${now}»`, action: { label: "Вернуть", run: () => {
              api.renameTopic(now, from).then(() => go(topicHref(from))).catch((e) => notify({ text: `Не получилось вернуть: ${message(e)}` }));
            } } });
          }} />
      )}
      {modal?.kind === "parent" && (
        <TopicPicker title="Сделать частью" ok="Готово" exclude={[page.name, ...page.parts.map((p) => p.name)]}
          text={`«${page.name}» станет частью выбранной темы: её факты будут видны и на странице родителя.`} onClose={close}
          onPick={(to) => { close(); void run(() => api.setParent(page.name, to), `«${page.name}» теперь часть «${to}»`, () => api.setParent(page.name, page.parent)); }} />
      )}
      {modal?.kind === "type" && (
        <Dialog title="Вид темы" text={`Сейчас: ${(KIND[page.kind]?.[0] ?? page.kind).toLowerCase()}.`} onClose={close}>
          <ul className="dlist">
            {["project", "person", "area"].map((k) => (
              <li key={k}><button type="button" className={k === page.kind ? "on" : ""} onClick={() => {
                close();
                if (k !== page.kind) void run(() => api.setKind(page.name, k), `Вид темы: ${KIND[k][0].toLowerCase()}`, () => api.setKind(page.name, page.kind));
              }}><span>{KIND[k][0]}</span></button></li>
            ))}
          </ul>
          <div className="row"><button className="btn" type="button" onClick={close}>Отмена</button></div>
        </Dialog>
      )}
      {modal?.kind === "merge" && (
        <TopicPicker title="Слить с другой темой" ok="Слить" danger exclude={[page.name]} onClose={close}
          text={`Все ${words(active, FACTS)} «${page.name}» переедут в выбранную тему, имя «${page.name}» станет её синонимом. Отменить слияние нельзя.`}
          onPick={(to) => { close(); void run(() => api.mergeTopic(page.name, to), `«${page.name}» влита в «${to}»`, undefined, to); }} />
      )}
      {modal?.kind === "move" && (
        <TopicPicker title="Перенести факт" ok="Перенести" exclude={[modal.fact.topic]} onClose={close}
          text={`Факт №${modal.fact.id} переедет в выбранную тему вместе со ссылками на записи.`}
          onPick={(to) => {
            const f = modal.fact;
            close();
            void run(() => api.moveFact(f.id, to), `Факт №${f.id} перенесён в «${to}»`, () => api.moveFact(f.id, f.topic));
          }} />
      )}
      {modal?.kind === "wrong" && (
        <Confirm title="Это ошибка?" ok="Пометить ошибкой" onClose={close}
          text={`Факт №${modal.fact.id} уйдёт в историю как ошибка. Если он заменил более старый факт, тот снова станет актуальным. Отменить это нельзя.`}
          onOk={() => { const f = modal.fact; close(); void run(() => api.setStatus(f.id, "wrong"), `Факт №${f.id} помечен ошибкой`); }} />
      )}
    </>
  );
}

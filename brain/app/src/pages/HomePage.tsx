import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Fact, type Home, type Sync } from "../api";
import type { AttTab } from "../App";
import { Activity } from "../components/Activity";
import { AttentionCard } from "../components/AttentionCard";
import { ChangesCard } from "../components/ChangesCard";
import { HowItWorks, type HowState } from "../components/HowItWorks";
import { SearchHero } from "../components/SearchHero";
import { StatStrip } from "../components/StatStrip";
import type { ToastState } from "../components/Toast";
import { message } from "../format";

function Skeleton() {
  return (
    <div aria-busy="true" aria-label="Загрузка">
      <div className="skel" style={{ height: 180, marginTop: 44 }} />
      <div className="skel" style={{ height: 56, marginTop: 28 }} />
      <div className="skel" style={{ height: 320, marginTop: 28 }} />
    </div>
  );
}

// «Сегодня»: поиск, показатели, задачи, изменения, активность и устройство базы.
export function HomePage({ sync, query, how, onHow, notify, openRecord }: {
  sync: Sync | null; query: string; how: HowState; onHow: (state: HowState) => void;
  notify: (toast: ToastState) => void; openRecord: (id: number) => void;
}) {
  const [home, setHome] = useState<Home | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<AttTab>("overdue");
  const picked = useRef(false);

  const load = useCallback(async () => {
    try {
      const data = await api.home();
      setHome(data);
      setError(null);
      if (!picked.current) {
        picked.current = true;
        setTab(data.attention.overdue.length ? "overdue" : "open");
      }
    } catch (e) {
      setError(message(e));
    }
  }, []);

  // Первая загрузка и каждая закончившаяся синхронизация.
  const finished = sync?.finished_at ?? null;
  useEffect(() => { void load(); }, [load, finished]);

  // Сервер недоступен — пробуем снова раз в 5 секунд.
  useEffect(() => {
    if (!error) return;
    const id = setInterval(() => { void load(); }, 5000);
    return () => clearInterval(id);
  }, [error, load]);

  // «Готово»: задача сразу уходит из списка; не получилось — возвращаем и говорим об этом.
  const closeTask = async (fact: Fact) => {
    const without = (list: Fact[]) => list.filter((f) => f.id !== fact.id);
    setHome((h) => h && {
      ...h, attention: { ...h.attention, overdue: without(h.attention.overdue), open: without(h.attention.open), stale: without(h.attention.stale) },
    });
    try {
      await api.setStatus(fact.id, "done");
      notify({
        text: "Задача закрыта",
        action: {
          label: "Вернуть",
          run: () => {
            api.setStatus(fact.id, "active").catch((e) => notify({ text: `Не получилось вернуть задачу: ${message(e)}` })).finally(() => void load());
          },
        },
      });
    } catch (e) {
      notify({ text: `Не получилось закрыть задачу: ${message(e)}` });
      void load();
    }
  };
  const toChanges = () => document.getElementById("changes")?.scrollIntoView({ behavior: "smooth", block: "center" });

  return (
    <>
      {error && <p className="banner" role="alert">{error}</p>}
      {home ? (
        <>
          <SearchHero home={home} query={query} onOpen={openRecord} />
          <StatStrip home={home} tab={tab} onTab={setTab} onWeek={toChanges} />
          <div className="section rise">
            <div className="sec-head"><h2>Сейчас</h2></div>
            <div className="grid cols-2-1">
              <AttentionCard attention={home.attention} tab={tab} onTab={setTab} onDone={closeTask} />
              <ChangesCard changes={home.changes} />
            </div>
          </div>
          <Activity home={home} />
          <HowItWorks home={home} open={how.open} step={how.step} onChange={onHow} />
          <footer />
        </>
      ) : (
        !error && <Skeleton />
      )}
    </>
  );
}

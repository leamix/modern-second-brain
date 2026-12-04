import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { api, type Sync } from "./api";
import type { HowState } from "./components/HowItWorks";
import { RecordPanel } from "./components/RecordPanel";
import { Toast, type ToastState } from "./components/Toast";
import { Shell } from "./components/Shell";
import { HomePage } from "./pages/HomePage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { TopicPage } from "./pages/TopicPage";
import { BasePage } from "./pages/BasePage";
import { SetupPage } from "./pages/SetupPage";
import { go, pageOf, parseHash, toHash, type Route } from "./route";

// Граф с Three.js — отдельный файл сборки: грузится при первом открытии раздела.
const GraphPage = lazy(() => import("./pages/GraphPage"));

export type AttTab = "overdue" | "open" | "stale" | "priorities";
export type Step = "sources" | "records" | "facts" | "topics";

export function App() {
  const [route, setRoute] = useState<Route>(() => parseHash(location.hash));
  const [sync, setSync] = useState<Sync | null>(null);
  const [how, setHow] = useState<HowState>({ open: false, step: null });
  const [toast, setToast] = useState<ToastState | null>(null);
  const [setupStep, setSetupStep] = useState(0);
  const closeToast = useCallback(() => setToast(null), []);

  useEffect(() => {
    const onHash = () => { setRoute(parseHash(location.hash)); };
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);
  // Новая страница — сверху; открытие и закрытие карточки записи прокрутку не трогают.
  const pageKey = route.page === "topic" ? `topic:${route.name}` : route.page;
  useEffect(() => { scrollTo(0, 0); }, [pageKey]);

  // Состояние синхронизации — раз в 30 секунд, на любой странице: метка в шапке и перечитывание «Сегодня».
  useEffect(() => {
    let alive = true;
    const tick = () => api.status().then((s) => { if (alive) setSync(s); }).catch(() => undefined);
    void tick();
    const id = setInterval(tick, 30000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  // Пока настройка не пройдена, любой адрес ведёт на «Настройку».
  const needed = sync?.setup_needed ?? false;
  useEffect(() => { if (needed && route.page !== "setup") go("#setup"); }, [needed, route.page]);
  // «Готово»: сначала новое состояние (настройка больше не нужна), потом «База» с прогрессом синхронизации.
  const setupDone = useCallback(() => {
    api.status().then(setSync).catch(() => undefined).finally(() => go("#base"));
  }, []);

  const page = pageOf(route);
  const openRecord = (id: number) => go(toHash(page, id));
  const closeRecord = () => {
    history.replaceState(null, "", location.pathname + location.search + toHash(page));
    setRoute({ ...route, record: null });
  };
  // Метка синхронизации в шапке ведёт к источникам в «Базе».
  const toSources = () => go("#base");

  return (
    <>
      <Shell sync={sync} page={route.page} onSync={toSources} setupStep={needed ? setupStep : null}>
      <main className={route.page === "graph" ? "gmain" : "wrap"}>
        {route.page === "home" && (
          <HomePage sync={sync} query={route.q} how={how} onHow={setHow} notify={setToast} openRecord={openRecord} />
        )}
        {route.page === "projects" && <ProjectsPage />}
        {route.page === "setup" && <SetupPage notify={setToast} onStep={setSetupStep} onDone={setupDone} />}
        {route.page === "base" && <BasePage filters={route.filters} notify={setToast} openRecord={openRecord} />}
        {route.page === "graph" && (
          <Suspense fallback={<p className="gmsg hint">Загружаю граф…</p>}>
            <GraphPage graph={route.graph} sources={sync?.sources ?? []} notify={setToast} openRecord={openRecord} />
          </Suspense>
        )}
        {route.page === "topic" && (
          <TopicPage key={route.name} name={route.name} sources={sync?.sources ?? []} notify={setToast} openRecord={openRecord} />
        )}
      </main>
      </Shell>
      {route.record !== null && (
        <RecordPanel id={route.record} sources={(sync?.sources ?? []).map((source) => ({ source }))} onClose={closeRecord} onOpen={openRecord} />
      )}
      {toast && <Toast {...toast} onClose={closeToast} />}
    </>
  );
}

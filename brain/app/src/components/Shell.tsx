// Оболочка в стиле Glisse: плавающий стеклянный сайдбар слева, страница прокручивается под ним.
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  SearchField, Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel,
  SidebarHeader, SidebarInset, SidebarMenu, SidebarMenuButton, SidebarMenuItem, SidebarProvider, SidebarTrigger, Switch,
} from "glisse";
import type { Sync } from "../api";
import { dm, hm, plural } from "../format";
import { go, type Route } from "../route";

const THEME_KEY = "brain.theme";

function syncLabel(sync: Sync): string {
  if (sync.state === "sync" || sync.state === "summarize") return "Идёт синхронизация";
  if (!sync.finished_at) return "Синхронизации ещё не было";
  return `Обновлено ${dm(sync.finished_at)}, ${hm(sync.finished_at)}`;
}

// Значки разделов — линейные 1,5px, как остальные значки панели.
const ICONS: Record<string, ReactNode> = {
  home: <><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></>,
  projects: <><rect x="3.5" y="5" width="17" height="14" rx="2.5" /><path d="M3.5 9.5h17" /></>,
  base: <><ellipse cx="12" cy="6.5" rx="7.5" ry="3" /><path d="M4.5 6.5v11c0 1.66 3.36 3 7.5 3s7.5-1.34 7.5-3v-11" /><path d="M4.5 12c0 1.66 3.36 3 7.5 3s7.5-1.34 7.5-3" /></>,
  setup: <><path d="M4 7h10M18 7h2M4 17h4M12 17h8" /><circle cx="16" cy="7" r="2" /><circle cx="10" cy="17" r="2" /></>,
  graph: <><circle cx="6" cy="7" r="2.2" /><circle cx="18" cy="6" r="2.2" /><circle cx="12" cy="17.5" r="2.2" /><path d="m8 7.8 8-1.3M7.2 8.9l3.7 6.6M16.9 7.9l-3.8 7.7" /></>,
};
const icon = (name: string) => (
  <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>
);

const SECTIONS: { label: string; items: { value: string; title: string; hash: string }[] }[] = [
  { label: "Обзор", items: [{ value: "home", title: "Сегодня", hash: "#" }, { value: "projects", title: "Проекты", hash: "#projects" }] },
  { label: "Архив", items: [{ value: "base", title: "База", hash: "#base" }, { value: "graph", title: "Граф", hash: "#graph" }] },
  { label: "Система", items: [{ value: "setup", title: "Настройки", hash: "#setup" }] },
];

// setupStep — пока идёт первая настройка: вместо разделов «Настройка · шаг N из 5» (0 — всё готово).
export function Shell({ sync, page, onSync, setupStep, children }: {
  sync: Sync | null; page: Route["page"]; onSync: () => void; setupStep: number | null; children: ReactNode;
}) {
  // По умолчанию тёмная: стекло Glisse рассчитано на неё.
  const [theme, setTheme] = useState<string>(() => localStorage.getItem(THEME_KEY) ?? "dark");
  const [q, setQ] = useState("");
  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);

  const dark = theme === "dark";
  const setDark = (on: boolean) => {
    const next = on ? "dark" : "light";
    localStorage.setItem(THEME_KEY, next);
    setTheme(next);
  };
  const search = (e: FormEvent) => {
    e.preventDefault();
    const text = q.trim();
    if (text) go(`#?q=${encodeURIComponent(text)}`);
  };
  const current = page === "topic" ? "projects" : page;
  const errors = sync?.errors.length ?? 0;

  return (
    <SidebarProvider className="shell">
      <Sidebar value={current} onValueChange={(v) => go(SECTIONS.flatMap((s) => s.items).find((i) => i.value === v)?.hash ?? "#")}>
        <SidebarHeader>
          <div className="sb-brand">
            <span className="sb-word">Второй мозг</span>
            <span className="sb-ver num">brain</span>
            <SidebarTrigger />
          </div>
          {setupStep === null && (
            <form onSubmit={search}>
              <SearchField aria-label="Поиск по архиву" placeholder="Поиск" value={q} onValueChange={setQ} />
            </form>
          )}
        </SidebarHeader>
        <SidebarContent>
          {setupStep !== null && (
            <p className="sb-step" id="sbstep">Настройка · <b>{setupStep ? `шаг ${setupStep} из 5` : "всё готово"}</b></p>
          )}
          {setupStep === null && SECTIONS.map((section) => (
            <SidebarGroup key={section.label}>
              <SidebarGroupLabel>{section.label}</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {section.items.map((item) => (
                    <SidebarMenuItem key={item.value}>
                      <SidebarMenuButton value={item.value}>{icon(item.value)}<span>{item.title}</span></SidebarMenuButton>
                    </SidebarMenuItem>
                  ))}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          ))}
        </SidebarContent>
        <SidebarFooter>
          {sync && (
            <button className="sb-sync" type="button" onClick={onSync} title="Когда обновлялись данные и состояние источников">
              <span className={`dot${errors ? " err" : ""}`} />
              <span>
                {syncLabel(sync)}
                {errors > 0 && <em> · {errors} {plural(errors, ["ошибка", "ошибки", "ошибок"])}</em>}
              </span>
            </button>
          )}
          <label className="sb-theme">
            <span>Тёмная тема</span>
            <Switch aria-label="Тёмная тема" checked={dark} onCheckedChange={setDark} />
          </label>
        </SidebarFooter>
      </Sidebar>
      <SidebarInset className="inset">
        {children}
      </SidebarInset>
    </SidebarProvider>
  );
}

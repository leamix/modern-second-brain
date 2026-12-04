import { useEffect, useState } from "react";
import { api, type FolderLink, type FreeFolder, type TopicPage } from "../api";
import { dm, message, monthName, RECORDS, sourceColor, words } from "../format";
import { go, toHash } from "../route";
import { Dialog } from "./Dialog";
import type { ToastState } from "./Toast";

const STEP = 12;

function why(f: FolderLink, topic: string): string {
  const base = f.origin === "manual" ? "привязана вручную" : f.origin === "name" ? "имя совпадает с темой"
    : `${f.votes?.[0]} из ${f.votes?.[1]} фактов о теме`;
  return f.topic !== topic ? `${base} · ${f.topic}` : base;
}

function FolderDialog({ onPick, onClose }: { onPick: (f: FreeFolder) => void; onClose: () => void }) {
  const [items, setItems] = useState<FreeFolder[] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  useEffect(() => { api.folders().then((d) => setItems(d.items)).catch((e) => setFailed(message(e))); }, []);
  return (
    <Dialog title="Привязать папку" text="Записи из папки появятся на странице темы. Здесь папки и репозитории без темы, больше записей — выше." onClose={onClose}>
      {failed && <p className="derr" role="alert">{failed}</p>}
      <ul className="dlist">
        {(items ?? []).map((f) => (
          <li key={f.key}><button type="button" onClick={() => onPick(f)}><span>{f.name}</span><small>{words(f.records, RECORDS)}{f.manual ? " · отвязана" : ""}</small></button></li>
        ))}
        {items && items.length === 0 && <li className="empty">Все папки уже привязаны к темам.</li>}
      </ul>
      <div className="row"><button className="btn" type="button" onClick={onClose}>Отмена</button></div>
    </Dialog>
  );
}

// Записи темы: привязанные папки (с причиной и отвязкой) и записи по месяцам, свежие сверху.
export function TopicRecords({ page, sources, notify, openRecord, reload }: {
  page: TopicPage; sources: string[]; notify: (t: ToastState) => void; openRecord: (id: number) => void; reload: () => Promise<void>;
}) {
  const [limit, setLimit] = useState(STEP);
  const [picking, setPicking] = useState(false);
  const colors = sources.map((source) => ({ source }));

  const change = async (action: () => Promise<unknown>, text: string, undo: () => Promise<unknown>) => {
    try {
      await action();
      await reload();
      notify({ text, action: { label: "Вернуть", run: () => { undo().then(reload).catch((e) => notify({ text: `Не получилось вернуть: ${message(e)}` })); } } });
    } catch (e) {
      notify({ text: `Не получилось: ${message(e)}` });
    }
  };
  const unlink = (f: FolderLink) => change(() => api.linkFolder(f.key, null), `Папка ${f.name} отвязана`,
    () => (f.origin === "manual" ? api.linkFolder(f.key, f.topic) : api.resetFolder(f.key)));
  const link = (f: FreeFolder) => {
    setPicking(false);
    void change(() => api.linkFolder(f.key, page.name), `Папка ${f.name} привязана к «${page.name}»`,
      () => (f.manual ? api.linkFolder(f.key, null) : api.resetFolder(f.key)));
  };

  const items = page.records.items.slice(0, limit);
  const months: [string, typeof items][] = [];
  for (const r of items) {
    const m = monthName(r.updated_at);
    if (months.length && months[months.length - 1][0] === m) months[months.length - 1][1].push(r);
    else months.push([m, [r]]);
  }
  const hidden = page.records.items.length - items.length;

  return (
    <div className="section rise" id="t-records">
      <div className="sec-head"><h2>Записи</h2></div>
      <div className="card glass">
        <div className="card-head">
          <h3>Записи по теме</h3>
          <button className="link" type="button" id="mentions" onClick={() => go(toHash({ page: "home", q: page.name }))}>Найти упоминания в архиве →</button>
        </div>
        <div className="folders">
          {page.folders.map((f) => (
            <span className="folder" key={f.key} title={why(f, page.name)}>
              {f.name} <small>{f.records} · {why(f, page.name)}</small>
              <button type="button" data-unlink={f.key} aria-label={`Отвязать папку ${f.name}`} onClick={() => void unlink(f)}>✕</button>
            </span>
          ))}
          <button className="addf" type="button" id="addf" onClick={() => setPicking(true)}>+ Привязать папку</button>
        </div>
        <p className="note">
          {page.from_facts ? `${words(page.from_facts, RECORDS)} — источники фактов темы` : "Факты темы не ссылаются на записи"}
          {page.folders.length > 0 && ", остальные — из привязанных папок"}. Записи из Notion, Telegram и почты попадают сюда только через факты.
        </p>
        {items.length === 0 && <p className="empty">Привязанных записей нет. Найди упоминания в архиве или привяжи папку.</p>}
        {months.map(([m, list]) => (
          <div key={m}>
            <p className="month">{m}</p>
            {list.map((r) => (
              <button type="button" className="rec" key={r.id} data-rec={r.id} onClick={() => openRecord(r.id)}>
                <i style={{ background: sourceColor(colors, r.source) }} />
                <div><b>{r.title}</b><small>{r.source_title}{r.folder && ` · ${r.folder}`}</small></div>
                <span>{dm(r.updated_at)}</span>
              </button>
            ))}
          </div>
        ))}
        {hidden > 0 && <button className="more" type="button" onClick={() => setLimit(limit + 50)}>Показать ещё {Math.min(hidden, 50)}</button>}
        {page.records.total > page.records.items.length && (
          <p className="note">Показаны {page.records.items.length} самых свежих из {page.records.total}.</p>
        )}
      </div>
      {picking && <FolderDialog onPick={link} onClose={() => setPicking(false)} />}
    </div>
  );
}

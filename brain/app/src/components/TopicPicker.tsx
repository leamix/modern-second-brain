import { useEffect, useState, type ReactNode } from "react";
import { api, type TopicList } from "../api";
import { message, words } from "../format";
import { FACTS } from "../labels";
import { Dialog } from "./Dialog";

// Выбор темы с поиском: перенос факта, родитель, слияние. Список — все темы базы, части с отступом.
export function TopicPicker({ title, text, exclude, ok, danger = false, onPick, onClose }: {
  title: string; text: ReactNode; exclude: string[]; ok: string; danger?: boolean;
  onPick: (name: string) => void; onClose: () => void;
}) {
  const [all, setAll] = useState<TopicList["all"] | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [chosen, setChosen] = useState<string | null>(null);
  useEffect(() => { api.topics().then((d) => setAll(d.all)).catch((e) => setFailed(message(e))); }, []);
  const norm = (s: string) => s.toLowerCase().replace(/ё/g, "е");
  const list = (all ?? []).filter((t) => !exclude.includes(t.name) && norm(t.name).includes(norm(q)));

  return (
    <Dialog title={title} text={text} onClose={onClose}>
      <input id="tq" autoFocus placeholder="Название темы" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Найти тему" />
      {failed && <p className="derr" role="alert">{failed}</p>}
      <ul className="dlist">
        {list.map((t) => (
          <li key={t.name}>
            <button type="button" className={t.name === chosen ? "on" : ""} style={{ paddingLeft: 10 + t.depth * 14 }}
              onClick={() => setChosen(t.name)} onDoubleClick={() => onPick(t.name)}>
              <span>{t.name}</span><small>{words(t.facts, FACTS)}</small>
            </button>
          </li>
        ))}
        {all && list.length === 0 && <li className="empty">Таких тем нет.</li>}
      </ul>
      <div className="row">
        <button className="btn" type="button" onClick={onClose}>Отмена</button>
        <button className={`btn ${danger ? "danger" : "primary"}`} type="button" disabled={!chosen} onClick={() => chosen && onPick(chosen)}>{ok}</button>
      </div>
    </Dialog>
  );
}

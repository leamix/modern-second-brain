import { useState } from "react";
import type { FeedItem } from "../api";
import { hm, plural, sourceColor } from "../format";
import { topicHref } from "../route";
import { TYPE_WORD } from "./SearchHero";

const SHOWN = 3;
const KNOWLEDGE: [string, string, string] = ["знание", "знания", "знаний"];

// Запись в ленте «Базы»: название, источник, папка, темы и знания. full — показать все знания (идёт отбор по типу или слову).
export function FeedCard({ item, full, sources, openRecord }: {
  item: FeedItem; full: boolean; sources: { source: string }[]; openRecord: (id: number) => void;
}) {
  const [open, setOpen] = useState(false);
  const shown = full || open ? item.atoms : item.atoms.slice(0, SHOWN);
  const rest = item.atoms.length - shown.length;
  return (
    <article className="rcard glass" data-id={item.id}>
      <button className="rhead" type="button" onClick={() => openRecord(item.id)}>
        <i style={{ background: sourceColor(sources, item.source) }} /><b>{item.title}</b><span className="t">{hm(item.updated_at)}</span>
      </button>
      <div className="rmeta">
        <span>{item.source_title}</span>
        {item.folder && <span>{item.folder}</span>}
        {item.topics.map((t) => <a key={t} href={topicHref(t)}>{t}</a>)}
        {item.status === "wait" && <span className="pill">без карточки</span>}
        {item.status === "err" && <span className="pill bad">ошибка пересказа</span>}
      </div>
      {shown.length > 0 && (
        <ul className="ratoms">
          {shown.map((a, i) => <li key={i}><span className={`ty ${a.type}`}>{TYPE_WORD[a.type] ?? a.type}</span><span>{a.text}</span></li>)}
        </ul>
      )}
      {rest > 0 && <button className="rmore" type="button" onClick={() => setOpen(true)}>ещё {rest} {plural(rest, KNOWLEDGE)}</button>}
    </article>
  );
}

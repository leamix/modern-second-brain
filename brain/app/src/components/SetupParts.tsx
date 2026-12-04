// Общие части экрана «Настройка»: карточка шага, результат проверки, сохранённый секрет, «Скопировать».
import { useState, type ReactNode } from "react";
import type { Check } from "../api";

export type StepMark = "done" | "skip" | "need" | "opt";
const MARKS: Record<StepMark, [string, string]> = {
  done: ["готово", "ok"], skip: ["пропущено", ""], need: ["нужно действие", "soft"], opt: ["по желанию", ""],
};

export function SetupStep({ n, id, title, mark, lead, children }: {
  n: number; id: string; title: ReactNode; mark: StepMark; lead?: string; children: ReactNode;
}) {
  const [label, tone] = MARKS[mark];
  return (
    <section className={`su-step glass${mark === "done" ? " done" : ""}`} id={id}>
      <div className="su-head">
        <span className="su-n">{n}</span>
        <h2>{title}</h2>
        <span className={`pill ${tone}`}>{label}</span>
      </div>
      {lead && <p className="su-lead">{lead}</p>}
      <div className="su-body">{children}</div>
    </section>
  );
}

export function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    }).catch(() => undefined);
  };
  return <button className="btn sm" type="button" onClick={copy}>{copied ? "Скопировано" : "Скопировать"}</button>;
}

// «✓ …» или «✕ причина»; у ошибки связки ключей — ручная команда, у ошибки проверки — действия.
export function CheckResult({ check, actions }: { check: Check | null; actions?: ReactNode }) {
  if (!check) return null;
  return (
    <div className={`su-res ${check.ok ? "ok" : "bad"}`} role="status">
      <div className="su-res-line">
        <span>{check.ok ? "✓" : "✕"} {check.text}</span>
        {!check.ok && actions && <span className="su-acts">{actions}</span>}
      </div>
      {check.command && (
        <div className="su-cmd"><code>{check.command}</code><CopyButton text={check.command} /></div>
      )}
    </div>
  );
}

export function SavedSecret({ text, onReplace }: { text: string; onReplace: () => void }) {
  return (
    <div className="su-saved grow">
      <span>🔒 {text}</span>
      <button type="button" onClick={onReplace}>Заменить</button>
    </div>
  );
}

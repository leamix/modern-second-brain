import { useEffect, useState, type ReactNode } from "react";

// Окно поверх страницы: Esc и клик по затемнению закрывают его.
export function Dialog({ title, text, onClose, children }: {
  title: string; text?: ReactNode; onClose: () => void; children: ReactNode;
}) {
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [onClose]);
  return (
    <div className="dialog-wrap" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="dialog" role="dialog" aria-modal="true" aria-label={title}>
        <h2>{title}</h2>
        {text && <p>{text}</p>}
        {children}
      </div>
    </div>
  );
}

// Подтверждение необратимого действия.
export function Confirm({ title, text, ok, onOk, onClose }: {
  title: string; text: ReactNode; ok: string; onOk: () => void; onClose: () => void;
}) {
  return (
    <Dialog title={title} text={text} onClose={onClose}>
      <div className="row">
        <button className="btn" type="button" onClick={onClose}>Отмена</button>
        <button className="btn danger" type="button" onClick={onOk}>{ok}</button>
      </div>
    </Dialog>
  );
}

// Ввод одной строки с ошибкой от сервера: окно не закрывается, пока действие не удалось.
export function Prompt({ title, text, value, ok, onOk, onClose }: {
  title: string; text: ReactNode; value: string; ok: string; onOk: (value: string) => Promise<void>; onClose: () => void;
}) {
  const [draft, setDraft] = useState(value);
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    try { await onOk(draft.trim()); } catch (e) { setError((e as Error).message); }
  };
  return (
    <Dialog title={title} text={text} onClose={onClose}>
      <input id="dname" autoFocus value={draft} onChange={(e) => { setDraft(e.target.value); setError(null); }}
        onKeyDown={(e) => { if (e.key === "Enter") void submit(); }} aria-label={title} />
      {error && <p className="derr" role="alert">{error}</p>}
      <div className="row">
        <button className="btn" type="button" onClick={onClose}>Отмена</button>
        <button className="btn primary" type="button" onClick={() => void submit()}>{ok}</button>
      </div>
    </Dialog>
  );
}

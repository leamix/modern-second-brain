import { useEffect, useRef, useState, type ReactNode } from "react";

export type MenuItem = { label: string; run: () => void; danger?: boolean } | "sep";

// Кнопка с выпадающим списком действий; закрывается кликом мимо и по Esc.
export function Menu({ label, title, className = "btn", items }: {
  label: ReactNode; title: string; className?: string; items: MenuItem[];
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", outside); document.removeEventListener("keydown", key); };
  }, [open]);
  return (
    <div className="menu" ref={box}>
      <button className={className} type="button" aria-label={title} title={title} aria-expanded={open} onClick={() => setOpen(!open)}>{label}</button>
      {open && (
        <div className="menu-pop" role="menu">
          {items.map((item, i) => item === "sep" ? <hr key={i} /> : (
            <button key={item.label} type="button" role="menuitem" className={item.danger ? "danger" : ""}
              onClick={() => { setOpen(false); item.run(); }}>{item.label}</button>
          ))}
        </div>
      )}
    </div>
  );
}

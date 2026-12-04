import { useEffect } from "react";

export type ToastState = { text: string; action?: { label: string; run: () => void } };

// Одно короткое сообщение о результате действия. С действием («Вернуть») висит 6 секунд, без него — 4.
export function Toast({ text, action, onClose }: ToastState & { onClose: () => void }) {
  useEffect(() => {
    const id = setTimeout(onClose, action ? 6000 : 4000);
    return () => clearTimeout(id);
  }, [text, action, onClose]);

  return (
    <div className="toast" role="status">
      <span>{text}</span>
      {action && <button type="button" onClick={() => { action.run(); onClose(); }}>{action.label}</button>}
    </div>
  );
}

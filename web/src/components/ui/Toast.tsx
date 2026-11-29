import { createContext, useCallback, useContext, useState, type ReactNode } from 'react';
import s from './Toast.module.css';

const ToastCtx = createContext<(msg: string) => void>(() => undefined);
export const TOAST_MS = 4000;

/** Dark-glass toasts in a polite live region; each disappears after 4 s. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: number; msg: string }[]>([]);
  const push = useCallback((msg: string) => {
    const id = Date.now() + Math.random();
    setItems((xs) => [...xs, { id, msg }]);
    window.setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), TOAST_MS);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className={s.toasts} aria-live="polite" role="status">
        {items.map((t) => (
          <div key={t.id} className={s.toast}>
            {t.msg}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export const useToast = () => useContext(ToastCtx);

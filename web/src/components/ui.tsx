import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type ReactNode,
} from 'react';
import type { TimelineEntry } from '../api/types';
import { relativeTime, statusTone, STATUS_LABEL, type Tone } from '../lib/format';
import s from './ui.module.css';

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ');

export function Button({
  variant = 'secondary',
  size,
  className,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'small';
}) {
  return (
    <button
      type="button"
      className={cx(
        s.button,
        variant === 'primary' && s.primary,
        variant === 'ghost' && s.ghost,
        variant === 'danger' && s.danger,
        size === 'small' && s.small,
        className,
      )}
      {...rest}
    />
  );
}

export function Card({ title, children, className }: { title?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx(s.card, className)}>
      {title && <h2 className={s.cardTitle}>{title}</h2>}
      {children}
    </section>
  );
}

export function Pill({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) {
  return <span className={cx(s.pill, s[tone])}>{children}</span>;
}

export function StatusPill({ status }: { status: string }) {
  return <Pill tone={statusTone(status)}>{STATUS_LABEL[status] ?? status}</Pill>;
}

interface FieldProps {
  label: ReactNode;
  required?: boolean;
  error?: string;
  hint?: string;
  children: (id: string, describedBy: string | undefined) => ReactNode;
}

export function Field({ label, required, error, hint, children }: FieldProps) {
  const id = useId();
  const errId = `${id}-err`;
  return (
    <div className={s.field}>
      <label className={s.label} htmlFor={id}>
        {label} {required ? <span className={s.hint}>(required)</span> : null}
      </label>
      {hint && <span className={s.hint}>{hint}</span>}
      {children(id, error ? errId : undefined)}
      {error && (
        <span id={errId} className={s.error}>
          {error}
        </span>
      )}
    </div>
  );
}

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }) {
  const { invalid, className, ...rest } = props;
  return (
    <input className={cx(s.input, invalid && s.invalid, className)} aria-invalid={invalid || undefined} {...rest} />
  );
}

export function TextArea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement> & { invalid?: boolean }) {
  const { invalid, className, ...rest } = props;
  return (
    <textarea
      className={cx(s.textarea, invalid && s.invalid, className)}
      aria-invalid={invalid || undefined}
      {...rest}
    />
  );
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement> & { invalid?: boolean }) {
  const { invalid, className, ...rest } = props;
  return (
    <select className={cx(s.select, invalid && s.invalid, className)} aria-invalid={invalid || undefined} {...rest} />
  );
}

export function RadioList<T extends string>({
  legend,
  name,
  options,
  value,
  onChange,
}: {
  legend: ReactNode;
  name: string;
  options: { value: T; label: ReactNode }[];
  value: T | null;
  onChange: (v: T) => void;
}) {
  return (
    <fieldset className={s.radioList}>
      <legend className={cx(s.label)} style={{ marginBottom: 8 }}>
        {legend}
      </legend>
      {options.map((o) => (
        <label key={o.value} className={cx(s.radioRow, value === o.value && s.radioRowChecked)}>
          <input
            type="radio"
            name={name}
            value={o.value}
            checked={value === o.value}
            onChange={() => onChange(o.value)}
          />
          <span>{o.label}</span>
        </label>
      ))}
    </fieldset>
  );
}

export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div className={s.segmented} role="group" aria-label={label}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          className={cx(s.segment, value === o.value && s.segmentActive)}
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    const first = ref.current?.querySelector<HTMLElement>('input, select, textarea, button');
    first?.focus();
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      prev?.focus();
    };
  }, [onClose]);
  return (
    <div className={s.backdrop} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div ref={ref} className={s.modal} role="dialog" aria-modal="true" aria-labelledby={titleId}>
        <h2 id={titleId}>{title}</h2>
        {children}
      </div>
    </div>
  );
}

export function ModalActions({ children }: { children: ReactNode }) {
  return <div className={s.modalActions}>{children}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className={s.empty}>{children}</p>;
}

export function Timeline({ items }: { items: { key: string | number; text: string; at: string }[] }) {
  return (
    <ol className={s.timeline}>
      {items.map((i) => (
        <li key={i.key} className={s.timelineItem}>
          <div>{i.text}</div>
          <div className={s.timelineTime}>
            <time dateTime={i.at} title={new Date(i.at).toLocaleString()}>
              {relativeTime(i.at)}
            </time>
          </div>
        </li>
      ))}
    </ol>
  );
}

export function timelineItems(entries: TimelineEntry[], sentence: (e: TimelineEntry) => string | null) {
  return entries.flatMap((e) => {
    const text = sentence(e);
    return text ? [{ key: e.id, text, at: e.at }] : [];
  });
}

export const ui = s;
export { cx };

// ---------------------------------------------------------------- toasts

const ToastCtx = createContext<(msg: string) => void>(() => undefined);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: number; msg: string }[]>([]);
  const push = useCallback((msg: string) => {
    const id = Date.now() + Math.random();
    setItems((xs) => [...xs, { id, msg }]);
    window.setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 4000);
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

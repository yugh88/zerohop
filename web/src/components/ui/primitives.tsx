import { forwardRef, useId, type ReactNode } from 'react';
import { statusTone, STATUS_LABEL, type Tone } from '../../lib/format';
import { cx } from './cx';
import s from './primitives.module.css';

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
  /** For a control that is not a form element (a radiogroup of chips): it is labelled by `${id}-label`. */
  group?: boolean;
  children: (id: string, describedBy: string | undefined) => ReactNode;
}

export function Field({ label, required, error, hint, group, children }: FieldProps) {
  const id = useId();
  const errId = `${id}-err`;
  const text = (
    <>
      {label}
      {required ? <span className={s.hint}> · required</span> : null}
    </>
  );
  return (
    <div className={s.field}>
      {group ? (
        <span className={s.label} id={`${id}-label`}>
          {text}
        </span>
      ) : (
        <label className={s.label} htmlFor={id}>
          {text}
        </label>
      )}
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

export const TextArea = forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement> & { invalid?: boolean }
>(function TextArea({ invalid, className, ...rest }, ref) {
  return (
    <textarea
      ref={ref}
      className={cx(s.textarea, invalid && s.invalid, className)}
      aria-invalid={invalid || undefined}
      {...rest}
    />
  );
});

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

export function Empty({ children }: { children: ReactNode }) {
  return <p className={s.empty}>{children}</p>;
}

export const ui = s;

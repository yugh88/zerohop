import type * as React from 'react';
import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { cx } from './cx';
import s from './Chip.module.css';

export type ChipTone = 'neutral' | 'accent' | 'ok' | 'warn' | 'bad' | 'term';

/** Static label (status, term, tag). Status chips always carry a word or symbol, never colour alone. */
export function Chip({ tone = 'neutral', icon, children }: { tone?: ChipTone; icon?: ReactNode; children: ReactNode }) {
  return (
    <span className={cx(s.chip, s[tone])}>
      {icon && (
        <span className={s.icon} aria-hidden="true">
          {icon}
        </span>
      )}
      {children}
    </span>
  );
}

/** Choice chip: a toggle button (aria-pressed). Selected = cocoa fill, cream text. */
export function ToggleChip({
  selected,
  className,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { selected: boolean }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={cx(s.toggle, selected && s.selected, className)}
      {...rest}
    />
  );
}

/**
 * Single choice as chips: a radiogroup of radio buttons (aria-checked), one Tab stop, arrow keys move and select.
 * Labelled by the visible label through `labelledBy`.
 */
export function ChoiceChips({
  labelledBy,
  options,
  value,
  onChange,
  describedBy,
  invalid,
}: {
  labelledBy: string;
  options: string[];
  value: string;
  onChange: (v: string) => void;
  describedBy?: string;
  invalid?: boolean;
}) {
  const index = options.indexOf(value);
  const move = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const step =
      e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = (Math.max(index, 0) + step + options.length) % options.length;
    onChange(options[next]!);
    (e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="radio"]')[next] ?? null)?.focus();
  };
  return (
    <div
      role="radiogroup"
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      aria-invalid={invalid || undefined}
      className={s.choices}
      onKeyDown={move}
    >
      {options.map((o, i) => (
        <button
          key={o}
          type="button"
          role="radio"
          aria-checked={value === o}
          tabIndex={value === o || (index < 0 && i === 0) ? 0 : -1}
          className={cx(s.toggle, value === o && s.selected)}
          onClick={() => onChange(o)}
        >
          {o}
        </button>
      ))}
    </div>
  );
}

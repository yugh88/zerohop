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

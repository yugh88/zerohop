import { cx } from './cx';
import s from './Badge.module.css';

/** Count badge. `label` is what a screen reader hears ("3 waiting"); the number alone is shown. */
export function Badge({ count, label, active }: { count: number; label: string; active?: boolean }) {
  if (count <= 0) return null;
  return (
    <span className={cx(s.badge, active && s.active)} aria-label={label} title={label}>
      {count > 99 ? '99+' : count}
    </span>
  );
}

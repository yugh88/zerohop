import { useRef, type CSSProperties, type KeyboardEvent, type ReactNode } from 'react';
import { cx } from './cx';
import s from './controls.module.css';

/**
 * Segmented control: a labelled group of toggle buttons (aria-pressed) on a 7%-ink track with a raised white thumb that
 * slides to the selection. Arrow keys move the selection; Tab enters and leaves the group.
 */
export function SegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
  block,
}: {
  label: string;
  options: { value: T; label: ReactNode }[];
  value: T;
  onChange: (v: T) => void;
  block?: boolean;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const index = Math.max(
    0,
    options.findIndex((o) => o.value === value),
  );
  const onKey = (e: KeyboardEvent) => {
    const step =
      e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = (index + step + options.length) % options.length;
    onChange(options[next]!.value);
    refs.current[next]?.focus();
  };
  return (
    <div
      className={cx(s.segmented, block && s.block)}
      role="group"
      aria-label={label}
      onKeyDown={onKey}
      style={{ '--n': options.length, '--i': index } as CSSProperties}
    >
      <span className={s.thumb} aria-hidden="true" />
      {options.map((o, i) => (
        <button
          key={o.value}
          ref={(el) => {
            refs.current[i] = el;
          }}
          type="button"
          className={cx(s.segment, value === o.value && s.segmentActive)}
          aria-pressed={value === o.value}
          tabIndex={value === o.value ? 0 : -1}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** On/off switch (62×36, knob slides over 240 ms). `danger` turns the track red when on (the kill switch). */
export function Switch({
  checked,
  onChange,
  label,
  danger,
  disabled,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  label: string;
  danger?: boolean;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      className={cx(s.switch, checked && s.on, checked && danger && s.danger)}
      onClick={() => onChange(!checked)}
    >
      <span className={s.knob} aria-hidden="true" />
    </button>
  );
}

/** Conic-gradient ring with a centre label. The value is announced through `label`. */
export function ProgressRing({
  value,
  label,
  center,
  size = 48,
  thickness = 5,
  tone = 'accent',
}: {
  value: number;
  label: string;
  center?: ReactNode;
  size?: number;
  thickness?: number;
  tone?: 'accent' | 'ok' | 'warn' | 'pilot';
}) {
  const v = Math.max(0, Math.min(1, value));
  return (
    <span
      className={cx(s.ring, s[`ring${tone[0]!.toUpperCase()}${tone.slice(1)}`])}
      role="img"
      aria-label={label}
      style={{ '--v': `${v * 360}deg`, '--size': `${size}px`, '--t': `${thickness}px` } as CSSProperties}
    >
      {center !== undefined && (
        <span className={s.ringCenter} aria-hidden="true">
          {center}
        </span>
      )}
    </span>
  );
}

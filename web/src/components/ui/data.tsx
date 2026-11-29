import type { ReactNode } from 'react';
import type { TimelineEntry } from '../../api/types';
import { relativeTime } from '../../lib/format';
import { Icon, type IconName } from '../Icon';
import { Chip, type ChipTone } from './Chip';
import { cx } from './cx';
import s from './data.module.css';

export type TileGradient = 'indigo' | 'terracotta' | 'rose' | 'sage' | 'amber' | 'violet';

/** KPI tile: gradient icon tile + label + status pill, large value + comparison value, delta, target. */
export function StatTile({
  icon,
  gradient,
  label,
  status,
  value,
  comparison,
  delta,
  target,
  ariaLabel,
  style,
}: {
  icon: IconName;
  gradient: TileGradient;
  label: ReactNode;
  status?: { tone: ChipTone; text: string };
  value: ReactNode;
  comparison?: ReactNode;
  delta?: ReactNode;
  target?: ReactNode;
  ariaLabel: string;
  style?: React.CSSProperties;
}) {
  return (
    <article className={cx('glass', s.tile)} aria-label={ariaLabel} style={style}>
      <div className={s.tileHead}>
        <span className={cx(s.iconTile, s[gradient])} aria-hidden="true">
          <Icon name={icon} size={17} />
        </span>
        <span className={s.tileLabel}>{label}</span>
        {status && <Chip tone={status.tone}>{status.text}</Chip>}
      </div>
      <div className={s.tileValue}>
        <span className={s.big}>{value}</span>
        {comparison && <span className={s.compare}>{comparison}</span>}
      </div>
      {delta && <span className={s.delta}>{delta}</span>}
      {target && <span className={s.target}>{target}</span>}
    </article>
  );
}

/** Icon tile on its own (cards, rows). */
export function IconTile({
  icon,
  gradient,
  size = 'md',
}: {
  icon: IconName;
  gradient: TileGradient;
  size?: 'md' | 'lg';
}) {
  return (
    <span className={cx(s.iconTile, s[gradient], size === 'lg' && s.iconTileLg)} aria-hidden="true">
      <Icon name={icon} size={size === 'lg' ? 20 : 17} />
    </span>
  );
}

export interface SlaState {
  tone: 'ok' | 'warn' | 'bad';
  text: string;
}

/** SLA state as a chip: the words carry the meaning, colour only reinforces it. */
export function SlaChip({ sla }: { sla: SlaState }) {
  return <Chip tone={sla.tone}>{sla.text}</Chip>;
}

export interface TimelineItem {
  key: string | number;
  text: ReactNode;
  at: string;
}

/**
 * Timeline. `relative` (default): dots and a rail with "2 hours ago"; `clock`: the time of day in front (agent view).
 */
export function Timeline({ items, variant = 'relative' }: { items: TimelineItem[]; variant?: 'relative' | 'clock' }) {
  if (variant === 'clock') {
    return (
      <ol className={s.clockList}>
        {items.map((i) => (
          <li key={i.key} className={s.clockItem}>
            <time dateTime={i.at} title={new Date(i.at).toLocaleString()} className={s.clockTime}>
              {new Date(i.at).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', hour12: false })}
            </time>
            <span>{i.text}</span>
          </li>
        ))}
      </ol>
    );
  }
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

export function timelineItems(entries: TimelineEntry[], sentence: (e: TimelineEntry) => string | null): TimelineItem[] {
  return entries.flatMap((e) => {
    const text = sentence(e);
    return text ? [{ key: e.id, text, at: e.at }] : [];
  });
}

export interface Column<R> {
  key: string;
  header: ReactNode;
  align?: 'left' | 'right';
  numeric?: boolean;
  render: (row: R) => ReactNode;
}

/** Table with hairline dividers and tabular numbers. The caption names it for assistive tech. */
export function DataTable<R>({
  caption,
  columns,
  rows,
  rowKey,
  captionHidden,
}: {
  caption: string;
  columns: Column<R>[];
  rows: R[];
  rowKey: (r: R) => string | number;
  captionHidden?: boolean;
}) {
  return (
    <table className={s.table}>
      <caption className={captionHidden ? 'visually-hidden' : s.caption}>{caption}</caption>
      <thead>
        <tr>
          {columns.map((c) => (
            <th key={c.key} scope="col" className={cx(c.align === 'right' && s.right)}>
              {c.header}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={rowKey(r)}>
            {columns.map((c, i) =>
              i === 0 ? (
                <th key={c.key} scope="row" className={cx(c.align === 'right' && s.right)}>
                  {c.render(r)}
                </th>
              ) : (
                <td key={c.key} className={cx(c.align === 'right' && s.right, c.numeric && 'num')}>
                  {c.render(r)}
                </td>
              ),
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

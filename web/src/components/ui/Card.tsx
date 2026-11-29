import { useId, type ReactNode } from 'react';
import { cx } from './cx';
import s from './Card.module.css';

export interface CardProps {
  title?: ReactNode;
  /** Right side of the header row (a count, a link, a small action). */
  action?: ReactNode;
  /** The screen's one dark contrast card. */
  tone?: 'glass' | 'dark';
  children?: ReactNode;
  className?: string;
  /** Rendered as a labelled region when titled. */
  as?: 'section' | 'div' | 'article' | 'aside';
}

/** Glass card. With a title it gets a header row separated by a 1 px divider. */
export function Card({ title, action, tone = 'glass', children, className, as = 'section' }: CardProps) {
  const id = useId();
  const Tag = as;
  return (
    <Tag className={cx('glass', s.card, tone === 'dark' && s.dark, className)} aria-labelledby={title ? id : undefined}>
      {title && <CardHeader id={id} title={title} action={action} />}
      {children}
    </Tag>
  );
}

export function CardHeader({ id, title, action }: { id?: string; title: ReactNode; action?: ReactNode }) {
  if (!action) {
    return (
      <h2 id={id} className={cx(s.header, s.title)}>
        {title}
      </h2>
    );
  }
  return (
    <div className={s.header}>
      <h2 id={id} className={s.title}>
        {title}
      </h2>
      {action && <div className={s.action}>{action}</div>}
    </div>
  );
}

export const cardStyles = s;

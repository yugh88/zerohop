import { useId } from 'react';
import s from './charts.module.css';

export interface Segment {
  key: string;
  label: string;
  value: number; // share 0..1
  count: number;
  color: string;
}

/** Horizontal 100% stacked bar (SVG) with a legend of exact values and a hidden data table. */
export function StackedBar({ title, segments }: { title: string; segments: Segment[] }) {
  const titleId = useId();
  let x = 0;
  const shown = segments.filter((g) => g.count > 0);
  return (
    <figure className={s.figure}>
      <svg
        className={s.svg}
        viewBox="0 0 600 28"
        preserveAspectRatio="none"
        role="img"
        aria-labelledby={titleId}
        height={28}
      >
        <title
          id={titleId}
        >{`${title}: ${shown.map((g) => `${g.label} ${Math.round(g.value * 100)}%`).join(', ')}`}</title>
        {shown.map((g) => {
          const w = g.value * 600;
          const rect = <rect key={g.key} x={x} y={0} width={Math.max(w, 0)} height={28} fill={g.color} />;
          x += w;
          return rect;
        })}
      </svg>
      <ul className={s.legend}>
        {shown.map((g) => (
          <li key={g.key}>
            <span className={s.swatch} style={{ background: g.color }} />
            {g.label} <strong>{Math.round(g.value * 100)}%</strong>{' '}
            <span style={{ color: 'var(--text-3)' }}>({g.count})</span>
          </li>
        ))}
      </ul>
      <table className="visually-hidden">
        <caption>{title}</caption>
        <tbody>
          {shown.map((g) => (
            <tr key={g.key}>
              <th scope="row">{g.label}</th>
              <td>{g.count}</td>
              <td>{Math.round(g.value * 100)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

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
        viewBox="0 0 600 16"
        preserveAspectRatio="none"
        role="img"
        aria-labelledby={titleId}
        height={16}
      >
        <defs>
          <clipPath id={`${titleId}-clip`}>
            <rect x={0} y={0} width={600} height={16} rx={8} />
          </clipPath>
        </defs>
        <title
          id={titleId}
        >{`${title}: ${shown.map((g) => `${g.label} ${Math.round(g.value * 100)}%`).join(', ')}`}</title>
        <g className={s.grow}>
          {shown.map((g) => {
            const w = g.value * 600;
            const rect = (
              <rect
                key={g.key}
                x={x}
                y={0}
                width={Math.max(w - 2, 0)}
                height={16}
                fill={g.color}
                clipPath={`url(#${titleId}-clip)`}
              />
            );
            x += w;
            return rect;
          })}
        </g>
      </svg>
      <ul className={s.mixRows}>
        {shown.map((g) => (
          <li key={g.key}>
            <span className={s.swatch} style={{ background: g.color }} aria-hidden="true" />
            <span className={s.mixLabel}>{g.label}</span>
            <span className={s.mixCount}>{g.count}</span>
            <strong className={s.mixShare}>{Math.round(g.value * 100)}%</strong>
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

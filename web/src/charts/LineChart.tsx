import { useId, useState } from 'react';
import s from './charts.module.css';

export interface LineSeries {
  key: string;
  label: string;
  color: string;
  points: { x: number; y: number | null; n?: number }[];
}

interface Props {
  title: string;
  desc: string;
  series: LineSeries[];
  format: (v: number) => string;
  xLabel: (x: number) => string;
  target?: number | null;
  height?: number;
  /** Shade the pilot period: from this x to the right edge, with a small label. */
  band?: { from: number; label: string };
  /** Fill the area under this series (the pilot arm). */
  areaKey?: string;
}

const W = 640;
const PAD = { left: 44, right: 92, top: 14, bottom: 28 };

/** Round tick step (1, 2 or 5 x 10^k) so axis labels are whole numbers or round percentages. */
export function niceTicks(max: number, count = 4): number[] {
  const raw = max > 0 ? max / count : 1;
  const exp = Math.pow(10, Math.floor(Math.log10(raw)));
  const f = raw / exp;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * exp;
  const top = Math.max(step, Math.ceil(max / step) * step);
  const ticks: number[] = [];
  for (let t = 0; t <= top + step / 2; t += step) ticks.push(Number(t.toPrecision(12)));
  return ticks;
}

/** Hand-written SVG line chart: direct labels at line ends, muted grid, dashed target, hover tooltip, hidden data table. */
export function LineChart({ title, desc, series, format, xLabel, target, height = 220, band, areaKey }: Props) {
  const titleId = useId();
  const descId = useId();
  const [hover, setHover] = useState<number | null>(null);
  const xs = [...new Set(series.flatMap((se) => se.points.map((p) => p.x)))].sort((a, b) => a - b);
  const ys = series.flatMap((se) => se.points.map((p) => p.y).filter((y): y is number => y !== null));
  const ticks = niceTicks(Math.max(...ys, target ?? 0, 0) * 1.05);
  const yMax = ticks[ticks.length - 1]!;
  const innerW = W - PAD.left - PAD.right;
  const innerH = height - PAD.top - PAD.bottom;
  const xPos = (x: number) => PAD.left + (xs.length <= 1 ? innerW / 2 : (xs.indexOf(x) / (xs.length - 1)) * innerW);
  const yPos = (y: number) => PAD.top + innerH - (y / yMax) * innerH;
  const step = xs.length > 1 ? innerW / (xs.length - 1) : innerW;

  return (
    <figure className={s.figure}>
      <svg className={s.svg} viewBox={`0 0 ${W} ${height}`} role="img" aria-labelledby={`${titleId} ${descId}`}>
        <title id={titleId}>{title}</title>
        <desc id={descId}>{desc}</desc>
        {band && xs.includes(band.from) && (
          <g>
            <rect
              className={s.band}
              x={xPos(band.from) - step / 2}
              y={PAD.top}
              width={W - PAD.right - (xPos(band.from) - step / 2)}
              height={innerH}
              rx={8}
            />
            <text className={s.bandLabel} x={xPos(band.from) - step / 2 + 8} y={PAD.top + 14}>
              {band.label}
            </text>
          </g>
        )}
        {ticks.map((t) => (
          <g key={t}>
            <line className={s.grid} x1={PAD.left} x2={W - PAD.right} y1={yPos(t)} y2={yPos(t)} />
            <text className={s.axis} x={PAD.left - 6} y={yPos(t) + 4} textAnchor="end">
              {format(t)}
            </text>
          </g>
        ))}
        {xs.map((x) => (
          <text key={x} className={s.axis} x={xPos(x)} y={height - 8} textAnchor="middle">
            {xLabel(x)}
          </text>
        ))}
        {target !== null && target !== undefined && (
          <g>
            <line className={s.target} x1={PAD.left} x2={W - PAD.right} y1={yPos(target)} y2={yPos(target)} />
            <text className={s.targetLabel} x={W - PAD.right + 6} y={yPos(target) + 4}>
              Target {format(target)}
            </text>
          </g>
        )}
        {hover !== null && (
          <line className={s.guide} x1={xPos(hover)} x2={xPos(hover)} y1={PAD.top} y2={PAD.top + innerH} />
        )}
        {series.map((se) => {
          const pts = se.points.filter((p): p is { x: number; y: number; n?: number } => p.y !== null);
          if (pts.length === 0) return null;
          const d = pts
            .map((p, i) => `${i === 0 ? 'M' : 'L'}${xPos(p.x).toFixed(1)},${yPos(p.y).toFixed(1)}`)
            .join(' ');
          const last = pts[pts.length - 1]!;
          // A series that stops before the right edge (baseline) is labelled above its last point, not over the next series.
          const atEnd = last.x === xs[xs.length - 1];
          const area =
            se.key === areaKey
              ? `${d} L${xPos(last.x).toFixed(1)},${yPos(0).toFixed(1)} L${xPos(pts[0]!.x).toFixed(1)},${yPos(0).toFixed(1)} Z`
              : null;
          return (
            <g key={se.key}>
              {area && <path d={area} fill={se.color} className={s.area} />}
              <path
                d={d}
                fill="none"
                stroke={se.color}
                strokeWidth={2.4}
                strokeLinejoin="round"
                strokeLinecap="round"
                pathLength={1}
                className={s.line}
              />
              {pts.map((p) => (
                <circle key={p.x} cx={xPos(p.x)} cy={yPos(p.y)} r={hover === p.x ? 4 : 2.5} fill={se.color} />
              ))}
              <text
                className={s.endLabel}
                x={atEnd ? xPos(last.x) + 8 : xPos(last.x)}
                y={atEnd ? yPos(last.y) + 4 : yPos(last.y) - 10}
                textAnchor={atEnd ? 'start' : 'middle'}
                fill={se.color}
              >
                {se.label}
              </text>
            </g>
          );
        })}
        {xs.map((x) => (
          <rect
            key={x}
            x={xPos(x) - step / 2}
            y={PAD.top}
            width={step}
            height={innerH}
            fill="transparent"
            onMouseEnter={() => setHover(x)}
            onMouseLeave={() => setHover(null)}
          />
        ))}
      </svg>
      {hover !== null && (
        <div className={s.tooltip} style={{ left: `${(xPos(hover) / W) * 100}%`, top: 0 }} aria-hidden="true">
          <strong>{xLabel(hover)}</strong>
          {series.map((se) => {
            const p = se.points.find((q) => q.x === hover);
            return p && p.y !== null ? (
              <div key={se.key}>
                <span className={s.swatch} style={{ background: se.color }} />
                {se.label}: {format(p.y)}
                {p.n !== undefined ? ` (n=${p.n})` : ''}
              </div>
            ) : null;
          })}
        </div>
      )}
      <table className="visually-hidden">
        <caption>{title}</caption>
        <thead>
          <tr>
            <th scope="col">Week</th>
            {series.map((se) => (
              <th key={se.key} scope="col">
                {se.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {xs.map((x) => (
            <tr key={x}>
              <th scope="row">{xLabel(x)}</th>
              {series.map((se) => {
                const p = se.points.find((q) => q.x === x);
                return <td key={se.key}>{p && p.y !== null ? format(p.y) : '–'}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

import s from './charts.module.css';

/**
 * Hand-off matrix (from team x to team) as a real table with tinted cells, so screen readers get the data directly.
 * Only rows and columns with any count are shown.
 */
export function MatrixTable({
  caption,
  cells,
  rowLabel,
  colLabel,
  max,
}: {
  caption: string;
  cells: { from: string; to: string; count: number }[];
  rowLabel: (k: string) => string;
  colLabel: (k: string) => string;
  max: number;
}) {
  const rows = [...new Set(cells.map((c) => c.from))];
  const cols = [...new Set(cells.map((c) => c.to))];
  const value = (r: string, c: string) => cells.find((x) => x.from === r && x.to === c)?.count ?? 0;
  if (cells.length === 0) {
    return <p style={{ color: 'var(--ink-4)' }}>{caption}: no hand-offs.</p>;
  }
  return (
    <table className={s.matrix}>
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">From \ to</th>
          {cols.map((c) => (
            <th key={c} scope="col">
              {colLabel(c)}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r}>
            <th scope="row">{rowLabel(r)}</th>
            {cols.map((c) => {
              const v = value(r, c);
              const a = max > 0 ? v / max : 0;
              return (
                <td
                  key={c}
                  style={{
                    background: v ? `rgba(60, 63, 181, ${0.08 + a * 0.72})` : 'rgba(255, 255, 255, 0.45)',
                    color: a > 0.55 ? '#fff' : 'var(--text)',
                  }}
                >
                  {v || ''}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

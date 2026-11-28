import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { LineChart, niceTicks } from './LineChart';

describe('LineChart', () => {
  it('uses round tick steps (found in the demo: 13 h and 38 h ticks)', () => {
    expect(niceTicks(24)).toEqual([0, 10, 20, 30]);
    expect(niceTicks(0.33)).toEqual([0, 0.1, 0.2, 0.3, 0.4]);
    expect(niceTicks(0)).toEqual([0, 1]);
  });

  it('draws one labelled line per series with a hidden data table', () => {
    render(
      <LineChart
        title="Mean resolution time by week"
        desc="d"
        format={(v) => `${v} h`}
        xLabel={(x) => `W${x}`}
        target={11}
        series={[
          { key: 'baseline', label: 'Baseline', color: '#999', points: [{ x: -1, y: 21 }] },
          {
            key: 'treatment',
            label: 'Treatment',
            color: '#24d',
            points: [
              { x: 1, y: 9 },
              { x: 2, y: 10 },
            ],
          },
        ]}
      />,
    );
    expect(screen.getByRole('img', { name: /Mean resolution time by week/ })).toBeInTheDocument();
    expect(screen.getByText('Target 11 h')).toBeInTheDocument();
    const baseline = screen.getAllByText('Baseline').find((el) => el.tagName.toLowerCase() === 'text')!;
    expect(baseline.getAttribute('text-anchor')).toBe('middle'); // not drawn over the next series
    expect(screen.getByRole('table', { name: 'Mean resolution time by week' })).toHaveTextContent('W2');
  });
});

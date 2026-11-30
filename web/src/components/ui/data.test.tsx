import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { DataTable, SlaChip, StatTile, Timeline, TOAST_MS, ToastProvider, useToast } from '.';

describe('StatTile', () => {
  it('is an article named for the measure, with status in words', () => {
    render(
      <StatTile
        ariaLabel="M1 Mean resolution time"
        icon="clock"
        gradient="indigo"
        label="Mean resolution time"
        status={{ tone: 'ok', text: 'On target' }}
        value="11.4 h"
        comparison={
          <>
            vs <strong>22.0 h</strong>
          </>
        }
        delta="−10.6 h (−12.5 to −8.8)"
        target="target ≤ 11 h VPN"
      />,
    );
    const tile = screen.getByRole('article', { name: 'M1 Mean resolution time' });
    expect(within(tile).getByText('On target')).toBeInTheDocument();
    expect(within(tile).getByText('11.4 h')).toBeInTheDocument();
    expect(tile).toHaveTextContent('vs 22.0 h');
  });
});

describe('SlaChip', () => {
  it('shows the SLA state as text', () => {
    render(<SlaChip sla={{ tone: 'bad', text: 'SLA breached' }} />);
    expect(screen.getByText('SLA breached')).toBeInTheDocument();
  });
});

describe('Timeline', () => {
  const items = [
    { key: 1, text: 'Created by Priya Menon', at: '2026-11-30T09:02:00' },
    { key: 2, text: 'Routed to Network Operations', at: '2026-11-30T09:02:30' },
  ];
  it('is an ordered list with machine-readable times', () => {
    render(<Timeline items={items} />);
    const list = screen.getByRole('list');
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(list.querySelector('time')).toHaveAttribute('dateTime', '2026-11-30T09:02:00');
  });
  it('shows the time of day first in the clock variant', () => {
    render(<Timeline items={items} variant="clock" />);
    expect(screen.getAllByRole('listitem')[0]).toHaveTextContent(/^09:02Created by Priya Menon$/);
  });
});

describe('DataTable', () => {
  it('is a captioned table with column headers and row headers', () => {
    render(
      <DataTable
        caption="Auto-route thresholds"
        rowKey={(r) => r.k}
        rows={[{ k: 'vpn', label: 'VPN not connecting', fitted: 0.81 }]}
        columns={[
          { key: 'label', header: 'Request type', render: (r) => r.label },
          { key: 'fitted', header: 'Fitted', align: 'right', numeric: true, render: (r) => r.fitted.toFixed(2) },
        ]}
      />,
    );
    const table = screen.getByRole('table', { name: 'Auto-route thresholds' });
    expect(within(table).getByRole('columnheader', { name: 'Fitted' })).toBeInTheDocument();
    expect(within(table).getByRole('rowheader', { name: 'VPN not connecting' })).toBeInTheDocument();
    expect(within(table).getByRole('cell', { name: '0.81' })).toHaveClass('num');
  });
});

describe('Toast', () => {
  it('announces in a polite live region and disappears after 4 s', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    function Push() {
      const toast = useToast();
      return (
        <button type="button" onClick={() => toast('ZH-10231 is now in progress')}>
          push
        </button>
      );
    }
    render(
      <ToastProvider>
        <Push />
      </ToastProvider>,
    );
    await userEvent.click(screen.getByRole('button', { name: 'push' }));
    const region = screen.getByRole('status');
    expect(region).toHaveAttribute('aria-live', 'polite');
    expect(region).toHaveTextContent('ZH-10231 is now in progress');
    act(() => vi.advanceTimersByTime(TOAST_MS + 10));
    expect(region).toHaveTextContent('');
    vi.useRealTimers();
  });
});

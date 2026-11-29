import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { MyRequests } from './MyRequests';
import { ticket } from '../test/fixtures';
import { ananya, mockApi, renderInSession } from '../test/utils';

describe('My requests', () => {
  it('shows the expected time, or the plain fallback, for open requests', async () => {
    mockApi([
      {
        method: 'GET',
        path: '/tickets',
        reply: () => ({
          json: {
            items: [
              ticket({ id: 1, ref: 'ZH-10001', etaAt: '2026-12-01T14:00:00Z' }),
              ticket({ id: 2, ref: 'ZH-10002', etaText: 'within 1 working day' }),
            ],
            page: 0,
            size: 50,
            total: 2,
          },
        }),
      },
    ]);
    renderInSession(<MyRequests />, ananya, '/requests');
    expect(await screen.findByText(/Expected by/)).toBeInTheDocument();
    expect(screen.getByText('Expected within 1 working day')).toBeInTheDocument();
  });
});

describe('Optimistic confirm', () => {
  it('shows Closed at once and rolls back on a 409', async () => {
    const resolved = ticket({ id: 5, ref: 'ZH-10005', status: 'resolved', allowedActions: ['confirm', 'reopen'] });
    mockApi([
      { method: 'GET', path: '/tickets', reply: () => ({ json: { items: [resolved], page: 0, size: 50, total: 1 } }) },
      { method: 'GET', path: /\/tickets\/5$/, reply: () => ({ json: resolved }) },
      {
        method: 'POST',
        path: /\/actions\/confirm/,
        reply: () =>
          new Promise((r) => setTimeout(() => r({ status: 409, json: { title: 'Conflict', detail: 'changed' } }), 200)),
      },
    ]);
    const { default: userEvent } = await import('@testing-library/user-event');
    renderInSession(<MyRequests />, ananya, '/requests');
    await userEvent.click(await screen.findByText('ZH-10005'));
    await userEvent.click(await screen.findByRole('button', { name: 'Yes, close it' }));
    expect(await screen.findAllByText('Closed')).not.toHaveLength(0); // optimistic
    expect(await screen.findByText('This ticket changed. Reloaded.')).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: 'Yes, close it' })).toBeInTheDocument(); // rolled back
  });
});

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

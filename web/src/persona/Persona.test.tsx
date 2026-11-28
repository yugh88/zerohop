import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { ananya, calls, lars, mockApi, renderApp, taxonomy } from '../test/utils';

describe('Persona switcher', () => {
  it('changes the X-Demo-User header sent on the next request', async () => {
    mockApi([
      {
        method: 'GET',
        path: '/demo/personas',
        reply: () => ({
          json: [
            {
              id: 'u-emp-6',
              name: 'Ananya Iyer',
              title: 'Engineer',
              roles: ['employee'],
              team: null,
              arm: 'TREATMENT',
            },
            {
              id: 'u-emp-1',
              name: 'Lars Johansson',
              title: 'Engineer',
              roles: ['employee'],
              team: null,
              arm: 'CONTROL',
            },
          ],
        }),
      },
      { method: 'GET', path: '/me', reply: (c) => ({ json: c.headers['X-Demo-User'] === 'u-emp-1' ? lars : ananya }) },
      { method: 'GET', path: '/taxonomy', reply: () => ({ json: taxonomy }) },
    ]);
    renderApp();
    expect(await screen.findByRole('heading', { name: "What's going on?" })).toBeInTheDocument();
    expect(calls.find((c) => c.url === '/api/me')?.headers['X-Demo-User']).toBe('u-emp-6');
    expect(screen.getByText('Demo environment: simulated data')).toBeInTheDocument();
    expect(screen.queryByLabelText(/Category/)).not.toBeInTheDocument(); // treatment: free text first

    await userEvent.selectOptions(screen.getByLabelText('Viewing as'), 'u-emp-1');
    await waitFor(() =>
      expect(calls.filter((c) => c.url === '/api/me').at(-1)?.headers['X-Demo-User']).toBe('u-emp-1'),
    );
    expect(await screen.findByLabelText(/Category/)).toBeInTheDocument(); // control: today's form
    expect(window.localStorage.getItem('zerohop.persona')).toBe('u-emp-1');
  });
});

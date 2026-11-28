import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { RerouteModal, slaState } from './Queue';
import { ticket } from '../test/fixtures';
import { calls, mockApi, rahul, renderInSession } from '../test/utils';

describe('Re-route', () => {
  it("can't be submitted without a reason", async () => {
    mockApi([
      {
        method: 'POST',
        path: /\/tickets\/12\/actions\/reroute/,
        reply: () => ({ json: ticket({ team: { key: 'iam_access', label: 'Identity & Access' } }) }),
      },
    ]);
    renderInSession(<RerouteModal ticket={ticket()} onClose={() => undefined} />, rahul);
    const submit = screen.getByRole('button', { name: 'Re-route' });
    expect(submit).toBeDisabled();
    await userEvent.selectOptions(screen.getByLabelText(/Team that should own this/), 'iam_access');
    expect(submit).toBeDisabled(); // team alone is not enough
    await userEvent.click(screen.getByLabelText('Ticket is about something else'));
    expect(submit).toBeEnabled();
    await userEvent.click(submit);
    const call = calls.find((c) => c.url.endsWith('/actions/reroute'))!;
    expect(call.body).toMatchObject({ toTeam: 'iam_access', reason: 'wrong_intent', version: 3 });
  });

  it('offers only other teams, and intents of the chosen team', async () => {
    mockApi([]);
    renderInSession(<RerouteModal ticket={ticket()} onClose={() => undefined} />, rahul);
    const team = screen.getByLabelText(/Team that should own this/);
    expect(screen.queryByRole('option', { name: 'Network Operations' })).not.toBeInTheDocument();
    await userEvent.selectOptions(team, 'iam_access');
    expect(screen.getByRole('option', { name: 'New VPN access' })).toBeInTheDocument();
    expect(screen.queryByRole('option', { name: 'Laptop slow / freezing' })).not.toBeInTheDocument();
  });
});

describe('SLA chip', () => {
  it('is green above half the time left, amber below, red when breached', () => {
    const now = Date.parse('2026-11-28T12:00:00Z');
    const t = (createdH: number, dueH: number) => ({
      createdAt: new Date(now + createdH * 3_600_000).toISOString(),
      slaDueAt: new Date(now + dueH * 3_600_000).toISOString(),
    });
    expect(slaState(t(-2, 22), now).tone).toBe('ok');
    expect(slaState(t(-20, 4), now).tone).toBe('warn');
    expect(slaState(t(-30, -6), now)).toEqual({ tone: 'bad', text: 'SLA breached' });
  });
});

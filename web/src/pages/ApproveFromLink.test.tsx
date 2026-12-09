import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { calls, mockApi, renderApp } from '../test/utils';

const approval = {
  id: 7,
  ticketId: 12,
  ref: 'ZH-10012',
  requester: { id: 'u-emp-6', name: 'Ananya Iyer', title: 'RAN Software Engineer' },
  action: 'vpn_group_add',
  profile: 'Corporate (standard)',
  businessReason: 'Working from home this week',
  neededUntil: '2026-12-31',
  ticketText: "VPN won't connect",
  checks: { activeEmployee: true, managerFound: true, alreadyMember: false, profileAllowed: true },
  approverRelation: 'manager',
  status: 'pending',
  requestedAt: new Date().toISOString(),
  remindedAt: null,
  decidedAt: null,
  reason: null,
  escalationLevel: 0,
  ticketStatus: 'awaiting_approval',
};

function api(decision: 'approve' | 'deny', preview: { status?: number; json?: unknown } = {}) {
  return mockApi([
    { method: 'GET', path: '/demo/personas', reply: () => ({ json: [] }) },
    {
      method: 'POST',
      path: '/approvals/act/preview',
      reply: () => (preview.json ? preview : { json: { decision, approval } }),
    },
    {
      method: 'POST',
      path: '/approvals/act',
      reply: (c) => ({
        json: {
          ...approval,
          status: (c.body as { reason?: string }).reason ? 'denied' : 'approved',
          ticketStatus: 'resolved',
        },
      }),
    },
  ]);
}

describe('Approve from a notification link', () => {
  it('previews the request without signing in, confirms in a sheet, then uses the token', async () => {
    api('approve');
    renderApp('/approvals/act?token=tok-a&deny=tok-d');
    expect(
      await screen.findByRole('heading', { name: 'Ananya Iyer needs Corporate (standard) VPN' }),
    ).toBeInTheDocument();
    expect(screen.getByText('All 4 checks passed')).toBeInTheDocument();
    expect(calls.find((c) => c.url === '/api/approvals/act/preview')?.body).toEqual({ token: 'tok-a' });
    expect(calls.some((c) => c.url === '/api/me')).toBe(false); // no session needed

    await userEvent.click(screen.getByRole('button', { name: 'Approve' }));
    const sheet = screen.getByRole('dialog', { name: 'Approve Corporate (standard) VPN for Ananya Iyer?' });
    expect(calls.some((c) => c.url === '/api/approvals/act')).toBe(false); // nothing used before confirming
    await userEvent.click(sheet.querySelector('button.primary, button[class*="primary"]') as HTMLElement);
    expect(await screen.findByRole('heading', { name: 'Approved' })).toBeInTheDocument();
    expect(calls.find((c) => c.url === '/api/approvals/act')?.body).toEqual({ token: 'tok-a' });
  });

  it('declines with a reason from the chips, using the deny token', async () => {
    api('approve');
    renderApp('/approvals/act?token=tok-a&deny=tok-d');
    await userEvent.click(await screen.findByRole('button', { name: 'Decline' }));
    const submit = screen.getByRole('button', { name: 'Decline request' });
    expect(submit).toBeDisabled(); // a reason is required
    await userEvent.click(screen.getByRole('button', { name: 'Use the standard profile instead' }));
    await userEvent.click(submit);
    expect(await screen.findByRole('heading', { name: 'Declined' })).toBeInTheDocument();
    expect(calls.find((c) => c.url === '/api/approvals/act')?.body).toEqual({
      token: 'tok-d',
      reason: 'Use the standard profile instead',
    });
  });

  it('explains a used or expired link instead of failing silently', async () => {
    api('approve', { status: 409, json: { title: 'Conflict', detail: 'This link was already used' } });
    renderApp('/approvals/act?token=tok-a');
    expect(await screen.findByRole('alert')).toHaveTextContent('This link was already used');
    expect(screen.getByRole('link', { name: 'Open approvals in ZeroHop' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Source code on GitHub/ })).toHaveAttribute(
      'href',
      'https://github.com/yugh88/zerohop',
    );
  });
});

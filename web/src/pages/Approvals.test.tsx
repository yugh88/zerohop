import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ApprovalCard, UNDO_MS } from './Approvals';
import type { Approval } from '../api/types';
import { ananya, calls, mockApi, renderInSession } from '../test/utils';

const approval: Approval = {
  id: 7,
  ticketId: 12,
  ref: 'ZH-10012',
  requester: { id: 'u-emp-6', name: 'Ananya Iyer', title: 'RAN Software Engineer' },
  action: 'vpn.grant:engineering-lab',
  profile: 'Engineering lab',
  businessReason: 'Lab testing for the 5G release',
  neededUntil: '2026-12-31',
  ticketText: "VPN won't connect",
  checks: { activeEmployee: true, managerFound: true, alreadyMember: false, profileAllowed: true },
  approverRelation: 'manager',
  status: 'pending',
  requestedAt: new Date().toISOString(),
  escalationLevel: 0,
  ticketStatus: 'awaiting_approval',
};

const erik = { ...ananya, id: 'u-mgr-1', name: 'Erik Lindqvist', roles: ['employee', 'approver'] };

describe('Approval card', () => {
  it('shows who, what, why and the pre-checks', () => {
    mockApi([]);
    renderInSession(<ApprovalCard approval={approval} onDecided={() => undefined} />, erik);
    expect(screen.getByText('Ananya Iyer')).toBeInTheDocument();
    expect(screen.getByText('Engineering lab VPN')).toBeInTheDocument();
    expect(screen.getByText('Lab testing for the 5G release')).toBeInTheDocument();
    const checks = screen.getByRole('list', { name: 'Pre-checks' });
    expect(checks).toHaveTextContent('✓ Active employee');
    expect(checks).toHaveTextContent('✓ You are their manager');
    expect(checks).toHaveTextContent('✓ Not already a member');
    expect(checks).toHaveTextContent('✓ Profile allowed for role');
  });

  it("decline can't be submitted without a reason, and is sent after the undo window", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    mockApi([
      {
        method: 'POST',
        path: '/approvals/7/decision',
        reply: () => ({ json: { ...approval, status: 'denied', reason: 'Not needed' } }),
      },
    ]);
    const onDecided = vi.fn();
    renderInSession(<ApprovalCard approval={approval} onDecided={onDecided} />, erik);
    await userEvent.click(screen.getByRole('button', { name: 'Decline' }));
    const deny = screen.getByRole('button', { name: 'Decline request' });
    expect(deny).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Reason for declining/), '   ');
    expect(deny).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Reason for declining/), 'Not needed');
    expect(deny).toBeEnabled();
    await userEvent.click(deny);
    expect(screen.getByText("Ananya Iyer's request will be declined")).toBeInTheDocument();
    expect(calls.some((c) => c.url === '/api/approvals/7/decision')).toBe(false); // not yet: Undo is still possible
    act(() => vi.advanceTimersByTime(UNDO_MS));
    await vi.waitFor(() => expect(onDecided).toHaveBeenCalled());
    expect(calls.find((c) => c.url === '/api/approvals/7/decision')?.body).toEqual({
      decision: 'deny',
      reason: '   Not needed',
    });
    vi.useRealTimers();
  });

  it('approve sends the decision after the undo window and collapses to a receipt', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    mockApi([
      {
        method: 'POST',
        path: '/approvals/7/decision',
        reply: () => ({ json: { ...approval, status: 'approved', ticketStatus: 'resolved' } }),
      },
    ]);
    const onDecided = vi.fn();
    renderInSession(<ApprovalCard approval={approval} onDecided={onDecided} />, erik);
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }));
    expect(screen.getByText("Ananya Iyer's Engineering lab VPN will be approved")).toBeInTheDocument();
    act(() => vi.advanceTimersByTime(UNDO_MS));
    await vi.waitFor(() =>
      expect(onDecided).toHaveBeenCalledWith(expect.stringContaining('Access was set up automatically')),
    );
    vi.useRealTimers();
  });

  it('Undo within the window sends nothing and brings the card back', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    mockApi([]);
    const onDecided = vi.fn();
    renderInSession(<ApprovalCard approval={approval} onDecided={onDecided} />, erik);
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }));
    await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
    act(() => vi.advanceTimersByTime(UNDO_MS * 2));
    expect(calls.some((c) => c.url === '/api/approvals/7/decision')).toBe(false);
    expect(onDecided).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: 'Approve' })).toBeInTheDocument();
    vi.useRealTimers();
  });
});

describe('Notifications panel', () => {
  it('approves from the notification action with its token', async () => {
    const { Approvals } = await import('./Approvals');
    mockApi([
      {
        method: 'GET',
        path: '/demo/personas',
        reply: () => ({
          json: [{ id: 'u-mgr-1', name: 'Erik', title: null, roles: ['approver'], team: null, arm: null }],
        }),
      },
      { method: 'GET', path: '/approvals', reply: () => ({ json: [approval] }) },
      {
        method: 'GET',
        path: '/approvals/notifications',
        reply: () => ({
          json: [
            {
              approvalId: 7,
              ref: 'ZH-10012',
              message: 'Ananya Iyer asks for Engineering lab VPN',
              approveToken: 'tok-a',
              denyToken: 'tok-d',
              expiresAt: new Date().toISOString(),
            },
          ],
        }),
      },
      {
        method: 'POST',
        path: '/approvals/act',
        reply: () => ({ json: { ...approval, status: 'approved', ticketStatus: 'resolved' } }),
      },
    ]);
    renderInSession(<Approvals />, erik, '/approvals');
    expect(await screen.findByText(/Ananya Iyer asks for Engineering lab VPN/)).toBeInTheDocument();
    const panel = screen.getByRole('heading', { name: /Notifications/ }).parentElement!;
    await userEvent.click(within(panel).getByRole('button', { name: 'Approve' }));
    await vi.waitFor(() => expect(calls.find((c) => c.url === '/api/approvals/act')?.body).toEqual({ token: 'tok-a' }));
    expect(await screen.findByText(/Approved from the notification/)).toBeInTheDocument();
  });
});

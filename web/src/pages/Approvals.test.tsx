import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ApprovalCard } from './Approvals';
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

  it("deny can't be submitted without a reason", async () => {
    mockApi([
      {
        method: 'POST',
        path: '/approvals/7/decision',
        reply: () => ({ json: { ...approval, status: 'denied', reason: 'Not needed' } }),
      },
    ]);
    const onDecided = vi.fn();
    renderInSession(<ApprovalCard approval={approval} onDecided={onDecided} />, erik);
    await userEvent.click(screen.getByRole('button', { name: 'Deny' }));
    const deny = screen.getByRole('button', { name: 'Deny request' });
    expect(deny).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Reason for denying/), '   ');
    expect(deny).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Reason for denying/), 'Not needed');
    expect(deny).toBeEnabled();
    await userEvent.click(deny);
    expect(calls.find((c) => c.url === '/api/approvals/7/decision')?.body).toEqual({
      decision: 'deny',
      reason: '   Not needed',
    });
    await vi.waitFor(() => expect(onDecided).toHaveBeenCalled());
  });

  it('approve sends the decision and collapses to a receipt', async () => {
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
    await vi.waitFor(() =>
      expect(onDecided).toHaveBeenCalledWith(expect.stringContaining('Access was set up automatically')),
    );
  });
});

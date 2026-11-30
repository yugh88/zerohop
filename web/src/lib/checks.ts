import type { Approval } from '../api/types';

/** The approval pre-checks (server `Approval.checks`), in display order. `invert`: the check passes when the value is false. */
export const CHECKS: { key: string; ok: string; bad: string; invert?: boolean }[] = [
  { key: 'activeEmployee', ok: 'Active employee', bad: 'Not an active employee' },
  { key: 'managerFound', ok: 'You are their manager', bad: 'Manager not found' },
  { key: 'alreadyMember', ok: 'Not already a member', bad: 'Already has this access', invert: true },
  { key: 'profileAllowed', ok: 'Profile allowed for role', bad: 'Profile not usual for this role' },
];

export interface CheckResult {
  key: string;
  pass: boolean;
  label: string;
}

export function checkResults(a: Pick<Approval, 'checks' | 'approverRelation'>): CheckResult[] {
  return CHECKS.map((c) => {
    const raw = a.checks[c.key];
    const pass = c.invert ? raw === false : raw === true;
    const label =
      c.key === 'managerFound' && a.approverRelation === 'escalation'
        ? 'Escalated to you as their manager’s manager'
        : pass
          ? c.ok
          : c.bad;
    return { key: c.key, pass, label };
  });
}

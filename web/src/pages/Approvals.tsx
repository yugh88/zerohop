import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from '../api/client';
import { keys, useApprovals } from '../api/hooks';
import type { Approval, ApprovalNotification } from '../api/types';
import { usePersona } from '../persona/PersonaContext';
import { Button, Card, Empty, Field, TextArea } from '../components/ui';
import { dayMonth, relativeTime } from '../lib/format';
import s from './Approvals.module.css';

export function Approvals() {
  const list = useApprovals();
  const [receipts, setReceipts] = useState<Record<number, string>>({});
  const pending = (list.data ?? []).filter((a) => !receipts[a.id]);
  return (
    <div className={s.page}>
      <h1>Approvals</h1>
      {Object.entries(receipts).map(([id, text]) => (
        <p key={id} className={s.receipt} role="status">
          {text}
        </p>
      ))}
      <NotificationsPanel onDecided={(id, text) => setReceipts((r) => ({ ...r, [id]: text }))} />
      {list.isLoading ? (
        <Empty>Loading…</Empty>
      ) : pending.length === 0 ? (
        <Empty>Nothing waiting for you.</Empty>
      ) : (
        pending.map((a) => (
          <ApprovalCard key={a.id} approval={a} onDecided={(text) => setReceipts((r) => ({ ...r, [a.id]: text }))} />
        ))
      )}
    </div>
  );
}

/** Demo: what the Teams/e-mail notification carries. Its buttons use the signed single-use action tokens. */
function NotificationsPanel({ onDecided }: { onDecided: (approvalId: number, receipt: string) => void }) {
  const { demo } = usePersona();
  const qc = useQueryClient();
  const notes = useQuery({
    queryKey: ['approvals', 'notifications'],
    queryFn: () => api<ApprovalNotification[]>('/approvals/notifications'),
    enabled: demo,
  });
  const [denying, setDenying] = useState<number | null>(null);
  const [reason, setReason] = useState('');
  const act = useMutation({
    mutationFn: (v: { token: string; reason?: string; note: ApprovalNotification }) =>
      api<Approval>('/approvals/act', { body: { token: v.token, reason: v.reason } }),
    onSuccess: (r, v) => {
      void qc.invalidateQueries({ queryKey: keys.approvals });
      void qc.invalidateQueries({ queryKey: ['approvals', 'notifications'] });
      setDenying(null);
      onDecided(
        v.note.approvalId,
        `${r.status === 'approved' ? 'Approved' : 'Denied'} from the notification: ${v.note.message} (${v.note.ref}).`,
      );
    },
  });
  if (!demo || !notes.data || notes.data.length === 0) return null;
  return (
    <Card title="Notifications (as sent to Teams / e-mail)">
      <ul className={s.notes}>
        {notes.data.slice(0, 3).map((n) => (
          <li key={n.approvalId} className={s.note}>
            <span>
              {n.message} · {n.ref}
            </span>
            {denying === n.approvalId ? (
              <Field label="Reason for denying" required>
                {(id) => (
                  <>
                    <TextArea id={id} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
                    <div className={s.buttons}>
                      <Button
                        variant="primary"
                        disabled={!reason.trim() || act.isPending}
                        onClick={() => act.mutate({ token: n.denyToken, reason, note: n })}
                      >
                        Deny
                      </Button>
                      <Button variant="ghost" onClick={() => setDenying(null)}>
                        Back
                      </Button>
                    </div>
                  </>
                )}
              </Field>
            ) : (
              <div className={s.buttons}>
                <Button
                  size="small"
                  variant="primary"
                  disabled={act.isPending}
                  onClick={() => act.mutate({ token: n.approveToken, note: n })}
                >
                  Approve
                </Button>
                <Button size="small" onClick={() => (setReason(''), setDenying(n.approvalId))}>
                  Deny…
                </Button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {act.error && (
        <p role="alert" style={{ color: 'var(--bad)' }}>
          {(act.error as Error).message}
        </p>
      )}
    </Card>
  );
}

const CHECKS: { key: string; ok: string; bad: string; invert?: boolean }[] = [
  { key: 'activeEmployee', ok: 'Active employee', bad: 'Not an active employee' },
  { key: 'managerFound', ok: 'You are their manager', bad: 'Manager not found' },
  { key: 'alreadyMember', ok: 'Not already a member', bad: 'Already has this access', invert: true },
  { key: 'profileAllowed', ok: 'Profile allowed for role', bad: 'Profile not usual for this role' },
];

export function ApprovalCard({ approval: a, onDecided }: { approval: Approval; onDecided: (receipt: string) => void }) {
  const qc = useQueryClient();
  const [denying, setDenying] = useState(false);
  const [reason, setReason] = useState('');
  const decide = useMutation({
    mutationFn: (body: { decision: 'approve' | 'deny'; reason?: string }) =>
      api<Approval>(`/approvals/${a.id}/decision`, { body }),
    onSuccess: (r) => {
      void qc.invalidateQueries({ queryKey: keys.approvals });
      onDecided(
        r.status === 'approved'
          ? `Approved ${a.requester.name}'s ${a.profile ?? 'access'} request (${a.ref}). ${
              r.ticketStatus === 'resolved'
                ? 'Access was set up automatically.'
                : 'Identity & Access will finish the set-up.'
            }`
          : `Denied ${a.requester.name}'s request (${a.ref}): ${r.reason ?? ''}`,
      );
    },
  });
  const error = decide.error instanceof ApiError ? decide.error : null;
  const relation =
    a.approverRelation === 'escalation' ? 'Escalated to you (their manager did not respond in 24 h)' : null;
  return (
    <Card>
      <div className={s.card}>
        <div className={s.who}>
          <div>
            <h2>
              {a.requester.name}
              {a.requester.title ? <span className={s.meta}> · {a.requester.title}</span> : null}
            </h2>
            <p>
              wants <strong>{a.profile ? `${a.profile} VPN` : a.action}</strong>
              {a.neededUntil ? ` until ${dayMonth(a.neededUntil)}` : ''}
            </p>
          </div>
          <span className={s.meta}>
            {a.ref} · asked {relativeTime(a.requestedAt)}
          </span>
        </div>
        {a.businessReason && <p className={s.quote}>{a.businessReason}</p>}
        <ul className={s.checks} aria-label="Pre-checks">
          {CHECKS.map((c) => {
            const raw = a.checks[c.key];
            const pass = c.invert ? raw === false : raw === true;
            const label =
              c.key === 'managerFound' && a.approverRelation === 'escalation'
                ? 'Escalated to you as their manager’s manager'
                : pass
                  ? c.ok
                  : c.bad;
            return (
              <li key={c.key} className={pass ? s.pass : s.fail}>
                {pass ? '✓' : '✗'} {label}
              </li>
            );
          })}
        </ul>
        {relation && <p className={s.meta}>{relation}</p>}
        {denying ? (
          <Field label="Reason for denying" required error={error?.fieldErrors.reason}>
            {(id) => (
              <>
                <TextArea id={id} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
                <div className={s.buttons}>
                  <Button
                    variant="primary"
                    disabled={!reason.trim() || decide.isPending}
                    onClick={() => decide.mutate({ decision: 'deny', reason })}
                  >
                    Deny request
                  </Button>
                  <Button variant="ghost" onClick={() => setDenying(false)}>
                    Back
                  </Button>
                </div>
              </>
            )}
          </Field>
        ) : (
          <div className={s.buttons}>
            <Button
              variant="primary"
              disabled={decide.isPending}
              onClick={() => decide.mutate({ decision: 'approve' })}
            >
              Approve
            </Button>
            <Button onClick={() => setDenying(true)}>Deny</Button>
          </div>
        )}
        {error && Object.keys(error.fieldErrors).length === 0 && (
          <p role="alert" style={{ color: 'var(--bad)' }}>
            {error.message}
          </p>
        )}
      </div>
    </Card>
  );
}

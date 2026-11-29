import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from '../api/client';
import { keys, useApprovals } from '../api/hooks';
import type { Approval, ApprovalNotification } from '../api/types';
import { usePersona } from '../persona/PersonaContext';
import { Avatar, Button, Card, Empty, Field, ProgressRing, TextArea, cx } from '../components/ui';
import { checkResults } from '../lib/checks';
import { dayMonth, relativeTime } from '../lib/format';
import { useSession } from '../session';
import s from './Approvals.module.css';

/** Approve/decline wait this long before they are sent, so Undo is real (a sent grant cannot be taken back). */
export const UNDO_MS = 5000;

export function Approvals() {
  const list = useApprovals();
  const [receipts, setReceipts] = useState<Record<number, string>>({});
  const pending = (list.data ?? []).filter((a) => !receipts[a.id]);
  return (
    <div className={s.layout}>
      <div className={s.main}>
        <header className={s.head}>
          <h1 className={s.h1}>Waiting for you</h1>
          <p className={s.sub}>Everything is checked already. You only decide.</p>
        </header>
        {Object.entries(receipts).map(([id, text]) => (
          <p key={id} className={s.receipt} role="status">
            {text}
          </p>
        ))}
        <NotificationsPanel onDecided={(id, text) => setReceipts((r) => ({ ...r, [id]: text }))} />
        {list.isLoading ? (
          <Empty>Loading…</Empty>
        ) : pending.length === 0 ? (
          <Card>
            <Empty>Nothing waiting for you.</Empty>
          </Card>
        ) : (
          pending.map((a) => (
            <ApprovalCard key={a.id} approval={a} onDecided={(text) => setReceipts((r) => ({ ...r, [a.id]: text }))} />
          ))
        )}
      </div>
      <aside className={s.rail} aria-label="About your approvals">
        <Turnaround />
        <BackupApprover />
        <Card tone="dark" className={s.contrast}>
          <p className={s.contrastTitle}>Approve from anywhere.</p>
          <p>Reminder at 4 h. Teams and email notifications carry Approve and Decline buttons.</p>
        </Card>
      </aside>
    </div>
  );
}

/** Median hours from request to decision over this approver's decisions in the last 30 days. */
function Turnaround() {
  const all = useQuery({
    queryKey: ['approvals', 'all'],
    queryFn: () => api<Approval[]>('/approvals?status=all'),
    staleTime: 60_000,
  });
  const since = Date.now() - 30 * 86_400_000;
  const hours = (all.data ?? [])
    .filter((a) => a.decidedAt && new Date(a.decidedAt).getTime() > since)
    .map((a) => (new Date(a.decidedAt!).getTime() - new Date(a.requestedAt).getTime()) / 3_600_000)
    .sort((x, y) => x - y);
  if (hours.length === 0) return null;
  const mid = Math.floor(hours.length / 2);
  const median = hours.length % 2 ? hours[mid]! : (hours[mid - 1]! + hours[mid]!) / 2;
  const text = median < 1 ? `${Math.round(median * 60)} min` : `${median.toFixed(1)} h`;
  return (
    <Card className={s.turnaround}>
      <ProgressRing
        value={Math.max(0.04, 1 - median / 24)}
        size={84}
        thickness={8}
        tone="ok"
        label={`Your median turnaround ${text}`}
        center={<span className={s.ringValue}>{text}</span>}
      />
      <div>
        <p className={s.railTitle}>Your median turnaround</p>
        <p className={s.railMeta}>
          last 30 days · {hours.length} decision{hours.length === 1 ? '' : 's'} · escalates at 24 h
        </p>
      </div>
    </Card>
  );
}

function BackupApprover() {
  const { me } = useSession();
  if (!me.delegate) return null;
  return (
    <Card title="Backup approver">
      <div className={s.backup}>
        <Avatar name={me.delegate.name} id={me.delegate.id} />
        <div>
          <p className={s.railTitle}>{me.delegate.name}</p>
          <p className={s.railMeta}>Takes over after 12 h, or while you're away</p>
        </div>
      </div>
    </Card>
  );
}

/** Demo: what the Teams/e-mail notification carries. Its buttons use the signed single-use action tokens. */
function NotificationsPanel({ onDecided }: { onDecided: (approvalId: number, receipt: string) => void }) {
  const { demo } = usePersona();
  const qc = useQueryClient();
  const notes = useQuery({
    queryKey: ['approvals', 'notifications'],
    queryFn: () => api<ApprovalNotification[]>('/approvals/notifications?limit=3'),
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
        `${r.status === 'approved' ? 'Approved' : 'Declined'} from the notification: ${v.note.message} (${v.note.ref}).`,
      );
    },
  });
  if (!demo || !notes.data || notes.data.length === 0) return null;
  return (
    <Card title="Notifications (as sent to Teams / e-mail)" className={s.notes}>
      <ul className={s.noteList}>
        {notes.data.map((n) => (
          <li key={n.approvalId} className={s.note}>
            <span className={s.noteText}>
              {n.message} · {n.ref}
              <a
                className={s.phone}
                href={`/approvals/act?token=${encodeURIComponent(n.approveToken)}&deny=${encodeURIComponent(n.denyToken)}`}
                target="_blank"
                rel="noreferrer"
              >
                Open as on a phone
              </a>
            </span>
            {denying === n.approvalId ? (
              <Field label="Reason for declining" required>
                {(id) => (
                  <>
                    <TextArea id={id} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
                    <div className={s.buttons}>
                      <Button variant="link" onClick={() => setDenying(null)}>
                        Back
                      </Button>
                      <Button
                        variant="danger"
                        disabled={!reason.trim() || act.isPending}
                        onClick={() => act.mutate({ token: n.denyToken, reason, note: n })}
                      >
                        Decline
                      </Button>
                    </div>
                  </>
                )}
              </Field>
            ) : (
              <div className={s.buttons}>
                <Button size="small" onClick={() => (setReason(''), setDenying(n.approvalId))}>
                  Decline…
                </Button>
                <Button
                  size="small"
                  variant="primary"
                  disabled={act.isPending}
                  onClick={() => act.mutate({ token: n.approveToken, note: n })}
                >
                  Approve
                </Button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {act.error && (
        <p role="alert" className={s.error}>
          {(act.error as Error).message}
        </p>
      )}
    </Card>
  );
}

type Decision = { decision: 'approve' | 'deny'; reason?: string };

export function ApprovalCard({ approval: a, onDecided }: { approval: Approval; onDecided: (receipt: string) => void }) {
  const qc = useQueryClient();
  const [denying, setDenying] = useState(false);
  const [reason, setReason] = useState('');
  const [queued, setQueued] = useState<Decision | null>(null);
  const timer = useRef<number | null>(null);
  const decide = useMutation({
    mutationFn: (body: Decision) => api<Approval>(`/approvals/${a.id}/decision`, { body }),
    onSuccess: (r) => {
      void qc.invalidateQueries({ queryKey: keys.approvals });
      onDecided(
        r.status === 'approved'
          ? `Approved ${a.requester.name}'s ${a.profile ?? 'access'} request (${a.ref}). ${
              r.ticketStatus === 'resolved'
                ? 'Access was set up automatically.'
                : 'Identity & Access will finish the set-up.'
            }`
          : `Declined ${a.requester.name}'s request (${a.ref}): ${r.reason ?? ''}`,
      );
    },
    onError: () => setQueued(null),
  });
  useEffect(() => () => void (timer.current && window.clearTimeout(timer.current)), []);
  const queue = (d: Decision) => {
    setQueued(d);
    timer.current = window.setTimeout(() => {
      timer.current = null;
      decide.mutate(d);
    }, UNDO_MS);
  };
  const undo = () => {
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = null;
    setQueued(null);
  };
  const error = decide.error instanceof ApiError ? decide.error : null;
  const relation =
    a.approverRelation === 'escalation' ? 'Escalated to you (their manager did not respond in 24 h)' : null;
  const what = a.profile ? `${a.profile} VPN` : a.action;

  if (queued) {
    return (
      <Card className={s.collapsed}>
        <div className={s.receiptRow} role="status">
          <span className={cx(s.receiptMark, queued.decision === 'approve' ? s.markOk : s.markNo)} aria-hidden="true">
            {queued.decision === 'approve' ? '✓' : '✕'}
          </span>
          <span className={s.receiptText}>
            {decide.isPending
              ? queued.decision === 'approve'
                ? `Approving ${a.requester.name}'s ${what}…`
                : `Declining ${a.requester.name}'s request…`
              : queued.decision === 'approve'
                ? `${a.requester.name}'s ${what} will be approved`
                : `${a.requester.name}'s request will be declined`}
          </span>
          {!decide.isPending && (
            <Button variant="link" onClick={undo}>
              Undo
            </Button>
          )}
        </div>
        {!decide.isPending && <span className={s.countdown} aria-hidden="true" />}
      </Card>
    );
  }

  return (
    <Card className={s.card}>
      <div className={s.who}>
        <Avatar name={a.requester.name} id={a.requester.id} size="lg" />
        <div className={s.whoText}>
          <p className={s.meta}>
            <strong className={s.name}>{a.requester.name}</strong>
            {a.requester.title ? <span> · {a.requester.title}</span> : null} · {relativeTime(a.requestedAt)} · {a.ref}
          </p>
          <h2 className={s.wants}>
            wants <strong>{what}</strong>
            {a.neededUntil ? <span className={s.until}> until {dayMonth(a.neededUntil)}</span> : null}
          </h2>
          {a.businessReason && <p className={s.quote}>{a.businessReason}</p>}
        </div>
      </div>
      <ul className={s.checks} aria-label="Pre-checks">
        {checkResults(a).map((c) => (
          <li key={c.key} className={c.pass ? s.pass : s.fail}>
            {c.pass ? '✓' : '!'} {c.label}
          </li>
        ))}
      </ul>
      {relation && <p className={s.meta}>{relation}</p>}
      {denying ? (
        <Field label="Reason for declining" required error={error?.fieldErrors.reason}>
          {(id) => (
            <>
              <TextArea id={id} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
              <div className={s.buttons}>
                <Button variant="link" onClick={() => setDenying(false)}>
                  Back
                </Button>
                <Button
                  variant="danger"
                  disabled={!reason.trim() || decide.isPending}
                  onClick={() => queue({ decision: 'deny', reason })}
                >
                  Decline request
                </Button>
              </div>
            </>
          )}
        </Field>
      ) : (
        <div className={s.buttons}>
          <Button onClick={() => setDenying(true)}>Decline</Button>
          <Button variant="primary" disabled={decide.isPending} onClick={() => queue({ decision: 'approve' })}>
            Approve
          </Button>
        </div>
      )}
      {error && Object.keys(error.fieldErrors).length === 0 && (
        <p role="alert" className={s.error}>
          {error.message}
        </p>
      )}
    </Card>
  );
}

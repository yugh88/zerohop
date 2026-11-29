import { useEffect, useRef, useState } from 'react';
import { useTicket, useTickets } from '../api/hooks';
import { useTicketAction } from '../api/useTicketAction';
import type { Ticket } from '../api/types';
import {
  Button,
  Card,
  Drawer,
  Empty,
  Field,
  ProgressRing,
  StatusPill,
  TextArea,
  Timeline,
  cx,
  timelineItems,
  useToast,
} from '../components/ui';
import { Icon } from '../components/Icon';
import { eventSentence } from '../lib/copy';
import { STATUS_LABEL, etaLabel, relativeTime } from '../lib/format';
import { useSession } from '../session';
import s from './MyRequests.module.css';

const DONE = new Set(['resolved', 'closed', 'self_resolved']);
const PROGRESS: Record<string, number> = {
  triage: 0.15,
  queued: 0.3,
  awaiting_approval: 0.45,
  in_progress: 0.6,
  awaiting_employee: 0.6,
  fulfilling: 0.8,
  cancelled: 0,
};

export function MyRequests() {
  const { me } = useSession();
  const list = useTickets('mine', { poll: true });
  const [open, setOpen] = useState<number | null>(null);
  const mine = (list.data?.items ?? []).filter((t) => t.requester.id === me.id);
  // In-app notification on every status change (the server also sends ticket_status_notified to Teams/e-mail).
  const toast = useToast();
  const seen = useRef<Map<number, string> | null>(null);
  useEffect(() => {
    if (!list.data) return;
    const now = new Map(mine.map((t) => [t.id, t.status] as const));
    if (seen.current) {
      for (const t of mine) {
        const before = seen.current.get(t.id);
        if (before && before !== t.status)
          toast(`${t.ref} is now ${(STATUS_LABEL[t.status] ?? t.status).toLowerCase()}`);
      }
    }
    seen.current = now;
  }, [list.data, mine, toast]);
  return (
    <div className={s.layout}>
      <header className={s.head}>
        <h1 className={s.h1}>My requests</h1>
        <p className={s.sub}>Everything you've asked for, and where it is now.</p>
      </header>
      {list.isLoading ? (
        <Empty>Loading…</Empty>
      ) : mine.length === 0 ? (
        <Card>
          <Empty>You haven't raised any requests yet.</Empty>
        </Card>
      ) : (
        <Card className={s.listCard}>
          <ul className={s.list}>
            {mine.map((t) => {
              const done = DONE.has(t.status);
              const p = PROGRESS[t.status] ?? (done ? 1 : 0.2);
              return (
                <li key={t.id} className={s.item}>
                  <button type="button" className={s.rowButton} onClick={() => setOpen(t.id)}>
                    <ProgressRing
                      value={p}
                      size={44}
                      thickness={4}
                      tone={done ? 'ok' : 'accent'}
                      label={`${STATUS_LABEL[t.status] ?? t.status}, ${Math.round(p * 100)}% along`}
                      center={done ? <Icon name="check" size={15} /> : undefined}
                    />
                    <span className={s.rowText}>
                      <span className={s.title}>{t.text.split('\n')[0]}</span>
                      <span className={s.meta}>
                        <span className={s.ref}>{t.ref}</span> · {t.team.label}
                      </span>
                    </span>
                    <span className={s.right}>
                      <StatusPill status={t.status} />
                      <span className={s.meta}>{etaLabel(t.etaAt, t.etaText) ?? relativeTime(t.createdAt)}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </Card>
      )}
      {open !== null && <RequestDrawer id={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

/** Request detail: a Drawer from the right on tablet and desktop, full screen on a phone. */
function RequestDrawer({ id, onClose }: { id: number; onClose: () => void }) {
  const { me, labels } = useSession();
  const q = useTicket(id);
  const t = q.data;
  return (
    <Drawer
      title={t ? `Request ${t.ref}` : 'Request details'}
      onClose={onClose}
      header={
        <div className={s.drawerHead}>
          <h2 className={s.drawerTitle}>{t ? t.ref : 'Loading…'}</h2>
          {t && (
            <p className={s.meta}>
              {t.team.label} · raised {relativeTime(t.createdAt)}
            </p>
          )}
        </div>
      }
    >
      {t && (
        <>
          <div className={s.statusRow}>
            <StatusPill status={t.status} />
            {etaLabel(t.etaAt, t.etaText) && <span className={s.meta}>{etaLabel(t.etaAt, t.etaText)}</span>}
          </div>
          <blockquote className={s.quote}>{t.text}</blockquote>
          <Timeline items={timelineItems(t.timeline, (e) => eventSentence(e, labels, me.id, 'employee'))} />
          <EmployeeActions ticket={t} />
        </>
      )}
    </Drawer>
  );
}

function EmployeeActions({ ticket }: { ticket: Ticket }) {
  const act = useTicketAction(ticket);
  const [reply, setReply] = useState('');
  const [rating, setRating] = useState<number | null>(null);
  const [reopening, setReopening] = useState(false);
  const [reason, setReason] = useState('');
  const can = (a: string) => ticket.allowedActions.includes(a);
  return (
    <>
      {can('reply') && (
        <Field label="Your reply" required>
          {(id) => (
            <>
              <TextArea id={id} rows={3} value={reply} onChange={(e) => setReply(e.target.value)} />
              <div>
                <Button
                  variant="primary"
                  disabled={!reply.trim() || act.isPending}
                  onClick={() =>
                    act.mutate({ action: 'reply', body: { message: reply } }, { onSuccess: () => setReply('') })
                  }
                >
                  Send reply
                </Button>
              </div>
            </>
          )}
        </Field>
      )}
      {can('confirm') && !reopening && (
        <div className={s.confirm}>
          <h3>Did this fix it?</h3>
          <div>
            <p className={s.meta} id="rate-label">
              How was it? (optional)
            </p>
            <div className={s.stars} role="group" aria-labelledby="rate-label">
              {[1, 2, 3, 4, 5].map((n) => (
                <button
                  key={n}
                  type="button"
                  className={cx(s.star, rating !== null && n <= rating && s.starOn)}
                  aria-pressed={rating === n}
                  aria-label={`${n} of 5`}
                  onClick={() => setRating(n)}
                >
                  {n}
                </button>
              ))}
            </div>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <Button
              variant="primary"
              disabled={act.isPending}
              onClick={() => act.mutate({ action: 'confirm', body: { csat: rating } })}
            >
              Yes, close it
            </Button>
            <Button onClick={() => setReopening(true)}>No, reopen</Button>
          </div>
        </div>
      )}
      {can('reopen') && !can('confirm') && !reopening && (
        <Button variant="link" onClick={() => setReopening(true)}>
          Not fixed after all? Reopen
        </Button>
      )}
      {reopening && (
        <Field label="What's still wrong?" required>
          {(id) => (
            <>
              <TextArea id={id} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
              <div style={{ display: 'flex', gap: 8 }}>
                <Button
                  variant="primary"
                  disabled={!reason.trim() || act.isPending}
                  onClick={() =>
                    act.mutate({ action: 'reopen', body: { reason } }, { onSuccess: () => setReopening(false) })
                  }
                >
                  Reopen request
                </Button>
                <Button variant="link" onClick={() => setReopening(false)}>
                  Never mind
                </Button>
              </div>
            </>
          )}
        </Field>
      )}
      {can('cancel') && (
        <Button variant="link" className="" onClick={() => act.mutate({ action: 'cancel' })}>
          Cancel this request
        </Button>
      )}
    </>
  );
}

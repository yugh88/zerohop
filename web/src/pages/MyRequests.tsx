import { useEffect, useRef, useState } from 'react';
import { useTicket, useTickets } from '../api/hooks';
import { useTicketAction } from '../api/useTicketAction';
import type { Ticket } from '../api/types';
import { Button, Empty, Field, StatusPill, TextArea, Timeline, cx, timelineItems, useToast } from '../components/ui';
import { eventSentence } from '../lib/copy';
import { STATUS_LABEL, etaLabel, relativeTime } from '../lib/format';
import { useSession } from '../session';
import s from './MyRequests.module.css';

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
      <h1>My requests</h1>
      {list.isLoading ? (
        <Empty>Loading…</Empty>
      ) : mine.length === 0 ? (
        <Empty>You haven't raised any requests yet.</Empty>
      ) : (
        <ul className={s.list}>
          {mine.map((t) => (
            <li key={t.id} className={s.item}>
              <button type="button" className={s.rowButton} onClick={() => setOpen(t.id)}>
                <span className={s.ref}>{t.ref}</span>
                <span>
                  <span className={s.title}>{t.text.split('\n')[0]}</span>
                  <span className={s.meta}> · {t.team.label}</span>
                </span>
                <span className={s.right}>
                  <StatusPill status={t.status} />
                  <span className={s.meta}>{etaLabel(t.etaAt, t.etaText) ?? relativeTime(t.createdAt)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {open !== null && <RequestDrawer id={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

function RequestDrawer({ id, onClose }: { id: number; onClose: () => void }) {
  const { me, labels } = useSession();
  const q = useTicket(id);
  const t = q.data;
  return (
    <aside className={s.drawer} aria-label="Request details">
      <div className={s.drawerHead}>
        <div>
          <h2>{t ? t.ref : 'Loading…'}</h2>
          {t && (
            <p className={s.meta}>
              {t.team.label} · raised {relativeTime(t.createdAt)}
            </p>
          )}
        </div>
        <Button variant="ghost" onClick={onClose} aria-label="Close details">
          Close
        </Button>
      </div>
      {t && (
        <>
          <StatusPill status={t.status} />
          {etaLabel(t.etaAt, t.etaText) && <p className={s.meta}>{etaLabel(t.etaAt, t.etaText)}</p>}
          <p>{t.text}</p>
          <Timeline items={timelineItems(t.timeline, (e) => eventSentence(e, labels, me.id, 'employee'))} />
          <EmployeeActions ticket={t} />
        </>
      )}
    </aside>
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
        <Button variant="ghost" onClick={() => setReopening(true)}>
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
                <Button variant="ghost" onClick={() => setReopening(false)}>
                  Never mind
                </Button>
              </div>
            </>
          )}
        </Field>
      )}
      {can('cancel') && (
        <Button variant="ghost" className="" onClick={() => act.mutate({ action: 'cancel' })}>
          Cancel this request
        </Button>
      )}
    </>
  );
}

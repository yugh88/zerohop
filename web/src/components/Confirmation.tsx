import { Link } from 'react-router-dom';
import type { Ticket } from '../api/types';
import { eventSentence } from '../lib/copy';
import { useSession } from '../session';
import { Icon } from './Icon';
import { Button, Card, StatusPill, Timeline, timelineItems } from './ui';
import s from './Confirmation.module.css';

/** The receipt after sending (or after "That fixed it"): headline, reference, status and what happened so far. */
export function Confirmation({ ticket, onAnother }: { ticket: Ticket; onAnother: () => void }) {
  const { me, labels } = useSession();
  const items = timelineItems(ticket.timeline, (e) => eventSentence(e, labels, me.id, 'employee'));
  const fixed = ticket.status === 'self_resolved';
  const headline = fixed
    ? 'Glad that worked.'
    : ticket.status === 'awaiting_approval'
      ? `Sent for approval to ${ticket.approval?.approver.name ?? 'your manager'}`
      : ticket.status === 'resolved'
        ? 'Done'
        : `Request sent to ${ticket.team.label}`;
  return (
    <Card className={s.card}>
      <div className={s.done} role="status">
        <div className={s.head}>
          <span className={fixed ? s.checkOk : s.check} aria-hidden="true">
            <Icon name={fixed ? 'check' : 'arrow'} size={22} />
          </span>
          <div>
            <h1 className={fixed ? s.serif : s.title}>{headline}</h1>
            <p className={s.meta}>
              <span className={s.ref}>{ticket.ref}</span> · <StatusPill status={ticket.status} />
            </p>
          </div>
        </div>
        {fixed && <p className={s.sub}>We've noted it as fixed by you, so nobody needs to pick it up.</p>}
        <Timeline items={items} />
        <div className={s.actions}>
          <Link to="/requests">See my requests</Link>
          <Button variant="link" onClick={onAnother}>
            Ask about something else
          </Button>
        </div>
      </div>
    </Card>
  );
}

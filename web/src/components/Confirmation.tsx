import { Link } from 'react-router-dom';
import type { Ticket } from '../api/types';
import { eventSentence } from '../lib/copy';
import { useSession } from '../session';
import { Button, Card, StatusPill, Timeline, timelineItems } from './ui';
import s from '../pages/GetHelp.module.css';

export function Confirmation({ ticket, onAnother }: { ticket: Ticket; onAnother: () => void }) {
  const { me, labels } = useSession();
  const items = timelineItems(ticket.timeline, (e) => eventSentence(e, labels, me.id, 'employee'));
  const headline =
    ticket.status === 'self_resolved'
      ? "Great, glad that's sorted."
      : ticket.status === 'awaiting_approval'
        ? `Sent for approval to ${ticket.approval?.approver.name ?? 'your manager'}`
        : ticket.status === 'resolved'
          ? 'Done'
          : `Request sent to ${ticket.team.label}`;
  return (
    <Card>
      <div className={s.done} role="status">
        <div>
          <h1>{headline}</h1>
          <p>
            <span className={s.ref}>{ticket.ref}</span> · <StatusPill status={ticket.status} />
          </p>
        </div>
        <Timeline items={items} />
        <div className={s.actions}>
          <Link to="/requests">See my requests</Link>
          <Button variant="ghost" onClick={onAnother}>
            Ask about something else
          </Button>
        </div>
      </div>
    </Card>
  );
}

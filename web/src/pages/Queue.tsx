import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from '../api/client';
import { useTicket, useTickets } from '../api/hooks';
import { useTicketAction } from '../api/useTicketAction';
import type { Ticket } from '../api/types';
import {
  Button,
  Card,
  Empty,
  Field,
  Modal,
  ModalActions,
  Pill,
  RadioList,
  Select,
  StatusPill,
  TextArea,
  Timeline,
  cx,
  timelineItems,
  useToast,
} from '../components/ui';
import { decisionWords, eventSentence } from '../lib/copy';
import { humanize, relativeTime } from '../lib/format';
import { useSession } from '../session';
import s from './Queue.module.css';

type Tab = 'team' | 'mine' | 'triage';

export function slaState(
  t: Pick<Ticket, 'createdAt' | 'slaDueAt'>,
  now = Date.now(),
): { tone: 'ok' | 'warn' | 'bad'; text: string } {
  if (!t.slaDueAt) return { tone: 'ok', text: 'No SLA' };
  const due = new Date(t.slaDueAt).getTime();
  const start = new Date(t.createdAt).getTime();
  const left = due - now;
  if (left <= 0) return { tone: 'bad', text: 'SLA breached' };
  const hoursLeft = Math.max(1, Math.round(left / 3_600_000));
  return { tone: left / (due - start) > 0.5 ? 'ok' : 'warn', text: `${hoursLeft} h left` };
}

export function Queue() {
  const { me, taxonomy } = useSession();
  const isTriage = me.team === taxonomy.routing.triageTeam;
  const [tab, setTab] = useState<Tab>(isTriage ? 'triage' : 'team');
  const list = useTickets(tab === 'mine' ? 'mine' : tab, { poll: true });
  const items = (list.data?.items ?? []).filter(
    (t) => tab !== 'mine' || (t.assignee?.id === me.id && t.status !== 'closed'),
  );
  const [selected, setSelected] = useState<number | null>(null);
  useEffect(() => {
    if (list.isFetching) return; // don't override a selection (e.g. from Take next) before the list has refreshed
    if (items.length > 0 && (selected === null || !items.some((t) => t.id === selected))) setSelected(items[0]!.id);
    if (items.length === 0 && selected !== null && !list.isFetching) setSelected(null);
  }, [items, selected, list.isFetching]);
  const qc = useQueryClient();
  const toast = useToast();
  const next = useMutation({
    mutationFn: () => api<Ticket>('/tickets/next', { method: 'POST' }),
    onSuccess: (t) => {
      qc.setQueryData(['ticket', t.id], t);
      void qc.invalidateQueries({ queryKey: ['tickets'] });
      setTab('mine');
      setSelected(t.id);
    },
    onError: (e) => toast(e instanceof ApiError ? e.message : 'Could not take the next ticket'),
  });
  const tabs: { key: Tab; label: string }[] = [
    { key: 'team', label: 'Team queue' },
    { key: 'mine', label: 'Mine' },
    ...(isTriage ? [{ key: 'triage' as const, label: 'Triage' }] : []),
  ];
  return (
    <div className={s.layout}>
      <section className={s.left} aria-label="Tickets">
        {tab !== 'triage' && (
          <div className={s.takeNext}>
            <Button variant="primary" disabled={next.isPending} onClick={() => next.mutate()}>
              {next.isPending ? 'Taking…' : 'Take next'}
            </Button>
            <span className={s.hint}>Smallest job first; anything waiting over 8 h goes first</span>
          </div>
        )}
        <div className={s.tabs} role="tablist">
          {tabs.map((t) => (
            <button
              key={t.key}
              role="tab"
              aria-selected={tab === t.key}
              className={cx(s.tab, tab === t.key && s.tabActive)}
              onClick={() => setTab(t.key)}
            >
              {t.label}
            </button>
          ))}
        </div>
        {list.isLoading ? (
          <Empty>Loading…</Empty>
        ) : items.length === 0 ? (
          <Empty>Nothing here right now.</Empty>
        ) : (
          <ul className={s.rows}>
            {items.map((t) => {
              const sla = slaState(t);
              return (
                <li key={t.id}>
                  <button className={cx(s.row, selected === t.id && s.rowActive)} onClick={() => setSelected(t.id)}>
                    <span className={s.rowTop}>
                      <span
                        className={cx(s.dot, t.priority === 1 && s.p1, t.priority === 2 && s.p2)}
                        aria-label={`Priority ${t.priority}`}
                      />
                      <span className={s.ref}>{t.ref}</span>
                      <Pill tone={sla.tone}>{sla.text}</Pill>
                      <span className={s.age}>{relativeTime(t.createdAt)}</span>
                    </span>
                    <span className={s.rowTitle}>{t.text}</span>
                    {t.expectedWorkH != null && t.status === 'queued' && (
                      <span className={s.hint}>
                        ~{t.expectedWorkH < 1 ? `${Math.round(t.expectedWorkH * 60)} min` : `${t.expectedWorkH} h`} work
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>
      <div>
        {selected !== null ? (
          <AgentTicket id={selected} triageTab={tab === 'triage'} />
        ) : (
          <Empty>Choose a ticket.</Empty>
        )}
      </div>
    </div>
  );
}

function AgentTicket({ id, triageTab }: { id: number; triageTab: boolean }) {
  const { me, labels, taxonomy } = useSession();
  const q = useTicket(id);
  const t = q.data;
  const act = useTicketAction(t);
  const [message, setMessage] = useState('');
  const [rerouting, setRerouting] = useState(false);
  const [resolving, setResolving] = useState(false);
  if (!t) return <Empty>Loading…</Empty>;
  const can = (a: string) => t.allowedActions.includes(a);
  const sla = slaState(t);
  const diag = t.diagnostics as {
    data?: Record<string, unknown>;
    findings?: { code: string; message: string; severity: string }[];
    recommendations?: { code: string; label: string }[];
    correction?: { fromIntent: string; toIntent: string; finding: string };
  };
  const terms = ((t.prediction.explanation as { term: string }[] | undefined) ?? []).slice(0, 4).map((x) => x.term);
  const lastReroute = [...t.timeline].reverse().find((e) => e.type === 'rerouted');
  const suggestions = ((t.prediction.options as string[] | undefined) ?? []).filter((k) =>
    taxonomy.intents.some((i) => i.key === k),
  );
  return (
    <div className={s.detail}>
      <div className={s.head}>
        <div>
          <h1>
            {t.ref} <StatusPill status={t.status} />
          </h1>
          <p className={s.age} style={{ marginLeft: 0 }}>
            {t.requester.name}
            {t.requester.title ? `, ${t.requester.title}` : ''} · raised {relativeTime(t.createdAt)} · with{' '}
            {t.team.label}
            {t.assignee ? ` · ${t.assignee.id === me.id ? 'assigned to you' : `assigned to ${t.assignee.name}`}` : ''}
          </p>
        </div>
        <Pill tone={sla.tone}>{sla.text}</Pill>
      </div>
      <p>{t.text}</p>

      <div className={s.why}>
        <h3>Why it's here</h3>
        <p>
          {lastReroute
            ? `Rerouted from ${labels.team(lastReroute.data.fromTeam)}: ${labels.reason(lastReroute.data.reason).toLowerCase()}`
            : decisionWords(t.routingDecision, t.prediction, labels)}
          {t.intentLabel ? ` · ${t.intentLabel}` : ''}
        </p>
        {terms.length > 0 && (
          <p className={s.age} style={{ marginLeft: 0 }}>
            Top words: {terms.join(', ')}
          </p>
        )}
        {diag.correction && (
          <p className={s.correction}>
            Changed to <em>{labels.intent(diag.correction.toIntent)}</em>: {diag.correction.finding.toLowerCase()}
          </p>
        )}
      </div>

      {triageTab && can('triage') && suggestions.length > 0 && (
        <Card title="Suggested routes">
          <div className={s.suggestions}>
            {suggestions.slice(0, 3).map((k) => (
              <Button
                key={k}
                onClick={() => act.mutate({ action: 'triage', body: { intent: k } })}
                disabled={act.isPending}
              >
                Route to {labels.intent(k)}
              </Button>
            ))}
          </div>
        </Card>
      )}

      {diag.data && (
        <Card title="Diagnostics">
          <dl className={s.grid}>
            {Object.entries(diag.data).map(([k, v]) => (
              <div key={k}>
                <dt>{humanize(k)}</dt>
                <dd>{Array.isArray(v) ? (v.length ? v.join(', ') : 'none') : String(v)}</dd>
              </div>
            ))}
          </dl>
          {(diag.findings ?? []).map((f) => (
            <p key={f.code} className={f.severity === 'warn' ? s.finding : undefined}>
              {f.message}
            </p>
          ))}
          {(diag.recommendations ?? []).length > 0 && (
            <p style={{ marginTop: 8 }}>Recommended: {(diag.recommendations ?? []).map((r) => r.label).join(' · ')}</p>
          )}
        </Card>
      )}

      {Object.keys(t.fields).length > 0 && (
        <Card title="What the employee told us">
          <dl className={s.grid}>
            {Object.entries(t.fields).map(([k, v]) => (
              <div key={k}>
                <dt>{humanize(k)}</dt>
                <dd>{String(v)}</dd>
              </div>
            ))}
          </dl>
        </Card>
      )}

      <Card title="Timeline">
        <Timeline items={timelineItems(t.timeline, (e) => eventSentence(e, labels, me.id, 'agent'))} />
      </Card>

      {can('comment') && (
        <Field label="Message">
          {(fid) => <TextArea id={fid} rows={2} value={message} onChange={(e) => setMessage(e.target.value)} />}
        </Field>
      )}

      <div className={s.actions}>
        {can('claim') && (
          <Button variant="primary" disabled={act.isPending} onClick={() => act.mutate({ action: 'claim' })}>
            Claim
          </Button>
        )}
        {can('request-info') && (
          <Button
            disabled={!message.trim() || act.isPending}
            onClick={() =>
              act.mutate({ action: 'request-info', body: { message } }, { onSuccess: () => setMessage('') })
            }
          >
            Request info
          </Button>
        )}
        {can('comment') && (
          <Button
            disabled={!message.trim() || act.isPending}
            onClick={() => act.mutate({ action: 'comment', body: { message } }, { onSuccess: () => setMessage('') })}
          >
            Comment
          </Button>
        )}
        {can('resolve') && <Button onClick={() => setResolving(true)}>Resolve</Button>}
        {can('reroute') && <Button onClick={() => setRerouting(true)}>Re-route</Button>}
      </div>

      {rerouting && <RerouteModal ticket={t} onClose={() => setRerouting(false)} />}
      {resolving && <ResolveModal ticket={t} onClose={() => setResolving(false)} />}
    </div>
  );
}

export function RerouteModal({ ticket, onClose }: { ticket: Ticket; onClose: () => void }) {
  const { taxonomy } = useSession();
  const act = useTicketAction(ticket);
  const [team, setTeam] = useState('');
  const [intent, setIntent] = useState('');
  const [reason, setReason] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const errors = act.error instanceof ApiError ? act.error.fieldErrors : {};
  const intents = taxonomy.intents.filter((i) => i.team === team);
  return (
    <Modal title={`Re-route ${ticket.ref}`} onClose={onClose}>
      <Field label="Team that should own this" required error={errors.toTeam}>
        {(id) => (
          <Select
            id={id}
            value={team}
            onChange={(e) => {
              setTeam(e.target.value);
              setIntent('');
            }}
          >
            <option value="">Choose a team</option>
            {taxonomy.teams
              .filter((t) => t.key !== ticket.team.key)
              .map((t) => (
                <option key={t.key} value={t.key}>
                  {t.label}
                </option>
              ))}
          </Select>
        )}
      </Field>
      {intents.length > 0 && (
        <Field label="What it is really about (optional)" error={errors.toIntent}>
          {(id) => (
            <Select id={id} value={intent} onChange={(e) => setIntent(e.target.value)}>
              <option value="">Not sure</option>
              {intents.map((i) => (
                <option key={i.key} value={i.key}>
                  {i.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      )}
      <RadioList
        legend="Reason (required)"
        name="reroute-reason"
        value={reason}
        onChange={setReason}
        options={taxonomy.rerouteReasons.map((r) => ({ value: r.key, label: r.label }))}
      />
      {errors.reason && <p style={{ color: 'var(--bad)' }}>{errors.reason}</p>}
      <Field label="Note (optional)">
        {(id) => <TextArea id={id} rows={2} value={note} onChange={(e) => setNote(e.target.value)} />}
      </Field>
      <ModalActions>
        <Button variant="ghost" onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant="primary"
          disabled={!team || !reason || act.isPending}
          onClick={() =>
            act.mutate(
              {
                action: 'reroute',
                body: { toTeam: team, toIntent: intent || undefined, reason, note: note || undefined },
              },
              { onSuccess: onClose },
            )
          }
        >
          Re-route
        </Button>
      </ModalActions>
    </Modal>
  );
}

function ResolveModal({ ticket, onClose }: { ticket: Ticket; onClose: () => void }) {
  const act = useTicketAction(ticket);
  const [resolution, setResolution] = useState('');
  return (
    <Modal title={`Resolve ${ticket.ref}`} onClose={onClose}>
      <Field label="What fixed it" required hint="The employee sees this and confirms or reopens.">
        {(id) => <TextArea id={id} rows={3} value={resolution} onChange={(e) => setResolution(e.target.value)} />}
      </Field>
      <ModalActions>
        <Button variant="ghost" onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant="primary"
          disabled={!resolution.trim() || act.isPending}
          onClick={() => act.mutate({ action: 'resolve', body: { resolution } }, { onSuccess: onClose })}
        >
          Resolve
        </Button>
      </ModalActions>
    </Modal>
  );
}

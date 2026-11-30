import { useEffect, useState, type ReactNode } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from '../api/client';
import { useTicket, useTickets } from '../api/hooks';
import { useTicketAction } from '../api/useTicketAction';
import type { Ticket } from '../api/types';
import { Icon } from '../components/Icon';
import {
  Avatar,
  Button,
  Card,
  Chip,
  Dialog,
  DialogActions,
  Drawer,
  Empty,
  Field,
  ProgressRing,
  RadioList,
  SegmentedControl,
  Select,
  SlaChip,
  StatusPill,
  TextArea,
  Timeline,
  cx,
  timelineItems,
  useToast,
} from '../components/ui';
import { decisionWords, eventSentence } from '../lib/copy';
import { humanize, relativeTime } from '../lib/format';
import { useLayout } from '../lib/useMediaQuery';
import { useSession } from '../session';
import s from './Queue.module.css';

type Tab = 'team' | 'mine' | 'triage';
const GUARD_H = 8; // anything waiting longer jumps the line (QueueOrder guard)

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

const workText = (h: number) => (h < 1 ? `~${Math.round(h * 60)} min` : `~${h} h`);

/** The coloured tile on each row: waiting past the guard (red "8h+"), else the expected size of the job. */
function workTile(t: Ticket, now = Date.now()): { label: string; tone: 'late' | 'small' | 'medium' | 'large' } {
  const waitedH = (now - new Date(t.createdAt).getTime()) / 3_600_000;
  if (t.status === 'queued' && waitedH > GUARD_H) return { label: `${GUARD_H}h+`, tone: 'late' };
  const h = t.expectedWorkH ?? 1;
  const label = h < 1 ? `${Math.round(h * 60)}m` : `${h}h`;
  return { label, tone: h <= 0.75 ? 'small' : h <= 2 ? 'medium' : 'large' };
}

export function Queue() {
  const { me, taxonomy } = useSession();
  const layout = useLayout();
  const twoColumns = layout === 'full';
  const [params] = useSearchParams();
  const q = (params.get('q') ?? '').trim().toLowerCase();
  const isTriage = me.team === taxonomy.routing.triageTeam;
  const [tab, setTab] = useState<Tab>(isTriage ? 'triage' : 'team');
  const list = useTickets(tab === 'mine' ? 'mine' : tab, { poll: true });
  const items = (list.data?.items ?? [])
    .filter((t) => tab !== 'mine' || (t.assignee?.id === me.id && t.status !== 'closed'))
    .filter((t) => !q || t.ref.toLowerCase().includes(q) || t.text.toLowerCase().includes(q));
  const [selected, setSelected] = useState<number | null>(null);
  const [drawer, setDrawer] = useState(false);
  useEffect(() => {
    if (!twoColumns) return; // tablet and phone: a ticket opens only when tapped
    if (list.isFetching) return; // don't override a selection (e.g. from Take next) before the list has refreshed
    if (items.length > 0 && (selected === null || !items.some((t) => t.id === selected))) setSelected(items[0]!.id);
    if (items.length === 0 && selected !== null && !list.isFetching) setSelected(null);
  }, [items, selected, list.isFetching, twoColumns]);
  const qc = useQueryClient();
  const toast = useToast();
  const open = (id: number) => {
    setSelected(id);
    if (!twoColumns) setDrawer(true);
  };
  const next = useMutation({
    mutationFn: () => api<Ticket>('/tickets/next', { method: 'POST' }),
    onSuccess: (t) => {
      qc.setQueryData(['ticket', t.id], t);
      void qc.invalidateQueries({ queryKey: ['tickets'] });
      setTab('mine');
      open(t.id);
    },
    onError: (e) => toast(e instanceof ApiError ? e.message : 'Could not take the next ticket'),
  });
  const teamCount = tab === 'team' ? (list.data?.items ?? []).filter((t) => t.status === 'queued').length : null;
  const tabs: { value: Tab; label: ReactNode }[] = [
    {
      value: 'team',
      label: <>Team{teamCount !== null && teamCount > 0 && <span className={s.tabCount}> {teamCount}</span>}</>,
    },
    { value: 'mine', label: 'Mine' },
    ...(isTriage ? [{ value: 'triage' as const, label: 'Triage' }] : []),
  ];
  return (
    <div className={cx(s.layout, twoColumns && s.twoColumns)}>
      <section className={cx('glass', s.left)} aria-label="Tickets">
        <div className={s.listHead}>
          <SegmentedControl label="Ticket list" options={tabs} value={tab} onChange={setTab} />
          {tab !== 'triage' && (
            <Button variant="primary" disabled={next.isPending} onClick={() => next.mutate()}>
              {next.isPending ? 'Taking…' : 'Take next'}
              {!next.isPending && <Icon name="arrow" size={16} />}
            </Button>
          )}
        </div>
        {tab !== 'triage' && <p className={s.hint}>Quickest jobs first · over {GUARD_H} h jumps the line</p>}
        {list.isLoading ? (
          <Empty>Loading…</Empty>
        ) : items.length === 0 ? (
          <Empty>{q ? `Nothing matches “${q}”.` : 'Nothing here right now.'}</Empty>
        ) : (
          <ul className={s.rows}>
            {items.map((t) => {
              const sla = slaState(t);
              const tile = workTile(t);
              return (
                <li key={t.id}>
                  <button
                    className={cx(s.row, selected === t.id && (twoColumns || drawer) && s.rowActive)}
                    aria-current={selected === t.id && twoColumns ? 'true' : undefined}
                    onClick={() => open(t.id)}
                  >
                    <span className={cx(s.tile, s[tile.tone])} aria-hidden="true">
                      {tile.label}
                    </span>
                    <span className={s.rowBody}>
                      <span className={s.rowTop}>
                        <span className={s.ref}>
                          {t.ref} · {relativeTime(t.createdAt).replace(' ago', '')}
                        </span>
                        <span className="visually-hidden">Priority {t.priority}</span>
                        <SlaChip sla={sla} />
                      </span>
                      <span className={s.rowTitle}>{t.text}</span>
                      <span className={s.rowMeta}>
                        {t.expectedWorkH != null && t.status === 'queued' && (
                          <span>{workText(t.expectedWorkH)} work</span>
                        )}
                        {t.intentLabel && <span className={s.intent}>{t.intentLabel}</span>}
                      </span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>
      {twoColumns ? (
        <div className={s.right}>
          {selected !== null ? (
            <AgentTicket id={selected} triageTab={tab === 'triage'} />
          ) : (
            <Card>
              <Empty>Choose a ticket.</Empty>
            </Card>
          )}
        </div>
      ) : (
        drawer &&
        selected !== null && <AgentTicket id={selected} triageTab={tab === 'triage'} onClose={() => setDrawer(false)} />
      )}
    </div>
  );
}

interface Diagnostics {
  data?: Record<string, unknown>;
  findings?: { code: string; message: string; severity: string }[];
  recommendations?: { code: string; label: string }[];
  correction?: { fromIntent: string; toIntent: string; finding: string };
}

/** Agent view of one ticket. With `onClose` it renders in a Drawer (tablet and phone), otherwise inline. */
function AgentTicket({ id, triageTab, onClose }: { id: number; triageTab: boolean; onClose?: () => void }) {
  const { me, labels, taxonomy } = useSession();
  const q = useTicket(id);
  const t = q.data;
  const act = useTicketAction(t);
  const [message, setMessage] = useState('');
  const [rerouting, setRerouting] = useState(false);
  const [resolving, setResolving] = useState(false);
  if (!t) {
    return onClose ? (
      <Drawer title="Ticket" onClose={onClose}>
        <Empty>Loading…</Empty>
      </Drawer>
    ) : (
      <Card>
        <Empty>Loading…</Empty>
      </Card>
    );
  }
  const can = (a: string) => t.allowedActions.includes(a);
  const sla = slaState(t);
  const diag = t.diagnostics as Diagnostics;
  const terms = ((t.prediction.explanation as { term: string }[] | undefined) ?? []).slice(0, 4).map((x) => x.term);
  const confidence = typeof t.prediction.confidence === 'number' ? t.prediction.confidence : null;
  const lastReroute = [...t.timeline].reverse().find((e) => e.type === 'rerouted');
  const suggestions = ((t.prediction.options as string[] | undefined) ?? []).filter((k) =>
    taxonomy.intents.some((i) => i.key === k),
  );
  const title = t.text.split('\n')[0]!;
  const who = (
    <>
      {t.ref} · {t.requester.name}
      {t.requester.title ? `, ${t.requester.title}` : ''} · {relativeTime(t.createdAt)}
      {t.assignee ? ` · ${t.assignee.id === me.id ? 'assigned to you' : `assigned to ${t.assignee.name}`}` : ''}
    </>
  );
  const head = (
    <div className={s.headTop}>
      <Avatar name={t.requester.name} id={t.requester.id} size="lg" />
      <div className={s.headText}>
        <p className={s.who}>{who}</p>
        <h1 className={s.title}>
          <span className="visually-hidden">{t.ref}: </span>
          {title}
        </h1>
      </div>
      <div className={s.headPills}>
        <StatusPill status={t.status} />
        <SlaChip sla={sla} />
      </div>
    </div>
  );
  const why = (
    <div className={s.whyRow}>
      <div className={s.whyText}>
        <p className={s.eyebrow}>Why it's here</p>
        <p className={s.whyLine}>
          {lastReroute
            ? `Rerouted from ${labels.team(lastReroute.data.fromTeam)}: ${labels.reason(lastReroute.data.reason).toLowerCase()}`
            : decisionWords(t.routingDecision, t.prediction, labels)}
          {t.intentLabel ? ` · ${t.intentLabel}` : ''}
        </p>
        {terms.length > 0 && (
          <p className={s.terms} aria-label={`Top words: ${terms.join(', ')}`}>
            {terms.map((w) => (
              <Chip key={w} tone="term">
                {w}
              </Chip>
            ))}
          </p>
        )}
        {diag.correction && (
          <p className={s.correction}>
            <Icon name="shield" size={16} />
            <span>
              Changed to <strong>{labels.intent(diag.correction.toIntent)}</strong>:{' '}
              {diag.correction.finding.toLowerCase()}
            </span>
          </p>
        )}
      </div>
      {confidence !== null && (
        <div className={s.confidence}>
          <ProgressRing
            value={confidence}
            size={84}
            thickness={8}
            label={`Model confidence ${Math.round(confidence * 100)}%`}
            center={<span className={s.ringValue}>{Math.round(confidence * 100)}%</span>}
          />
          <span className={s.ringLabel}>model confidence</span>
        </div>
      )}
    </div>
  );
  const sections = (
    <>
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
      <div className={s.pair}>
        {diag.data && (
          <Card title="Diagnostics">
            <dl className={s.grid}>
              {Object.entries(diag.data).map(([k, v]) => (
                <div key={k} className={s.cell}>
                  <dt>{humanize(k)}</dt>
                  <dd>{Array.isArray(v) ? (v.length ? v.join(', ') : 'none') : String(v)}</dd>
                </div>
              ))}
              {(diag.findings ?? []).map((f) => (
                <div key={f.code} className={cx(s.cell, f.severity === 'warn' && s.cellWarn)}>
                  <dt>{f.severity === 'warn' ? 'Warning' : 'Finding'}</dt>
                  <dd>{f.message}</dd>
                </div>
              ))}
            </dl>
            {(diag.recommendations ?? []).length > 0 && (
              <p className={s.suggest}>
                <strong>Suggested next step</strong> · {(diag.recommendations ?? []).map((r) => r.label).join(' · ')}
              </p>
            )}
          </Card>
        )}
        <Card title="In their words">
          <blockquote className={s.quote}>“{t.text}”</blockquote>
          {Object.keys(t.fields).length > 0 && (
            <dl className={s.fields}>
              {Object.entries(t.fields).map(([k, v]) => (
                <div key={k}>
                  <dt>{humanize(k)}</dt>
                  <dd>{String(v)}</dd>
                </div>
              ))}
            </dl>
          )}
        </Card>
      </div>
    </>
  );
  const actions = (
    <div className={s.actions}>
      {can('claim') && (
        <Button variant="dark" disabled={act.isPending} onClick={() => act.mutate({ action: 'claim' })}>
          Claim
        </Button>
      )}
      {can('request-info') && (
        <Button
          disabled={!message.trim() || act.isPending}
          onClick={() => act.mutate({ action: 'request-info', body: { message } }, { onSuccess: () => setMessage('') })}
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
      {can('reroute') && (
        <Button className={s.reroute} onClick={() => setRerouting(true)}>
          Re-route…
        </Button>
      )}
    </div>
  );
  const timeline = (
    <Card className={s.timelineCard}>
      <h2 className="visually-hidden">Timeline</h2>
      <Timeline variant="clock" items={timelineItems(t.timeline, (e) => eventSentence(e, labels, me.id, 'agent'))} />
      {can('comment') && (
        <Field label="Message">
          {(fid) => <TextArea id={fid} rows={2} value={message} onChange={(e) => setMessage(e.target.value)} />}
        </Field>
      )}
      {!onClose && actions}
    </Card>
  );
  const modals = (
    <>
      {rerouting && <RerouteModal ticket={t} onClose={() => setRerouting(false)} />}
      {resolving && <ResolveModal ticket={t} onClose={() => setResolving(false)} />}
    </>
  );
  if (onClose) {
    return (
      <Drawer title={`${t.ref}: ${title}`} onClose={onClose} header={head} footer={actions}>
        {why}
        {sections}
        {timeline}
        {modals}
      </Drawer>
    );
  }
  return (
    <div className={s.detail}>
      <Card className={s.headCard}>
        {head}
        {why}
      </Card>
      {sections}
      {timeline}
      {modals}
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
    <Dialog title={`Re-route ${ticket.ref}`} onClose={onClose}>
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
      {errors.reason && <p className={s.error}>{errors.reason}</p>}
      <Field label="Note (optional)">
        {(id) => <TextArea id={id} rows={2} value={note} onChange={(e) => setNote(e.target.value)} />}
      </Field>
      <DialogActions>
        <Button variant="link" onClick={onClose}>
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
      </DialogActions>
    </Dialog>
  );
}

function ResolveModal({ ticket, onClose }: { ticket: Ticket; onClose: () => void }) {
  const act = useTicketAction(ticket);
  const [resolution, setResolution] = useState('');
  return (
    <Dialog title={`Resolve ${ticket.ref}`} onClose={onClose}>
      <Field label="What fixed it" required hint="The employee sees this and confirms or reopens.">
        {(id) => <TextArea id={id} rows={3} value={resolution} onChange={(e) => setResolution(e.target.value)} />}
      </Field>
      <DialogActions>
        <Button variant="link" onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant="primary"
          disabled={!resolution.trim() || act.isPending}
          onClick={() => act.mutate({ action: 'resolve', body: { resolution } }, { onSuccess: onClose })}
        >
          Resolve
        </Button>
      </DialogActions>
    </Dialog>
  );
}

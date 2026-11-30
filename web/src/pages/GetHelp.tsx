import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, api, newIdempotencyKey } from '../api/client';
import { useTickets } from '../api/hooks';
import type { AnalyzeResponse, FieldDef, GuidedFix, Ticket } from '../api/types';
import { Confirmation } from '../components/Confirmation';
import { DynamicFields, missingRequired } from '../components/DynamicFields';
import { Icon } from '../components/Icon';
import { Button, Card, Field, IconTile, ProgressRing, Select, TextArea, cx } from '../components/ui';
import { STATUS_LABEL, confidenceWords } from '../lib/format';
import { usePersona } from '../persona/PersonaContext';
import { useSession } from '../session';
import s from './GetHelp.module.css';

const EXAMPLES = [
  'VPN keeps dropping when I join calls…',
  'My laptop is slow since the last update…',
  'I need access to the lab VPN for a new project…',
  "I'm out of disk space and can't save files…",
];
/** "try" chips under the composer: one clear, one ambiguous, one laptop (the demo's three stories). */
const TRY = ["VPN won't connect from home", 'vpn issue', 'My laptop is really slow and the fan is loud'];
const DEBOUNCE_MS = 350;
const MIN_CHARS = 8;
const OPEN = new Set(['triage', 'queued', 'in_progress', 'awaiting_employee', 'awaiting_approval', 'fulfilling']);
/** How far along a request is, for the progress ring (status order of the workflow). */
const PROGRESS: Record<string, number> = {
  triage: 0.15,
  queued: 0.3,
  awaiting_approval: 0.45,
  in_progress: 0.6,
  awaiting_employee: 0.6,
  fulfilling: 0.8,
  resolved: 1,
};

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(t);
  }, [value, ms]);
  return v;
}

function useRotatingPlaceholder(): string {
  const [i, setI] = useState(0);
  useEffect(() => {
    const t = window.setInterval(() => setI((x) => (x + 1) % EXAMPLES.length), 4000);
    return () => window.clearInterval(t);
  }, []);
  return EXAMPLES[i]!;
}

export function GetHelp() {
  const { me } = useSession();
  return me.arm === 'CONTROL' ? <ControlForm /> : <TreatmentForm />;
}

// ---------------------------------------------------------------- shared submit

interface Draft {
  text: string;
  selectedCategory?: string;
  confirmedIntent?: string;
  fields: Record<string, string>;
  analysisId?: string;
}

function useCreateTicket(onDone: (t: Ticket) => void) {
  const qc = useQueryClient();
  const keyRef = useRef(newIdempotencyKey());
  const m = useMutation({
    mutationFn: (d: Draft) => api<Ticket>('/tickets', { body: d, headers: { 'Idempotency-Key': keyRef.current } }),
    onSuccess: (t) => {
      keyRef.current = newIdempotencyKey();
      void qc.invalidateQueries({ queryKey: ['tickets'] });
      onDone(t);
    },
  });
  const fieldErrors = m.error instanceof ApiError ? m.error.fieldErrors : {};
  const otherError = m.error && Object.keys(fieldErrors).length === 0 ? (m.error as Error).message : null;
  return { submit: m.mutate, pending: m.isPending, fieldErrors, otherError, reset: m.reset };
}

function SubmitError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className={s.error} role="alert">
      <span>We couldn't send that: {message}. Your text is still here.</span>
      <Button size="small" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

// ---------------------------------------------------------------- control arm (today's experience)

/** The comparison group keeps today's form exactly: category, description, send. Same shell and glass, no new flow. */
function ControlForm() {
  const { taxonomy } = useSession();
  const { demo } = usePersona();
  const [category, setCategory] = useState('');
  const [text, setText] = useState('');
  const [done, setDone] = useState<Ticket | null>(null);
  const create = useCreateTicket(setDone);
  if (done) {
    return (
      <div className={s.single}>
        <Confirmation ticket={done} onAnother={() => (setDone(null), setText(''), setCategory(''), create.reset())} />
      </div>
    );
  }
  const send = () => create.submit({ text, selectedCategory: category, fields: {} });
  return (
    <div className={s.single}>
      <h1 className={s.h1}>What's going on?</h1>
      <Card className={s.controlCard}>
        <form
          className={s.fields}
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
        >
          <Field label="Category" required error={create.fieldErrors.selectedCategory}>
            {(id) => (
              <Select id={id} value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="">Choose a category</option>
                {taxonomy.categories.map((c) => (
                  <option key={c.key} value={c.key}>
                    {c.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label="Description" required error={create.fieldErrors.text}>
            {(id) => <TextArea id={id} rows={5} value={text} onChange={(e) => setText(e.target.value)} />}
          </Field>
          {create.otherError && <SubmitError message={create.otherError} onRetry={send} />}
          <div className={s.sendRow}>
            <Button variant="primary" size="large" type="submit" disabled={!category || !text.trim() || create.pending}>
              {create.pending ? 'Sending…' : 'Send request'}
            </Button>
          </div>
        </form>
      </Card>
      {demo && <p className={s.footnote}>You're in the pilot's comparison group.</p>}
    </div>
  );
}

// ---------------------------------------------------------------- treatment arm

function TreatmentForm() {
  const { me, taxonomy } = useSession();
  const qc = useQueryClient();
  const placeholder = useRotatingPlaceholder();
  const boxRef = useRef<HTMLTextAreaElement>(null);
  const [text, setText] = useState('');
  const debounced = useDebounced(text.trim(), DEBOUNCE_MS);
  const [confirmedIntent, setConfirmedIntent] = useState<string | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [category, setCategory] = useState('');
  const [hideFix, setHideFix] = useState(false);
  const [hideDupe, setHideDupe] = useState(false);
  const [showWhy, setShowWhy] = useState(false);
  const [done, setDone] = useState<Ticket | null>(null);
  const [followedUp, setFollowedUp] = useState<string | null>(null);
  const create = useCreateTicket(setDone);
  const whyId = useId();

  const analysis = useQuery({
    queryKey: ['analyze', me.id, debounced],
    queryFn: ({ signal }) => api<AnalyzeResponse>('/intake/analyze', { body: { text: debounced }, signal }),
    enabled: debounced.length >= MIN_CHARS,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    retry: false,
  });
  const a = debounced.length >= MIN_CHARS ? analysis.data : undefined;
  const analysisFailed = debounced.length >= MIN_CHARS && analysis.isError && !analysis.data;
  // Any failure or a LEGACY decision quietly falls back to today's form (no error shown to the employee).
  const legacy = analysisFailed || a?.decision === 'LEGACY';

  // Pre-fill what the diagnostics already know (e.g. asset tag), without overwriting anything typed.
  useEffect(() => {
    const prefill = a?.prefill;
    if (prefill && Object.keys(prefill).length > 0) {
      setValues((v) => ({ ...prefill, ...Object.fromEntries(Object.entries(v).filter(([, x]) => x !== '')) }));
    }
  }, [a?.prefill]);

  useEffect(() => {
    if (a?.question && confirmedIntent && !a.question.options.some((o) => o.intent === confirmedIntent)) {
      setConfirmedIntent(null);
    }
  }, [a, confirmedIntent]);

  const chosen = a?.question?.options.find((o) => o.intent === confirmedIntent);
  const fields: FieldDef[] = a?.decision === 'AUTO' ? a.fields : (chosen?.fields ?? []);
  const privileged = a?.decision === 'AUTO' ? a.privileged : !!chosen?.privileged;
  const fix: GuidedFix | undefined = hideFix ? undefined : a?.guidedFixes[0];
  const dupe = hideDupe ? undefined : a?.duplicates[0];
  const waitingForAnswer = a?.decision === 'ASK' && !confirmedIntent;
  const settled = text.trim() === debounced && !analysis.isFetching;

  const selfResolve = useMutation({
    mutationFn: (articleId: string) =>
      api<Ticket>('/intake/self-resolved', { body: { analysisId: a!.analysisId, articleId } }),
    onSuccess: (t) => {
      void qc.invalidateQueries({ queryKey: ['tickets'] });
      setDone(t);
    },
  });
  const followup = useMutation({
    mutationFn: (ticketId: number) => api<Ticket>(`/tickets/${ticketId}/followups`, { body: { text: text.trim() } }),
    onSuccess: (t) => {
      void qc.invalidateQueries({ queryKey: ['tickets'] });
      setFollowedUp(t.ref);
    },
  });

  const reset = () => {
    setDone(null);
    setFollowedUp(null);
    setText('');
    setValues({});
    setConfirmedIntent(null);
    setCategory('');
    setHideFix(false);
    setHideDupe(false);
    create.reset();
  };

  if (done) {
    return (
      <div className={s.single}>
        <Confirmation ticket={done} onAnother={reset} />
      </div>
    );
  }
  if (followedUp) {
    return (
      <div className={s.single}>
        <Card>
          <div className={s.done} role="status">
            <h1 className={s.doneTitle}>Added to {followedUp}</h1>
            <p className={s.muted}>The team working on it can see your update. No new request was created.</p>
            <div>
              <Button variant="link" onClick={reset}>
                Ask about something else
              </Button>
            </div>
          </div>
        </Card>
      </div>
    );
  }

  const canSend =
    text.trim().length >= MIN_CHARS &&
    settled &&
    (a !== undefined || analysisFailed) &&
    !waitingForAnswer &&
    !(legacy && !category) &&
    !missingRequired(legacy ? [] : fields, values) &&
    !create.pending;

  const send = () =>
    create.submit({
      text: text.trim(),
      selectedCategory: legacy ? category : undefined,
      confirmedIntent: a?.decision === 'ASK' ? (confirmedIntent ?? undefined) : undefined,
      fields: legacy ? {} : values,
      analysisId: a?.analysisId,
    });

  const terms = a?.prediction?.explanation.slice(0, 3).map((t) => t.term) ?? [];
  const routed = a && (a.decision === 'AUTO' || a.decision === 'RULE') && a.routedTeam;

  return (
    <div className={s.layout}>
      <div className={s.main}>
        <header className={s.intro}>
          <h1 className={s.h1}>What's going on?</h1>
          <p className={s.subtitle}>Say it your way. We'll reach the right team, the first time.</p>
        </header>

        <div className={cx('glass', s.composer)}>
          <label htmlFor="describe" className="visually-hidden">
            Describe the problem
          </label>
          <TextArea
            ref={boxRef}
            id="describe"
            className={s.big}
            rows={4}
            autoFocus
            placeholder={placeholder}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div className={s.try} aria-label="Examples">
            <span className={s.tryLabel}>try</span>
            {TRY.map((t) => (
              <button
                key={t}
                type="button"
                className={s.tryChip}
                onClick={() => {
                  setText(t);
                  boxRef.current?.focus();
                }}
              >
                {t}
              </button>
            ))}
          </div>
        </div>

        <div className={s.panel} aria-live="polite">
          {dupe && (
            <div className={cx('glass', s.dupe, 'rise')}>
              <IconTile icon="duplicate" gradient="terracotta" />
              <p className={s.dupeText}>
                Is this about your open request <strong>{dupe.ref}</strong> · “{dupe.text}”?
              </p>
              <div className={s.dupeActions}>
                <Button variant="dark" disabled={followup.isPending} onClick={() => followup.mutate(dupe.ticketId)}>
                  Add to that request
                </Button>
                <Button onClick={() => setHideDupe(true)}>No, it's new</Button>
              </div>
            </div>
          )}

          {fix && (
            <FixCard
              fix={fix}
              busy={selfResolve.isPending}
              onFixed={() => selfResolve.mutate(fix.id)}
              onDismiss={() => setHideFix(true)}
            />
          )}

          {a?.check && a.check.corrected === null && (a.check.findings.length > 0 || a.check.advice.length > 0) && (
            <CheckCard check={a.check} />
          )}

          {routed && a.routedTeam && (
            <div className={cx(s.routeBlock, 'rise')}>
              <div className={s.routeRow}>
                <p className={s.routePill}>
                  <span className={s.routeDot} aria-hidden="true">
                    <Icon name="arrow" size={13} />
                  </span>
                  <span>
                    Will go to <strong>{a.routedTeam.label}</strong>
                    <span className={s.routeIntent}>
                      {a.check?.corrected
                        ? ` · ${a.check.corrected.label}`
                        : a.prediction && a.decision === 'AUTO'
                          ? ` · ${a.prediction.intentLabel}`
                          : ''}
                    </span>
                  </span>
                </p>
                {a.prediction && a.decision === 'AUTO' && (
                  <Button
                    variant="link"
                    size="small"
                    aria-expanded={showWhy}
                    aria-controls={whyId}
                    onClick={() => setShowWhy((x) => !x)}
                  >
                    Why?
                  </Button>
                )}
              </div>
              {showWhy && a.prediction && (
                <div id={whyId} className={cx('glass', s.why)}>
                  We matched words like{' '}
                  {terms.map((t, i) => (
                    <span key={t}>
                      {i > 0 && ', '}
                      <em className={s.term}>{t}</em>
                    </span>
                  ))}
                  . We're {confidenceWords(a.prediction.confidence)}.
                </div>
              )}
              {a.reason === 'diagnostics_disambiguated' && !a.check?.corrected && (
                <p className={s.note}>
                  <Icon name="check" size={16} />
                  <span>We checked your account and laptop, so there was no need to ask you which one it is.</span>
                </p>
              )}
              {a.check?.corrected && (
                <p className={s.note}>
                  <Icon name="shield" size={16} />
                  <span>
                    We checked your {a.check.source === 'identity' ? 'account' : 'laptop'}:{' '}
                    {a.check.corrected.because.replace(/^./, (c) => c.toLowerCase())}. So this goes as{' '}
                    <strong>{a.check.corrected.label}</strong>, with the details that team needs below.
                  </span>
                </p>
              )}
            </div>
          )}

          {a?.decision === 'ASK' && a.question && (
            <Question
              options={a.question.options.map((o) => ({ value: o.intent, label: o.label }))}
              value={confirmedIntent}
              onChange={setConfirmedIntent}
            />
          )}

          {a?.decision === 'TRIAGE' && (
            <p className={s.note}>
              <Icon name="user" size={16} />
              <span>A person will route this, usually within an hour.</span>
            </p>
          )}

          {legacy && text.trim().length >= MIN_CHARS && settled && (
            <Card>
              <Field label="Category" required>
                {(id) => (
                  <Select id={id} value={category} onChange={(e) => setCategory(e.target.value)}>
                    <option value="">Choose a category</option>
                    {taxonomy.categories.map((c) => (
                      <option key={c.key} value={c.key}>
                        {c.label}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </Card>
          )}

          {!waitingForAnswer && !legacy && fields.length > 0 && (
            <Card title="A couple of details" className="rise">
              <div className={s.fields}>
                <DynamicFields
                  fields={fields}
                  values={values}
                  errors={create.fieldErrors}
                  onChange={(k, v) => setValues((x) => ({ ...x, [k]: v }))}
                />
              </div>
              {privileged && (
                <p className={s.approvalNote}>
                  This needs approval from your manager, <strong>{me.manager?.name ?? 'your manager'}</strong>. We'll
                  send it with everything pre-checked; most approvals come back the same day.
                </p>
              )}
            </Card>
          )}

          {!waitingForAnswer && !legacy && privileged && fields.length === 0 && (
            <p className={s.note}>
              This needs approval from your manager, <strong>{me.manager?.name ?? 'your manager'}</strong>. We'll send
              it with everything pre-checked; most approvals come back the same day.
            </p>
          )}

          {create.otherError && <SubmitError message={create.otherError} onRetry={send} />}

          {text.trim().length >= MIN_CHARS && !waitingForAnswer && (
            <div className={s.sendRow}>
              <Button variant="primary" size="large" disabled={!canSend} onClick={send}>
                {create.pending ? 'Sending…' : 'Send request'}
              </Button>
            </div>
          )}
        </div>
      </div>

      <aside className={s.rail} aria-label="Your requests">
        <OpenRequests />
        <Card tone="dark" className={s.contrast}>
          <p className={s.contrastTitle}>No categories to pick.</p>
          <p>Just describe it. If we're unsure, we ask one quick question instead of guessing.</p>
        </Card>
      </aside>
    </div>
  );
}

/** The one question, as glass radio rows with numbered tiles (same on every screen size). */
function Question({
  options,
  value,
  onChange,
}: {
  options: { value: string; label: string }[];
  value: string | null;
  onChange: (v: string) => void;
}) {
  const legend = useId();
  return (
    <Card className={cx(s.question, 'rise')}>
      <fieldset className={s.questionSet}>
        <legend id={legend} className={s.questionLegend}>
          <span className={s.eyebrow}>One quick question</span>
          <span className={s.questionTitle}>Which is closest?</span>
          <span className={s.muted}>So it reaches the right team, not the next one.</span>
        </legend>
        {options.map((o, i) => (
          <label key={o.value} className={cx(s.option, value === o.value && s.optionChecked)}>
            <input
              type="radio"
              name="closest"
              value={o.value}
              checked={value === o.value}
              onChange={() => onChange(o.value)}
              className="visually-hidden"
            />
            <span className={cx(s.optionTile, s[`tile${i % 3}`])} aria-hidden="true" data-n={i + 1} />
            <span>{o.label}</span>
            {value === o.value && (
              <span className={s.optionCheck} aria-hidden="true">
                <Icon name="check" size={16} />
              </span>
            )}
          </label>
        ))}
      </fieldset>
    </Card>
  );
}

/** Right rail: the employee's open (and just-resolved) requests with how far along they are. */
function OpenRequests() {
  const { me } = useSession();
  const list = useTickets('mine');
  const mine = (list.data?.items ?? [])
    .filter((t) => t.requester.id === me.id && (OPEN.has(t.status) || t.status === 'resolved'))
    .slice(0, 4);
  return (
    <Card title="Open requests" action={<span className="num">{mine.length}</span>}>
      {mine.length === 0 ? (
        <p className={s.muted}>Nothing open. Anything you send shows up here.</p>
      ) : (
        <ul className={s.openList}>
          {mine.map((t) => {
            const resolved = t.status === 'resolved';
            const p = PROGRESS[t.status] ?? 0.2;
            return (
              <li key={t.id} className={s.openItem}>
                <ProgressRing
                  value={p}
                  size={38}
                  thickness={4}
                  tone={resolved ? 'ok' : 'accent'}
                  label={`${STATUS_LABEL[t.status] ?? t.status}, ${Math.round(p * 100)}% along`}
                  center={resolved ? <Icon name="check" size={14} /> : undefined}
                />
                <span className={s.openText}>
                  <span className={s.openTitle}>{t.text.split('\n')[0]}</span>
                  <span className={s.openMeta}>
                    {t.ref} · {t.team.label} · {(STATUS_LABEL[t.status] ?? t.status).toLowerCase()}
                    {resolved && t.allowedActions.includes('confirm') && (
                      <>
                        {' · '}
                        <Link to="/requests">confirm</Link>
                      </>
                    )}
                  </span>
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

function CheckCard({ check }: { check: NonNullable<AnalyzeResponse['check']> }) {
  const [ran, setRan] = useState<Record<string, 'running' | 'done'>>({});
  useEffect(() => {
    const running = Object.entries(ran).filter(([, v]) => v === 'running');
    if (running.length === 0) return;
    const t = window.setTimeout(
      () => setRan((r) => ({ ...r, ...Object.fromEntries(running.map(([k]) => [k, 'done'])) })),
      2000,
    );
    return () => window.clearTimeout(t);
  }, [ran]);
  return (
    <Card title={`We checked your ${check.source === 'identity' ? 'account' : 'laptop'}`} className="rise">
      <ul className={s.findings}>
        {check.findings.map((f) => (
          <li key={f}>
            <span className={s.findingMark} aria-hidden="true">
              !
            </span>
            {f}
          </li>
        ))}
      </ul>
      {check.advice.length > 0 && (
        <div className={s.adviceRow}>
          {check.advice.map((a) =>
            a.selfService ? (
              <Button
                key={a.code}
                disabled={!!ran[a.code]}
                onClick={() => setRan((r) => ({ ...r, [a.code]: 'running' }))}
              >
                {ran[a.code] === 'running' ? 'Running…' : ran[a.code] === 'done' ? `${a.label}: done` : a.label}
              </Button>
            ) : (
              <span key={a.code} className={s.tip}>
                Tip: {a.label}
              </span>
            ),
          )}
        </div>
      )}
    </Card>
  );
}

function FixCard({
  fix,
  busy,
  onFixed,
  onDismiss,
}: {
  fix: GuidedFix;
  busy: boolean;
  onFixed: () => void;
  onDismiss: () => void;
}) {
  const [all, setAll] = useState(false);
  const [run, setRun] = useState<'idle' | 'running' | 'done'>('idle');
  const steps = useMemo(() => (all ? fix.steps : fix.steps.slice(0, 3)), [all, fix.steps]);
  useEffect(() => {
    if (run !== 'running') return;
    const t = window.setTimeout(() => setRun('done'), 2000);
    return () => window.clearTimeout(t);
  }, [run]);
  return (
    <Card className={cx(s.fix, 'rise')}>
      <div className={s.fixHead}>
        <IconTile icon="wrench" gradient="sage" size="lg" />
        <h2 className={s.fixTitle}>Try this first: {fix.title}</h2>
      </div>
      <ol className={s.steps}>
        {steps.map((st, i) => (
          <li key={st}>
            <span className={s.stepNo} aria-hidden="true">
              {String(i + 1).padStart(2, '0')}
            </span>
            <span>{st}</span>
          </li>
        ))}
      </ol>
      {fix.steps.length > 3 && !all && (
        <div>
          <Button variant="link" size="small" onClick={() => setAll(true)}>
            Show all {fix.steps.length} steps
          </Button>
        </div>
      )}
      {run !== 'idle' && (
        <div className={s.health}>
          <div
            className={cx(s.healthBar, run === 'done' && s.healthDone)}
            role="progressbar"
            aria-label="Health check"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={run === 'done' ? 100 : undefined}
          >
            <span />
          </div>
          <span className={s.muted}>{run === 'done' ? 'Health check finished' : 'Running the health check…'}</span>
        </div>
      )}
      <div className={s.fixActions}>
        {fix.selfService && (
          <Button disabled={run !== 'idle'} onClick={() => setRun('running')}>
            {run === 'idle' ? fix.selfService.label : run === 'running' ? 'Running…' : 'Done'}
          </Button>
        )}
        <Button variant="primary" disabled={busy} onClick={onFixed}>
          That fixed it
        </Button>
        <Button variant="link" onClick={onDismiss}>
          I still need help
        </Button>
      </div>
    </Card>
  );
}

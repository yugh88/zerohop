import { useEffect, useMemo, useRef, useState } from 'react';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, api, newIdempotencyKey } from '../api/client';
import type { AnalyzeResponse, FieldDef, GuidedFix, Ticket } from '../api/types';
import { Confirmation } from '../components/Confirmation';
import { DynamicFields, missingRequired } from '../components/DynamicFields';
import { Button, Card, Field, RadioList, Select, TextArea } from '../components/ui';
import { confidenceWords } from '../lib/format';
import { usePersona } from '../persona/PersonaContext';
import { useSession } from '../session';
import s from './GetHelp.module.css';

const EXAMPLES = [
  'VPN keeps dropping when I join calls…',
  'My laptop is slow since the last update…',
  'I need access to the lab VPN for a new project…',
  "I'm out of disk space and can't save files…",
];
const DEBOUNCE_MS = 350;
const MIN_CHARS = 8;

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

function ControlForm() {
  const { taxonomy } = useSession();
  const { demo } = usePersona();
  const [category, setCategory] = useState('');
  const [text, setText] = useState('');
  const [done, setDone] = useState<Ticket | null>(null);
  const create = useCreateTicket(setDone);
  if (done) {
    return (
      <div className={s.page}>
        <Confirmation ticket={done} onAnother={() => (setDone(null), setText(''), setCategory(''), create.reset())} />
      </div>
    );
  }
  const send = () => create.submit({ text, selectedCategory: category, fields: {} });
  return (
    <div className={s.page}>
      <h1>What's going on?</h1>
      <Card>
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
          <div className={s.actions}>
            <Button variant="primary" type="submit" disabled={!category || !text.trim() || create.pending}>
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
      <div className={s.page}>
        <Confirmation ticket={done} onAnother={reset} />
      </div>
    );
  }
  if (followedUp) {
    return (
      <div className={s.page}>
        <Card>
          <div className={s.done} role="status">
            <h1>Added to {followedUp}</h1>
            <p className={s.ref}>The team working on it can see your update. No new request was created.</p>
            <div className={s.actions}>
              <Button variant="ghost" onClick={reset}>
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

  return (
    <div className={s.page}>
      <div className={s.intro}>
        <h1>What's going on?</h1>
        <p className={s.footnote}>Describe it in your own words. We'll work out who can help.</p>
      </div>
      <label htmlFor="describe" className="visually-hidden">
        Describe the problem
      </label>
      <TextArea
        id="describe"
        className={s.big}
        rows={4}
        autoFocus
        placeholder={placeholder}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />

      <div className={s.panel} aria-live="polite">
        {dupe && (
          <div className={s.dupe}>
            <p>
              Is this about your open request <strong>{dupe.ref}</strong> · “{dupe.text}”?
            </p>
            <div className={s.actions}>
              <Button variant="primary" disabled={followup.isPending} onClick={() => followup.mutate(dupe.ticketId)}>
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

        {a && (a.decision === 'AUTO' || a.decision === 'RULE') && a.routedTeam && (
          <div>
            <p className={s.routing}>
              <span>
                Will go to <strong>{a.routedTeam.label}</strong>
                {a.check?.corrected
                  ? ` · ${a.check.corrected.label}`
                  : a.prediction && a.decision === 'AUTO'
                    ? ` · ${a.prediction.intentLabel}`
                    : ''}
              </span>
              {a.prediction && a.decision === 'AUTO' && (
                <Button variant="ghost" size="small" aria-expanded={showWhy} onClick={() => setShowWhy((x) => !x)}>
                  Why?
                </Button>
              )}
            </p>
            {a.reason === 'diagnostics_disambiguated' && !a.check?.corrected && (
              <p className={s.note}>
                We checked your account and laptop, so there was no need to ask you which one it is.
              </p>
            )}
            {a.check?.corrected && (
              <p className={s.note}>
                We checked your {a.check.source === 'identity' ? 'account' : 'laptop'}:{' '}
                {a.check.corrected.because.replace(/^./, (c) => c.toLowerCase())}. So this goes as{' '}
                <strong>{a.check.corrected.label}</strong>, with the details that team needs below.
              </p>
            )}
            {showWhy && a.prediction && (
              <p className={s.why}>
                We matched words like{' '}
                {terms.map((t, i) => (
                  <span key={t}>
                    {i > 0 && ', '}
                    <em>{t}</em>
                  </span>
                ))}
                . We're {confidenceWords(a.prediction.confidence)}.
              </p>
            )}
          </div>
        )}

        {a?.decision === 'ASK' && a.question && (
          <Card>
            <RadioList
              legend="Which is closest?"
              name="closest"
              value={confirmedIntent}
              onChange={(v) => setConfirmedIntent(v)}
              options={a.question.options.map((o) => ({ value: o.intent, label: o.label }))}
            />
          </Card>
        )}

        {a?.decision === 'TRIAGE' && <p className={s.note}>A person will route this, usually within an hour.</p>}

        {legacy && text.trim().length >= MIN_CHARS && settled && (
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
        )}

        {!waitingForAnswer && !legacy && fields.length > 0 && (
          <Card title="Details">
            <div className={s.fields}>
              <DynamicFields
                fields={fields}
                values={values}
                errors={create.fieldErrors}
                onChange={(k, v) => setValues((x) => ({ ...x, [k]: v }))}
              />
            </div>
          </Card>
        )}

        {!waitingForAnswer && !legacy && privileged && (
          <p className={s.note}>
            This needs approval from your manager, <strong>{me.manager?.name ?? 'your manager'}</strong>. We'll send it
            with everything pre-checked; most approvals come back the same day.
          </p>
        )}

        {create.otherError && <SubmitError message={create.otherError} onRetry={send} />}

        {text.trim().length >= MIN_CHARS && !waitingForAnswer && (
          <div className={s.actions}>
            <Button variant="primary" disabled={!canSend} onClick={send}>
              {create.pending ? 'Sending…' : 'Send request'}
            </Button>
          </div>
        )}
      </div>
    </div>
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
    <Card title={`We checked your ${check.source === 'identity' ? 'account' : 'laptop'}`}>
      <ul className={s.steps}>
        {check.findings.map((f) => (
          <li key={f}>{f}</li>
        ))}
      </ul>
      {check.advice.length > 0 && (
        <div className={s.actions} style={{ marginTop: 12 }}>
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
              <span key={a.code} className={s.footnote}>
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
    <Card title={`Try this first: ${fix.title}`}>
      <ol className={s.steps}>
        {steps.map((st) => (
          <li key={st}>{st}</li>
        ))}
      </ol>
      {fix.steps.length > 3 && !all && (
        <Button variant="ghost" size="small" onClick={() => setAll(true)}>
          Show all {fix.steps.length} steps
        </Button>
      )}
      <div className={s.actions} style={{ marginTop: 16 }}>
        {fix.selfService && (
          <Button disabled={run !== 'idle'} onClick={() => setRun('running')}>
            {run === 'idle' ? fix.selfService.label : run === 'running' ? 'Running…' : 'Done'}
          </Button>
        )}
        <Button variant="primary" disabled={busy} onClick={onFixed}>
          That fixed it
        </Button>
        <Button variant="ghost" onClick={onDismiss}>
          I still need help
        </Button>
      </div>
    </Card>
  );
}

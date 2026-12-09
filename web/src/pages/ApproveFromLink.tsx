import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { ApiError, api } from '../api/client';
import type { Approval } from '../api/types';
import { Icon } from '../components/Icon';
import { RepoLink } from '../components/RepoLink';
import { BottomSheet, Button, Card, Field, TextArea, ToggleChip, cx } from '../components/ui';
import { checkResults } from '../lib/checks';
import { dayMonth, relativeTime } from '../lib/format';
import s from './ApproveFromLink.module.css';

interface Preview {
  decision: 'approve' | 'deny';
  approval: Approval;
}

const REASONS = ['Not needed for this role', 'Use the standard profile instead', "Let's talk first"];

/**
 * The page a signed notification link opens (/approvals/act?token=…[&deny=…]). No sign-in: the single-use token is
 * the credential. It shows what the link will do, asks once more in a sheet, then uses the token (POST /approvals/act).
 */
export function ApproveFromLink() {
  const [params] = useSearchParams();
  const token = params.get('token') ?? '';
  const denyParam = params.get('deny');
  const preview = useQuery({
    queryKey: ['approval-link', token],
    queryFn: () => api<Preview>('/approvals/act/preview', { body: { token } }),
    enabled: token !== '',
    retry: false,
    staleTime: Infinity,
  });
  const [sheet, setSheet] = useState<'approve' | 'deny' | null>(null);
  const [reason, setReason] = useState('');
  const [note, setNote] = useState('');
  const act = useMutation({
    mutationFn: (v: { token: string; reason?: string }) => api<Approval>('/approvals/act', { body: v }),
    onSuccess: () => setSheet(null),
  });

  const p = preview.data;
  const approveToken = p?.decision === 'approve' ? token : null;
  const denyToken = p?.decision === 'deny' ? token : denyParam;
  const a = p?.approval;
  const checks = a ? checkResults(a) : [];
  const passed = checks.filter((c) => c.pass).length;
  const what = a ? (a.profile ? `${a.profile} VPN` : a.action) : '';
  const fullReason = [reason, note.trim()].filter(Boolean).join('. ');

  return (
    <div className={s.page}>
      <p className={s.date}>
        {new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })}
      </p>
      {token === '' ? (
        <Problem text="This link is incomplete. Open the approval in ZeroHop instead." />
      ) : preview.isLoading ? (
        <p className={s.loading}>Checking the link…</p>
      ) : preview.error ? (
        <Problem text={preview.error instanceof ApiError ? preview.error.message : 'This link could not be checked.'} />
      ) : act.data ? (
        <Card className={s.done}>
          <span className={cx(s.burst, act.data.status === 'approved' ? s.burstOk : s.burstNo)} aria-hidden="true">
            <Icon name={act.data.status === 'approved' ? 'check' : 'close'} size={30} />
          </span>
          <div role="status">
            <h1 className={s.doneTitle}>{act.data.status === 'approved' ? 'Approved' : 'Declined'}</h1>
          </div>
          <p className={s.muted}>
            {act.data.status === 'approved'
              ? act.data.ticketStatus === 'resolved'
                ? `${a!.requester.name} has ${what} now. Access was set up automatically.`
                : `Identity & Access will finish setting up ${what} for ${a!.requester.name}.`
              : `${a!.requester.name} will see your reason.`}
          </p>
        </Card>
      ) : (
        a && (
          <article className={cx('glass', s.note)} aria-labelledby="link-title">
            <div className={s.app}>
              <span className={s.logo} aria-hidden="true">
                Z
              </span>
              <span className={s.appName}>ZeroHop</span>
              <span className={s.when}>· {relativeTime(a.requestedAt)}</span>
            </div>
            <h1 id="link-title" className={s.title}>
              {a.requester.name} needs {what}
            </h1>
            <p className={s.line}>
              {a.neededUntil ? `Until ${dayMonth(a.neededUntil)}` : a.ref}
              {a.businessReason ? ` · “${a.businessReason}”` : ''}
            </p>
            <p className={cx(s.checks, passed === checks.length ? s.allOk : s.someBad)}>
              <Icon name={passed === checks.length ? 'check' : 'bolt'} size={16} />
              {passed === checks.length
                ? `All ${checks.length} checks passed`
                : `${passed} of ${checks.length} checks passed: ${checks
                    .filter((c) => !c.pass)
                    .map((c) => c.label.toLowerCase())
                    .join(', ')}`}
            </p>
            <div className={s.buttons}>
              {denyToken && (
                <Button size="large" onClick={() => setSheet('deny')}>
                  Decline
                </Button>
              )}
              {approveToken && (
                <Button variant="primary" size="large" onClick={() => setSheet('approve')}>
                  Approve
                </Button>
              )}
            </div>
          </article>
        )
      )}

      {sheet === 'approve' && a && approveToken && (
        <BottomSheet title={`Approve ${what} for ${a.requester.name}?`} onClose={() => setSheet(null)}>
          <ul className={s.sheetChecks}>
            {checks.map((c) => (
              <li key={c.key} className={c.pass ? s.pass : s.fail}>
                <span aria-hidden="true">{c.pass ? '✓' : '!'}</span> {c.label}
              </li>
            ))}
          </ul>
          <p className={s.muted}>Access is set up automatically after you approve. The link then stops working.</p>
          {act.error && <ActError error={act.error} />}
          <Button
            variant="primary"
            size="large"
            block
            disabled={act.isPending}
            onClick={() => act.mutate({ token: approveToken })}
          >
            {act.isPending ? 'Approving…' : 'Approve'}
          </Button>
        </BottomSheet>
      )}

      {sheet === 'deny' && a && denyToken && (
        <BottomSheet title={`Decline ${a.requester.name}'s request?`} onClose={() => setSheet(null)}>
          <div className={s.reasons} role="group" aria-label="Reason">
            {REASONS.map((r) => (
              <ToggleChip key={r} selected={reason === r} onClick={() => setReason(reason === r ? '' : r)}>
                {r}
              </ToggleChip>
            ))}
          </div>
          <Field label="Anything to add?" hint="They see this with your decision.">
            {(id) => <TextArea id={id} rows={2} value={note} onChange={(e) => setNote(e.target.value)} />}
          </Field>
          {act.error && <ActError error={act.error} />}
          <Button
            variant="danger"
            size="large"
            block
            disabled={!fullReason || act.isPending}
            onClick={() => act.mutate({ token: denyToken, reason: fullReason })}
          >
            {act.isPending ? 'Declining…' : 'Decline request'}
          </Button>
        </BottomSheet>
      )}

      <RepoLink variant="card" className={s.repo} />
    </div>
  );
}

function Problem({ text }: { text: string }) {
  return (
    <Card className={s.problem}>
      <div role="alert">
        <h1 className={s.problemTitle}>{text}</h1>
      </div>
      <a href="/approvals">Open approvals in ZeroHop</a>
    </Card>
  );
}

function ActError({ error }: { error: unknown }) {
  return (
    <p role="alert" className={s.err}>
      {error instanceof ApiError ? error.message : 'That did not go through. Try again.'}
    </p>
  );
}

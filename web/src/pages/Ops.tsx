import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from '../api/client';
import { keys, useSettings } from '../api/hooks';
import type { AdminSettings, Mode } from '../api/types';
import { Button, Card, Empty, Modal, ModalActions, Pill, Segmented, TextInput, cx } from '../components/ui';
import { MODE_TEXT } from '../lib/copy';
import { relativeTime } from '../lib/format';
import { useSession } from '../session';
import s from './Ops.module.css';

const MODES: { value: Mode; label: string }[] = [
  { value: 'LEGACY', label: 'Legacy' },
  { value: 'SHADOW', label: 'Shadow' },
  { value: 'ASSIST', label: 'Assist' },
  { value: 'AUTO', label: 'Auto' },
];

export function Ops() {
  const { taxonomy } = useSession();
  const qc = useQueryClient();
  const settings = useSettings();
  const [confirmKill, setConfirmKill] = useState(false);
  const [saved, setSaved] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const save = useMutation({
    mutationFn: (body: Record<string, unknown>) => api<AdminSettings>('/admin/settings', { method: 'PUT', body }),
    onSuccess: (d, body) => {
      qc.setQueryData(keys.settings, d);
      void qc.invalidateQueries({ queryKey: ['dashboard'] });
      setSaved(Object.keys(body)[0] ?? 'settings');
      if ('thresholdOverrides' in body) setDrafts({});
    },
  });
  const errors = save.error instanceof ApiError ? save.error.fieldErrors : {};
  const d = settings.data;
  if (!d) return <Empty>{settings.isLoading ? 'Loading…' : "Couldn't load settings."}</Empty>;

  const savedNote = (key: string) =>
    saved === key && !save.isPending ? <span className={s.saved}>Saved · audited</span> : null;
  const catLabel = (k: string) => taxonomy.categories.find((c) => c.key === k)?.label ?? k;
  const overrideError = (intent: string, fitted: number | null, raw: string): string | null => {
    if (raw.trim() === '') return null;
    const v = Number(raw);
    if (Number.isNaN(v)) return 'Enter a number';
    if (v > 0.99) return 'At most 0.99';
    if (fitted != null && v < fitted) return `At least the fitted ${fitted.toFixed(2)}`;
    return errors[`thresholdOverrides.${intent}`] ?? null;
  };
  const rows = [...d.thresholds].sort((a, b) => Number(b.pilot) - Number(a.pilot));
  const dirty = Object.keys(drafts).length > 0;
  const draftInvalid = rows.some(
    (r) => drafts[r.intent] !== undefined && overrideError(r.intent, r.fitted, drafts[r.intent]!) !== null,
  );
  const saveThresholds = () => {
    const merged = {
      ...Object.fromEntries(Object.entries(d.thresholdOverrides).map(([k, v]) => [k, String(v)])),
      ...drafts,
    };
    const next = Object.fromEntries(
      Object.entries(merged)
        .filter(([, v]) => v.trim() !== '')
        .map(([k, v]) => [k, Number(v)]),
    );
    save.mutate({ thresholdOverrides: next });
  };

  return (
    <div className={s.page}>
      <h1>Ops</h1>

      <Card>
        <div className={s.switchRow}>
          <div>
            <h2>Kill switch</h2>
            <p className={s.desc}>
              {d.killSwitch
                ? 'ON: all pilot routing is using today’s process.'
                : 'Off: pilot routing follows the modes below.'}
            </p>
            {savedNote('killSwitch')}
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={d.killSwitch}
            aria-label="Kill switch"
            className={cx(s.switch, d.killSwitch && s.on)}
            onClick={() => (d.killSwitch ? save.mutate({ killSwitch: false }) : setConfirmKill(true))}
          />
        </div>
      </Card>
      {confirmKill && (
        <Modal title="Turn on the kill switch?" onClose={() => setConfirmKill(false)}>
          <p>All pilot routing returns to today's process immediately.</p>
          <ModalActions>
            <Button variant="ghost" onClick={() => setConfirmKill(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => save.mutate({ killSwitch: true }, { onSuccess: () => setConfirmKill(false) })}
            >
              Turn on
            </Button>
          </ModalActions>
        </Modal>
      )}

      <Card title="Mode per pilot category">
        {d.pilotCategories.map((c) => {
          const mode = d.modes[c] ?? 'LEGACY';
          return (
            <div key={c} className={s.modeRow}>
              <div>
                <strong>{catLabel(c)}</strong>
                <p className={s.desc}>{MODE_TEXT[mode]}</p>
              </div>
              <Segmented
                label={`Mode for ${catLabel(c)}`}
                options={MODES}
                value={mode}
                onChange={(m) => save.mutate({ modes: { [c]: m } })}
              />
            </div>
          );
        })}
        {savedNote('modes')}
      </Card>

      <Card title="Queue order">
        <div className={s.modeRow}>
          <div>
            <strong>Treatment arm</strong>
            <p className={s.desc}>
              {d.queuePolicy === 'fifo'
                ? 'Oldest first.'
                : 'Smallest expected job first; anything waiting over 8 h goes first. The control arm always stays first-in, first-out.'}
            </p>
          </div>
          <Segmented
            label="Queue order for the treatment arm"
            options={[
              { value: 'size-aware', label: 'Size-aware' },
              { value: 'fifo', label: 'FIFO' },
            ]}
            value={d.queuePolicy}
            onChange={(v) => save.mutate({ queuePolicy: v })}
          />
        </div>
        {savedNote('queuePolicy')}
      </Card>

      <Card title="Thresholds">
        <p className={s.desc} style={{ marginBottom: 12 }}>
          An override can only raise the fitted threshold. Higher means fewer automatic routes and more questions.
        </p>
        <table className={s.table}>
          <thead>
            <tr>
              <th scope="col">Intent</th>
              <th scope="col">Fitted</th>
              <th scope="col">Override</th>
              <th scope="col">In use</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const raw = drafts[r.intent] ?? (r.override == null ? '' : String(r.override));
              const err = overrideError(r.intent, r.fitted, raw);
              return (
                <tr key={r.intent}>
                  <td>
                    {r.label} {r.pilot && <Pill tone="accent">pilot</Pill>}
                  </td>
                  <td className={s.num}>{r.fitted?.toFixed(3) ?? '–'}</td>
                  <td>
                    <label className="visually-hidden" htmlFor={`ov-${r.intent}`}>
                      Override for {r.label}
                    </label>
                    <TextInput
                      id={`ov-${r.intent}`}
                      className={s.override}
                      inputMode="decimal"
                      value={raw}
                      invalid={!!err}
                      onChange={(e) => setDrafts((x) => ({ ...x, [r.intent]: e.target.value }))}
                    />
                    {err && <div className={s.error}>{err}</div>}
                  </td>
                  <td className={s.num}>{r.effective?.toFixed(3) ?? '–'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div style={{ display: 'flex', gap: 12, alignItems: 'center', marginTop: 12 }}>
          <Button
            variant="primary"
            disabled={!dirty || draftInvalid || save.isPending || !d.mlAvailable}
            onClick={saveThresholds}
          >
            Save thresholds
          </Button>
          {!d.mlAvailable && <span className={s.desc}>ml-service is down, so fitted thresholds can't be checked.</span>}
          {savedNote('thresholdOverrides')}
        </div>
      </Card>

      <Card title="Services">
        <p>
          ml-service: {d.mlAvailable ? <Pill tone="ok">UP</Pill> : <Pill tone="warn">Fallback: legacy routing</Pill>}{' '}
          <span className={s.desc}>{d.modelVersion ?? ''}</span>
        </p>
        {d.mlAvailable && (
          <p className={s.desc} style={{ marginTop: 8 }}>
            Accuracy {pct(d.evaluation.accuracy)} · auto-route coverage {pct(d.evaluation.auto_route_coverage)} ·
            auto-route team precision {pct(d.evaluation.auto_route_team_precision)}
          </p>
        )}
      </Card>

      <Card title="Audit">
        {d.audit.length === 0 ? (
          <Empty>No changes yet.</Empty>
        ) : (
          <ul className={s.audit}>
            {d.audit.map((a) => (
              <li key={a.id}>
                <strong>{a.actorName}</strong> changed <code>{a.key}</code> from <code>{a.oldValue ?? '–'}</code> to{' '}
                <code>{a.newValue}</code> · <span className={s.desc}>{relativeTime(a.at)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

function pct(v: unknown): string {
  return typeof v === 'number' ? `${(v * 100).toFixed(1)}%` : '–';
}

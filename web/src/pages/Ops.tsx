import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from '../api/client';
import { keys, useSettings } from '../api/hooks';
import type { AdminSettings, Mode } from '../api/types';
import { Icon } from '../components/Icon';
import {
  Button,
  Card,
  Chip,
  Dialog,
  DialogActions,
  Empty,
  SegmentedControl,
  Switch,
  TextInput,
  cx,
} from '../components/ui';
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
const MODE_SHORT: Record<Mode, string> = {
  LEGACY: "today's process",
  SHADOW: 'predicts, logs only',
  ASSIST: 'suggests, a person routes',
  AUTO: 'routes on its own',
};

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
      <header className={s.head}>
        <h1 className={s.h1}>Pilot controls</h1>
        <p className={s.sub}>Every change applies at once and is audited.</p>
      </header>

      <Card className={s.killCard}>
        <div className={s.switchRow}>
          <span className={cx(s.killTile, d.killSwitch && s.killOn)} aria-hidden="true">
            <Icon name="power" size={22} />
          </span>
          <div className={s.killText}>
            <h2 className={s.killTitle}>Kill switch</h2>
            <p className={s.desc}>
              {d.killSwitch
                ? 'On · all pilot routing is using today’s process.'
                : 'Off · pilot routing follows the modes below.'}
            </p>
            {savedNote('killSwitch')}
          </div>
          <Switch
            checked={d.killSwitch}
            danger
            label="Kill switch"
            onChange={(on) => (on ? setConfirmKill(true) : save.mutate({ killSwitch: false }))}
          />
        </div>
      </Card>
      {confirmKill && (
        <Dialog title="Turn on the kill switch?" onClose={() => setConfirmKill(false)}>
          <p>
            All pilot routing returns to today's process immediately. Turning it off again restores the modes below.
          </p>
          <DialogActions>
            <Button variant="link" onClick={() => setConfirmKill(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={() => save.mutate({ killSwitch: true }, { onSuccess: () => setConfirmKill(false) })}
            >
              Turn on
            </Button>
          </DialogActions>
        </Dialog>
      )}

      <Card title="Routing mode" action={savedNote('modes')}>
        {d.pilotCategories.map((c) => {
          const mode = d.modes[c] ?? 'LEGACY';
          return (
            <div key={c} className={s.modeRow}>
              <div className={s.modeHead}>
                <strong>{catLabel(c)}</strong>
                <span className={s.desc} title={MODE_TEXT[mode]}>
                  {MODE_SHORT[mode]}
                </span>
              </div>
              <SegmentedControl
                block
                label={`Mode for ${catLabel(c)}`}
                options={MODES}
                value={mode}
                onChange={(m) => save.mutate({ modes: { [c]: m } })}
              />
            </div>
          );
        })}
      </Card>

      <Card title="Auto-route thresholds" action={<span>overrides can only raise</span>}>
        <table className={s.table}>
          <caption className="visually-hidden">Auto-route thresholds per request type</caption>
          <thead>
            <tr>
              <th scope="col">Request type</th>
              <th scope="col">Fitted</th>
              <th scope="col" className={s.right}>
                Override
              </th>
              <th scope="col" className={s.right}>
                In use
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const raw = drafts[r.intent] ?? (r.override == null ? '' : String(r.override));
              const err = overrideError(r.intent, r.fitted, raw);
              return (
                <tr key={r.intent}>
                  <th scope="row">
                    {r.label} {r.pilot && <Chip tone="accent">pilot</Chip>}
                  </th>
                  <td>
                    <span className={s.fitted}>
                      <span className={s.bar} aria-hidden="true">
                        <span style={{ width: `${(r.fitted ?? 0) * 100}%` }} />
                      </span>
                      <span className="num">{r.fitted?.toFixed(2) ?? '–'}</span>
                    </span>
                  </td>
                  <td className={s.right}>
                    <label className="visually-hidden" htmlFor={`ov-${r.intent}`}>
                      Override for {r.label}
                    </label>
                    <TextInput
                      id={`ov-${r.intent}`}
                      className={s.override}
                      inputMode="decimal"
                      placeholder="—"
                      value={raw}
                      invalid={!!err}
                      onChange={(e) => setDrafts((x) => ({ ...x, [r.intent]: e.target.value }))}
                    />
                    {err && <div className={s.error}>{err}</div>}
                  </td>
                  <td className={cx(s.right, 'num')}>{r.effective?.toFixed(2) ?? '–'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div className={s.saveRow}>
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

      <div className={s.tiles}>
        <Card className={s.status}>
          <span className={s.statusLabel}>ml-service</span>
          <span className={s.statusValue}>
            <span className={cx(s.dot, d.mlAvailable ? s.dotOk : s.dotWarn)} aria-hidden="true" />
            {d.mlAvailable ? 'Up' : 'Down · legacy routing'}
          </span>
          <span className={s.desc}>{d.modelVersion ?? ''}</span>
          {d.mlAvailable && (
            <span className={s.desc}>
              Accuracy {pct(d.evaluation.accuracy)} · auto-route coverage {pct(d.evaluation.auto_route_coverage)} · team
              precision {pct(d.evaluation.auto_route_team_precision)}
            </span>
          )}
        </Card>
        <Card className={s.status}>
          <span className={s.statusLabel}>Queue order · pilot arm</span>
          <span className={s.statusValue}>{d.queuePolicy === 'fifo' ? 'Oldest first' : 'Quickest first'}</span>
          <span className={s.desc}>
            {d.queuePolicy === 'fifo' ? 'First in, first out' : '8 h guard'} · comparison stays FIFO
          </span>
          <SegmentedControl
            label="Queue order for the treatment arm"
            options={[
              { value: 'size-aware', label: 'Size-aware' },
              { value: 'fifo', label: 'FIFO' },
            ]}
            value={d.queuePolicy}
            onChange={(v) => save.mutate({ queuePolicy: v })}
          />
          {savedNote('queuePolicy')}
        </Card>
      </div>

      <section className={s.audit} aria-labelledby="audit-title">
        <h2 id="audit-title" className={s.auditTitle}>
          Audit
        </h2>
        {d.audit.length === 0 ? (
          <Empty>No changes yet.</Empty>
        ) : (
          <ul>
            {d.audit.map((a) => (
              <li key={a.id}>
                <span className={s.desc}>{relativeTime(a.at)}</span> · <strong>{a.actorName}</strong> changed{' '}
                <code>{a.key}</code> from <code>{a.oldValue ?? '–'}</code> to <code>{a.newValue}</code>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function pct(v: unknown): string {
  return typeof v === 'number' ? `${(v * 100).toFixed(1)}%` : '–';
}

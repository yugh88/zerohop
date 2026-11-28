import { useState } from 'react';
import { useModelHealth, useRouting, useSeries, useSummary } from '../api/hooks';
import type { Kpi, Timeseries } from '../api/types';
import { LineChart, type LineSeries } from '../charts/LineChart';
import { MatrixTable } from '../charts/Matrix';
import { StackedBar } from '../charts/StackedBar';
import { Card, Empty, Segmented, cx } from '../components/ui';
import { dateLabel, hours, percent } from '../lib/format';
import { useSession } from '../session';
import s from './Dashboard.module.css';

const SERIES = {
  baseline: { label: 'Baseline', color: 'var(--series-baseline)' },
  control: { label: 'Control', color: 'var(--series-control)' },
  treatment: { label: 'Treatment', color: 'var(--series-treatment)' },
} as const;

const DECISIONS: { key: string; label: string; color: string }[] = [
  { key: 'auto', label: 'Auto', color: '#2459d6' },
  { key: 'disambiguated', label: 'Asked employee', color: '#7c9be6' },
  { key: 'triage', label: 'Human triage', color: '#c27c0e' },
  { key: 'rule', label: 'Rule', color: '#b3261e' },
  { key: 'self_service', label: 'Self-service', color: '#1d7a46' },
  { key: 'legacy', label: 'Legacy fallback', color: '#9a958c' },
];

function fmtValue(k: Kpi, v: number | null): string {
  if (v === null) return '–';
  if (k.unit === 'hours') return hours(v);
  if (k.unit === 'rate') return percent(v);
  return v.toFixed(2);
}

function fmtDiff(k: Kpi, v: number): string {
  const sign = v > 0 ? '+' : v < 0 ? '−' : '';
  const a = Math.abs(v);
  if (k.unit === 'hours') return `${sign}${a.toFixed(1)} h`;
  if (k.unit === 'rate') return `${sign}${(a * 100).toFixed(1)} pts`;
  return `${sign}${a.toFixed(2)}`;
}

function signedPlain(k: Kpi, v: number): string {
  return fmtDiff(k, v).replace(' h', '').replace(' pts', '');
}

export function KpiTile({ kpi }: { kpi: Kpi }) {
  const on = kpi.status === 'on_target';
  return (
    <article className={s.tile} aria-label={`${kpi.key} ${kpi.label}`}>
      <span className={s.tileLabel}>
        {kpi.key} · {kpi.label}
      </span>
      <span className={s.big}>{fmtValue(kpi, kpi.treatment)}</span>
      <span className={s.small}>Control {fmtValue(kpi, kpi.control)}</span>
      {kpi.difference !== null && (
        <span className={s.delta}>
          {fmtDiff(kpi, kpi.difference)}
          {kpi.ciLow !== null && kpi.ciHigh !== null
            ? `, CI ${signedPlain(kpi, kpi.ciLow)} to ${signedPlain(kpi, kpi.ciHigh)}`
            : ''}
        </span>
      )}
      <span className={cx(s.status, on ? s.onTarget : s.notYet)}>{on ? 'On target' : 'Not yet'}</span>
      <span className={s.target}>Target: {kpi.targetText}</span>
    </article>
  );
}

function toSeries(ts: Timeseries | undefined): LineSeries[] {
  if (!ts) return [];
  return ts.series.map((se) => ({
    key: se.key,
    label: SERIES[se.key].label,
    color: SERIES[se.key].color,
    points: se.points.map((p) => ({ x: p.week, y: p.value, n: p.n })),
  }));
}

const fmtPsi = (v: number | null) => (v === null ? '–' : v.toFixed(2));

const weekLabel = (w: number) => (w < 0 ? `W${w}` : `W${w}`);

export function Dashboard() {
  const { taxonomy, labels } = useSession();
  const [cat, setCat] = useState('both');
  const summary = useSummary(cat);
  const resolution = useSeries('resolution_hours', cat);
  const misroute = useSeries('misroute_rate', cat);
  const model = useModelHealth(cat);
  const routing = useRouting(cat);
  const options = [
    { value: 'both', label: 'Both' },
    ...taxonomy.pilotCategories.map((k) => ({
      value: k,
      label: (taxonomy.categories.find((c) => c.key === k)?.label ?? k).split(' ')[0]!,
    })),
  ];
  const pilotLabel = taxonomy.pilotCategories
    .map((k) => taxonomy.categories.find((c) => c.key === k)?.label ?? k)
    .join(' & ');
  const hand = routing.data?.handoffs;
  const max = hand
    ? Math.max(1, ...hand.byArm.control.map((c) => c.count), ...hand.byArm.treatment.map((c) => c.count))
    : 1;
  const mix = model.data?.decisionMix ?? [];

  return (
    <div className={s.page}>
      <div className={s.head}>
        <div>
          <h1>Pilot · {pilotLabel}</h1>
          <p className={s.sub}>
            {summary.data?.dataUntil ? `Data until ${dateLabel(summary.data.dataUntil)}. ` : ''}
            Simulated data: generated to match the case table, not real tickets.
          </p>
        </div>
        <Segmented label="Category" options={options} value={cat} onChange={setCat} />
      </div>

      {summary.isLoading ? (
        <Empty>Loading…</Empty>
      ) : summary.data ? (
        <section className={s.tiles} aria-label="Success measures">
          {summary.data.kpis.map((k) => (
            <KpiTile key={k.key} kpi={k} />
          ))}
        </section>
      ) : (
        <Empty>Couldn't load the KPIs.</Empty>
      )}

      <div className={s.two}>
        <Card title="Resolution time by week">
          <LineChart
            title="Mean resolution time by week"
            desc="Baseline weeks before the pilot, then control and treatment arms during the pilot. Dashed line: target."
            series={toSeries(resolution.data)}
            format={(v) => `${v.toFixed(0)} h`}
            xLabel={weekLabel}
            target={resolution.data?.target}
          />
        </Card>
        <Card title="Misrouting by week">
          <LineChart
            title="Share of tickets re-routed at least once, by week"
            desc="Baseline weeks before the pilot, then control and treatment arms. Dashed line: target."
            series={toSeries(misroute.data)}
            format={(v) => `${Math.round(v * 100)}%`}
            xLabel={weekLabel}
            target={misroute.data?.target}
          />
        </Card>
      </div>

      <div className={s.two}>
        <Card title="How tickets were routed (treatment)">
          {model.data && (
            <StackedBar
              title="Routing decisions in the treatment arm"
              segments={DECISIONS.map((d) => {
                const m = mix.find((x) => x.decision === d.key);
                return { key: d.key, label: d.label, color: d.color, value: m?.share ?? 0, count: m?.count ?? 0 };
              })}
            />
          )}
        </Card>
        <Card title="Model health">
          {model.data && (
            <div className={s.health}>
              <div className={s.tile}>
                <span className={s.tileLabel}>Auto-route coverage</span>
                <span className={s.big}>{percent(model.data.coverage, 0)}</span>
              </div>
              <div className={s.tile}>
                <span className={s.tileLabel}>Precision proxy</span>
                <span className={s.big}>{percent(model.data.precisionProxy, 1)}</span>
                <span className={s.target}>auto-routed, not re-routed</span>
              </div>
              <div className={s.tile}>
                <span className={s.tileLabel}>Drift (PSI, last 7 days)</span>
                <span className={s.small}>
                  vs training <strong>{fmtPsi(model.data.drift.psi)}</strong> · vs weeks 1–2{' '}
                  <strong>{fmtPsi(model.data.drift.psiReference)}</strong>
                </span>
                <span className={cx(s.status, model.data.drift.flagged ? s.notYet : s.onTarget)}>
                  {model.data.drift.psi === null && model.data.drift.psiReference === null
                    ? 'No data'
                    : model.data.drift.flagged
                      ? `Above ${model.data.drift.alertLevel}: review`
                      : `OK < ${model.data.drift.alertLevel}`}
                </span>
              </div>
              <div className={s.tile}>
                <span className={s.tileLabel}>Model</span>
                <span className={s.small}>{model.data.modelVersion ?? 'ml-service unavailable'}</span>
              </div>
            </div>
          )}
        </Card>
      </div>

      <Card title="Where tickets bounce">
        {hand && (
          <div className={s.two}>
            <MatrixTable
              caption="Control"
              cells={hand.byArm.control}
              rowLabel={labels.team}
              colLabel={labels.team}
              max={max}
            />
            <MatrixTable
              caption="Treatment"
              cells={hand.byArm.treatment}
              rowLabel={labels.team}
              colLabel={labels.team}
              max={max}
            />
          </div>
        )}
      </Card>
    </div>
  );
}

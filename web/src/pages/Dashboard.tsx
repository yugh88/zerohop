import { useState } from 'react';
import { useModelHealth, useRouting, useSeries, useSummary } from '../api/hooks';
import type { Kpi, Timeseries } from '../api/types';
import { LineChart, type LineSeries } from '../charts/LineChart';
import { MatrixTable } from '../charts/Matrix';
import { StackedBar } from '../charts/StackedBar';
import type { IconName } from '../components/Icon';
import { Card, Chip, Empty, SegmentedControl, StatTile, type TileGradient } from '../components/ui';
import { dateLabel, hours, percent } from '../lib/format';
import { useSession } from '../session';
import s from './Dashboard.module.css';

const PILOT_WEEKS = 12;

/** Chart series colours come from the --viz-* tokens only. */
const SERIES = {
  baseline: { label: 'Before pilot', color: 'var(--viz-baseline)' },
  control: { label: 'Comparison', color: 'var(--viz-comparison)' },
  treatment: { label: 'Pilot', color: 'var(--viz-pilot)' },
} as const;

const DECISIONS: { key: string; label: string; color: string }[] = [
  { key: 'auto', label: 'Automatically', color: 'var(--viz-pilot)' },
  { key: 'disambiguated', label: 'After one question', color: 'var(--viz-pilot-2)' },
  { key: 'triage', label: 'Human triage', color: 'var(--viz-comparison)' },
  { key: 'rule', label: 'Rule', color: 'var(--bad)' },
  { key: 'self_service', label: 'Fixed by the employee', color: 'var(--ok)' },
  { key: 'legacy', label: 'Legacy fallback', color: 'var(--viz-baseline)' },
];

/** Presentation for the six success measures (docs/05): plain label, icon tile and its gradient. */
const TILE: Record<string, { label: string; icon: IconName; gradient: TileGradient }> = {
  M1: { label: 'Mean resolution time', icon: 'clock', gradient: 'indigo' },
  M2: { label: 'Sent to the wrong team', icon: 'arrow', gradient: 'terracotta' },
  M3: { label: 'Repeat contacts', icon: 'repeat', gradient: 'rose' },
  M4: { label: 'Open over 48 h or reopened · guardrail', icon: 'shield', gradient: 'sage' },
  M5: { label: 'First useful response · self-fix', icon: 'check', gradient: 'amber' },
  M6: { label: 'Satisfaction (1–5)', icon: 'star', gradient: 'violet' },
};

const num = (x: unknown): number | null => (typeof x === 'number' ? x : null);

/** A second line for the measures with two parts (doc 05): M1 for tickets handled by people, M5's first useful response. */
function kpiDetail(k: Kpi): string | null {
  const sec = k.secondary;
  if (k.key === 'M1') {
    const t = num(sec.peopleTreatment);
    return t === null ? null : `Handled by people ${hours(t)} vs ${hours(num(sec.peopleControl))}`;
  }
  if (k.key === 'M5') {
    if (sec.firstResponseMeasured !== true) return 'Shown: share self-fixed';
    return `First useful response ${hours(num(sec.firstResponseTreatment))} vs ${hours(num(sec.firstResponseControl))}`;
  }
  return null;
}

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

export function KpiTile({ kpi, index = 0 }: { kpi: Kpi; index?: number }) {
  const on = kpi.status === 'on_target';
  const t = TILE[kpi.key] ?? { label: kpi.label, icon: 'chart' as IconName, gradient: 'indigo' as TileGradient };
  const detail = kpiDetail(kpi);
  return (
    <StatTile
      ariaLabel={`${kpi.key} ${kpi.label}`}
      icon={t.icon}
      gradient={t.gradient}
      label={t.label}
      status={{ tone: on ? 'ok' : 'warn', text: on ? 'On target' : 'Not yet' }}
      value={fmtValue(kpi, kpi.treatment)}
      comparison={
        <>
          vs <span className="visually-hidden">comparison </span>
          <strong>{fmtValue(kpi, kpi.control)}</strong>
        </>
      }
      delta={
        kpi.difference !== null
          ? `${fmtDiff(kpi, kpi.difference)}${
              kpi.ciLow !== null && kpi.ciHigh !== null
                ? ` (${signedPlain(kpi, kpi.ciLow)} to ${signedPlain(kpi, kpi.ciHigh)})`
                : ''
            }`
          : undefined
      }
      target={
        <>
          target {kpi.targetText}
          {detail && (
            <>
              <br />
              {detail}
            </>
          )}
        </>
      }
      style={{ animationDelay: `${index * 70}ms` }}
    />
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
const weekLabel = (w: number) => `W${w}`;
const firstPilotWeek = (ts: Timeseries | undefined) =>
  ts?.series.find((x) => x.key === 'treatment')?.points.find((p) => p.value !== null)?.week;

function Legend() {
  return (
    <span className={s.legend} aria-hidden="true">
      <span>
        <i style={{ background: 'var(--viz-baseline)' }} /> before pilot
      </span>
      <span>
        <i style={{ background: 'var(--viz-comparison)' }} /> comparison
      </span>
      <span>
        <i style={{ background: 'var(--viz-pilot)' }} /> pilot
      </span>
      <span>
        <i className={s.dash} /> target
      </span>
    </span>
  );
}

export function Dashboard() {
  const { taxonomy, labels } = useSession();
  const [cat, setCat] = useState('both');
  const summary = useSummary(cat);
  const resolution = useSeries('resolution_hours', cat);
  const misroute = useSeries('misroute_rate', cat);
  const model = useModelHealth(cat);
  const routing = useRouting(cat);
  const catLabel = (k: string) => taxonomy.categories.find((c) => c.key === k)?.label ?? k;
  const options = [
    { value: 'both', label: 'Both' },
    ...taxonomy.pilotCategories.map((k) => ({
      value: k,
      label: k === taxonomy.pilotCategories[0] ? catLabel(k) : catLabel(k).split(' ')[0]!,
    })),
  ];
  const names = taxonomy.pilotCategories.map(catLabel);
  const hand = routing.data?.handoffs;
  const max = hand
    ? Math.max(1, ...hand.byArm.control.map((c) => c.count), ...hand.byArm.treatment.map((c) => c.count))
    : 1;
  const mix = model.data?.decisionMix ?? [];
  const m1 = summary.data?.kpis.find((k) => k.key === 'M1');
  const week =
    summary.data?.pilotStart && summary.data.dataUntil
      ? Math.min(
          PILOT_WEEKS,
          Math.max(
            1,
            Math.floor(
              (new Date(summary.data.dataUntil).getTime() - new Date(summary.data.pilotStart).getTime()) /
                (7 * 86_400_000),
            ) + 1,
          ),
        )
      : null;
  const legacyShare = mix.find((x) => x.decision === 'legacy')?.share ?? 0;

  return (
    <div className={s.page}>
      <div className={s.head}>
        <div className={s.titleBlock}>
          <p className={s.eyebrow}>
            {week ? `Week ${week} of ${PILOT_WEEKS} · ` : ''}A/B by employee
            {m1 ? ` · ${m1.nTreatment} vs ${m1.nControl} tickets` : ''}
          </p>
          <h1 className={s.h1}>
            {names.map((n, i) => (
              <span key={n}>
                {i > 0 && <span className={s.amp}> &amp; </span>}
                {n}
              </span>
            ))}
          </h1>
          <p className={s.sub}>
            {summary.data?.dataUntil ? `Data until ${dateLabel(summary.data.dataUntil)}. ` : ''}
            Simulated data: generated to match the case table, not real tickets.
          </p>
        </div>
        <SegmentedControl label="Category" options={options} value={cat} onChange={setCat} />
      </div>

      {summary.isLoading ? (
        <section className={s.tiles} aria-label="Loading success measures" aria-busy="true">
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className={`glass ${s.skeleton}`} />
          ))}
        </section>
      ) : summary.data ? (
        <section className={s.tiles} aria-label="Success measures">
          {summary.data.kpis.map((k, i) => (
            <KpiTile key={k.key} kpi={k} index={i} />
          ))}
        </section>
      ) : (
        <Empty>Couldn't load the KPIs.</Empty>
      )}

      <div className={s.grid}>
        <div className={s.charts}>
          <Card title="Mean resolution time by week" action={<Legend />}>
            <LineChart
              title="Mean resolution time by week"
              desc="Weeks before the pilot, then the comparison and pilot arms during the pilot. Dashed line: target."
              series={toSeries(resolution.data)}
              format={(v) => `${v.toFixed(0)} h`}
              xLabel={weekLabel}
              target={resolution.data?.target}
              band={
                firstPilotWeek(resolution.data) !== undefined
                  ? { from: firstPilotWeek(resolution.data)!, label: 'pilot running' }
                  : undefined
              }
              areaKey="treatment"
              height={250}
            />
          </Card>
          <Card title="Sent to the wrong team, by week">
            <LineChart
              title="Share of tickets re-routed at least once, by week"
              desc="Weeks before the pilot, then the comparison and pilot arms. Dashed line: target."
              series={toSeries(misroute.data)}
              format={(v) => `${Math.round(v * 100)}%`}
              xLabel={weekLabel}
              target={misroute.data?.target}
              band={
                firstPilotWeek(misroute.data) !== undefined
                  ? { from: firstPilotWeek(misroute.data)!, label: 'pilot running' }
                  : undefined
              }
              areaKey="treatment"
            />
          </Card>
        </div>
        <div className={s.side}>
          <Card title="How pilot tickets were routed" className={s.mixCard}>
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
          <Card title="Model health" tone="dark" className={s.healthCard}>
            {model.data && (
              <>
                <div className={s.health}>
                  <div className={s.hTile}>
                    <span className={s.hLabel}>Kept where routed</span>
                    <span className={s.hValue}>{percent(model.data.precisionProxy, 1)}</span>
                  </div>
                  <div className={s.hTile}>
                    <span className={s.hLabel}>Auto-route coverage</span>
                    <span className={s.hValue}>{percent(model.data.coverage, 0)}</span>
                  </div>
                  <div className={`${s.hTile} ${s.hWide}`}>
                    <span className={s.hLabel}>Drift (PSI, last 7 days)</span>
                    <span className={s.hDrift}>
                      vs training <strong>{fmtPsi(model.data.drift.psi)}</strong> · vs weeks 1–2{' '}
                      <strong>{fmtPsi(model.data.drift.psiReference)}</strong>
                    </span>
                    <Chip tone={model.data.drift.flagged ? 'warn' : 'ok'}>
                      {model.data.drift.psi === null && model.data.drift.psiReference === null
                        ? 'No data'
                        : model.data.drift.flagged
                          ? `Above ${model.data.drift.alertLevel}: review`
                          : `OK < ${model.data.drift.alertLevel}`}
                    </Chip>
                  </div>
                  <div className={s.hTile}>
                    <span className={s.hLabel}>ML fallback</span>
                    <span className={s.hValue}>{percent(legacyShare, 0)}</span>
                  </div>
                  <div className={s.hTile}>
                    <span className={s.hLabel}>Model</span>
                    <span className={s.hSmall}>{model.data.modelVersion ?? 'ml-service unavailable'}</span>
                  </div>
                </div>
                <p className={s.hNote}>Alerts below 95% kept, or drift above {model.data.drift.alertLevel}.</p>
              </>
            )}
          </Card>
        </div>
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

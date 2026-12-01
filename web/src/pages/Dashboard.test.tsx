import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Dashboard } from './Dashboard';
import type { Kpi } from '../api/types';
import { mockApi, renderInSession, yugh } from '../test/utils';

const kpi = (key: string, label: string, unit: Kpi['unit'], t: number, c: number, status: Kpi['status']): Kpi => ({
  key,
  label,
  unit,
  better: 'lower',
  treatment: t,
  control: c,
  baseline: c,
  difference: t - c,
  ciLow: t - c - 1,
  ciHigh: t - c + 1,
  pValue: 0.001,
  nTreatment: 300,
  nControl: 300,
  target: null,
  targetText: 'target',
  status,
  secondary: {},
});

const summary = {
  category: 'both',
  categoryLabel: 'VPN access & Laptop performance',
  pilotStart: '2026-10-17T09:00:00Z',
  generatedAt: '2026-11-28T09:00:00Z',
  dataUntil: '2026-11-28T08:00:00Z',
  simulated: true,
  kpis: [
    {
      ...kpi('M1', 'Mean resolution time', 'hours', 9.6, 19.5, 'on_target'),
      secondary: { peopleTreatment: 11.2, peopleControl: 20.1 },
    },
    kpi('M2', 'Incorrect-routing rate', 'rate', 0.006, 0.286, 'on_target'),
    kpi('M3', 'Repeat-contact rate', 'rate', 0.187, 0.3, 'not_yet'),
    kpi('M4', 'Unresolved guardrail', 'rate', 0, 0.003, 'on_target'),
    {
      ...kpi('M5', 'First useful response · self-fix', 'rate', 0.24, 0, 'not_yet'),
      secondary: { firstResponseMeasured: false },
    },
    kpi('M6', 'Employee satisfaction (CSAT)', 'score', 4.25, 3.3, 'on_target'),
  ],
};

const series = (metric: string) => ({
  metric,
  category: 'both',
  unit: metric === 'resolution_hours' ? 'hours' : 'rate',
  target: metric === 'resolution_hours' ? null : 0.1,
  series: [
    {
      key: 'baseline',
      points: [
        { week: -2, value: 20, n: 40 },
        { week: -1, value: 21, n: 38 },
      ],
    },
    {
      key: 'control',
      points: [
        { week: 1, value: 19, n: 30 },
        { week: 2, value: 20, n: 31 },
      ],
    },
    {
      key: 'treatment',
      points: [
        { week: 1, value: 11, n: 29 },
        { week: 2, value: 9, n: 33 },
      ],
    },
  ],
});

describe('Pilot dashboard', () => {
  it('renders all six KPI tiles from a fixture and exposes the chart data tables to screen readers', async () => {
    mockApi([
      { method: 'GET', path: '/dashboard/summary', reply: () => ({ json: summary }) },
      {
        method: 'GET',
        path: '/dashboard/timeseries',
        reply: (c) => ({ json: series(new URL(c.url, 'http://x').searchParams.get('metric')!) }),
      },
      {
        method: 'GET',
        path: '/dashboard/model',
        reply: () => ({
          json: {
            tickets: 100,
            decisionMix: [
              { decision: 'auto', count: 85, share: 0.85 },
              { decision: 'disambiguated', count: 13, share: 0.13 },
              { decision: 'triage', count: 2, share: 0.02 },
            ],
            coverage: 0.85,
            askRate: 0.13,
            triageRate: 0.02,
            precisionProxy: 0.98,
            precisionProxyN: 80,
            drift: { psi: 0.04, psiReference: 0.1, flagged: false, alertLevel: 0.2, n: 50 },
            mlAvailable: true,
            modelVersion: 'tfidf-lr+svm-test',
            evaluation: {},
            thresholds: [],
          },
        }),
      },
      {
        method: 'GET',
        path: '/dashboard/routing',
        reply: () => ({
          json: {
            category: 'both',
            handoffs: {
              rows: [],
              columns: [],
              byArm: {
                control: [{ from: 'iam_access', to: 'network_ops', count: 40 }],
                treatment: [{ from: 'network_ops', to: 'iam_access', count: 2 }],
              },
            },
            selectedVsFinal: { rows: [], columns: [], byArm: { control: [], treatment: [] } },
          },
        }),
      },
    ]);
    renderInSession(<Dashboard />, yugh, '/dashboard');
    const tiles = within(await screen.findByRole('region', { name: 'Success measures' })).getAllByRole('article');
    expect(tiles).toHaveLength(6);
    expect(tiles[0]).toHaveTextContent('9.6 h');
    expect(tiles[0]).toHaveTextContent('vs comparison 19.5 h');
    expect(tiles[0]).toHaveTextContent('−9.9 h (−10.9 to −8.9)');
    expect(tiles[0]).toHaveTextContent('On target');
    expect(tiles[2]).toHaveTextContent('Not yet');
    expect(tiles[0]).toHaveTextContent('Handled by people 11.2 h vs 20.1 h');
    expect(tiles[4]).toHaveTextContent('First useful response · self-fix');
    expect(tiles[4]).toHaveTextContent('Shown: share self-fixed');
    // charts: SVG with title + desc, and a visually hidden data table per chart
    expect(await screen.findByRole('table', { name: 'Mean resolution time by week' })).toBeInTheDocument();
    expect(
      screen.getByRole('table', { name: 'Share of tickets re-routed at least once, by week' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /Mean resolution time by week/ })).toBeInTheDocument();
    expect(await screen.findByRole('table', { name: 'Routing decisions in the treatment arm' })).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Control' })).toHaveTextContent('40');
    expect(screen.getByText('OK < 0.2')).toBeInTheDocument();
    expect(screen.getByText(/vs training/)).toHaveTextContent('vs training 0.04 · vs weeks 1–2 0.10');
    expect(screen.getByText(/Simulated data/)).toBeInTheDocument();
  });
});

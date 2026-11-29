// k6 load test for the intake path (O8). Against `docker compose up` (demo profile, X-Demo-User auth):
//   docker run --rm -i --network zerohop_default -e BASE_URL=http://web:8080 grafana/k6:0.54.0 run - < deploy/perf/intake.js
// or with a local k6:  k6 run -e BASE_URL=http://localhost:8088 deploy/perf/intake.js
// Budgets: analyze p95 < 100 ms, p99 < 250 ms; create p99 < 300 ms; errors < 0.1%.
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://localhost:8088';
const DURATION = __ENV.DURATION || '2m';
const EMPLOYEES = Number(__ENV.EMPLOYEES || 2400); // v1.0.0's seed has 240

export const options = {
  discardResponseBodies: false,
  scenarios: {
    analyze: { executor: 'constant-arrival-rate', rate: 50, timeUnit: '1s', duration: DURATION, preAllocatedVUs: 40, maxVUs: 200,
               exec: 'analyze' },
    create: { executor: 'constant-arrival-rate', rate: 10, timeUnit: '1s', duration: DURATION, preAllocatedVUs: 20, maxVUs: 100,
              exec: 'createTicket' },
  },
  thresholds: {
    'http_req_duration{endpoint:analyze}': ['p(95)<100', 'p(99)<250'],
    'http_req_duration{endpoint:create}': ['p(99)<300'],
    http_req_failed: ['rate<0.001'],
  },
  summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
};

const TEXTS = [
  'AnyConnect stuck on connecting since this morning',
  'my laptop is really slow and the fan is loud',
  'vpn issue',
  'VPN keeps dropping when I join Teams calls',
  'I need VPN access for the lab project',
  'laptop freezes and the battery drains fast',
  'out of disk space, cannot save files',
  'my authenticator code for VPN is rejected',
  'outlook calendar not syncing on my phone',
  'expense claim for the Stockholm trip was rejected',
];

// Simulated employees from the seed (u-e-0 .. u-e-<EMPLOYEES-1>): both A/B arms.
function employee() {
  return `u-e-${Math.floor(Math.random() * EMPLOYEES)}`;
}

// Idempotency-Key: 1-64 of [A-Za-z0-9_-], unique per submit.
function idempotencyKey() {
  return `k6-${__VU}-${__ITER}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function headers(user, extra = {}) {
  return { headers: Object.assign({ 'Content-Type': 'application/json', 'X-Demo-User': user }, extra) };
}

function text() {
  return `${TEXTS[Math.floor(Math.random() * TEXTS.length)]} (${Math.floor(Math.random() * 1e6)})`;
}

export function analyze() {
  const r = http.post(`${BASE}/api/intake/analyze`, JSON.stringify({ text: text() }),
    Object.assign(headers(employee()), { tags: { endpoint: 'analyze' } }));
  check(r, { 'analyze 200': (x) => x.status === 200 });
}

function answer(field) {
  if (field.kind === 'select') return field.options[0];
  if (field.kind === 'date') return '2026-12-31';
  return 'Load test';
}

export function createTicket() {
  const user = employee();
  const t = text();
  const a = http.post(`${BASE}/api/intake/analyze`, JSON.stringify({ text: t }),
    Object.assign(headers(user), { tags: { endpoint: 'analyze_for_create' } }));
  if (a.status !== 200) return;
  const analysis = a.json();
  const body = { text: t, analysisId: analysis.analysisId, fields: {} };
  let fields = analysis.fields || [];
  if (analysis.decision === 'ASK' && analysis.question) {
    const option = analysis.question.options[0];
    body.confirmedIntent = option.intent;
    fields = option.fields || [];
  }
  if (analysis.decision === 'LEGACY') body.selectedCategory = 'vpn_access';
  for (const f of fields) {
    if (f.required) body.fields[f.key] = answer(f);
  }
  const r = http.post(`${BASE}/api/tickets`, JSON.stringify(body),
    Object.assign(headers(user, { 'Idempotency-Key': idempotencyKey() }), { tags: { endpoint: 'create' } }));
  check(r, { 'create 201': (x) => x.status === 201 });
}

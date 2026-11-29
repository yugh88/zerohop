// Mirrors triage-service DTOs (docs/08 section 6).

export type Arm = 'TREATMENT' | 'CONTROL';
export type DecisionType = 'AUTO' | 'ASK' | 'TRIAGE' | 'LEGACY' | 'RULE' | 'DISAMBIGUATED';
export type TicketStatus =
  | 'triage'
  | 'queued'
  | 'in_progress'
  | 'awaiting_employee'
  | 'awaiting_approval'
  | 'fulfilling'
  | 'resolved'
  | 'closed'
  | 'self_resolved'
  | 'cancelled';
export type Mode = 'LEGACY' | 'SHADOW' | 'ASSIST' | 'AUTO';

export interface Persona {
  id: string;
  name: string;
  title: string | null;
  roles: string[];
  team: string | null;
  arm: Arm | null;
}

export interface Me {
  id: string;
  name: string;
  email: string;
  title: string | null;
  site: string | null;
  roles: string[];
  team: string | null;
  arm: Arm;
  manager?: { id: string; name: string } | null;
  /** Backup approver who takes over pending approvals after 12 h. */
  delegate?: { id: string; name: string } | null;
}

export interface FieldDef {
  key: string;
  label: string;
  kind: 'select' | 'text' | 'date';
  options: string[];
  required: boolean;
}

export interface Intent {
  key: string;
  label: string;
  category: string;
  team: string;
  privileged: boolean;
  pilot: boolean;
  question: string;
  fields: FieldDef[];
}

export interface Taxonomy {
  version: number;
  pilotCategories: string[];
  routing: { triageTeam: string; securityTeam: string; fallbackCategory: string; provisioningFallbackTeam: string };
  teams: { key: string; label: string }[];
  categories: { key: string; label: string; legacyTeam: string }[];
  intents: Intent[];
  rerouteReasons: { key: string; label: string }[];
}

export interface Term {
  term: string;
  weight: number;
}

export interface AnalyzeResponse {
  analysisId: string;
  decision: DecisionType;
  reason: string;
  arm: Arm;
  inPilot: boolean;
  mlAvailable: boolean;
  prediction?: {
    intent: string;
    intentLabel: string;
    confidence: number;
    threshold: number;
    evidenceTokens: number;
    top: { intent: string; label: string; p: number }[];
    explanation: Term[];
    modelVersion: string;
  };
  routedTeam?: { key: string; label: string };
  question?: {
    prompt: string;
    options: { intent: string; label: string; fields: FieldDef[]; privileged: boolean }[];
  } | null;
  fields: FieldDef[];
  privileged: boolean;
  approver?: { id: string; name: string };
  guidedFixes: GuidedFix[];
  duplicates: { ticketId: number; ref: string; text: string; status: TicketStatus; score: number }[];
  /** Field values the diagnostics already know (editable defaults). */
  prefill?: Record<string, string>;
  /** Read-only diagnostics run during analysis (treatment, AUTO). */
  check?: {
    source: 'identity' | 'endpoint';
    findings: string[];
    advice: { code: string; label: string; selfService: string | null }[];
    corrected: { intent: string; label: string; because: string } | null;
  } | null;
}

export interface GuidedFix {
  id: string;
  intent: string;
  title: string;
  steps: string[];
  selfService?: { action: string; label: string } | null;
  score: number;
}

export interface PersonRef {
  id: string;
  name: string;
  title?: string | null;
}

export interface TimelineEntry {
  id: number;
  at: string;
  actorId: string;
  actorName: string;
  type: string;
  data: Record<string, unknown>;
}

export interface Ticket {
  id: number;
  ref: string;
  text: string;
  selectedCategory: string;
  selectedCategoryLabel: string;
  intent?: string | null;
  intentLabel?: string | null;
  category: string;
  categoryLabel: string;
  team: { key: string; label: string };
  status: TicketStatus;
  arm: Arm;
  pilot: boolean;
  privileged: boolean;
  routingDecision: string;
  prediction: Record<string, unknown>;
  fields: Record<string, unknown>;
  diagnostics: Record<string, unknown>;
  requester: PersonRef;
  assignee?: PersonRef | null;
  priority: number;
  rerouteCount: number;
  reopenCount: number;
  duplicateCount: number;
  outcome?: string | null;
  csat?: number | null;
  createdAt: string;
  updatedAt: string;
  resolvedAt?: string | null;
  closedAt?: string | null;
  slaDueAt?: string | null;
  version: number;
  allowedActions: string[];
  timeline: TimelineEntry[];
  expectedWorkH?: number | null;
  etaAt?: string | null;
  etaText?: string | null;
  approval?: {
    id: number;
    status: string;
    approver: PersonRef;
    action: string;
    requestedAt: string;
    decidedAt?: string | null;
    reason?: string | null;
    escalationLevel: number;
  } | null;
}

export interface Page<T> {
  items: T[];
  page: number;
  size: number;
  total: number;
}

export interface Approval {
  id: number;
  ticketId: number;
  ref: string;
  requester: PersonRef;
  action: string;
  profile?: string | null;
  businessReason?: string | null;
  neededUntil?: string | null;
  ticketText: string;
  checks: Record<string, boolean>;
  approverRelation: 'manager' | 'escalation' | 'delegate';
  status: string;
  requestedAt: string;
  remindedAt?: string | null;
  decidedAt?: string | null;
  reason?: string | null;
  escalationLevel: number;
  ticketStatus: TicketStatus;
}

export interface Kpi {
  key: string;
  label: string;
  unit: 'hours' | 'rate' | 'score';
  better: 'lower' | 'higher';
  treatment: number | null;
  control: number | null;
  baseline: number | null;
  difference: number | null;
  ciLow: number | null;
  ciHigh: number | null;
  pValue: number | null;
  nTreatment: number;
  nControl: number;
  target: number | null;
  targetText: string;
  status: 'on_target' | 'not_yet';
  secondary: Record<string, unknown>;
}

export interface Summary {
  category: string;
  categoryLabel: string;
  pilotStart: string;
  generatedAt: string;
  dataUntil: string | null;
  simulated: boolean;
  kpis: Kpi[];
}

export interface Timeseries {
  metric: string;
  category: string;
  unit: 'hours' | 'rate';
  target: number | null;
  series: { key: 'baseline' | 'control' | 'treatment'; points: { week: number; value: number | null; n: number }[] }[];
}

export interface ThresholdRow {
  intent: string;
  label: string;
  pilot: boolean;
  fitted: number | null;
  override: number | null;
  effective: number | null;
}

export interface ModelHealth {
  tickets: number;
  decisionMix: { decision: string; count: number; share: number }[];
  coverage: number | null;
  askRate: number | null;
  triageRate: number | null;
  precisionProxy: number | null;
  precisionProxyN: number;
  drift: { psi: number | null; psiReference: number | null; flagged: boolean; alertLevel: number; n: number };
  mlAvailable: boolean;
  modelVersion: string | null;
  evaluation: Record<string, unknown>;
  thresholds: ThresholdRow[];
}

export interface Matrix {
  rows: string[];
  columns: string[];
  byArm: Record<'control' | 'treatment', { from: string; to: string; count: number }[]>;
}

export interface RoutingMatrices {
  category: string;
  handoffs: Matrix;
  selectedVsFinal: Matrix;
}

export interface AdminSettings {
  modes: Record<string, Mode>;
  queuePolicy: 'size-aware' | 'fifo';
  expectedWork: Record<string, number>;
  killSwitch: boolean;
  thresholdOverrides: Record<string, number>;
  treatmentShare: number;
  pilotStart: string | null;
  pilotCategories: string[];
  thresholds: ThresholdRow[];
  mlAvailable: boolean;
  modelVersion: string | null;
  evaluation: Record<string, unknown>;
  audit: {
    id: number;
    at: string;
    actorId: string;
    actorName: string;
    key: string;
    oldValue: string | null;
    newValue: string;
  }[];
}

export interface ApprovalNotification {
  approvalId: number;
  ref: string;
  message: string;
  approveToken: string;
  denyToken: string;
  expiresAt: string;
}

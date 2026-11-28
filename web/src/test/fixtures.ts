import type { AnalyzeResponse, Ticket } from '../api/types';
import { intent } from './utils';

const base: Omit<AnalyzeResponse, 'decision' | 'reason'> = {
  analysisId: 'a-1',
  arm: 'TREATMENT',
  inPilot: true,
  mlAvailable: true,
  fields: [],
  privileged: false,
  guidedFixes: [],
  duplicates: [],
};

export const autoVpn: AnalyzeResponse = {
  ...base,
  decision: 'AUTO',
  reason: 'confident',
  prediction: {
    intent: 'vpn_connectivity',
    intentLabel: 'VPN not connecting',
    confidence: 0.99,
    threshold: 0.85,
    evidenceTokens: 4,
    top: [{ intent: 'vpn_connectivity', label: 'VPN not connecting', p: 0.99 }],
    explanation: [
      { term: 'anyconnect', weight: 1.2 },
      { term: 'connecting', weight: 0.8 },
    ],
    modelVersion: 'test',
  },
  routedTeam: { key: 'network_ops', label: 'Network Operations' },
  fields: intent('vpn_connectivity').fields,
};

export const askVpn: AnalyzeResponse = {
  ...base,
  decision: 'ASK',
  reason: 'ambiguous',
  question: {
    prompt: 'Which is closest to your situation?',
    options: ['vpn_new_access', 'vpn_mfa', 'vpn_connectivity'].map((k) => ({
      intent: k,
      label: intent(k).question,
      fields: intent(k).fields,
      privileged: intent(k).privileged,
    })),
  },
};

export const laptopWithFix: AnalyzeResponse = {
  ...base,
  decision: 'AUTO',
  reason: 'confident',
  routedTeam: { key: 'euc_support', label: 'End-User Computing' },
  fields: intent('laptop_slow').fields,
  guidedFixes: [
    {
      id: 'KB-201',
      intent: 'laptop_slow',
      title: 'Laptop slow or freezing',
      steps: ['Restart', 'Close unused apps', 'Run the health check', 'Still slow? Send a request'],
      selfService: { action: 'health_check', label: 'Run laptop health check' },
      score: 0.8,
    },
  ],
};

export const mlDown: AnalyzeResponse = { ...base, decision: 'LEGACY', reason: 'ml_unavailable', mlAvailable: false };

export function ticket(over: Partial<Ticket> = {}): Ticket {
  return {
    id: 12,
    ref: 'ZH-10012',
    text: 'AnyConnect stuck on connecting',
    selectedCategory: 'other_unclear',
    selectedCategoryLabel: 'Other / unclear',
    intent: 'vpn_connectivity',
    intentLabel: 'VPN not connecting',
    category: 'vpn_access',
    categoryLabel: 'VPN access',
    team: { key: 'network_ops', label: 'Network Operations' },
    status: 'queued',
    arm: 'TREATMENT',
    pilot: true,
    privileged: false,
    routingDecision: 'auto',
    prediction: { confidence: 0.99, explanation: [{ term: 'anyconnect', weight: 1 }] },
    fields: { network: 'Home Wi-Fi' },
    diagnostics: {},
    requester: { id: 'u-emp-6', name: 'Ananya Iyer' },
    assignee: null,
    priority: 3,
    rerouteCount: 0,
    reopenCount: 0,
    duplicateCount: 0,
    createdAt: new Date(Date.now() - 3_600_000).toISOString(),
    updatedAt: new Date().toISOString(),
    slaDueAt: new Date(Date.now() + 20 * 3_600_000).toISOString(),
    version: 3,
    allowedActions: ['claim', 'comment', 'reroute'],
    timeline: [
      { id: 1, at: new Date().toISOString(), actorId: 'u-emp-6', actorName: 'Ananya Iyer', type: 'created', data: {} },
      {
        id: 2,
        at: new Date().toISOString(),
        actorId: 'system',
        actorName: 'system',
        type: 'routed',
        data: { team: 'network_ops', decision: 'auto' },
      },
    ],
    ...over,
  };
}

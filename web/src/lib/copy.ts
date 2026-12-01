import type { TimelineEntry } from '../api/types';

export interface Labels {
  team: (key: unknown) => string;
  intent: (key: unknown) => string;
  reason: (key: unknown) => string;
}

const s = (v: unknown) => (v === null || v === undefined ? '' : String(v));

/** One sentence per event for timelines (docs/09 4.3). Returns null for events the viewer need not see. */
export function eventSentence(
  e: TimelineEntry,
  l: Labels,
  viewerId: string,
  audience: 'employee' | 'agent',
): string | null {
  const d = e.data;
  const who = e.actorId === viewerId ? 'You' : e.actorName;
  switch (e.type) {
    case 'created':
      return 'Request received';
    case 'classified':
      return audience === 'agent'
        ? `Read as ${l.intent(d.intent)} (${Math.round(Number(d.confidence) * 100)}% sure)`
        : null;
    case 'routed':
      switch (d.decision) {
        case 'auto':
          return `Routed to ${l.team(d.team)} automatically`;
        case 'disambiguated':
          return `Routed to ${l.team(d.team)} from ${audience === 'employee' ? 'your answer' : "the employee's answer"}`;
        case 'triage':
          return d.reason === 'assist'
            ? `Suggested ${l.intent((d.options as unknown[] | undefined)?.[0])}; a person confirms the route`
            : 'Sent to the Service Desk, who will route it';
        case 'rule':
          return `Sent to ${l.team(d.team)} (security rule)`;
        default:
          return `Routed to ${l.team(d.team)}`;
      }
    case 'diagnostics_attached':
      return 'Diagnostics attached';
    case 'intent_corrected':
      return `Changed to ${l.intent(d.to)}: ${s(d.finding).replace(/^./, (c) => c.toLowerCase())}`;
    case 'assigned':
      return audience === 'agent' ? 'Assigned automatically' : null;
    case 'claimed':
      return `${who} started working on it`;
    case 'info_requested':
      return `${who} asked: ${s(d.message)}`;
    case 'replied':
      return `${who} replied: ${s(d.message)}`;
    case 'commented':
      return `${who}: ${s(d.message)}`;
    case 'triaged':
      return `${who} routed it to ${l.team(d.team)}`;
    case 'rerouted':
      return `Rerouted from ${l.team(d.fromTeam)} to ${l.team(d.toTeam)}: ${l.reason(d.reason).toLowerCase()}`;
    case 'approval_requested':
      return `Approval requested from ${s(d.approverName) || 'your manager'}`;
    case 'approval_reminded':
      return 'Reminder sent to the approver';
    case 'approval_escalated':
      return `Escalated to ${s(d.toName)}`;
    case 'approval_decided':
      return d.decision === 'approve' ? `Approved by ${e.actorName}` : `Denied by ${e.actorName}: ${s(d.reason)}`;
    case 'approval_cancelled':
      return 'Approval request withdrawn';
    case 'approver_missing':
      return 'No approver found; the Service Desk will assign one';
    case 'provisioned':
      return 'Access set up automatically';
    case 'provisioning_failed':
      return 'Automatic set-up failed; Identity & Access will finish it';
    case 'resolved':
      return d.resolution ? `Resolved: ${s(d.resolution)}` : 'Resolved';
    case 'self_resolved':
      return 'Fixed with a guided fix';
    case 'confirmed':
      return d.csat ? `Confirmed fixed · rated ${s(d.csat)}/5` : 'Confirmed fixed';
    case 'reopened':
      return `Reopened: ${s(d.reason)}`;
    case 'followup':
      return `Follow-up added: ${s(d.text)}`;
    case 'cancelled':
      return 'Cancelled';
    case 'auto_closed':
      return 'Closed automatically after 3 days';
    default:
      return null;
  }
}

/** Why a ticket is with this team, in words (docs/09 4.4). */
export function decisionWords(routingDecision: string, prediction: Record<string, unknown>, l: Labels): string {
  const conf = typeof prediction.confidence === 'number' ? Math.round(prediction.confidence * 100) : null;
  switch (routingDecision) {
    case 'auto':
      if (prediction.reason === 'diagnostics_disambiguated') {
        return 'Routed automatically: the employee’s diagnostics answered the question';
      }
      return conf !== null ? `Routed automatically, ${conf}% sure` : 'Routed automatically';
    case 'disambiguated':
      return 'Employee chose their answer to one question';
    case 'triage':
      return prediction.reason === 'assist'
        ? `Suggested: ${l.intent(prediction.intent)}`
        : 'Needs a person to route it';
    case 'rule':
      return 'Security rule';
    case 'self_service':
      return 'Self-service';
    default:
      return 'Routed by the category the employee picked';
  }
}

export const MODE_TEXT: Record<string, string> = {
  LEGACY: "Today's routing; nothing predicted",
  SHADOW: "Today's routing; predictions logged and scored",
  ASSIST: 'A support analyst confirms each suggested route',
  AUTO: 'Routes automatically; asks or sends to triage below threshold',
};

export function relativeTime(iso: string, now: Date = new Date()): string {
  const diff = (now.getTime() - new Date(iso).getTime()) / 1000;
  const abs = Math.abs(diff);
  const fmt = (v: number, unit: string) => `${Math.round(v)} ${unit}${Math.round(v) === 1 ? '' : 's'}`;
  let s: string;
  if (abs < 60) s = 'just now';
  else if (abs < 3600) s = fmt(abs / 60, 'minute');
  else if (abs < 86400) s = fmt(abs / 3600, 'hour');
  else s = fmt(abs / 86400, 'day');
  if (s === 'just now') return s;
  return diff >= 0 ? `${s} ago` : `in ${s}`;
}

export function hours(h: number | null | undefined, digits = 1): string {
  return h === null || h === undefined ? '–' : `${h.toFixed(digits)} h`;
}

export function percent(r: number | null | undefined, digits = 1): string {
  return r === null || r === undefined ? '–' : `${(r * 100).toFixed(digits)}%`;
}

export function signed(v: number, text: string): string {
  return `${v > 0 ? '+' : v < 0 ? '−' : ''}${text}`;
}

/** Confidence in plain words for employees (docs/09 4.1). */
export function confidenceWords(c: number): string {
  if (c >= 0.95) return 'very sure';
  if (c >= 0.8) return 'fairly sure';
  return 'not very sure';
}

export function dateLabel(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}

export function dayMonth(isoDate: string): string {
  const d = new Date(`${isoDate}T00:00:00`);
  return Number.isNaN(d.getTime()) ? isoDate : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}

export function humanize(key: string): string {
  const s = key
    .replace(/([A-Z])/g, ' $1')
    .replace(/_/g, ' ')
    .trim();
  return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase();
}

export const STATUS_LABEL: Record<string, string> = {
  triage: 'Being routed',
  queued: 'Queued',
  in_progress: 'In progress',
  awaiting_employee: 'Waiting for you',
  awaiting_approval: 'Awaiting approval',
  fulfilling: 'Being set up',
  resolved: 'Resolved',
  closed: 'Closed',
  self_resolved: 'Fixed by you',
  cancelled: 'Cancelled',
};

export type Tone = 'neutral' | 'accent' | 'ok' | 'warn' | 'bad';

export function statusTone(status: string): Tone {
  switch (status) {
    case 'resolved':
    case 'closed':
    case 'self_resolved':
      return 'ok';
    case 'awaiting_employee':
    case 'awaiting_approval':
      return 'warn';
    case 'cancelled':
      return 'neutral';
    default:
      return 'accent';
  }
}

/** "Expected by Tue 14:00" (or the server's plain fallback, e.g. "within 1 working day"). */
export function etaLabel(etaAt?: string | null, etaText?: string | null): string | null {
  if (etaAt) {
    const d = new Date(etaAt);
    const day = d.toLocaleDateString(undefined, { weekday: 'short' });
    const time = d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', hour12: false });
    return `Expected by ${day} ${time}`;
  }
  return etaText ? `Expected ${etaText}` : null;
}

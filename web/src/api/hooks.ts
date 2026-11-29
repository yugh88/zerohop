import { useQuery } from '@tanstack/react-query';
import { api } from './client';
import type {
  AdminSettings,
  Approval,
  Me,
  ModelHealth,
  Page,
  Persona,
  RoutingMatrices,
  Summary,
  Taxonomy,
  Ticket,
  Timeseries,
} from './types';

export const keys = {
  me: ['me'] as const,
  taxonomy: ['taxonomy'] as const,
  personas: ['personas'] as const,
  tickets: (scope: string, status?: string) => ['tickets', scope, status ?? ''] as const,
  ticket: (id: number) => ['ticket', id] as const,
  approvals: ['approvals'] as const,
  approvalCount: ['approvals', 'count'] as const,
  summary: (c: string) => ['dashboard', 'summary', c] as const,
  series: (m: string, c: string) => ['dashboard', 'series', m, c] as const,
  model: (c: string) => ['dashboard', 'model', c] as const,
  routing: (c: string) => ['dashboard', 'routing', c] as const,
  settings: ['admin', 'settings'] as const,
};

export const useMe = (persona: string | null) =>
  useQuery({ queryKey: [...keys.me, persona], queryFn: () => api<Me>('/me'), enabled: persona !== null, retry: false });

export const useTaxonomy = (enabled: boolean) =>
  useQuery({ queryKey: keys.taxonomy, queryFn: () => api<Taxonomy>('/taxonomy'), staleTime: Infinity, enabled });

export const usePersonas = () =>
  useQuery({
    queryKey: keys.personas,
    queryFn: () => api<Persona[]>('/demo/personas'),
    staleTime: Infinity,
    retry: false,
  });

export const useTickets = (scope: string, opts: { status?: string; poll?: boolean; enabled?: boolean } = {}) =>
  useQuery({
    enabled: opts.enabled ?? true,
    queryKey: keys.tickets(scope, opts.status),
    queryFn: () =>
      api<Page<Ticket>>(
        `/tickets?scope=${scope}&size=50${opts.status ? `&status=${encodeURIComponent(opts.status)}` : ''}`,
      ),
    refetchInterval: opts.poll ? 10_000 : false,
  });

export const useTicket = (id: number | null) =>
  useQuery({ queryKey: keys.ticket(id ?? 0), queryFn: () => api<Ticket>(`/tickets/${id}`), enabled: id !== null });

export const useApprovals = () =>
  useQuery({
    queryKey: keys.approvals,
    queryFn: () => api<Approval[]>('/approvals?status=pending'),
    refetchInterval: 10_000,
  });

export const useApprovalCount = (enabled: boolean) =>
  useQuery({
    queryKey: keys.approvalCount,
    queryFn: () => api<{ pending: number }>('/approvals/count'),
    enabled,
    refetchInterval: 10_000,
  });

const cat = (c: string) => (c === 'both' ? '' : `category=${c}`);

export const useSummary = (c: string) =>
  useQuery({ queryKey: keys.summary(c), queryFn: () => api<Summary>(`/dashboard/summary?${cat(c)}`) });

export const useSeries = (metric: string, c: string) =>
  useQuery({
    queryKey: keys.series(metric, c),
    queryFn: () => api<Timeseries>(`/dashboard/timeseries?metric=${metric}&${cat(c)}`),
  });

export const useModelHealth = (c: string) =>
  useQuery({ queryKey: keys.model(c), queryFn: () => api<ModelHealth>(`/dashboard/model?${cat(c)}`) });

export const useRouting = (c: string) =>
  useQuery({ queryKey: keys.routing(c), queryFn: () => api<RoutingMatrices>(`/dashboard/routing?${cat(c)}`) });

export const useSettings = () =>
  useQuery({ queryKey: keys.settings, queryFn: () => api<AdminSettings>('/admin/settings') });

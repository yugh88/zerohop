import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ApiError, api } from './client';
import { keys } from './hooks';
import type { Ticket } from './types';
import { useToast } from '../components/ui';

/** Status shown immediately for actions whose outcome is certain (rolled back if the server says otherwise). */
const OPTIMISTIC: Record<string, Ticket['status']> = { claim: 'in_progress', confirm: 'closed' };

/** Runs a ticket action with the optimistic-lock version; a 409 reloads the ticket and says so. */
export function useTicketAction(ticket: Ticket | undefined) {
  const qc = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: ({ action, body = {} }: { action: string; body?: Record<string, unknown> }) =>
      api<Ticket>(`/tickets/${ticket!.id}/actions/${action}`, { body: { ...body, version: ticket!.version } }),
    onMutate: async ({ action }) => {
      const status = OPTIMISTIC[action];
      if (!ticket || !status) return { previous: undefined };
      await qc.cancelQueries({ queryKey: keys.ticket(ticket.id) });
      const previous = qc.getQueryData<Ticket>(keys.ticket(ticket.id));
      qc.setQueryData<Ticket>(keys.ticket(ticket.id), (t) => (t ? { ...t, status, allowedActions: [] } : t));
      return { previous };
    },
    onSuccess: (t) => {
      qc.setQueryData(keys.ticket(t.id), t);
      void qc.invalidateQueries({ queryKey: ['tickets'] });
    },
    onError: (e, _v, context) => {
      if (ticket && context?.previous) qc.setQueryData(keys.ticket(ticket.id), context.previous); // roll back
      if (e instanceof ApiError && e.status === 409) {
        toast('This ticket changed. Reloaded.');
        void qc.invalidateQueries({ queryKey: keys.ticket(ticket!.id) });
        void qc.invalidateQueries({ queryKey: ['tickets'] });
      } else if (e instanceof ApiError && Object.keys(e.fieldErrors).length === 0) {
        toast(e.message);
      }
    },
  });
}

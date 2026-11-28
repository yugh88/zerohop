import { render } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import type { ReactNode } from 'react';
import { vi } from 'vitest';
import rawTaxonomy from '../../../contracts/taxonomy.json';
import type { Me, Taxonomy } from '../api/types';
import { ToastProvider } from '../components/ui';
import { PersonaProvider } from '../persona/PersonaContext';
import { SessionProvider } from '../session';
import { App } from '../App';
import { setPersonaHeader } from '../api/client';
import { savePersona } from '../persona/storage';

/** The real shared taxonomy, as GET /api/taxonomy returns it. */
export const taxonomy = rawTaxonomy as unknown as Taxonomy;

export const intent = (key: string) => taxonomy.intents.find((i) => i.key === key)!;

export interface Call {
  method: string;
  url: string;
  headers: Record<string, string>;
  body: unknown;
  signal?: AbortSignal;
}

type Reply = { status?: number; json?: unknown };
type Handler = { method: string; path: string | RegExp; reply: (call: Call) => Reply | Promise<Reply> };

export const calls: Call[] = [];

export function mockApi(handlers: Handler[]) {
  calls.length = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    const headers = (init?.headers ?? {}) as Record<string, string>;
    const call: Call = {
      method,
      url,
      headers,
      body: init?.body ? JSON.parse(String(init.body)) : undefined,
      signal: init?.signal ?? undefined,
    };
    calls.push(call);
    const path = url.replace(/^\/api/, '').split('?')[0]!;
    const h = handlers.find(
      (x) => x.method === method && (typeof x.path === 'string' ? x.path === path : x.path.test(path)),
    );
    const r: Reply = h
      ? await h.reply(call)
      : { status: 404, json: { title: 'Not found', detail: `${method} ${url}` } };
    return new Response(r.json === undefined ? '' : JSON.stringify(r.json), {
      status: r.status ?? 200,
      headers: { 'Content-Type': 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

export const ananya: Me = {
  id: 'u-emp-6',
  name: 'Ananya Iyer',
  email: 'ananya@example.com',
  title: 'RAN Software Engineer',
  site: 'Gurgaon',
  roles: ['employee'],
  team: null,
  arm: 'TREATMENT',
  manager: { id: 'u-mgr-1', name: 'Erik Lindqvist' },
};
export const lars: Me = { ...ananya, id: 'u-emp-1', name: 'Lars Johansson', arm: 'CONTROL' };
export const rahul: Me = {
  ...ananya,
  id: 'u-agent-net',
  name: 'Rahul Nair',
  roles: ['agent'],
  team: 'network_ops',
  manager: null,
};
export const yugh: Me = { ...ananya, id: 'u-admin-1', name: 'Yugh Juneja', roles: ['admin', 'analyst'], manager: null };

function client() {
  return new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false }, mutations: { retry: false } },
  });
}

/** A screen inside a signed-in session (no persona switching). */
export function renderInSession(ui: ReactNode, me: Me, route = '/') {
  savePersona(me.id);
  setPersonaHeader(me.id);
  return render(
    <QueryClientProvider client={client()}>
      <MemoryRouter initialEntries={[route]}>
        <ToastProvider>
          <PersonaProvider>
            <SessionProvider me={me} taxonomy={taxonomy}>
              {ui}
            </SessionProvider>
          </PersonaProvider>
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** The whole app with the persona switcher. */
export function renderApp(route = '/') {
  return render(
    <QueryClientProvider client={client()}>
      <MemoryRouter initialEntries={[route]}>
        <ToastProvider>
          <PersonaProvider>
            <App />
          </PersonaProvider>
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

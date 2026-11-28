import { createContext, useContext, useMemo, type ReactNode } from 'react';
import type { Me, Taxonomy } from './api/types';
import type { Labels } from './lib/copy';

interface Session {
  me: Me;
  taxonomy: Taxonomy;
  labels: Labels;
  has: (role: string) => boolean;
}

const Ctx = createContext<Session | null>(null);

export function SessionProvider({ me, taxonomy, children }: { me: Me; taxonomy: Taxonomy; children: ReactNode }) {
  const value = useMemo<Session>(() => {
    const teams = new Map(taxonomy.teams.map((t) => [t.key, t.label]));
    const intents = new Map(taxonomy.intents.map((i) => [i.key, i.label]));
    const reasons = new Map(taxonomy.rerouteReasons.map((r) => [r.key, r.label]));
    const get = (m: Map<string, string>) => (k: unknown) => (typeof k === 'string' ? (m.get(k) ?? k) : '');
    return {
      me,
      taxonomy,
      labels: { team: get(teams), intent: get(intents), reason: get(reasons) },
      has: (role: string) => me.roles.includes(role),
    };
  }, [me, taxonomy]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useSession(): Session {
  const v = useContext(Ctx);
  if (!v) throw new Error('useSession outside SessionProvider');
  return v;
}

/** Where a persona lands by default. */
export function homeFor(roles: string[]): string {
  if (roles.includes('employee')) return '/';
  if (roles.includes('agent')) return '/queue';
  if (roles.includes('admin') || roles.includes('analyst')) return '/dashboard';
  return '/';
}

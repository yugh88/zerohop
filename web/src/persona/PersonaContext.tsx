import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { setPersonaHeader } from '../api/client';
import { usePersonas } from '../api/hooks';
import type { Persona } from '../api/types';
import { loadPersona, savePersona } from './storage';

interface PersonaState {
  personaId: string | null;
  personas: Persona[];
  demo: boolean;
  loading: boolean;
  setPersona: (id: string) => void;
}

const Ctx = createContext<PersonaState | null>(null);

export function PersonaProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const personas = usePersonas();
  const [personaId, setPersonaId] = useState<string | null>(() => {
    const stored = loadPersona();
    setPersonaHeader(stored);
    return stored;
  });

  const setPersona = useCallback(
    (id: string) => {
      setPersonaHeader(id);
      savePersona(id);
      setPersonaId(id);
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== 'personas' && q.queryKey[0] !== 'taxonomy' });
    },
    [queryClient],
  );

  const list = useMemo(() => personas.data ?? [], [personas.data]);
  useEffect(() => {
    const first = list[0];
    if (first && (personaId === null || !list.some((p) => p.id === personaId))) {
      setPersona(first.id);
    }
  }, [list, personaId, setPersona]);

  const value = useMemo(
    () => ({ personaId, personas: list, demo: personas.isSuccess, loading: personas.isLoading, setPersona }),
    [personaId, list, personas.isSuccess, personas.isLoading, setPersona],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePersona(): PersonaState {
  const v = useContext(Ctx);
  if (!v) throw new Error('usePersona outside PersonaProvider');
  return v;
}

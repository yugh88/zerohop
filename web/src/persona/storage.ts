// Persona id in localStorage, wrapped in try/catch with an in-memory fallback (private mode, blocked storage).
const KEY = 'zerohop.persona';
let memory: string | null = null;

export function loadPersona(): string | null {
  try {
    return window.localStorage.getItem(KEY) ?? memory;
  } catch {
    return memory;
  }
}

export function savePersona(id: string): void {
  memory = id;
  try {
    window.localStorage.setItem(KEY, id);
  } catch {
    /* memory fallback only */
  }
}

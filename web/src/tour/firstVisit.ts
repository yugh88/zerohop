// A first-time visitor to the demo lands on the guided tour instead of an app screen. "First time" means no persona
// stored yet and the tour never seen; both live in localStorage, wrapped like persona/storage.ts.
import { loadPersona } from '../persona/storage';

const KEY = 'zerohop.tourSeen';
let memory = false;

export function tourSeen(): boolean {
  try {
    return window.localStorage.getItem(KEY) === '1';
  } catch {
    return memory;
  }
}

export function markTourSeen(): void {
  try {
    window.localStorage.setItem(KEY, '1');
  } catch {
    memory = true; // storage blocked: remember for this page load only
  }
}

/** True when this visit should open on /tour: the app root, nobody chosen yet, tour not seen. */
export function shouldLandOnTour(pathname: string): boolean {
  return pathname === '/' && loadPersona() === null && !tourSeen();
}

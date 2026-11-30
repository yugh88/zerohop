import { useEffect, useState } from 'react';

/** Live `matchMedia` result. Where matchMedia doesn't exist (tests without a mock, old browsers) it returns `fallback`. */
export function useMediaQuery(query: string, fallback = false): boolean {
  const get = () => (typeof window !== 'undefined' && window.matchMedia ? window.matchMedia(query).matches : fallback);
  const [matches, setMatches] = useState(get);
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia(query);
    const on = () => setMatches(mq.matches);
    on();
    mq.addEventListener?.('change', on);
    return () => mq.removeEventListener?.('change', on);
  }, [query]);
  return matches;
}

export type Layout = 'full' | 'rail' | 'tabs';

/** ≥ 1200 px: sidebar · 768–1199 px: icon rail · < 768 px: bottom tab bar. Without matchMedia: the desktop layout. */
export function useLayout(): Layout {
  const wide = useMediaQuery('(min-width: 1200px)', true);
  const medium = useMediaQuery('(min-width: 768px)', true);
  return wide ? 'full' : medium ? 'rail' : 'tabs';
}

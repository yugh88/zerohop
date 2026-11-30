import { useEffect, useRef, useState, type RefObject } from 'react';
import { useMediaQuery } from '../lib/useMediaQuery';

/** True when the visitor asked for less motion. Every scroll effect then shows its finished state. */
export function useReducedMotion(): boolean {
  return useMediaQuery('(prefers-reduced-motion: reduce)', false);
}

const clamp = (v: number) => Math.min(1, Math.max(0, v));

/**
 * How far a tall "scene" section has been scrolled through: 0 when its top meets the top of the viewport,
 * 1 when its bottom meets the bottom. Written to the element as the CSS variable `--p` on every animation frame
 * (continuous effects read it in CSS without React re-rendering), and returned quantised to `steps` so components
 * that switch content (typing, step lists) re-render only when the step changes.
 *
 * Without layout (jsdom) or with reduced motion it reports 1: the finished scene.
 */
export function useSceneProgress<T extends HTMLElement>(steps = 100): [RefObject<T>, number] {
  const ref = useRef<T>(null);
  const reduced = useReducedMotion();
  const [step, setStep] = useState(steps);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (reduced || typeof window.requestAnimationFrame !== 'function') {
      el.style.setProperty('--p', '1');
      setStep(steps);
      return;
    }
    let frame = 0;
    const measure = () => {
      frame = 0;
      const r = el.getBoundingClientRect();
      const run = r.height - window.innerHeight;
      const p = run <= 0 ? 1 : clamp(-r.top / run);
      el.style.setProperty('--p', p.toFixed(4));
      setStep(Math.round(p * steps));
    };
    const onScroll = () => {
      if (!frame) frame = window.requestAnimationFrame(measure);
    };
    measure();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [reduced, steps]);
  return [ref, step / steps];
}

/**
 * Marks elements carrying `data-reveal` inside the container as shown (`data-shown`) the first time they enter the
 * viewport; CSS does the blur / rise / 3D unfold. Without IntersectionObserver or with reduced motion everything is
 * shown at once, so no content ever depends on the animation.
 */
export function useReveal<T extends HTMLElement>(): RefObject<T> {
  const ref = useRef<T>(null);
  const reduced = useReducedMotion();
  useEffect(() => {
    const root = ref.current;
    if (!root) return;
    const items = Array.from(root.querySelectorAll<HTMLElement>('[data-reveal]'));
    if (reduced || typeof IntersectionObserver === 'undefined') {
      items.forEach((el) => el.setAttribute('data-shown', ''));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            e.target.setAttribute('data-shown', '');
            io.unobserve(e.target);
          }
        }
      },
      { rootMargin: '0px 0px -12% 0px', threshold: 0.15 },
    );
    items.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [reduced]);
  return ref;
}

/** Maps overall progress p onto a sub-range [a, b] of a scene, returning 0..1 within it. */
export function span(p: number, a: number, b: number): number {
  return clamp((p - a) / (b - a));
}

import { useEffect, useId, useRef, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { cx } from './cx';
import s from './overlay.module.css';

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Modal behaviour shared by Dialog, BottomSheet and Drawer: focus moves in (first field, else first control), Tab and
 * Shift+Tab stay inside, Escape closes, and focus returns to whatever opened it.
 */
export function useFocusTrap(onClose: () => void) {
  const ref = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    const root = ref.current;
    const items = () => [...(root?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])];
    const field = root?.querySelector<HTMLElement>('input, select, textarea');
    (field ?? items()[0] ?? root)?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        close.current();
        return;
      }
      if (e.key !== 'Tab') return;
      const list = items();
      if (list.length === 0) {
        e.preventDefault();
        return;
      }
      const first = list[0]!;
      const last = list[list.length - 1]!;
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      prev?.focus?.();
    };
  }, []);
  return ref;
}

type Kind = 'dialog' | 'sheet' | 'drawer';

function Overlay({
  kind,
  title,
  onClose,
  children,
  footer,
  header,
  className,
}: {
  kind: Kind;
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  header?: ReactNode;
  className?: string;
}) {
  const ref = useFocusTrap(onClose);
  const titleId = useId();
  const node = (
    <div
      className={cx(s.scrim, s[`${kind}Scrim`])}
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
      data-testid={`${kind}-scrim`}
    >
      <div
        ref={ref}
        className={cx(s.panel, s[kind], className)}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
      >
        {kind === 'sheet' && <SheetHandle onClose={onClose} />}
        {header ? (
          <div className={s.head}>
            <div id={titleId} className={s.headContent}>
              {header}
            </div>
            <CloseButton onClose={onClose} label={`Close ${title}`} />
          </div>
        ) : kind === 'drawer' ? (
          <div className={s.head}>
            <h2 id={titleId} className={s.title}>
              {title}
            </h2>
            <CloseButton onClose={onClose} label={`Close ${title}`} />
          </div>
        ) : (
          <h2 id={titleId} className={s.title}>
            {title}
          </h2>
        )}
        <div className={s.body}>{children}</div>
        {footer && <div className={s.footer}>{footer}</div>}
      </div>
    </div>
  );
  return createPortal(node, document.body);
}

function CloseButton({ onClose, label }: { onClose: () => void; label: string }) {
  return (
    <button type="button" className={s.close} onClick={onClose} aria-label={label}>
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M6 6l12 12M18 6 6 18" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      </svg>
    </button>
  );
}

/** Drag handle: dragging the sheet down by more than 80 px closes it (Escape and the scrim also close). */
function SheetHandle({ onClose }: { onClose: () => void }) {
  const start = useRef<number | null>(null);
  return (
    <div
      className={s.handle}
      aria-hidden="true"
      onPointerDown={(e) => {
        start.current = e.clientY;
        (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
      }}
      onPointerUp={(e) => {
        if (start.current !== null && e.clientY - start.current > 80) onClose();
        start.current = null;
      }}
    >
      <span />
    </div>
  );
}

export interface OverlayProps {
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  /** Custom header content (avatar + title) in place of the plain title; labels the dialog. */
  header?: ReactNode;
  className?: string;
}

/** Centred glass dialog (scrim + 4 px blur; fade, rise 12 px and scale .97 over 280 ms). */
export const Dialog = (p: OverlayProps) => <Overlay kind="dialog" {...p} />;
/** Phone sheet: slides up over 400 ms, with a drag handle. */
export const BottomSheet = (p: OverlayProps) => <Overlay kind="sheet" {...p} />;
/** Tablet/desktop side panel: slides in from the right over 450 ms, inset 14 px, radius 24. */
export const Drawer = (p: OverlayProps) => <Overlay kind="drawer" {...p} />;

export function DialogActions({ children }: { children: ReactNode }) {
  return <div className={s.actions}>{children}</div>;
}

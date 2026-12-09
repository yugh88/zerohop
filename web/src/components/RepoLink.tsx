import { cx } from './ui';
import s from './RepoLink.module.css';

/** Where the full source lives. Reviewers reach it from every screen of the hosted demo. */
export const REPO_URL = 'https://github.com/yugh88/zerohop';
export const REPO_NAME = 'yugh88/zerohop';

const MARK =
  'M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8Z';

export function GitHubMark({ size = 18 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" fill="currentColor" aria-hidden="true" focusable="false">
      <path d={MARK} />
    </svg>
  );
}

function External({ size = 14 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d="M7 17 17 7 M9 7h8v8" />
    </svg>
  );
}

const LINK = { href: REPO_URL, target: '_blank', rel: 'noopener noreferrer' } as const;
const LABEL = `Source code on GitHub: ${REPO_NAME} (opens in a new tab)`;

/**
 * The link to the source on GitHub, in the shape each place needs:
 * - `pill`: the desktop top bar and the tour's nav
 * - `icon`: the icon rail and the phone header (44 px to touch)
 * - `card`: the sidebar, under the tour card
 * - `banner`: a closing call to action (end of the tour, foot of the approval-link page)
 */
export function RepoLink({ variant, className }: { variant: 'pill' | 'icon' | 'card' | 'banner'; className?: string }) {
  if (variant === 'icon') {
    return (
      <a {...LINK} className={cx(s.icon, className)} aria-label={LABEL} title="Source code on GitHub">
        <GitHubMark size={20} />
      </a>
    );
  }
  if (variant === 'pill') {
    return (
      <a {...LINK} className={cx(s.pill, className)} aria-label={LABEL}>
        <GitHubMark size={17} />
        <span>
          View code <span className={s.pillLong}>on GitHub</span>
        </span>
        <External size={13} />
      </a>
    );
  }
  if (variant === 'card') {
    return (
      <a {...LINK} className={cx(s.card, className)} aria-label={LABEL}>
        <span className={s.cardTile}>
          <GitHubMark size={19} />
        </span>
        <span className={s.cardText}>
          <span className={s.cardTitle}>Code on GitHub</span>
          <span className={s.cardSub}>{REPO_NAME}</span>
        </span>
        <span className={s.cardArrow}>
          <External size={14} />
        </span>
      </a>
    );
  }
  return (
    <aside className={cx(s.banner, className)} aria-labelledby="repo-banner-title">
      <div className={s.bannerInner}>
        <span className={s.bannerTile} aria-hidden="true">
          <GitHubMark size={30} />
        </span>
        <div className={s.bannerText}>
          <h2 id="repo-banner-title" className={s.bannerTitle}>
            Everything behind this demo is open on GitHub
          </h2>
          <p className={s.bannerSub}>
            The Spring Boot triage service, the Python classifier, this React app, the case analysis, the design docs
            and the tests.
          </p>
        </div>
        <a {...LINK} className={s.bannerCta} aria-label={LABEL}>
          <GitHubMark size={17} />
          {REPO_NAME}
          <External size={14} />
        </a>
      </div>
    </aside>
  );
}

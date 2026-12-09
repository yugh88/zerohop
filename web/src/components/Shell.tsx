import { Link, NavLink, useLocation, useSearchParams } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useApprovalCount, useSummary, useTickets } from '../api/hooks';
import { useLayout, type Layout } from '../lib/useMediaQuery';
import { usePersona } from '../persona/PersonaContext';
import { useSession } from '../session';
import { Icon, type IconName } from './Icon';
import { RepoLink } from './RepoLink';
import { Avatar, Badge, cx } from './ui';
import s from './Shell.module.css';

const ROLE_LABEL: Record<string, string> = {
  employee: 'Employee',
  agent: 'Support analyst',
  approver: 'Approver',
  admin: 'Admin',
  analyst: 'Analyst',
};
const PILOT_WEEKS = 12; // docs/10: a 12-week pilot
const OPEN = new Set(['triage', 'queued', 'in_progress', 'awaiting_employee', 'awaiting_approval', 'fulfilling']);

type CountKey = 'requests' | 'queue' | 'approvals';
interface NavItem {
  to: string;
  label: string;
  icon: IconName;
  roles: string[];
  end?: boolean;
  count?: CountKey;
}
const NAV: { group: string; items: NavItem[] }[] = [
  {
    group: 'Employee',
    items: [
      { to: '/', label: 'Get help', icon: 'help', roles: ['employee'], end: true },
      { to: '/requests', label: 'My requests', icon: 'bookmark', roles: ['employee'], count: 'requests' },
    ],
  },
  {
    group: 'Resolve',
    items: [
      { to: '/queue', label: 'Queue', icon: 'list', roles: ['agent'], count: 'queue' },
      { to: '/approvals', label: 'Approvals', icon: 'shield', roles: ['approver'], count: 'approvals' },
    ],
  },
  {
    group: 'Pilot',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: 'chart', roles: ['admin', 'analyst'] },
      { to: '/ops', label: 'Ops', icon: 'gear', roles: ['admin'] },
    ],
  },
];
const COUNT_LABEL: Record<CountKey, string> = { requests: 'open', queue: 'queued', approvals: 'waiting' };

function personaLine(p: { roles: string[]; arm?: string | null }): string {
  const role = p.roles.filter((r) => r !== 'employee' || p.roles.length === 1).map((r) => ROLE_LABEL[r] ?? r);
  const arm = p.arm ? ` · ${p.arm === 'TREATMENT' ? 'pilot' : 'comparison'}` : '';
  return `${role.join(', ')}${arm}`;
}

/** The demo persona switcher: a native select (keyboard, screen readers and phones get the platform picker). */
export function PersonaSwitcher({ overlay }: { overlay?: boolean }) {
  const { personas, personaId, setPersona, demo } = usePersona();
  if (!demo) return null;
  return (
    <div className={cx(s.persona, overlay && s.personaOverlay)}>
      <label htmlFor="persona" className="visually-hidden">
        Viewing as
      </label>
      <select id="persona" value={personaId ?? ''} onChange={(e) => setPersona(e.target.value)}>
        {personas.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name} · {personaLine(p)}
          </option>
        ))}
      </select>
    </div>
  );
}

function useCounts(): Record<CountKey, number> {
  const { me, has } = useSession();
  const mine = useTickets('mine', { enabled: has('employee') });
  const team = useTickets('team', { enabled: has('agent') });
  const approvals = useApprovalCount(has('approver'));
  return {
    requests: (mine.data?.items ?? []).filter((t) => t.requester.id === me.id && OPEN.has(t.status)).length,
    queue: (team.data?.items ?? []).filter((t) => t.status === 'queued').length,
    approvals: approvals.data?.pending ?? 0,
  };
}

function visibleNav(has: (r: string) => boolean) {
  return NAV.map((g) => ({ ...g, items: g.items.filter((i) => i.roles.some(has)) })).filter((g) => g.items.length > 0);
}

/** Who you are: avatar, name, role. In the demo the whole row opens the persona switcher. */
function PersonaRow({ compact }: { compact?: boolean }) {
  const { me, labels } = useSession();
  const { demo } = usePersona();
  const sub = me.team ? labels.team(me.team) : [personaLine(me), me.site].filter(Boolean).join(' · ');
  return (
    <div className={cx(s.personaRow, compact && s.personaCompact)} title={compact ? `${me.name} · ${sub}` : undefined}>
      <Avatar name={me.name} id={me.id} role={me.roles[0]} />
      {!compact && (
        <span className={s.personaText}>
          <span className={s.personaName}>{me.name}</span>
          <span className={s.personaSub}>{sub}</span>
        </span>
      )}
      {demo && (
        <span className={cx(s.switchHint, compact && s.switchHintCompact)} aria-hidden="true" data-testid="switch-hint">
          <Icon name="chevrons" size={compact ? 11 : 15} />
        </span>
      )}
      {demo && <PersonaSwitcher overlay />}
    </div>
  );
}

function PilotCard() {
  const { taxonomy } = useSession();
  const summary = useSummary('both');
  const start = summary.data?.pilotStart;
  if (!start) return null;
  const until = summary.data?.dataUntil ? new Date(summary.data.dataUntil) : new Date();
  const week = Math.min(
    PILOT_WEEKS,
    Math.max(1, Math.floor((until.getTime() - new Date(start).getTime()) / (7 * 86_400_000)) + 1),
  );
  const cats = taxonomy.pilotCategories
    .map((k) => taxonomy.categories.find((c) => c.key === k)?.label.split(' ')[0] ?? k)
    .join(' · ');
  const full = taxonomy.pilotCategories.map((k) => taxonomy.categories.find((c) => c.key === k)?.label ?? k);
  return (
    <div className={s.pilot} aria-label={`Pilot week ${week} of ${PILOT_WEEKS}`}>
      <div className={s.pilotTop}>
        <span>Pilot</span>
        <span>
          week {week} of {PILOT_WEEKS}
        </span>
      </div>
      <div
        className={s.pilotBar}
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={PILOT_WEEKS}
        aria-valuenow={week}
        aria-label="Pilot progress"
      >
        <span style={{ width: `${(week / PILOT_WEEKS) * 100}%` }} />
      </div>
      <span className={s.pilotCats} title={full.join(' · ')}>
        {full.length > 1 ? full.join(' · ') : cats}
      </span>
    </div>
  );
}

function Logo({ compact }: { compact?: boolean }) {
  return (
    <NavLink to="/" className={s.logo} aria-label={compact ? 'ZeroHop' : undefined}>
      <span className={s.logoTile} aria-hidden="true">
        Z
      </span>
      {!compact && (
        <span className={s.logoText}>
          <span className={s.logoName}>ZeroHop</span>
          <span className={s.tagline}>right the first time</span>
        </span>
      )}
    </NavLink>
  );
}

function Sidebar({ compact }: { compact: boolean }) {
  const { has } = useSession();
  const counts = useCounts();
  const groups = visibleNav(has);
  return (
    <aside className={cx(s.sidebar, compact && s.rail)} data-testid="sidebar" data-compact={compact || undefined}>
      <Logo compact={compact} />
      <nav aria-label="Main" className={s.nav}>
        {groups.map((g) => (
          <div key={g.group} className={s.group}>
            {!compact && (
              <p className={s.groupLabel} id={`nav-${g.group}`}>
                {g.group}
              </p>
            )}
            <ul aria-labelledby={compact ? undefined : `nav-${g.group}`} aria-label={compact ? g.group : undefined}>
              {g.items.map((i) => {
                const n = i.count ? counts[i.count] : 0;
                return (
                  <li key={i.to}>
                    <NavLink
                      to={i.to}
                      end={i.end}
                      className={({ isActive }) => cx(s.item, isActive && s.active)}
                      title={compact ? i.label : undefined}
                      aria-label={compact ? (n > 0 ? `${i.label}, ${n} ${COUNT_LABEL[i.count!]}` : i.label) : undefined}
                    >
                      {({ isActive }) => (
                        <>
                          <Icon name={i.icon} />
                          {!compact && <span className={s.itemLabel}>{i.label}</span>}
                          {i.count && (
                            <Badge count={n} label={`${n} ${COUNT_LABEL[i.count]}`} active={isActive && !compact} />
                          )}
                        </>
                      )}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>
      <div className={s.bottom}>
        <TourCard variant={compact ? 'rail' : 'card'} />
        <RepoLink variant={compact ? 'icon' : 'card'} className={compact ? s.repoRail : undefined} />
        {!compact && (has('admin') || has('analyst')) && <PilotCard />}
        <PersonaRow compact={compact} />
      </div>
    </aside>
  );
}

function BottomTabs() {
  const { has } = useSession();
  const counts = useCounts();
  const items = visibleNav(has)
    .flatMap((g) => g.items)
    .slice(0, 4);
  return (
    <nav className={s.tabs} aria-label="Main">
      {items.map((i) => {
        const n = i.count ? counts[i.count] : 0;
        return (
          <NavLink key={i.to} to={i.to} end={i.end} className={({ isActive }) => cx(s.tab, isActive && s.tabActive)}>
            <span className={s.tabIcon}>
              <Icon name={i.icon} size={21} />
              {i.count && n > 0 && (
                <span className={s.tabDot} aria-label={`${n} ${COUNT_LABEL[i.count]}`}>
                  {n}
                </span>
              )}
            </span>
            <span className={s.tabLabel}>{i.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );
}

const CRUMBS: Record<string, [string, string]> = {
  '/': ['Employee', 'Get help'],
  '/requests': ['Employee', 'My requests'],
  '/queue': ['Resolve', 'Queue'],
  '/approvals': ['Resolve', 'Approvals'],
  '/dashboard': ['Pilot', 'Dashboard'],
  '/ops': ['Pilot', 'Ops'],
};

function QueueSearch() {
  const [params, setParams] = useSearchParams();
  return (
    <div className={s.search}>
      <Icon name="search" size={17} />
      <label htmlFor="queue-search" className="visually-hidden">
        Search tickets
      </label>
      <input
        id="queue-search"
        type="search"
        placeholder="Search tickets"
        value={params.get('q') ?? ''}
        onChange={(e) => {
          const next = new URLSearchParams(params);
          if (e.target.value) next.set('q', e.target.value);
          else next.delete('q');
          setParams(next, { replace: true });
        }}
      />
    </div>
  );
}

function DemoChip() {
  const { demo } = usePersona();
  return demo ? <span className={s.demo}>Demo · simulated data</span> : null;
}

/**
 * The way back to the guided tour (demo only): a raised card in the sidebar, an icon tile on the rail, a round
 * button in the phone header. Always at least 44 px to touch.
 */
function TourCard({ variant }: { variant: 'card' | 'rail' | 'header' }) {
  const { demo } = usePersona();
  if (!demo) return null;
  if (variant !== 'card') {
    return (
      <Link
        to="/tour"
        className={variant === 'rail' ? s.tourRail : s.tourButton}
        aria-label="How it works"
        title="How it works"
      >
        <Icon name="sparkle" size={variant === 'rail' ? 20 : 18} />
      </Link>
    );
  }
  return (
    <Link to="/tour" className={s.tourCard}>
      <span className={s.tourStack} aria-hidden="true">
        <span />
        <span />
        <span>
          <Icon name="sparkle" size={16} />
        </span>
      </span>
      <span className={s.tourText}>
        <span className={s.tourTitle}>How it works</span>
        <span className={s.tourSub}>2-min scroll tour</span>
      </span>
      <span className={s.tourArrow} aria-hidden="true">
        <Icon name="arrow" size={16} />
      </span>
    </Link>
  );
}

function TopBar() {
  const { pathname } = useLocation();
  const [group, page] = CRUMBS[pathname] ?? ['ZeroHop', ''];
  return (
    <header className={s.top}>
      <nav aria-label="Breadcrumb" className={s.crumbs}>
        <span>{group}</span>
        <span aria-hidden="true" className={s.slash}>
          /
        </span>
        <span aria-current="page" className={s.crumbPage}>
          {page}
        </span>
      </nav>
      <div className={s.topRight}>
        {pathname === '/queue' && <QueueSearch />}
        <DemoChip />
        <RepoLink variant="pill" />
      </div>
    </header>
  );
}

function MobileHeader() {
  return (
    <header className={cx('glass', s.mobileTop)}>
      <Logo />
      <div className={s.topRight}>
        <DemoChip />
        <RepoLink variant="icon" className={s.repoHeader} />
        <TourCard variant="header" />
        <PersonaRow compact />
      </div>
    </header>
  );
}

export function Shell({ children, layout: forced }: { children: ReactNode; layout?: Layout }) {
  const detected = useLayout();
  const layout = forced ?? detected;
  return (
    <div className={s.app} data-layout={layout}>
      <a href="#main" className={s.skip}>
        Skip to content
      </a>
      {layout !== 'tabs' && <Sidebar compact={layout === 'rail'} />}
      <div className={s.content}>
        {layout === 'tabs' ? <MobileHeader /> : <TopBar />}
        <main id="main" className={s.main} tabIndex={-1}>
          {children}
          {layout === 'tabs' && <RepoLink variant="card" className={s.repoFoot} />}
        </main>
      </div>
      {layout === 'tabs' && <BottomTabs />}
    </div>
  );
}

export const shell = s;

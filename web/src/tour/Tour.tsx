import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
  type RefObject,
} from 'react';
import { Link, useNavigate } from 'react-router-dom';
import rawTaxonomy from '../../../contracts/taxonomy.json';
import type { Taxonomy } from '../api/types';
import { Icon, type IconName } from '../components/Icon';
import { RepoLink } from '../components/RepoLink';
import { cx } from '../components/ui';
import { usePersona } from '../persona/PersonaContext';
import { homeFor } from '../session';
import { markTourSeen } from './firstVisit';
import { span, useReducedMotion, useReveal, useSceneProgress } from './scroll';
import s from './Tour.module.css';

// Labels come from the one taxonomy (no hard-coded categories); the tour only names keys.
const tx = rawTaxonomy as unknown as Taxonomy;
const team = (key: string) => tx.teams.find((t) => t.key === key)?.label ?? key;
const intent = (key: string) => tx.intents.find((i) => i.key === key);
const intentLabel = (key: string) => intent(key)?.label ?? key;
const category = (key: string) => tx.categories.find((c) => c.key === key)?.label ?? key;

type Vars = CSSProperties & Record<`--${string}`, string | number>;

/** The guided tour: one long page that explains ZeroHop as you scroll. Needs no backend, so it opens instantly. */
export function Tour() {
  const root = useReveal<HTMLDivElement>();
  usePageProgress(root);
  useEffect(() => {
    markTourSeen();
    const prev = document.title;
    document.title = 'ZeroHop · How it works';
    return () => {
      document.title = prev;
    };
  }, []);
  return (
    <div ref={root} className={s.page}>
      <TopNav />
      <main id="main">
        <Hero />
        <Problem />
        <PilotChoice />
        <ReadingScene />
        <OutcomesScene />
        <DiagnosticsScene />
        <GuidedFix />
        <ApprovalScene />
        <SafetyRails />
        <Proof />
        <ArchitectureScene />
        <TryIt />
      </main>
    </div>
  );
}

/** Whole-page scroll progress as `--page` on the root (drives the thin bar under the nav). */
function usePageProgress(ref: RefObject<HTMLElement>) {
  const reduced = useReducedMotion();
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof window.requestAnimationFrame !== 'function') return;
    let frame = 0;
    const measure = () => {
      frame = 0;
      const max = document.documentElement.scrollHeight - window.innerHeight;
      el.style.setProperty('--page', max > 0 ? (window.scrollY / max).toFixed(4) : '0');
    };
    const on = () => {
      if (!frame) frame = window.requestAnimationFrame(measure);
    };
    measure();
    window.addEventListener('scroll', on, { passive: true });
    window.addEventListener('resize', on);
    return () => {
      window.removeEventListener('scroll', on);
      window.removeEventListener('resize', on);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [ref, reduced]);
}

function TopNav() {
  return (
    <header className={s.nav}>
      <a href="#main" className={s.skip}>
        Skip to content
      </a>
      <Link to="/" className={s.brand} onClick={markTourSeen}>
        <span className={s.brandTile} aria-hidden="true">
          Z
        </span>
        ZeroHop
      </Link>
      <span className={s.navNote}>How it works · simulated data</span>
      <RepoLink variant="pill" className={s.navRepo} />
      <a href="#try" className={s.navCta}>
        Try the demo
        <Icon name="arrow" size={16} />
      </a>
      <span className={s.pageBar} aria-hidden="true" />
    </header>
  );
}

/* ------------------------------------------------------------------------------------------------ 1 · hero */

const HERO_WORDS = ['Right', 'the', 'first', 'time.'];

function Hero() {
  const [ref] = useSceneProgress<HTMLElement>(1);
  return (
    <section ref={ref} className={cx(s.scene, s.heroScene)} aria-labelledby="hero-title">
      <div className={s.sticky}>
        <div className={s.heroText}>
          <p className={s.kicker}>An employee support desk pilot</p>
          <h1 id="hero-title" className={s.heroTitle}>
            {HERO_WORDS.map((w, i) => (
              <span key={w} className={s.word} style={{ '--i': i } as Vars}>
                {w}{' '}
              </span>
            ))}
          </h1>
          <p className={s.heroLead}>
            ZeroHop routes a request by what it is <em>about</em>, not the category someone picked. It asks one question
            when it isn't sure, checks the account before you press send, and leaves the approval itself to a person.
          </p>
          <p className={s.scrollCue} aria-hidden="true">
            <span className={s.mouse} />
            Scroll to see how it works
          </p>
        </div>
        <div className={s.heroStage} aria-hidden="true">
          <div className={s.heroCard}>
            <div className={s.heroCardHead}>
              <span className={s.dot} />
              <span className={s.dot} />
              <span className={s.dot} />
              <span className={s.heroCardTitle}>What's going on?</span>
            </div>
            <p className={s.heroQuote}>VPN keeps dropping whenever I join a call…</p>
            <div className={s.heroRoute}>
              <Icon name="bolt" size={16} />
              Will go to <strong>{team('network_ops')}</strong> · {intentLabel('vpn_connectivity')}
            </div>
            <div className={s.heroChips}>
              <span>no category picked</span>
              <span>no hops</span>
              <span>diagnostics attached</span>
            </div>
          </div>
          <div className={cx(s.heroGhost, s.ghostA)} />
          <div className={cx(s.heroGhost, s.ghostB)} />
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 2 · problem */

const HOPS = [
  { team: 'service_desk', note: `Filed under “${category('other_unclear')}”` },
  { team: 'iam_access', note: '“Not an access issue.” Back in a queue.' },
  { team: 'euc_support', note: '“Laptop looks fine.” Back in a queue.' },
  { team: 'network_ops', note: 'Finally the right team.' },
];

function Problem() {
  const [ref, p] = useSceneProgress<HTMLElement>(40);
  const at = Math.min(HOPS.length - 1, Math.floor(span(p, 0.1, 0.85) * HOPS.length));
  return (
    <section ref={ref} className={cx(s.scene, s.dark, s.problemScene)} aria-labelledby="problem-title">
      <div className={cx(s.sticky, s.mobileFlow)}>
        <div className={s.split}>
          <div>
            <p className={s.kickerLight}>The problem</p>
            <h2 id="problem-title" className={s.h2}>
              Today the employee picks the category. <span className={s.dim}>One ticket in three lands wrong.</span>
            </h2>
            <p className={s.leadLight}>
              Every wrong pick is a hop: a new queue, a new person reading from the start, another day waiting. The
              request is fine. The routing is the problem.
            </p>
            <div className={s.bigStats}>
              <Stat value={32} suffix="%" label="of tickets misrouted today" light />
              <Stat value={17.05} decimals={2} suffix=" h" label="mean time to resolve" light />
            </div>
          </div>
          <ol className={cx(s.hops, s.visual)} aria-label="One request, four teams">
            {HOPS.map((h, i) => (
              <li key={h.team} className={cx(s.hop, i < at && s.hopPast, i === at && s.hopNow)}>
                <span className={s.hopDot} aria-hidden="true">
                  {i < at ? <Icon name="close" size={14} /> : i === HOPS.length - 1 && i === at ? '✓' : i + 1}
                </span>
                <span>
                  <strong>{team(h.team)}</strong>
                  <span className={s.hopNote}>{h.note}</span>
                </span>
              </li>
            ))}
            <li className={s.hopCount} aria-live="off">
              {at} {at === 1 ? 'hop' : 'hops'} so far
            </li>
          </ol>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 3 · pilot choice */

const PILOT_BARS = [
  { label: 'of ticket volume', value: 25 },
  { label: 'of ticket-hours', value: 31 },
  { label: 'of misroutes', value: 29 },
  { label: 'of repeat contacts', value: 31 },
];

function PilotChoice() {
  const cats = tx.pilotCategories.map(category);
  return (
    <section className={s.block} aria-labelledby="pilot-title">
      <div className={s.narrow}>
        <p className={s.kicker} data-reveal>
          Where to start
        </p>
        <h2 id="pilot-title" className={s.h2} data-reveal>
          Two categories. <span className={s.accent}>{cats.join(' and ')}.</span>
        </h2>
        <p className={s.lead} data-reveal>
          A quarter of the volume, but more than their share of everything that goes wrong. One needs a privileged
          approval and one doesn't, so the pilot proves both patterns. Everything else keeps today's routing.
        </p>
      </div>
      <div className={s.bars}>
        {PILOT_BARS.map((b, i) => (
          <div key={b.label} className={s.barRow} data-reveal style={{ '--i': i, '--v': b.value / 40 } as Vars}>
            <span className={s.barValue}>{b.value}%</span>
            <span className={s.barTrack} aria-hidden="true">
              <span className={s.barFill} />
            </span>
            <span className={s.barLabel}>{b.label}</span>
          </div>
        ))}
      </div>
      <p className={s.footnote} data-reveal>
        Ranked first in <strong>92%</strong> of 20,000 random weightings of the selection criteria.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 4 · reading */

const TYPED = "VPN won't connect from home since this morning";
const SIGNAL = new Set(['vpn', 'connect', 'home', 'morning']);
const PIPELINE: { icon: IconName; title: string; text: string }[] = [
  { icon: 'search', title: 'Read', text: 'Word and character n-grams (TF-IDF): typos and “anyconnect” still count.' },
  { icon: 'chart', title: 'Score', text: 'Logistic regression and a linear SVM, each temperature-scaled, averaged.' },
  { icon: 'shield', title: 'Calibrate', text: 'When it says 90%, it is right about 90% of the time (ECE 1.4%).' },
];
const SCORES = [
  { key: 'vpn_connectivity', p: 0.91 },
  { key: 'vpn_new_access', p: 0.06 },
  { key: 'vpn_mfa', p: 0.02 },
];

function ReadingScene() {
  const [ref, p] = useSceneProgress<HTMLElement>(120);
  const typed = TYPED.slice(0, Math.round(span(p, 0.02, 0.28) * TYPED.length));
  const marking = span(p, 0.3, 0.4) > 0;
  const stage = Math.floor(span(p, 0.4, 0.62) * PIPELINE.length + (p >= 0.62 ? 1 : 0));
  const scored = span(p, 0.62, 0.8);
  const decided = p >= 0.85;
  return (
    <section ref={ref} className={cx(s.scene, s.readingScene)} aria-labelledby="reading-title">
      <div className={cx(s.sticky, s.mobileFlow)}>
        <div className={s.split}>
          <div>
            <p className={s.kicker}>Step 1 · read, don't pick</p>
            <h2 id="reading-title" className={s.h2}>
              Just say what's wrong. <span className={s.accent}>The model reads it.</span>
            </h2>
            <ol className={s.pipeline}>
              {PIPELINE.map((st, i) => (
                <li key={st.title} className={cx(s.pipeStep, i < stage && s.pipeOn)}>
                  <span className={s.pipeIcon}>
                    <Icon name={st.icon} size={18} />
                  </span>
                  <span>
                    <strong>{st.title}</strong>
                    <span className={s.pipeText}>{st.text}</span>
                  </span>
                </li>
              ))}
            </ol>
            <p className={s.small}>About 1–3 ms on a CPU. No ticket text leaves the company.</p>
          </div>
          <div className={cx(s.device, s.visual)} aria-label="Illustration: an employee typing a request">
            <p className={s.deviceLabel}>What's going on?</p>
            <p className={s.typed}>
              {typed.split(/(\s+)/).map((w, i) =>
                SIGNAL.has(w.toLowerCase().replace(/[^a-z]/g, '')) && marking ? (
                  <mark key={i} className={s.signal}>
                    {w}
                  </mark>
                ) : (
                  <span key={i}>{w}</span>
                ),
              )}
              {typed.length < TYPED.length && <span className={s.caret} aria-hidden="true" />}
            </p>
            <div className={s.scores}>
              {SCORES.map((sc) => (
                <div key={sc.key} className={s.score}>
                  <span className={s.scoreLabel}>{intentLabel(sc.key)}</span>
                  <span className={s.scoreTrack} aria-hidden="true">
                    <span className={s.scoreFill} style={{ width: `${sc.p * scored * 100}%` }} />
                  </span>
                  <span className={s.scoreValue}>{Math.round(sc.p * scored * 100)}%</span>
                </div>
              ))}
            </div>
            <div className={cx(s.decision, decided && s.decisionOn)}>
              <Icon name="bolt" size={16} />
              Will go to <strong>{team(intent('vpn_connectivity')?.team ?? '')}</strong>
            </div>
            <p className={s.illustrative}>Scores are illustrative.</p>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 5 · outcomes */

function OutcomesScene() {
  const [ref, p] = useSceneProgress<HTMLElement>(3);
  const active = Math.min(2, Math.floor(p * 3));
  const ask = ['vpn_connectivity', 'vpn_new_access'].map((k) => intent(k)?.question ?? k);
  const cards = [
    {
      tag: 'Auto',
      title: 'Sure enough? It routes itself.',
      body: (
        <>
          Confidence clears the intent's fitted threshold and there are at least three informative words.{' '}
          <strong>84%</strong> of pilot tickets, with a <strong>1.6–2.8%</strong> wrong-team rate.
        </>
      ),
    },
    {
      tag: 'Ask',
      title: 'Two good answers? One plain question.',
      body: (
        <div className={s.askBox}>
          <p className={s.askQ}>Which is closest?</p>
          {ask.map((q, i) => (
            <span key={q} className={cx(s.askOpt, i === 0 && s.askPicked)}>
              <span className={s.radio} aria-hidden="true" />
              {q}
            </span>
          ))}
        </div>
      ),
    },
    {
      tag: 'Triage',
      title: 'Not enough to go on? A person routes it.',
      body: (
        <>
          It lands with {team(tx.routing.triageTeam)} with the model's top three suggestions as one-click buttons. No
          pretend precision.
        </>
      ),
    },
  ];
  return (
    <section ref={ref} className={cx(s.scene, s.outcomesScene)} aria-labelledby="outcomes-title">
      <div className={cx(s.sticky, s.mobileFlow)}>
        <div className={s.centerHead}>
          <p className={s.kicker}>Step 2 · know when it doesn't know</p>
          <h2 id="outcomes-title" className={s.h2}>
            A confident wrong answer is worse than a question.
          </h2>
        </div>
        <div className={cx(s.carousel, s.visual)}>
          {cards.map((c, i) => (
            <article
              key={c.tag}
              className={cx(s.outcome, i === active && s.outcomeOn)}
              style={{ '--i': i } as Vars}
              aria-current={i === active ? 'step' : undefined}
            >
              <span className={s.outcomeTag}>{c.tag}</span>
              <h3 className={s.outcomeTitle}>{c.title}</h3>
              <div className={s.outcomeBody}>{c.body}</div>
            </article>
          ))}
        </div>
        <p className={s.rule}>
          Each threshold is the lowest confidence at which the 95% lower bound of precision is still ≥ 95%, re-fitted on
          every retrain. Config can raise it, never lower it.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 6 · diagnostics */

const CHECKS = [
  { label: 'Account active', ok: true },
  { label: 'MFA registered', ok: true },
  { label: 'VPN entitlement', ok: false, detail: 'none on this account' },
];

function DiagnosticsScene() {
  const [ref, p] = useSceneProgress<HTMLElement>(60);
  const shown = Math.floor(span(p, 0.1, 0.55) * (CHECKS.length + 0.999));
  const flipped = p >= 0.68;
  const from = intent('vpn_connectivity');
  const to = intent('vpn_new_access');
  return (
    <section ref={ref} className={cx(s.scene, s.diagScene)} aria-labelledby="diag-title">
      <div className={cx(s.sticky, s.mobileFlow)}>
        <div className={s.split}>
          <div>
            <p className={s.kicker}>Step 3 · check before sending</p>
            <h2 id="diag-title" className={s.h2}>
              The words say “won't connect”. <span className={s.accent}>The account says something else.</span>
            </h2>
            <p className={s.lead}>
              While the employee is still typing, ZeroHop looks at their identity and laptop. If the facts contradict
              the text, the facts win, and the support analyst sees why. Ananya can't connect because she never had VPN
              access, so she gets the access form and her manager is named as approver.
            </p>
          </div>
          <div className={cx(s.diagStage, s.visual)}>
            <ul className={s.checks} aria-label="Account checks">
              {CHECKS.map((c, i) => (
                <li key={c.label} className={cx(s.check, i < shown && s.checkOn, i < shown && !c.ok && s.checkBad)}>
                  <span className={s.checkIcon} aria-hidden="true">
                    <Icon name={c.ok ? 'check' : 'close'} size={14} />
                  </span>
                  {c.label}
                  <span className={s.checkResult}>{i < shown ? (c.ok ? 'OK' : c.detail) : 'checking…'}</span>
                </li>
              ))}
            </ul>
            <div className={cx(s.flip, flipped && s.flipped)}>
              <div className={cx(s.face, s.front)} aria-hidden={flipped}>
                <span className={s.faceLabel}>From the words</span>
                <strong>{team(from?.team ?? '')}</strong>
                <span>{from?.label}</span>
              </div>
              <div className={cx(s.face, s.back)} aria-hidden={!flipped}>
                <span className={s.faceLabel}>Corrected by diagnostics</span>
                <strong>{team(to?.team ?? '')}</strong>
                <span>{to?.label}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 7 · guided fix */

function GuidedFix() {
  return (
    <section className={cx(s.block, s.fixBlock)} aria-labelledby="fix-title">
      <div className={s.narrow}>
        <p className={s.kicker} data-reveal>
          Step 4 · the fix, when there is one
        </p>
        <h2 id="fix-title" className={s.h2} data-reveal>
          The fastest ticket is the one <span className={s.accent}>nobody has to work.</span>
        </h2>
      </div>
      <div className={s.fixRow}>
        <TiltCard className={s.fixCard} reveal>
          <span className={s.fixQuote}>“My laptop is really slow and the fan is loud.”</span>
        </TiltCard>
        <Icon name="arrow" size={22} className={s.fixArrow} />
        <TiltCard className={s.fixCard} reveal delay={1}>
          <span className={s.fixHead}>
            <Icon name="laptop" size={18} /> Her laptop says
          </span>
          <span className={s.finding}>21 days without a restart</span>
          <span className={s.finding}>3 updates pending</span>
        </TiltCard>
        <Icon name="arrow" size={22} className={s.fixArrow} />
        <TiltCard className={cx(s.fixCard, s.fixDone)} reveal delay={2}>
          <span className={s.fixHead}>
            <Icon name="check" size={18} /> “That fixed it”
          </span>
          <span>Restart and update, guided step by step. Closed by the employee, no queue, no support analyst.</span>
        </TiltCard>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 8 · approval */

const PRECHECKS = ['Active employee', 'You are their manager', 'Not already a member', 'Profile allowed for the role'];

function ApprovalScene() {
  const [ref, p] = useSceneProgress<HTMLElement>(60);
  const ticks = Math.floor(span(p, 0.08, 0.5) * (PRECHECKS.length + 0.999));
  const approved = p >= 0.62;
  const provisioned = p >= 0.8;
  return (
    <section ref={ref} className={cx(s.scene, s.dark, s.approvalScene)} aria-labelledby="approval-title">
      <div className={cx(s.sticky, s.mobileFlow)}>
        <div className={s.split}>
          <div>
            <p className={s.kickerLight}>Step 5 · the human part stays human</p>
            <h2 id="approval-title" className={s.h2}>
              Granting access needs a person. <span className={s.dim}>Everything around it doesn't.</span>
            </h2>
            <p className={s.leadLight}>
              The checks run before the manager is asked, so approving is one informed tap, even straight from the
              notification. Provisioning runs only for an approved approval tied to that ticket and that action.
            </p>
            <div className={s.sod} aria-label="Separation of duties">
              <span>Requester</span>
              <span className={s.neq}>≠</span>
              <span>Approver</span>
              <span className={s.neq}>≠</span>
              <span>Assignee</span>
            </div>
            <p className={s.smallLight}>Separation of duties is enforced in code, not by convention.</p>
          </div>
          <div className={cx(s.approvalCard, s.visual)}>
            <p className={s.approvalWho}>
              <strong>Ananya Iyer</strong> wants <strong>Engineering lab VPN</strong>
            </p>
            <ul className={s.prechecks}>
              {PRECHECKS.map((c, i) => (
                <li key={c} className={cx(s.precheck, i < ticks && s.precheckOn)}>
                  <span className={s.tick} aria-hidden="true">
                    <Icon name="check" size={13} />
                  </span>
                  {c}
                </li>
              ))}
            </ul>
            <div className={cx(s.approveBtn, approved && s.approvePressed)}>
              {approved ? 'Approved by Erik Lindqvist' : 'Approve'}
            </div>
            <p className={cx(s.provision, provisioned && s.provisionOn)}>
              <Icon name="bolt" size={15} /> Access set up automatically · ticket resolved
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 9 · safety rails */

const RAILS: { icon: IconName; title: string; text: string }[] = [
  {
    icon: 'shield',
    title: 'The server decides',
    text: 'Routing is re-evaluated on the server for every new ticket. A decision sent by the browser is ignored.',
  },
  {
    icon: 'power',
    title: 'One switch back',
    text: "A kill switch returns all pilot routing to today's process immediately. Every change is audited.",
  },
  {
    icon: 'repeat',
    title: 'ML is optional',
    text: 'If the model is slow or down, intake quietly shows the category list. The desk never stops.',
  },
  {
    icon: 'gear',
    title: 'Thresholds only go up',
    text: 'An admin can make the model stricter for an intent, never looser than what was fitted.',
  },
  {
    icon: 'check',
    title: 'Confirm to close',
    text: 'The employee confirms the fix. Auto-close only after 72 h, with one-click reopen; a reopened self-fix counts at its full time.',
  },
  {
    icon: 'list',
    title: 'Two categories, nothing more',
    text: 'Outside the pilot, predictions are only logged (shadow mode) for later comparison.',
  },
];

function SafetyRails() {
  return (
    <section className={s.block} aria-labelledby="rails-title">
      <div className={s.narrow}>
        <p className={s.kicker} data-reveal>
          Guardrails
        </p>
        <h2 id="rails-title" className={s.h2} data-reveal>
          Built so it can be <span className={s.accent}>trusted, and switched off.</span>
        </h2>
      </div>
      <div className={s.rails}>
        {RAILS.map((r, i) => (
          <TiltCard key={r.title} className={s.rail} reveal delay={i % 3}>
            <span className={s.railIcon}>
              <Icon name={r.icon} size={20} />
            </span>
            <h3>{r.title}</h3>
            <p>{r.text}</p>
          </TiltCard>
        ))}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 10 · proof */

const RESULTS = [
  { label: 'Misrouted', before: 32.7, after: 1.5, unit: '%', decimals: 1 },
  { label: 'Repeat contacts', before: 21.0, after: 6.9, unit: '%', decimals: 1 },
  { label: 'Mean time to resolve', before: 22.4, after: 11.5, unit: ' h', decimals: 1 },
];

function Proof() {
  return (
    <section className={cx(s.block, s.dark, s.proofBlock)} aria-labelledby="proof-title">
      <div className={s.narrow}>
        <p className={s.kickerLight} data-reveal>
          Measured, not claimed
        </p>
        <h2 id="proof-title" className={s.h2} data-reveal>
          A randomised A/B test, <span className={s.dim}>split by employee.</span>
        </h2>
        <p className={s.leadLight} data-reveal>
          Half the employees get ZeroHop, half keep today's form. About 393 tickets per arm detect a 20% change. The
          dashboard reports every metric with a 95% confidence interval.
        </p>
      </div>
      <div className={s.results}>
        {RESULTS.map((r, i) => (
          <div key={r.label} className={s.result} data-reveal style={{ '--i': i } as Vars}>
            <span className={s.resultLabel}>{r.label}</span>
            <span className={s.resultBefore}>
              {r.before.toFixed(r.decimals)}
              {r.unit} today
            </span>
            <Stat value={r.after} decimals={r.decimals} suffix={r.unit} label="with ZeroHop" light big />
          </div>
        ))}
      </div>
      <p className={s.footnoteLight} data-reveal>
        Comparison arm vs pilot arm on the 12-week simulated demo data. Projection with every assumption ranged: VPN 20
        h → 8.5 h, Laptop 22 h → 11.0 h; tickets handled by people 10.3 h and 15.5 h, so self-fixes are not the whole
        story.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 11 · architecture */

const LAYERS = [
  { name: 'web', tech: 'React · TypeScript', text: 'Intake, queue, approvals, dashboard, ops' },
  { name: 'triage-service', tech: 'Java 21 · Spring Boot 3', text: 'Decision policy, workflow, approvals, KPIs' },
  { name: 'ml-service', tech: 'Python · FastAPI · scikit-learn', text: 'Classifier, abstention, guided-fix search' },
  { name: 'data', tech: 'PostgreSQL · Kafka', text: 'Append-only events, outbox, analytics stream' },
];

function ArchitectureScene() {
  const [ref] = useSceneProgress<HTMLElement>(1);
  return (
    <section ref={ref} className={cx(s.scene, s.archScene)} aria-labelledby="arch-title">
      <div className={cx(s.sticky, s.mobileFlow)}>
        <div className={s.split}>
          <div>
            <p className={s.kicker}>Under the hood</p>
            <h2 id="arch-title" className={s.h2}>
              Four layers. <span className={s.accent}>Each one replaceable.</span>
            </h2>
            <ul className={s.layerList}>
              {LAYERS.map((l) => (
                <li key={l.name}>
                  <strong>{l.name}</strong> <span className={s.tech}>{l.tech}</span>
                  <span className={s.layerText}>{l.text}</span>
                </li>
              ))}
            </ul>
            <p className={s.small}>
              Analyze answers in 20 ms at p99 under load. Kubernetes, Helm, Prometheus and Jenkins in production; this
              demo runs statelessly and resets after a few idle minutes.
            </p>
          </div>
          <div className={cx(s.stack, s.visual)} aria-hidden="true">
            {LAYERS.map((l, i) => (
              <div key={l.name} className={s.layer} style={{ '--i': LAYERS.length - 1 - i } as Vars}>
                <span>{l.name}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ 12 · try it */

const TRIES: { id: string; to?: string; text: string }[] = [
  { id: 'u-emp-6', text: "“VPN won't connect from home since this morning”: watch diagnostics re-route it." },
  { id: 'u-emp-7', text: '“vpn issue”: get the one question, already narrowed by her account.' },
  { id: 'u-emp-1', text: "The comparison group: today's category form, for a fair test." },
  { id: 'u-mgr-1', to: '/approvals', text: "Approve Ananya's VPN request with the checks already done." },
  { id: 'u-agent-net', text: 'Work the size-aware queue. Re-route needs a reason.' },
  { id: 'u-admin-1', text: 'Treatment vs control with confidence intervals, and the kill switch.' },
];

function TryIt() {
  const { personas, setPersona, demo, loading } = usePersona();
  const navigate = useNavigate();
  const people = TRIES.flatMap((t) => {
    const p = personas.find((x) => x.id === t.id);
    return p ? [{ ...t, persona: p }] : [];
  });
  const go = (id: string, to: string) => {
    markTourSeen();
    setPersona(id);
    navigate(to);
    document.documentElement.scrollTop = 0;
  };
  return (
    <section id="try" className={cx(s.block, s.tryBlock)} aria-labelledby="try-title">
      <div className={s.narrow}>
        <p className={s.kicker} data-reveal>
          Your turn
        </p>
        <h2 id="try-title" className={s.h2} data-reveal>
          Now try it. <span className={s.accent}>Pick someone to be.</span>
        </h2>
        <p className={s.lead} data-reveal>
          Every persona sees the app as that role would. You can switch at any time from the bottom of the sidebar, or
          the avatar on a phone.
        </p>
      </div>
      <div className={s.people} data-reveal>
        {people.length > 0 ? (
          people.map((t) => (
            <button
              key={t.id}
              type="button"
              className={s.person}
              onClick={() => go(t.id, t.to ?? homeFor(t.persona.roles))}
            >
              <span className={s.personName}>{t.persona.name}</span>
              <span className={s.personRole}>{t.persona.title}</span>
              <span className={s.personTry}>{t.text}</span>
              <span className={s.personGo}>
                Open as {t.persona.name.split(' ')[0]} <Icon name="arrow" size={15} />
              </span>
            </button>
          ))
        ) : (
          <p className={s.waking} role="status">
            {loading
              ? 'Waking the demo up. After a quiet spell this takes about 20 seconds…'
              : demo
                ? 'No demo personas available.'
                : 'The live demo is not reachable right now.'}
          </p>
        )}
      </div>
      <p className={s.center} data-reveal>
        <Link to="/" className={s.openApp} onClick={markTourSeen}>
          Open the app <Icon name="arrow" size={16} />
        </Link>
      </p>
      <div className={s.narrow} data-reveal>
        <RepoLink variant="banner" className={s.repoBanner} />
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------------------ shared pieces */

/** A glass card that tilts toward the pointer in 3D. */
function TiltCard({
  children,
  className,
  reveal,
  delay = 0,
}: {
  children: ReactNode;
  className?: string;
  reveal?: boolean;
  delay?: number;
}) {
  const onMove = (e: PointerEvent<HTMLDivElement>) => {
    if (e.pointerType !== 'mouse') return;
    const r = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5;
    const y = (e.clientY - r.top) / r.height - 0.5;
    e.currentTarget.style.setProperty('--rx', `${(-y * 10).toFixed(2)}deg`);
    e.currentTarget.style.setProperty('--ry', `${(x * 12).toFixed(2)}deg`);
  };
  const onLeave = (e: PointerEvent<HTMLDivElement>) => {
    e.currentTarget.style.setProperty('--rx', '0deg');
    e.currentTarget.style.setProperty('--ry', '0deg');
  };
  return (
    <div className={s.tiltWrap} data-reveal={reveal ? '' : undefined} style={{ '--i': delay } as Vars}>
      <div className={cx(s.tilt, className)} onPointerMove={onMove} onPointerLeave={onLeave}>
        {children}
      </div>
    </div>
  );
}

/** A number that counts up the first time it scrolls into view. Screen readers get the final value only. */
function Stat({
  value,
  decimals = 0,
  suffix = '',
  label,
  light,
  big,
}: {
  value: number;
  decimals?: number;
  suffix?: string;
  label: string;
  light?: boolean;
  big?: boolean;
}) {
  const ref = useRef<HTMLSpanElement>(null);
  const reduced = useReducedMotion();
  const canAnimate = !reduced && typeof IntersectionObserver !== 'undefined';
  const [shown, setShown] = useState(canAnimate ? 0 : value);
  useEffect(() => {
    const el = ref.current;
    if (!el || !canAnimate) {
      setShown(value);
      return;
    }
    let frame = 0;
    const io = new IntersectionObserver(
      ([e]) => {
        if (!e?.isIntersecting) return;
        io.disconnect();
        const start = performance.now();
        const tick = (now: number) => {
          const t = Math.min(1, (now - start) / 1400);
          setShown(value * (1 - Math.pow(1 - t, 3)));
          if (t < 1) frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
      },
      { threshold: 0.6 },
    );
    io.observe(el);
    return () => {
      io.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [value, canAnimate]);
  const text = `${value.toFixed(decimals)}${suffix}`;
  return (
    <span ref={ref} className={cx(s.stat, light && s.statLight, big && s.statBig)}>
      <span className={s.statValue} aria-hidden="true">
        {shown.toFixed(decimals)}
        {suffix}
      </span>
      <span className="visually-hidden">{text}</span>
      <span className={s.statLabel}>{label}</span>
    </span>
  );
}

# 09 · Web UI specification

**Feel:** calm, light, quiet. A support tool people open when they are already frustrated, so it must feel faster than writing an email. One primary action per screen, plain words, no jargon ("intent", "conformal" never appear in employee screens), and nothing that moves unless it means something.

## 1. Stack
React 18 + TypeScript (strict) + Vite, React Router 6, TanStack Query 5 (server state, polling every 10 s on queues), no UI kit: small hand-written components with CSS Modules and CSS variables (keeps the bundle < 200 kB gzip). Charts are hand-written SVG components (see 5). Tests: Vitest + Testing Library. Lint: ESLint + Prettier. API base `/api`, proxied by Vite in dev to `http://localhost:8080`.

## 2. Design tokens (`src/styles/tokens.css`), v1.2 "warm glass"
The visual reference is `docs/design/mockups.pdf` (nine screens). Key tokens:
```css
:root {
  --bg: linear-gradient(160deg, #F7E9DF 0%, #F2DCCD 55%, #EED6CB 100%);   /* + 3 blurred orbs, one floating */
  --glass: rgba(255,251,248,.62); --glass-strong: rgba(255,251,248,.92); --glass-edge: rgba(255,255,255,.80);
  --glass-blur: blur(18px) saturate(150%);
  --ink: #2A1E18; --ink-2: #3E2D24; --ink-3: #5C463A; --ink-4: #735A4D;      /* --ink-faint is decorative only */
  --line: rgba(42,30,24,.09); --line-soft: rgba(42,30,24,.06); --line-strong: rgba(42,30,24,.14);
  --primary: linear-gradient(150deg, #B0532D, #93391F); --primary-text: #FFF6EF;  /* terracotta: main action */
  --accent: #A34A25; --cocoa: linear-gradient(150deg, #3A2A22, #1E1511);         /* dark button, selected chip */
  --ok: #3F7A55 / --ok-text #245238; --warn: #A3660B / #6E3F0A; --bad: #A8322A / #8C1D17 (+ *-weak tints);
  --viz-baseline: #9A8E80; --viz-comparison: #C27C0E; --viz-pilot: #3C3FB5;       /* charts use these only */
  --r-xl: 24px; --r-lg: 20px; --r-md: 14px; --r-sm: 11px;
  --font: "Inter"; --font-accent: "Instrument Serif" (italic, exactly two lines);
  --ease: cubic-bezier(.2,.7,.2,1);
}
```
Fonts are self-hosted (`@fontsource`, latin subset, `font-display: swap`). Glass cards have a header row on a 1 px `--line` divider; each screen has one dark contrast card. Fallbacks: no `backdrop-filter` or `prefers-reduced-transparency` → opaque `rgba(255,251,248,.94)` and no orbs; `prefers-reduced-motion` → no animation. Never blur scrolling list rows. Text contrast ≥ 4.5:1 on the real surface is enforced by `tokens.contrast.test.ts` (two specified tokens were darkened for it, D79); the serif limit by `styles.serif.test.ts`. Focus ring 2 px `--accent`, offset 2; targets ≥ 44 px; status never by colour alone. Motion: enter 300–450 ms rise, KPI tiles staggered 70 ms, dialog 280 ms, sheet 400 ms, drawer 450 ms, switch 240 ms, chart lines 1.2 s; only the one orb loops.

## 3. App shell
≥ 1200 px: 248 px glass **sidebar** with grouped nav (Employee: *Get help*, *My requests* · Resolve: *Queue*, *Approvals* · Pilot: *Dashboard*, *Ops*), shown per role; active item is a raised pill with `aria-current="page"`; count badges; a "Pilot week N of 12" card for admin/analyst; a dark **"How it works"** card (demo only) links to the guided tour (4.8; an icon tile on the rail, a round button in the phone header); the persona row at the bottom, marked with up-down chevrons, opens the demo **persona switcher** (a native select labelled "Viewing as", stored in `localStorage` with a memory fallback, sent as `X-Demo-User`). 768–1199 px: 76 px icon rail (labels hidden, names kept). < 768 px: floating glass header and a glass bottom tab bar. Top bar: breadcrumb, the "Demo · simulated data" chip (demo only), ticket search on the queue. The approve-from-notification page (`/approvals/act?token=…`) renders outside the shell.

## 4. Screens

### 4.1 Get help (employee, treatment arm): `/`
One column. Title "What's going on?" and a large textarea (min 4 rows, autofocus) with rotating placeholder examples ("VPN keeps dropping when I join calls…"). Below it, the **live panel**, updated 600 ms after typing stops once there are ≥ 8 characters (cancel in-flight requests). Sections appear top to bottom only when relevant:
1. **Repeat contact:** soft blue card "Is this about your open request ZH-10231 · 'VPN keeps disconnecting'?" [Add to that request] [No, it's new].
2. **Try this first:** guided fix card: title, numbered steps (collapsed after 3), optional self-service button (shows a 2-second simulated "Running…" state, then "Done"), then two buttons: **"That fixed it"** (calls self-resolved, shows a friendly done state) and "I still need help".
3. **Routing line** (AUTO/RULE): small grey line "Will go to **Network Operations** · VPN not connecting · Why?". "Why?" opens a popover: "We matched words like *anyconnect*, *connecting*", plus confidence as plain words (≥ 0.95 "very sure", ≥ 0.8 "fairly sure").
4. **One question** (ASK): card "Which is closest?" with 2–4 large radio rows using each intent's `question` text. Selecting one sets `confirmedIntent`. Nothing else is shown until answered.
5. **Person will check** (TRIAGE): "A person will route this, usually within an hour." No pretend precision.
6. **Details:** dynamic fields for the decided intent (select / text / date) with clear labels; required ones marked "required" in text, not only with an asterisk.
7. **Approval note** (privileged): "This needs approval from your manager, **Erik Lindqvist**. We'll send it with everything pre-checked; most approvals come back the same day."
8. Primary button **"Send request"** (disabled until valid). On success: a confirmation view with the ref, the team, and a short vertical timeline (Received → Routed to X → …), plus a link to *My requests*.

Empty and edge states: ml unavailable → the panel silently shows the plain category select (LEGACY behaviour) with no error shown to the employee. Errors from create → inline message plus retry, keeping the typed text.

### 4.2 Get help (employee, control arm): same route
Today's experience, for a fair A/B: category `<select>` (8 categories), description textarea, "Send request". In demo mode only, a footnote reads "You're in the pilot's comparison group." Nothing else.

### 4.3 My requests: `/requests`
List rows: ref, first line of text, status pill, team, relative time. Clicking opens a detail drawer: timeline of events written as sentences ("Routed to Network Operations automatically", "Rahul Nair asked: …", "Approved by Erik Lindqvist"), the reply box when status is `awaiting_employee`, and on `resolved` a confirm card: "Did this fix it?" [Yes, close it] with an optional 1–5 rating, or [No, reopen].

### 4.4 Agent queue: `/queue`
Two panes. **Left (360 px):** tabs *Team queue* · *Mine* · *Triage* (service-desk agents only); rows show priority dot, ref, title line, SLA chip (green > 50% time left, amber < 50%, red breached), age. **Right:** ticket detail:
- Header: ref, status pill, requester, created, SLA countdown.
- **"Why it's here"** box (subtle grey): decision type in words ("Routed automatically, 97% sure", "Employee chose: VPN not connecting", "Rerouted from Network Ops: wrong intent"), top terms, any **diagnostic correction** ("Changed to *New VPN access*: account has no VPN entitlement").
- **Diagnostics** card: key/value grid with findings highlighted (warn tint) and recommended actions.
- Fields the employee gave; conversation/timeline; composer.
- Actions bar (only `allowedActions`): **Claim** · Request info · Resolve · Re-route. The Re-route modal requires team (+ intent optional) and **one reason** from the taxonomy's reroute reasons (radio list) plus an optional note.
- Triage tab: shows the model's top-3 suggestions as one-click "Route to …" buttons.
- Optimistic-lock conflict (409): toast "This ticket changed. Reloaded." and refetch.

### 4.5 Approvals: `/approvals`
Cards, oldest first: requester (name, title), "wants **Engineering lab VPN** until 31 Dec", business reason, **pre-checks** list (✓ active employee, ✓ you are their manager, ✓ not already a member, ✓ profile allowed for role), age and escalation note. Buttons: **Approve** (primary) · Deny (reason required, inline textarea). After a decision the card collapses to a one-line receipt. Empty state: "Nothing waiting for you."

### 4.6 Pilot dashboard: `/dashboard`
Header: "Pilot · VPN access & Laptop performance", segmented control *Both · VPN · Laptop*, date of data, and the simulated-data notice.
- **KPI row (6 tiles, M1–M6):** label, treatment value (large), control value (small), delta with 95% CI ("−9.8 h, CI −11.2 to −8.4"), and target status as text plus colour ("On target" ok / "Not yet" warn). Never colour alone.
- **Resolution time by week:** line chart, three series: baseline (grey, weeks −6..−1), control and treatment (weeks 1..6), with a dashed target line at the category target.
- **Misrouting by week:** same layout.
- **How tickets were routed (treatment):** horizontal stacked bar of Auto / Asked employee / Human triage / Rule.
- **Model health:** small tiles for coverage, precision proxy, drift PSI (with "OK < 0.2"), model version.
- **Where tickets bounce:** hand-off matrix heatmap (from team × to team, counts) for control vs treatment side by side.

### 4.7 Ops: `/ops` (admin)
- **Kill switch:** large toggle with confirmation dialog ("All pilot routing returns to today's process immediately").
- **Mode per pilot category:** segmented control Legacy · Shadow · Assist · Auto, with a one-line description of each.
- **Thresholds:** table of intent, fitted threshold, override input (validation: ≥ fitted, ≤ 0.99), coverage effect hint.
- **Services:** ml-service status (UP/fallback), model version and evaluation summary.
- Every change shows "Saved · audited" and appears in the audit list below.

### 4.8 Guided tour: `/tour` (demo, reviewers)
A single scroll story that explains the system before a reviewer touches it, rendered outside the shell and loaded on demand. It needs no backend, so it opens instantly while the hosted services cold-start (the persona list it fetches also wakes them). Twelve sections, top to bottom: hero · the problem (one ticket hopping across four teams) · pilot choice · reading (typing, signal words, pipeline, scores, decision) · Auto / Ask / Triage carousel · diagnostics correcting the route (3D flip) · guided fix · human approval with pre-checks and separation of duties · guardrails · A/B results (count-up) · architecture (exploded 3D layers) · "Now try it" persona cards that set the persona and open that role's screen. Pinned scenes scrub with scroll progress (`--p`); other blocks reveal once with blur, rise and a 3D unfold. On phones the text flows and only the visual stays pinned. `prefers-reduced-motion` shows every scene finished, in normal flow. Labels come from `contracts/taxonomy.json`; scores in the reading scene are marked illustrative. A first-time visitor at `/` (no persona stored, tour not seen) opens on the tour; the top bar links back to it ("How it works"). This page is the one deliberate exception to "nothing moves unless it means something": it exists to show motion of the mechanism.

## 5. Charts (hand-written SVG)
Follow the repo's data-viz rules: direct labels at line ends instead of legends where possible, muted grid (1 px `--border`), no 3D, no gradients, tooltips on hover with exact values, series colours **baseline `#9a958c` · control `#c27c0e` · treatment `#2459d6`**, target lines dashed `--text-3`. Accessible: every chart has a `<title>`, a `<desc>`, and a visually hidden data table.

## 6. Acceptance checks (Vitest + Testing Library)
- Typing a clear VPN text shows the routing line and fields for `vpn_connectivity`; an ambiguous text shows the question; choosing an option reveals the fields.
- "That fixed it" creates a self-resolved request and shows the done state.
- Control persona sees the category select and no live panel.
- Re-route can't be submitted without a reason.
- Deny can't be submitted without a reason.
- Dashboard renders all six tiles from a fixture and exposes the data tables to screen readers.
- Persona switch changes the header sent on the next request.

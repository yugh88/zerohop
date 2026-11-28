# 09 · Web UI specification

**Feel:** calm, light, quiet. A support tool people open when they are already frustrated, so it must feel faster than writing an email. One primary action per screen, plain words, no jargon ("intent", "conformal" never appear in employee screens), and nothing that moves unless it means something.

## 1. Stack
React 18 + TypeScript (strict) + Vite, React Router 6, TanStack Query 5 (server state, polling every 10 s on queues), no UI kit: small hand-written components with CSS Modules and CSS variables (keeps the bundle < 200 kB gzip). Charts are hand-written SVG components (see 5). Tests: Vitest + Testing Library. Lint: ESLint + Prettier. API base `/api`, proxied by Vite in dev to `http://localhost:8080`.

## 2. Design tokens (`src/styles/tokens.css`)
```css
:root {
  --bg: #f7f7f5;        --surface: #ffffff;   --surface-2: #fbfbfa;
  --border: #e6e4df;    --border-strong: #d6d3cc;
  --text: #1d1c1a;      --text-2: #5f5b55;    --text-3: #8b867e;
  --accent: #2459d6;    --accent-weak: #eaf0fd;  --focus: #2459d6;
  --ok: #1d7a46;  --ok-weak: #e7f4ec;
  --warn: #9a5b00; --warn-weak: #fbf1e1;
  --bad: #b3261e;  --bad-weak: #fbeceb;
  --radius: 10px; --radius-sm: 6px;
  --shadow: 0 1px 2px rgba(20,18,15,.04), 0 1px 1px rgba(20,18,15,.03);
  --font: "Inter", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --mono: ui-monospace, "SF Mono", Menlo, monospace;
  --s1: 4px; --s2: 8px; --s3: 12px; --s4: 16px; --s5: 24px; --s6: 32px; --s7: 48px;
}
```
Type: 14 px base, 1.5 line height; headings 600 weight, sizes 20/16/14. Content max width 760 px for employee pages, full width for agent and dashboard pages. Status pills use the weak tints with the strong colour text. Motion: 120 ms ease-out for hover/expand only. Must pass WCAG 2.1 AA (contrast, focus rings, labels, keyboard only, `aria-live="polite"` on the live analysis area). Respect `prefers-reduced-motion`.

## 3. App shell
Top bar (56 px, white, bottom border): product mark "ZeroHop" (text only, no logos), role-based nav, and on the right the **persona switcher** (`demo` profile only): a dropdown of demo personas showing name · role · arm. It stores the chosen id in `localStorage` (wrapped in try/catch, falling back to memory) and sends it as the `X-Demo-User` header. A thin amber strip under the bar in demo mode: "Demo environment: simulated data".

Nav by role: Employee → *Get help*, *My requests* · Agent → *Queue* · Approver → *Approvals* (with pending count badge) · Admin/Analyst → *Pilot dashboard*, *Ops*.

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

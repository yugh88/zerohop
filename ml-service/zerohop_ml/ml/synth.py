"""Synthetic ticket history.

The real pilot trains on historical ticket descriptions + final resolving team
(the case says both exist). This generator stands in for them so the system can
be built, tested and demoed end to end. It is calibrated to the case table:
weekly volume per employee-selected category and the legacy misroute rate per
category (via the intent mix inside each category, see CATEGORY_INTENT_MIX).

It deliberately includes the things that make real tickets hard: terse/vague
texts, typos, chatty padding, cross-topic confusers ("VPN is slow" vs "laptop is
slow") and ~3% label noise on the historical resolving team.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from zerohop_ml.taxonomy import INTENTS, LEGACY_ROUTING

# Intent mix inside each employee-selected category. Chosen so that legacy routing
# (category -> one default team) reproduces the table's misroute %:
#   vpn 32, laptop 24, password 8, software 28, travel 18, finance access 35, email 12.
CATEGORY_INTENT_MIX: dict[str, dict[str, float]] = {
    "password_reset": {"password_reset": 0.90, "vpn_mfa": 0.02, "email_issue": 0.05, "laptop_slow": 0.03},
    "vpn_access": {"vpn_new_access": 0.59, "vpn_mfa": 0.06, "vpn_connectivity": 0.29, "password_reset": 0.03, "laptop_slow": 0.03},
    "laptop_performance": {"laptop_slow": 0.66, "laptop_disk": 0.10, "laptop_hardware": 0.17, "software_install": 0.04, "vpn_connectivity": 0.03},
    "software_installation": {"software_install": 0.72, "laptop_slow": 0.10, "finance_access": 0.08, "email_issue": 0.05, "vpn_new_access": 0.05},
    "travel_expense": {"travel_expense": 0.82, "finance_access": 0.12, "email_issue": 0.06},
    "finance_system_access": {"finance_access": 0.65, "travel_expense": 0.20, "software_install": 0.10, "password_reset": 0.05},
    "email_issue": {"email_issue": 0.88, "password_reset": 0.06, "laptop_slow": 0.06},
    # "Other / unclear": every intent, proportional to the concrete categories' volume
    "other_unclear": {
        "password_reset": 0.20, "vpn_new_access": 0.09, "vpn_connectivity": 0.05, "vpn_mfa": 0.02,
        "laptop_slow": 0.09, "laptop_hardware": 0.03, "laptop_disk": 0.02, "software_install": 0.12,
        "travel_expense": 0.18, "finance_access": 0.06, "email_issue": 0.14,
    },
}

WEEKLY_VOLUME: dict[str, int] = {
    "password_reset": 2200, "vpn_access": 1600, "laptop_performance": 1400, "software_installation": 1200,
    "travel_expense": 1800, "finance_system_access": 600, "email_issue": 1300, "other_unclear": 1900,
}

APPS = ["Teams", "Outlook", "Chrome", "Excel", "PowerPoint", "Zoom", "IntelliJ", "VS Code", "Jira", "Confluence", "SAP GUI", "Wireshark", "MATLAB", "Docker Desktop", "Python", "Visio", "Adobe Acrobat", "Slack", "Postman", "Git"]
SITES = ["Kista", "Gurgaon", "Bangalore", "Chennai", "Plano", "Ottawa", "Montreal", "Budapest", "Aachen", "Jorvas"]
FIN_SYS = ["SAP", "SAP FI", "Concur admin", "Coupa", "the GL reporting tool", "Hyperion", "the procurement portal", "Ariba"]
ERRORS = ["error 809", "error 691", "error 0x80070005", "TLS handshake failed", "authentication failed", "timeout", "certificate expired", "error 720", "connection reset", "gateway unreachable"]

CORE: dict[str, list[str]] = {
    "password_reset": [
        "I forgot my password and can't log in", "my account is locked after too many attempts",
        "password expired and I can't sign in to windows", "need a password reset please",
        "locked out of my account", "can't log in, it says my password is incorrect even though it's right",
        "reset my AD password", "my windows login doesn't accept my password anymore",
        "account locked out again this morning", "password expired while I was on leave",
        "I changed my password and now nothing accepts it", "sign in fails, account disabled message",
        "cannot unlock my laptop with my password", "forgot password for my corporate account",
    ],
    "vpn_new_access": [
        "I need VPN access to work from home", "please grant me access to the corporate VPN",
        "new joiner, need VPN account set up", "requesting access to the engineering lab VPN profile",
        "need remote access to the {site} lab network", "can you add me to the VPN group",
        "my manager asked me to get VPN access for the customer project", "I don't have VPN rights yet",
        "request VPN profile for contractor access", "need VPN access before my business trip next week",
        "VPN access request for new team member", "I was never given VPN, need it to reach internal tools",
        "need access to the partner VPN to reach the test environment", "please enable VPN for my account",
        "need to get VPN for my new laptop, never had it before",
    ],
    "vpn_connectivity": [
        "VPN won't connect", "VPN keeps disconnecting every few minutes", "VPN connects but I can't reach internal sites",
        "VPN client shows {error}", "VPN is extremely slow today", "cannot connect to VPN from home wifi",
        "VPN drops whenever I join a Teams call", "AnyConnect stuck on connecting", "VPN was working yesterday, now fails",
        "VPN connected but intranet pages time out", "can't reach {site} servers over VPN",
        "VPN fails from hotel wifi", "VPN disconnects when laptop wakes from sleep", "my VPN tunnel keeps resetting",
        "VPN says gateway unreachable",
    ],
    "vpn_mfa": [
        "my authenticator code is rejected when connecting to VPN", "VPN MFA push never arrives",
        "got a new phone and lost my MFA token for VPN", "VPN asks for MFA but my token is not registered",
        "the one-time code for VPN is always invalid", "need to re-register MFA for VPN after phone reset",
        "Authenticator app not showing VPN prompt",
    ],
    "laptop_slow": [
        "my laptop is very slow", "laptop freezes several times a day", "everything takes forever to open",
        "{app} keeps hanging and laptop becomes unresponsive", "laptop fan loud and machine is sluggish",
        "laptop extremely slow after the latest update", "computer lags when I have {app} and {app2} open",
        "boot takes 15 minutes", "laptop performance is terrible since last week", "apps not responding, need to force restart often",
        "high CPU usage all the time and laptop is slow", "mouse lags and windows freeze", "laptop slow when sharing screen in {app}",
        "machine crawls, 100% memory usage", "laptop hangs at login screen for a long time",
    ],
    "laptop_hardware": [
        "laptop battery drains in an hour", "battery not charging", "screen flickering", "keyboard keys not working",
        "laptop overheats and shuts down", "cracked screen", "trackpad not responding", "laptop won't power on",
        "charger is broken", "hinge broke on my laptop", "laptop makes clicking noise and shuts off", "USB-C ports not working",
        "display has dead pixels and lines", "battery is swollen", "laptop very hot to touch and turns off",
    ],
    "laptop_disk": [
        "disk full warning", "C drive is out of space", "laptop says low disk space", "no storage left, can't save files",
        "hard drive almost full and laptop slow", "can't install updates because disk is full", "need more disk space",
    ],
    "software_install": [
        "please install {app} on my laptop", "need {app} installed for my project", "request licence for {app}",
        "need admin rights to install {app}", "software centre doesn't have {app}", "can you install {app} and {app2}",
        "need the latest version of {app}", "{app} installation fails with permission error", "require {app} for training next week",
        "install request: {app}", "please upgrade {app} to the new version",
    ],
    "travel_expense": [
        "question about my travel expense claim", "expense report rejected, don't understand why", "how do I claim hotel costs",
        "per diem rates for {site} trip", "when will my expense reimbursement be paid", "can I expense a taxi to the airport",
        "my travel claim is stuck in approval", "how to submit receipts in Concur", "expense policy for client dinners",
        "reimbursement amount is wrong", "need to correct my expense claim", "is visa fee reimbursable", "travel advance request question",
    ],
    "finance_access": [
        "need access to {fin}", "request role in {fin} for month-end close", "my {fin} access was removed",
        "please grant approver role in {fin}", "can't log in to {fin}, need access", "new controller needs {fin} authorisation",
        "request read access to {fin} reports", "need {fin} posting rights", "access request for {fin} cost centre reporting",
    ],
    "email_issue": [
        "Outlook not syncing", "can't send emails", "mailbox full", "Outlook keeps crashing", "calendar invites not showing",
        "emails stuck in outbox", "shared mailbox not visible", "Outlook asks for password repeatedly", "not receiving external emails",
        "Outlook search not working", "distribution list access", "email signature not saving", "Outlook very slow to load emails",
    ],
}

OPENERS = ["", "", "", "Hi, ", "Hello team, ", "Hi support, ", "Urgent: ", "Good morning. ", "Hey, ", "Please help: ", "Since this morning ", "FYI "]
CONTEXT = ["", "", "", " I'm working from home today.", " I'm at the {site} office.", " This is blocking my work.", " Customer demo in 2 hours.",
           " Started after the weekend.", " Colleagues don't have this problem.", " Tried restarting already.", " Happening for 3 days now.",
           " I'm travelling this week.", " My manager is in copy."]
CLOSERS = ["", "", "", " Thanks", " Thanks in advance.", " Regards", " Please fix asap.", " thx", " Appreciate the help."]

# Genuinely ambiguous texts: the SAME words are filed for several intents, so no model can
# be certain. These are what the abstention / disambiguation logic exists for.
AMBIGUOUS: list[tuple[str, tuple[str, ...]]] = [
    ("vpn problem", ("vpn_new_access", "vpn_connectivity", "vpn_mfa")),
    ("vpn issue", ("vpn_new_access", "vpn_connectivity", "vpn_mfa")),
    ("vpn not working", ("vpn_connectivity", "vpn_mfa", "vpn_new_access")),
    ("help with vpn please", ("vpn_new_access", "vpn_connectivity")),
    ("laptop issue", ("laptop_slow", "laptop_hardware", "laptop_disk")),
    ("laptop problem", ("laptop_slow", "laptop_hardware")),
    ("computer not working properly", ("laptop_slow", "laptop_hardware", "software_install")),
    ("need access", ("vpn_new_access", "finance_access")),
    ("access issue", ("password_reset", "finance_access", "vpn_new_access")),
    ("can't log in", ("password_reset", "vpn_mfa", "email_issue")),
    ("login problem", ("password_reset", "vpn_mfa")),
    ("outlook is slow", ("email_issue", "laptop_slow")),
    ("teams calls keep dropping", ("vpn_connectivity", "laptop_slow")),
    ("everything is slow when I work from home", ("vpn_connectivity", "laptop_slow")),
    ("laptop slow when vpn is on", ("vpn_connectivity", "laptop_slow")),
    ("laptop gets hot and slow", ("laptop_hardware", "laptop_slow")),
    ("laptop slow and storage almost full", ("laptop_disk", "laptop_slow")),
    ("can't reach internal tools from home", ("vpn_connectivity", "vpn_new_access")),
    ("need vpn to access SAP from home", ("vpn_new_access", "finance_access")),
    ("expense approval stuck in the system", ("travel_expense", "finance_access")),
    ("need admin access on my laptop", ("software_install", "laptop_slow")),
    ("new phone, can't log in to vpn", ("vpn_mfa", "password_reset")),
    ("need software", ("software_install",)),
    ("expense question", ("travel_expense",)),
    ("mail problem", ("email_issue",)),
    ("password not working anywhere", ("password_reset",)),
]
AMBIG_FOR: dict[str, list[str]] = {}
for _txt, _ints in AMBIGUOUS:
    for _i in _ints:
        AMBIG_FOR.setdefault(_i, []).append(_txt)


def _typo(s: str, rng: random.Random, rate: float) -> str:
    out = []
    for ch in s:
        r = rng.random()
        if ch.isalpha() and r < rate:
            op = rng.randrange(3)
            if op == 0:
                continue  # drop
            if op == 1:
                out.append(ch + ch)  # double
                continue
            out.append(rng.choice("qwertyuiopasdfghjklzxcvbnm"))  # substitute
            continue
        out.append(ch)
    return "".join(out)


def make_text(intent: str, rng: random.Random, vague_rate: float = 0.14) -> str:
    if rng.random() < vague_rate:
        text = rng.choice(AMBIG_FOR[intent]) + rng.choice(CLOSERS)
    else:
        a1, a2 = rng.sample(APPS, 2)
        core = rng.choice(CORE[intent]).format(app=a1, app2=a2, site=rng.choice(SITES), error=rng.choice(ERRORS), fin=rng.choice(FIN_SYS))
        if rng.random() < 0.15:  # terse: first few words only
            core = " ".join(core.split()[: rng.randint(2, 4)])
        text = rng.choice(OPENERS) + core + "." + rng.choice(CONTEXT).format(site=rng.choice(SITES)) + rng.choice(CLOSERS)
        if rng.random() < 0.08:  # a second, secondary topic mentioned in passing
            other = rng.choice([k for k in CORE if k != intent])
            text += " Also " + rng.choice(AMBIG_FOR[other]) + " sometimes."
    if rng.random() < 0.35:
        text = text.lower()
    if rng.random() < 0.30:
        text = _typo(text, rng, 0.02)
    return text.strip()


@dataclass
class SynthTicket:
    text: str
    selected_category: str
    intent: str  # ground truth
    resolving_team: str  # historical label (has ~3% noise)


def generate(n: int, seed: int = 7, label_noise: float = 0.03, vague_rate: float = 0.14) -> list[SynthTicket]:
    rng = random.Random(seed)
    cats = list(WEEKLY_VOLUME)
    weights = [WEEKLY_VOLUME[c] for c in cats]
    teams = sorted({i.team for i in INTENTS.values()})
    out: list[SynthTicket] = []
    for _ in range(n):
        cat = rng.choices(cats, weights)[0]
        mix = CATEGORY_INTENT_MIX[cat]
        intent = rng.choices(list(mix), list(mix.values()))[0]
        team = INTENTS[intent].team
        if rng.random() < label_noise:
            team = rng.choice(teams)
        out.append(SynthTicket(make_text(intent, rng, vague_rate), cat, intent, team))
    return out


def legacy_misroute_rate(tickets: list[SynthTicket]) -> dict[str, float]:
    """Sanity check: legacy routing misroute % per selected category (should match the case table)."""
    tot: dict[str, int] = {}
    bad: dict[str, int] = {}
    for t in tickets:
        tot[t.selected_category] = tot.get(t.selected_category, 0) + 1
        if LEGACY_ROUTING[t.selected_category] != INTENTS[t.intent].team:
            bad[t.selected_category] = bad.get(t.selected_category, 0) + 1
    return {c: bad.get(c, 0) / tot[c] for c in tot}

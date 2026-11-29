"""Generate contracts/demo-seed.json: a people directory + 12 weeks of ticket history for the demo.

    python -m zerohop_ml.seed_export
    python -m zerohop_ml.seed_export --sample 1.0 --employees 20000 --out /tmp/seed-full.json   # full case volume (scale test)

Weeks -6..-1: baseline (legacy routing on the employee-selected category).
Weeks  1..6 : pilot A/B, randomised by employee: control = legacy, treatment = ZeroHop.

Routing outcomes are NOT invented: control tickets are misrouted exactly when the legacy
category->team map disagrees with the true intent's team; treatment tickets are routed by
the real trained classifier + decision policy, so its mistakes show up as re-routes.
Durations come from a stochastic model whose means are the analysis' mid-point assumptions
(analysis/pilot_selection.py) - the dashboard labels this data as simulated.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from zerohop_ml.ml.synth import CATEGORY_INTENT_MIX, WEEKLY_VOLUME, make_text
from zerohop_ml.ml.train import load_or_train
from zerohop_ml.taxonomy import INTENTS, LEGACY_ROUTING, PILOT_CATEGORIES

OUT = Path(__file__).resolve().parents[2] / "contracts" / "demo-seed.json"
NOW = datetime(2026, 11, 28, 9, 0, tzinfo=UTC)
PILOT_START = NOW - timedelta(weeks=6)
SAMPLE = {"pilot": 0.06, "other": 0.012}  # sampling of the weekly volume to keep the seed small

# Hours a correctly-routed ticket needs (legacy process), per intent. Tuned so that control
# category means land on the case table (VPN 20 h, laptop 22 h) once hand-off penalties are added.
CLEAN_H = {"vpn_new_access": 19.5, "vpn_connectivity": 14.5, "vpn_mfa": 8.0, "laptop_slow": 19.0, "laptop_hardware": 35.0,
           "laptop_disk": 9.0, "password_reset": 4.5, "software_install": 15.5, "travel_expense": 14.0, "finance_access": 27.0, "email_issue": 9.0}
PENALTY_H = 10.0  # extra time per hand-off
ZERO_TOUCH = {"vpn_connectivity": 0.35, "vpn_mfa": 0.30, "laptop_slow": 0.33, "laptop_disk": 0.55}
INFO_GAIN = 0.175  # structured intake + attached diagnostics
APPROVAL_SHARE, APPROVAL_CUT = 0.45, 0.55
REPEAT_CONTROL = {"vpn_access": 0.18, "laptop_performance": 0.21}

FIRST = ["Aarav", "Ananya", "Erik", "Sofia", "Lars", "Priya", "Rahul", "Maja", "Johan", "Neha", "Oskar", "Isha", "Karin", "Vikram", "Elin",
         "Arjun", "Sara", "Nils", "Meera", "Anders", "Kavya", "Emma", "Rohan", "Ingrid", "Tanvi", "Gustav", "Diya", "Hugo", "Aditi", "Linnea"]
LAST = ["Sharma", "Lindqvist", "Patel", "Andersson", "Iyer", "Berg", "Nair", "Johansson", "Gupta", "Nilsson", "Rao", "Karlsson",
        "Menon", "Svensson", "Reddy", "Eriksson", "Kapoor", "Larsson", "Bose", "Olsson"]
SITES = ["Kista", "Gurgaon", "Bangalore", "Chennai", "Plano", "Ottawa", "Budapest", "Aachen"]


def _lognorm(rng: random.Random, mean: float, cv: float = 0.8) -> float:
    s2 = math.log(1 + cv * cv)
    return max(0.15, rng.lognormvariate(math.log(mean) - s2 / 2, math.sqrt(s2)))


def people(rng: random.Random, n_employees: int = 2400) -> list[dict]:
    out = []
    # named demo personas first (stable ids used by the UI persona switcher)
    out += [
        # persona ids chosen so the A/B hash puts Ananya in treatment and Lars in control (both arms demoable)
        {"id": "u-emp-6", "name": "Ananya Iyer", "roles": ["employee"], "team": None, "managerId": "u-mgr-1", "site": "Gurgaon", "title": "RAN Software Engineer"},
        {"id": "u-emp-7", "name": "Priya Menon", "roles": ["employee"], "team": None, "managerId": "u-mgr-1", "site": "Bangalore", "title": "Packet Core Engineer"},
        {"id": "u-emp-1", "name": "Lars Johansson", "roles": ["employee"], "team": None, "managerId": "u-mgr-1", "site": "Kista", "title": "Cloud RAN Engineer"},
        {"id": "u-mgr-1", "name": "Erik Lindqvist", "roles": ["employee", "approver"], "team": None, "managerId": "u-dir-1", "site": "Kista", "title": "Engineering Manager",
         "delegateId": "u-m-0"},
        {"id": "u-dir-1", "name": "Karin Berg", "roles": ["employee", "approver"], "team": None, "managerId": None, "site": "Kista", "title": "Director"},
        {"id": "u-agent-net", "name": "Rahul Nair", "roles": ["agent"], "team": "network_ops", "managerId": None, "site": "Bangalore", "title": "Network Engineer"},
        {"id": "u-agent-iam", "name": "Sofia Andersson", "roles": ["agent"], "team": "iam_access", "managerId": None, "site": "Budapest", "title": "IAM Analyst"},
        {"id": "u-agent-euc", "name": "Vikram Rao", "roles": ["agent"], "team": "euc_support", "managerId": None, "site": "Chennai", "title": "EUC Specialist"},
        {"id": "u-agent-hw", "name": "Maja Nilsson", "roles": ["agent"], "team": "hardware_services", "managerId": None, "site": "Kista", "title": "Hardware Technician"},
        {"id": "u-agent-sd", "name": "Neha Gupta", "roles": ["agent"], "team": "service_desk", "managerId": None, "site": "Gurgaon", "title": "Service Desk Triage"},
        {"id": "u-admin-1", "name": "Yugh Juneja", "roles": ["admin", "analyst"], "team": None, "managerId": None, "site": "Gurgaon", "title": "Pilot Lead"},
    ]
    for team in ["network_ops", "iam_access", "euc_support", "hardware_services", "service_desk", "software_packaging", "finance_te", "finance_systems", "messaging"]:
        for k in range(3):
            out.append({"id": f"u-ag-{team}-{k}", "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "roles": ["agent"], "team": team,
                        "managerId": None, "site": rng.choice(SITES), "title": "Support Engineer"})
    managers = [f"u-m-{k}" for k in range(max(12, n_employees // 200))]
    for m in managers:
        out.append({"id": m, "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "roles": ["employee", "approver"], "team": None,
                    "managerId": "u-dir-1", "site": rng.choice(SITES), "title": "Manager"})
    # 2,400 sampled employees by default: with only 240 the seed produced ~17% chance "repeat" contacts
    for k in range(n_employees):
        out.append({"id": f"u-e-{k}", "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "roles": ["employee"], "team": None,
                    "managerId": "u-mgr-1" if k < 12 else rng.choice(managers), "site": rng.choice(SITES), "title": "Engineer"})
    for p in out:
        p["email"] = p["name"].lower().replace(" ", ".") + "@example.com"
    return out


def arm_for(employee_id: str, salt: str = "zerohop-pilot-1", share: float = 0.5) -> str:
    h = int(hashlib.sha256(f"{salt}:{employee_id}".encode()).hexdigest()[:8], 16)
    return "treatment" if (h % 10000) < share * 10000 else "control"


def decide(model, text: str) -> tuple[str, str, float, list]:
    """Mirror of the Java DecisionPolicy (docs/08 section 4) for seeding: returns (decision, intent, confidence, top)."""
    p = model.predict(text, explain=False)
    if p.above_threshold:
        return "auto", p.intent, p.confidence, p.top
    options = ask_options(p)
    if len(options) >= 2:
        return "ask", p.intent, p.confidence, [(o, dict(p.top).get(o, 0.0)) for o in options]
    if len(options) == 1 and p.confidence >= 0.9:
        return "auto", p.intent, p.confidence, p.top
    return "triage", p.intent, p.confidence, p.top


def ask_options(p) -> list[str]:
    """Mirror of DecisionPolicy.askOptions: plausible intents (p >= 0.05, top 3) plus pilot siblings of the top intent; max 4."""
    opts = [i for i, v in p.top if v >= 0.05][:3]
    top = INTENTS[p.intent]
    if top.pilot:
        opts += [k for k, i in INTENTS.items() if i.category == top.category and k not in opts]
    return opts[:4]
    return "triage", p.intent, p.confidence, p.top


def main(seed: int = 2026, sample: dict | None = None, n_employees: int = 2400, out: Path = OUT) -> None:
    sample = sample or SAMPLE
    rng = random.Random(seed)
    model = load_or_train()
    ppl = people(rng, n_employees)
    employees = [p for p in ppl if p["id"].startswith("u-e-")]
    by_id = {p["id"]: p for p in ppl}
    agents_by_team: dict[str, list[str]] = {}
    for p in ppl:
        if "agent" in p["roles"]:
            agents_by_team.setdefault(p["team"], []).append(p["id"])
    tickets = []
    tid = 0
    for week in range(-6, 6):
        week_start = PILOT_START + timedelta(weeks=week)
        for cat, vol in WEEKLY_VOLUME.items():
            n = round(vol * (sample["pilot"] if cat in PILOT_CATEGORIES else sample["other"]))
            for _ in range(n):
                mix = CATEGORY_INTENT_MIX[cat]
                intent = rng.choices(list(mix), list(mix.values()))[0]
                emp = rng.choice(employees)
                arm = "control" if week < 0 else arm_for(emp["id"])
                created = week_start + timedelta(hours=rng.uniform(0, 24 * 5)) if week_start + timedelta(days=5) < NOW else week_start + timedelta(hours=rng.uniform(0, max(1, (NOW - week_start).total_seconds() / 3600 - 2)))
                if created > NOW - timedelta(hours=1):
                    continue
                tid += 1
                tickets.append(simulate(rng, model, tid, emp, by_id, agents_by_team, cat, intent, arm, created, week >= 0))
    tickets += open_queue(rng, model, tid, employees, agents_by_team)
    out.write_text(json.dumps({"generatedAt": NOW.isoformat(), "pilotStart": PILOT_START.isoformat(), "simulated": True,
                               "note": "Simulated demo data - see ml-service/zerohop_ml/seed_export.py", "people": ppl, "tickets": tickets}, separators=(",", ":")))
    summarise(tickets, out)


def simulate(rng, model, tid, emp, by_id, agents_by_team, cat, intent, arm, created, in_pilot_period) -> dict:
    text = make_text(intent, rng)
    true_team = INTENTS[intent].team
    events = [{"at": created, "actor": emp["id"], "type": "created", "data": {"selectedCategory": cat}}]
    t = created
    reroutes = 0
    decision = "legacy"
    pred = {}
    pilot_scope = False
    treat = arm == "treatment" and in_pilot_period
    self_resolved = False
    approval = None
    if treat:
        d, p_int, conf, top = decide(model, text)
        pred = {"intent": p_int, "confidence": round(conf, 4), "top": [[i, round(v, 4)] for i, v in top]}
        pilot_scope = INTENTS[p_int].pilot or INTENTS[intent].pilot and d != "auto"
        if not (INTENTS[p_int].pilot or (cat in PILOT_CATEGORIES)):
            treat = False  # out of pilot scope -> legacy handling even in the treatment arm
    if treat:
        decision = d
        if d == "auto":
            routed_team, routed_intent = INTENTS[p_int].team, p_int
        elif d == "ask":
            # employee picks from the top options; right if the true intent is offered
            offered = [i for i, _ in top[:3]]
            routed_intent = intent if intent in offered else p_int
            routed_team = INTENTS[routed_intent].team
            decision = "disambiguated"
        else:
            t += timedelta(hours=_lognorm(rng, 1.5, 0.6))  # human triage touch
            routed_intent, routed_team = intent, true_team
            events.append({"at": t, "actor": rng.choice(agents_by_team["service_desk"]), "type": "triaged", "data": {"intent": intent}})
        events.append({"at": t, "actor": "system", "type": "routed", "data": {"team": routed_team, "intent": routed_intent, "decision": decision}})
        z = ZERO_TOUCH.get(routed_intent, 0.0) if routed_intent == intent else 0.0
        if rng.random() < z:
            self_resolved = True
            t += timedelta(hours=_lognorm(rng, 0.6, 0.5))
        else:
            if routed_team != true_team:
                reroutes += 1
                t += timedelta(hours=_lognorm(rng, PENALTY_H))
                events.append({"at": t, "actor": rng.choice(agents_by_team[routed_team]), "type": "rerouted",
                               "data": {"fromTeam": routed_team, "toTeam": true_team, "reason": "wrong_intent"}})
            work = CLEAN_H[intent] * (1 - INFO_GAIN)
            if INTENTS[intent].privileged:
                work -= CLEAN_H[intent] * APPROVAL_SHARE * APPROVAL_CUT
            t += timedelta(hours=_lognorm(rng, max(work, 0.5)))
    else:
        routed_team = LEGACY_ROUTING[cat]
        events.append({"at": t, "actor": "system", "type": "routed", "data": {"team": routed_team, "decision": "legacy"}})
        if routed_team != true_team:
            reroutes += 1
            t += timedelta(hours=_lognorm(rng, PENALTY_H))
            events.append({"at": t, "actor": rng.choice(agents_by_team[routed_team]), "type": "rerouted",
                           "data": {"fromTeam": routed_team, "toTeam": true_team, "reason": "wrong_intent"}})
        if cat == "other_unclear" and rng.random() < 0.54:
            reroutes = 0  # service desk resolves these itself (case: 46% misrouted)
        t += timedelta(hours=_lognorm(rng, CLEAN_H[intent]))
    if INTENTS[intent].privileged and not self_resolved:
        mgr = emp["managerId"]
        req_at = created + (t - created) * 0.25
        dec_at = created + (t - created) * (0.55 if treat else 0.8)
        approval = {"approverId": mgr, "requestedAt": req_at, "decidedAt": dec_at, "status": "approved" if rng.random() < 0.94 else "denied"}
    resolved = t
    repeat_p = REPEAT_CONTROL.get(cat, 0.12) * (0.45 if treat else 1.0)
    reopen = 1 if (not self_resolved and rng.random() < repeat_p) else 0
    status = "self_resolved" if self_resolved else "closed"
    if resolved > NOW:  # still open
        status = "in_progress" if reroutes == 0 else "queued"
        resolved = None
    closed = resolved + timedelta(hours=rng.uniform(1, 30)) if resolved and not self_resolved else resolved
    if closed and closed > NOW:
        status, closed = "resolved", None
    csat = None
    if resolved and rng.random() < 0.35:
        base = 4.2 if treat else 3.4
        csat = max(1, min(5, round(rng.gauss(base - 0.4 * reroutes - 0.5 * reopen, 0.8))))
    if resolved:
        events.append({"at": resolved, "actor": emp["id"] if self_resolved else rng.choice(agents_by_team[true_team]),
                       "type": "self_resolved" if self_resolved else "resolved", "data": {}})
    if reopen and resolved:
        events.append({"at": resolved + timedelta(hours=2), "actor": emp["id"], "type": "reopened", "data": {}})
    iso = lambda d: d.isoformat() if d else None
    return {
        "id": tid, "requesterId": emp["id"], "text": text, "selectedCategory": cat, "intent": intent, "category": INTENTS[intent].category,
        "team": true_team, "status": status, "arm": arm, "pilot": INTENTS[intent].category in PILOT_CATEGORIES or pilot_scope,
        "privileged": INTENTS[intent].privileged, "routingDecision": decision, "prediction": pred,
        "createdAt": iso(created), "resolvedAt": iso(resolved), "closedAt": iso(closed),
        "rerouteCount": reroutes, "reopenCount": reopen, "csat": csat, "outcome": "self_resolved" if self_resolved else ("resolved" if resolved else None),
        "approval": {k: (iso(v) if isinstance(v, datetime) else v) for k, v in approval.items()} if approval else None,
        "events": [{**e, "at": iso(e["at"])} for e in sorted(events, key=lambda e: e["at"])],
    }


def open_queue(rng, model, start_id, employees, agents_by_team, n=60) -> list[dict]:
    """Currently-open treatment tickets so agent queues, triage and the approver inbox have live work."""
    out = []
    pool = [e for e in employees if arm_for(e["id"]) == "treatment"]
    mine = [e for e in pool if e["managerId"] == "u-mgr-1"]
    for k in range(n):
        cat = rng.choices(["vpn_access", "laptop_performance", "other_unclear"], [0.45, 0.40, 0.15])[0]
        mix = CATEGORY_INTENT_MIX[cat]
        intent = rng.choices(list(mix), list(mix.values()))[0]
        if not INTENTS[intent].pilot:
            continue
        emp = rng.choice(mine) if (INTENTS[intent].privileged and rng.random() < 0.6) else rng.choice(pool)
        text = make_text(intent, rng)
        created = NOW - timedelta(hours=rng.uniform(0.2, 40))
        d, p_int, conf, top = decide(model, text)
        if k % 7 == 0:  # some genuinely unclear contacts for the Service Desk triage queue
            text = rng.choice(["need help asap", "it's not working again, please call me", "problem since this morning", "help pls, can't work"])
            p = model.predict(text, explain=False)
            d, p_int, conf, top = "triage", p.intent, p.confidence, p.top
        routed = p_int if d == "auto" else intent
        team = "service_desk" if d == "triage" else INTENTS[routed].team
        if d == "triage":
            status = "triage"
        elif INTENTS[routed].privileged:
            status = "awaiting_approval"
        else:
            status = rng.choice(["queued", "queued", "in_progress", "awaiting_employee"])
        decision = {"auto": "auto", "ask": "disambiguated", "triage": "triage"}[d]
        events = [{"at": created.isoformat(), "actor": emp["id"], "type": "created", "data": {"selectedCategory": cat}},
                  {"at": created.isoformat(), "actor": "system", "type": "routed", "data": {"team": team, "intent": routed, "decision": decision}}]
        approval = None
        if status == "awaiting_approval":
            approval = {"approverId": emp["managerId"], "requestedAt": created.isoformat(), "decidedAt": None, "status": "pending"}
            events.append({"at": created.isoformat(), "actor": "system", "type": "approval_requested", "data": {"approverId": emp["managerId"]}})
        out.append({
            "id": start_id + k + 1, "requesterId": emp["id"], "text": text, "selectedCategory": cat, "intent": routed if d != "triage" else None,
            "category": INTENTS[intent].category, "team": team, "status": status, "arm": "treatment", "pilot": True,
            "privileged": INTENTS[routed].privileged, "routingDecision": decision,
            "prediction": {"intent": p_int, "confidence": round(conf, 4), "top": [[i, round(v, 4)] for i, v in top]},
            "createdAt": created.isoformat(), "resolvedAt": None, "closedAt": None, "rerouteCount": 0, "reopenCount": 0, "csat": None,
            "outcome": None, "approval": approval, "events": events,
        })
    return out


def summarise(tickets: list[dict], out: Path = OUT) -> None:
    from collections import defaultdict
    agg = defaultdict(lambda: [0, 0.0, 0, 0])
    for t in tickets:
        if not t["resolvedAt"] or t["selectedCategory"] not in PILOT_CATEGORIES:
            continue
        period = "baseline" if t["createdAt"] < PILOT_START.isoformat() else t["arm"]
        k = (t["selectedCategory"], period)
        h = (datetime.fromisoformat(t["resolvedAt"]) - datetime.fromisoformat(t["createdAt"])).total_seconds() / 3600
        a = agg[k]
        a[0] += 1
        a[1] += h
        a[2] += t["rerouteCount"] > 0
        a[3] += t["reopenCount"] > 0
    print(f"{len(tickets)} tickets -> {out}")
    for k in sorted(agg):
        n, h, r, o = agg[k]
        print(f"{k[0]:20s} {k[1]:10s} n={n:4d} mean_h={h / n:5.1f} misroute={r / n:5.1%} repeat={o / n:5.1%}")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample", type=float, default=None, help="fraction of the weekly volume for every category (1.0 = full case volume)")
    ap.add_argument("--employees", type=int, default=2400)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    main(sample={"pilot": args.sample, "other": args.sample} if args.sample else None, n_employees=args.employees, out=args.out)

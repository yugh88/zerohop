"""Company-wide rollout against the stated 18 h baseline (Monte Carlo).

Run:  python -m analysis.plan_18h      (writes analysis/results/plan_18h.json)

Mirrors the Rollout sheet of ZeroHop_CaseStudy1_Calculations.xlsx:
- the table's volume-weighted mean is 17.05 h; the 0.95 h gap to the stated 18 h
  is added to every projection and never reduced (conservative);
- treated categories use v1 (core design) or v1.1 (+ size-aware queue order and
  approvals v2) resolution times from analysis.pilot_selection;
- tickets of a treated type hidden in "Other / unclear" are caught at
  `other_capture_rate`, in proportion to concrete-category volume.

Every input is a uniform range from pilot_selection.ASSUMPTIONS / ENHANCED. Inputs that
only the floor and the pilot KPIs need (FLOOR_AND_KPI) are drawn from a second random
stream, so adding them leaves every earlier result bit-for-bit unchanged.

Also computed, from the same draws:
- plan D (plan C with "Other / unclear" in wave 2), see PLANS;
- the floor: the company mean if nothing is misrouted and nobody waits (no queue,
  approval or misroute waiting), leaving hands-on work, self-fix time, the human
  approval decision and the 0.95 h gap. No routing or workflow change can beat it;
- the company-wide misroute rate after each wave;
- per-draw pilot KPIs: tickets open > 48 h, time to first useful response, share
  fixed with no agent.
"""

from __future__ import annotations

import json
import math

import numpy as np

from analysis.data import BY_KEY, CATEGORIES, STATED_BASELINE_H, TARGET_RESOLUTION_H
from analysis.pilot_selection import (
    ASSUMPTIONS,
    ENHANCED,
    RESULTS,
    new_resolution,
    new_resolution_enhanced,
)

RUNS = 20000
SEED = 20261130
TOTAL_VOLUME = sum(c.weekly_volume for c in CATEGORIES)
TABLE_MEAN_H = sum(c.ticket_hours for c in CATEGORIES) / TOTAL_VOLUME
GAP_H = STATED_BASELINE_H - TABLE_MEAN_H  # 0.95 h, never reduced

PILOT = ["vpn_access", "laptop_performance"]
PLANS: dict[str, list[list[str]]] = {
    "A": [PILOT, ["software_installation", "travel_expense", "finance_system_access"], ["password_reset", "email_issue", "other_unclear"]],
    "B": [PILOT, ["software_installation", "travel_expense", "finance_system_access", "password_reset"], ["email_issue", "other_unclear"]],
    "C": [PILOT, ["software_installation", "travel_expense", "finance_system_access", "password_reset", "email_issue"], ["other_unclear"]],
    "C2": [PILOT, ["software_installation", "travel_expense", "password_reset", "email_issue"], ["finance_system_access", "other_unclear"]],
    # Plan D: plan C with "Other / unclear" moved into wave 2. Routing reads intent from the text, not the
    # picked category, so once every concrete intent is live (end of wave 2) the Other tickets that carry
    # one of those intents are routed by intent like any other ticket; the residual Other tickets (no
    # recognisable intent) go to Service Desk triage with top-3 suggestions, complete fields and
    # diagnostics, which is what the other_unclear treatment models. Wave 3 then adds nothing new.
    "D": [PILOT, ["software_installation", "travel_expense", "finance_system_access", "password_reset", "email_issue", "other_unclear"], []],
}
PLAN_LABELS = {
    "A": "Software, Travel, Finance access in wave 2",
    "B": "as A, plus password self-service in wave 2",
    "C": "all concrete categories by wave 2 (recommended)",
    "C2": "plan C, but Finance access slips to wave 3",
    "D": "plan C with Other / unclear in wave 2",
}
FLOOR_SEED = SEED + 1
FLOOR_AND_KPI = {
    "approval_decision_h": (0.1, 0.5),  # the approver reading a pre-checked request and deciding (hands-on, not waiting)
    "resolution_cv": (0.8, 1.5),  # coefficient of variation of resolution time per category (A/B sizing assumes 1.0)
}
OPEN_LIMIT_H = 48.0


def company_mean(treated: set[str], a: dict[str, float], v11: bool) -> float:
    """Company mean resolution (h) incl. the unexplained gap, for one draw of assumptions."""
    other = BY_KEY["other_unclear"]
    concrete_vol = TOTAL_VOLUME - other.weekly_volume
    other_vol = float(other.weekly_volume)
    hours = 0.0

    def res(key: str) -> float:
        return new_resolution_enhanced(key, a) if v11 else new_resolution(key, a)[0]

    for c in CATEGORIES:
        if c.key == "other_unclear":
            continue
        if c.key in treated:
            hidden = other.weekly_volume * c.weekly_volume / concrete_vol * a["other_capture_rate"]
            other_vol -= hidden
            hours += (c.weekly_volume + hidden) * res(c.key)
        else:
            hours += c.ticket_hours
    hours += other_vol * (res("other_unclear") if "other_unclear" in treated else other.avg_resolution_h)
    return hours / TOTAL_VOLUME + GAP_H


def floor_resolution(key: str, a: dict[str, float], b: dict[str, float]) -> float:
    """Resolution time with zero misroutes and zero waiting: the model with every waiting lever at 100%."""
    c = BY_KEY[key]
    clean = max(c.avg_resolution_h - c.misroute_pct / 100 * a["handoff_penalty_h"], 0.5)
    p = a.get(f"p_{key}", 0.0)
    z = min(a.get(f"z_{key}", 0.0), 1 - p)
    worked = clean * (1 - a["info_completeness_gain"])
    worked_priv = max(worked - clean * a["approval_wait_share"], 0.5)  # all approval waiting removed
    zero_touch = z * a["zero_touch_h"]
    handled = (1 - p - z) * worked + p * worked_priv
    return zero_touch + handled * (1 - a["queue_wait_share"]) + p * b["approval_decision_h"]  # no queue wait


def company_floor(a: dict[str, float], b: dict[str, float]) -> float:
    other = BY_KEY["other_unclear"]
    concrete_vol = TOTAL_VOLUME - other.weekly_volume
    other_vol = float(other.weekly_volume)
    hours = 0.0
    for c in CATEGORIES:
        if c.key == "other_unclear":
            continue
        hidden = other.weekly_volume * c.weekly_volume / concrete_vol * a["other_capture_rate"]
        other_vol -= hidden
        hours += (c.weekly_volume + hidden) * floor_resolution(c.key, a, b)
    hours += other_vol * floor_resolution("other_unclear", a, b)
    return hours / TOTAL_VOLUME + GAP_H


def company_misroute(treated: set[str], a: dict[str, float]) -> float:
    """Company-wide share of tickets sent to the wrong team (same treatment model as company_mean)."""
    other = BY_KEY["other_unclear"]
    concrete_vol = TOTAL_VOLUME - other.weekly_volume
    other_vol = float(other.weekly_volume)
    wrong = 0.0
    for c in CATEGORIES:
        if c.key == "other_unclear":
            continue
        if c.key in treated:
            hidden = other.weekly_volume * c.weekly_volume / concrete_vol * a["other_capture_rate"]
            other_vol -= hidden
            wrong += (c.weekly_volume + hidden) * new_resolution(c.key, a)[1]
        else:
            wrong += c.misroutes
    rate = new_resolution("other_unclear", a)[1] if "other_unclear" in treated else other.misroute_pct / 100
    return (wrong + other_vol * rate) / TOTAL_VOLUME


def share_open_over(mean_h: float, cv: float, limit_h: float = OPEN_LIMIT_H) -> float:
    """P(resolution > limit) for a lognormal resolution time with this mean and CV."""
    sigma = math.sqrt(math.log(1 + cv**2))
    mu = math.log(mean_h) - sigma**2 / 2
    return 0.5 * math.erfc((math.log(limit_h) - mu) / (sigma * math.sqrt(2)))


def first_useful_response(key: str, a: dict[str, float], after: bool) -> float:
    """Mean hours to the first useful response (a fix, a guided fix or real work by the right team).

    Today: the wait in the first queue (queue share x routed-right time) plus the hand-off penalty for
    misrouted tickets, which only get useful help once they reach the right team. After: self-fixed
    tickets (zero-touch share) get it at submission; the rest wait in a shorter queue, and only the
    remaining misroutes pay the penalty.
    """
    c = BY_KEY[key]
    m = c.misroute_pct / 100
    pen = a["handoff_penalty_h"]
    clean = max(c.avg_resolution_h - m * pen, 0.5)
    wait = a["queue_wait_share"] * clean
    if not after:
        return wait + m * pen
    p = a.get(f"p_{key}", 0.0)
    z = min(a.get(f"z_{key}", 0.0), 1 - p)
    return (1 - z) * (wait * (1 - a["queue_wait_cut"]) + m * (1 - a["misroute_reduction"]) * pen)


def simulate(runs: int = RUNS, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    rng2 = np.random.default_rng(FLOOR_SEED)
    ranges = {**ASSUMPTIONS, **ENHANCED}
    floor: list[float] = []
    misroute: dict[str, list[list[float]]] = {p: [[] for _ in w] for p, w in PLANS.items()}
    vol = {k: BY_KEY[k].weekly_volume for k in PILOT}
    pilot_vol = sum(vol.values())
    kpi: dict[str, list[float]] = {
        "open48_today": [], "open48_after": [], "open48_reduction": [],
        "fur_today_h": [], "fur_after_h": [], "fur_reduction": [],
        "no_agent_share": [], "misroute_after": [],
    }
    pilot: dict[str, dict[str, list[float]]] = {k: {"v1": [], "v1_1": []} for k in PILOT}
    saved: list[float] = []
    samples: dict[str, dict[str, list[list[float]]]] = {
        p: {"v1": [[] for _ in w], "v1_1": [[] for _ in w]} for p, w in PLANS.items()
    }
    for _ in range(runs):
        a = {k: float(rng.uniform(lo, hi)) for k, (lo, hi) in ranges.items()}
        b = {k: float(rng2.uniform(lo, hi)) for k, (lo, hi) in FLOOR_AND_KPI.items()}
        floor.append(company_floor(a, b))
        for k in PILOT:
            pilot[k]["v1"].append(new_resolution(k, a)[0])
            pilot[k]["v1_1"].append(new_resolution_enhanced(k, a))
        saved.append(sum(BY_KEY[k].weekly_volume * (BY_KEY[k].avg_resolution_h - pilot[k]["v1_1"][-1]) for k in PILOT))
        o_today = sum(vol[k] * share_open_over(BY_KEY[k].avg_resolution_h, b["resolution_cv"]) for k in PILOT) / pilot_vol
        o_after = sum(vol[k] * share_open_over(pilot[k]["v1_1"][-1], b["resolution_cv"]) for k in PILOT) / pilot_vol
        f_today = sum(vol[k] * first_useful_response(k, a, after=False) for k in PILOT) / pilot_vol
        f_after = sum(vol[k] * first_useful_response(k, a, after=True) for k in PILOT) / pilot_vol
        kpi["open48_today"].append(o_today)
        kpi["open48_after"].append(o_after)
        kpi["open48_reduction"].append(1 - o_after / o_today)
        kpi["fur_today_h"].append(f_today)
        kpi["fur_after_h"].append(f_after)
        kpi["fur_reduction"].append(1 - f_after / f_today)
        kpi["no_agent_share"].append(sum(vol[k] * min(a.get(f"z_{k}", 0.0), 1 - a.get(f"p_{k}", 0.0)) for k in PILOT) / pilot_vol)
        kpi["misroute_after"].append(sum(vol[k] * new_resolution(k, a)[1] for k in PILOT) / pilot_vol)
        for plan, waves in PLANS.items():
            treated: set[str] = set()
            for wi, wave in enumerate(waves):
                treated |= set(wave)
                samples[plan]["v1"][wi].append(company_mean(treated, a, v11=False))
                samples[plan]["v1_1"][wi].append(company_mean(treated, a, v11=True))
                misroute[plan][wi].append(company_misroute(treated, a))

    def summary(v: list[float]) -> dict[str, float]:
        s = np.asarray(v)
        return {
            "p10": float(np.percentile(s, 10)),
            "p50": float(np.percentile(s, 50)),
            "p90": float(np.percentile(s, 90)),
            "prob_below_target": float((s < TARGET_RESOLUTION_H).mean()),
        }

    return {
        "runs": runs,
        "seed": seed,
        "table_mean_h": TABLE_MEAN_H,
        "gap_h": GAP_H,
        "target_h": TARGET_RESOLUTION_H,
        "pilot": {
            k: {"baseline_h": BY_KEY[k].avg_resolution_h, "v1": summary(v["v1"]), "v1_1": summary(v["v1_1"])}
            for k, v in pilot.items()
        },
        "waiting_hours_removed_per_week": summary(saved),
        "floor": summary(floor),
        "floor_assumptions": {k: list(v) for k, v in FLOOR_AND_KPI.items()},
        "company_misroute_today": sum(c.misroutes for c in CATEGORIES) / TOTAL_VOLUME,
        "pilot_kpis": {k: summary(v) for k, v in kpi.items()},
        "prob_no_agent_at_least_20pct": float((np.asarray(kpi["no_agent_share"]) >= 0.20).mean()),
        "prob_no_agent_at_least": {f"{t / 100:.2f}": float((np.asarray(kpi["no_agent_share"]) >= t / 100).mean()) for t in range(5, 26)},
        "plans": {
            p: {
                "label": PLAN_LABELS[p],
                "waves": PLANS[p],
                "v1": [summary(w) for w in samples[p]["v1"]],
                "v1_1": [summary(w) for w in samples[p]["v1_1"]],
                "misroute": [summary(w) for w in misroute[p]],
            }
            for p in PLANS
        },
    }


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    out = simulate()
    (RESULTS / "plan_18h.json").write_text(json.dumps(out, indent=2))
    print(f"table mean {out['table_mean_h']:.2f} h + gap {out['gap_h']:.2f} h; target < {out['target_h']:.0f} h")
    for k, r in out["pilot"].items():
        print(f"{k:<20} v1 {r['v1']['p50']:.2f} ({r['v1']['p10']:.2f}-{r['v1']['p90']:.2f})  v1.1 {r['v1_1']['p50']:.2f} ({r['v1_1']['p10']:.2f}-{r['v1_1']['p90']:.2f})")
    w = out["waiting_hours_removed_per_week"]
    print(f"waiting hours removed/wk P50 {w['p50']:,.0f} (P10-P90 {w['p10']:,.0f}-{w['p90']:,.0f})")
    f = out["floor"]
    print(f"floor P50 {f['p50']:.2f} h (P10-P90 {f['p10']:.2f}-{f['p90']:.2f})")
    for p in ("C", "D"):
        r = out["plans"][p]
        cells = "  ".join(f"M{3 * (i + 1)}: P50 {w['p50']:.2f} P10 {w['p10']:.2f} P(<10) {w['prob_below_target']:.1%}" for i, w in enumerate(r["v1_1"]))
        print(f"plan {p} {cells}")
        print(f"plan {p} misroute " + "  ".join(f"M{3 * (i + 1)}: {w['p50']:.1%}" for i, w in enumerate(r["misroute"])))
    for k, v in out["pilot_kpis"].items():
        print(f"pilot {k:<18} P10 {v['p10']:.4f}  P50 {v['p50']:.4f}  P90 {v['p90']:.4f}")
    for p, r in out["plans"].items():
        for lever in ("v1_1", "v1"):
            cells = "  ".join(f"M{3 * (i + 1)}: {w['p50']:.1f} h · {w['prob_below_target']:.1%}" for i, w in enumerate(r[lever]))
            print(f"plan {p:<2} {lever:<4} {cells}")


if __name__ == "__main__":
    main()

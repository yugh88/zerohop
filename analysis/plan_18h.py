"""Company-wide rollout against the stated 18 h baseline (Monte Carlo).

Run:  python -m analysis.plan_18h      (writes analysis/results/plan_18h.json)

Mirrors the Rollout sheet of ZeroHop_CaseStudy1_Calculations.xlsx:
- the table's volume-weighted mean is 17.05 h; the 0.95 h gap to the stated 18 h
  is added to every projection and never reduced (conservative);
- treated categories use v1 (core design) or v1.1 (+ size-aware queue order and
  approvals v2) resolution times from analysis.pilot_selection;
- tickets of a treated type hidden in "Other / unclear" are caught at
  `other_capture_rate`, in proportion to concrete-category volume.

Every input is a uniform range from pilot_selection.ASSUMPTIONS / ENHANCED.
"""

from __future__ import annotations

import json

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
}
PLAN_LABELS = {
    "A": "Software, Travel, Finance access in wave 2",
    "B": "as A, plus password self-service in wave 2",
    "C": "all concrete categories by wave 2 (recommended)",
    "C2": "plan C, but Finance access slips to wave 3",
}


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


def simulate(runs: int = RUNS, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    ranges = {**ASSUMPTIONS, **ENHANCED}
    pilot: dict[str, dict[str, list[float]]] = {k: {"v1": [], "v1_1": []} for k in PILOT}
    saved: list[float] = []
    samples: dict[str, dict[str, list[list[float]]]] = {
        p: {"v1": [[] for _ in w], "v1_1": [[] for _ in w]} for p, w in PLANS.items()
    }
    for _ in range(runs):
        a = {k: float(rng.uniform(lo, hi)) for k, (lo, hi) in ranges.items()}
        for k in PILOT:
            pilot[k]["v1"].append(new_resolution(k, a)[0])
            pilot[k]["v1_1"].append(new_resolution_enhanced(k, a))
        saved.append(sum(BY_KEY[k].weekly_volume * (BY_KEY[k].avg_resolution_h - pilot[k]["v1_1"][-1]) for k in PILOT))
        for plan, waves in PLANS.items():
            treated: set[str] = set()
            for wi, wave in enumerate(waves):
                treated |= set(wave)
                samples[plan]["v1"][wi].append(company_mean(treated, a, v11=False))
                samples[plan]["v1_1"][wi].append(company_mean(treated, a, v11=True))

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
        "plans": {
            p: {
                "label": PLAN_LABELS[p],
                "waves": PLANS[p],
                "v1": [summary(w) for w in samples[p]["v1"]],
                "v1_1": [summary(w) for w in samples[p]["v1_1"]],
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
    for p, r in out["plans"].items():
        for lever in ("v1_1", "v1"):
            cells = "  ".join(f"M{3 * (i + 1)}: {w['p50']:.1f} h · {w['prob_below_target']:.1%}" for i, w in enumerate(r[lever]))
            print(f"plan {p:<2} {lever:<4} {cells}")


if __name__ == "__main__":
    main()

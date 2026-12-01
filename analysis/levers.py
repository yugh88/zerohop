"""Where the pilot's hours come from: a Shapley split of the saving across the five levers.

Run:  python -m analysis.levers      (writes analysis/results/levers.json)

Levers (each one switched off sets its own effect to zero in the v1.1 model):
  routing    - fewer misroutes (misroute_reduction)
  info       - complete fields and diagnostics (info_completeness_gain)
  approval   - shorter approval waiting (approval_wait_cut_v2)
  self_fix   - guided fixes with no support analyst (zero-touch share z)
  queue      - quickest-first queue order (queue_wait_cut)
With every lever off the model returns today's resolution time exactly, and with every lever on
it returns the v1.1 time, so the split adds up to the whole saving. The Shapley value averages each
lever's marginal effect over all 120 orders, so the split does not depend on which lever is
counted first. "Likely" uses the assumption midpoints (the same values as the workbook); the
Monte Carlo mean shares are reported alongside as a check.

Also: the plan B -> plan C step at month 6, split into Email's own tickets and the email tickets
hidden in "Other / unclear" that are caught once email is live.
"""

from __future__ import annotations

import itertools
import json
import math

import numpy as np

from analysis.data import BY_KEY, CATEGORIES
from analysis.pilot_selection import (
    ASSUMPTIONS,
    ENHANCED,
    RESULTS,
    new_resolution_enhanced,
)

PILOT = ["vpn_access", "laptop_performance"]
LEVERS = ["routing", "info", "approval", "self_fix", "queue"]
RUNS = 2000
SEED = 20261201


def resolution(key: str, a: dict[str, float], on: frozenset[str]) -> float:
    b = dict(a)
    if "routing" not in on:
        b["misroute_reduction"] = 0.0
    if "info" not in on:
        b["info_completeness_gain"] = 0.0
    if "approval" not in on:
        b["approval_wait_cut_v2"] = 0.0
        b["approval_wait_cut"] = 0.0
    if "self_fix" not in on:
        b[f"z_{key}"] = 0.0
    if "queue" not in on:
        b["queue_wait_cut"] = 0.0
    return new_resolution_enhanced(key, b)


def saving(a: dict[str, float], on: frozenset[str], keys: list[str]) -> float:
    return sum(BY_KEY[k].weekly_volume * (BY_KEY[k].avg_resolution_h - resolution(k, a, on)) for k in keys)


def shapley(a: dict[str, float], keys: list[str]) -> dict[str, float]:
    n = len(LEVERS)
    phi = dict.fromkeys(LEVERS, 0.0)
    for lever in LEVERS:
        others = [x for x in LEVERS if x != lever]
        for r in range(n):
            w = math.factorial(r) * math.factorial(n - r - 1) / math.factorial(n)
            for subset in itertools.combinations(others, r):
                s = frozenset(subset)
                phi[lever] += w * (saving(a, s | {lever}, keys) - saving(a, s, keys))
    return phi


def midpoints() -> dict[str, float]:
    return {k: (lo + hi) / 2 for k, (lo, hi) in {**ASSUMPTIONS, **ENHANCED}.items()}


def plan_b_to_c(a: dict[str, float]) -> dict[str, float]:
    """Month-6 saving from adding Email to wave 2 (plan B -> plan C), midpoints."""
    email, other = BY_KEY["email_issue"], BY_KEY["other_unclear"]
    concrete = sum(c.weekly_volume for c in CATEGORIES) - other.weekly_volume
    new = new_resolution_enhanced("email_issue", a)
    hidden = other.weekly_volume * email.weekly_volume / concrete * a["other_capture_rate"]
    own = email.weekly_volume * (email.avg_resolution_h - new)
    caught = hidden * (other.avg_resolution_h - new)
    return {"email_today_h": email.avg_resolution_h, "email_new_h": new, "hidden_email_tickets": hidden,
            "other_today_h": other.avg_resolution_h, "own_tickets_hours": own, "hidden_tickets_hours": caught,
            "total_hours": own + caught, "company_mean_change_h": (own + caught) / 12000}


def main() -> None:
    a = midpoints()
    total = saving(a, frozenset(LEVERS), PILOT)
    phi = shapley(a, PILOT)
    per_cat = {k: shapley(a, [k]) for k in PILOT}
    rng = np.random.default_rng(SEED)
    ranges = {**ASSUMPTIONS, **ENHANCED}
    shares = {lever: [] for lever in LEVERS}
    for _ in range(RUNS):
        d = {k: float(rng.uniform(lo, hi)) for k, (lo, hi) in ranges.items()}
        p = shapley(d, PILOT)
        t = sum(p.values())
        for lever in LEVERS:
            shares[lever].append(p[lever] / t)
    out = {
        "pilot_today_hours": sum(BY_KEY[k].weekly_volume * BY_KEY[k].avg_resolution_h for k in PILOT),
        "pilot_saving_hours_midpoints": total,
        "shapley_hours": phi,
        "shapley_share": {k: v / total for k, v in phi.items()},
        "shapley_hours_by_category": per_cat,
        "monte_carlo_mean_share": {k: float(np.mean(v)) for k, v in shares.items()},
        "monte_carlo_runs": RUNS,
        "plan_b_to_c": plan_b_to_c(a),
    }
    (RESULTS / "levers.json").write_text(json.dumps(out, indent=2))
    print(f"pilot saving {total:,.0f} h/week (sum of Shapley {sum(phi.values()):,.0f})")
    for k in LEVERS:
        print(f"  {k:<9} {phi[k]:>8,.0f} h  {phi[k] / total:6.1%}   (MC mean share {out['monte_carlo_mean_share'][k]:.1%})")
    print("plan B -> C:", {k: round(v, 2) for k, v in out["plan_b_to_c"].items()})


if __name__ == "__main__":
    main()

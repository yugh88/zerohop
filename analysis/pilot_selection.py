"""Pilot category selection and impact projection.

Run:  python -m analysis.pilot_selection      (writes analysis/results/*.json and .md)

Layer 1 - selection: multi-criteria score built only from the case table plus one
explicit, documented feasibility judgement per category. Robustness is tested by
re-running the ranking under 20,000 random weightings (Dirichlet) and perturbed
feasibility values.

Layer 2 - projection: a scenario model with every assumption named and given a
range, propagated with Monte Carlo (P10/P50/P90). These assumptions are what the
pilot's discovery weeks must confirm or correct; they are NOT facts.
"""

from __future__ import annotations

import itertools
import json
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np

from analysis.data import BY_KEY, CATEGORIES, STATED_BASELINE_H, TARGET_RESOLUTION_H

RESULTS = Path(__file__).parent / "results"
RNG = np.random.default_rng(20261128)

# ----------------------------------------------------------------------------
# Baseline facts (pure arithmetic on the table)
# ----------------------------------------------------------------------------


def baseline() -> dict:
    vol = sum(c.weekly_volume for c in CATEGORIES)
    hours = sum(c.ticket_hours for c in CATEGORIES)
    mis = sum(c.misroutes for c in CATEGORIES)
    rep = sum(c.repeats for c in CATEGORIES)
    weighted_mean = hours / vol
    hours_needed_cut = hours - TARGET_RESOLUTION_H * vol
    rows = []
    for c in CATEGORIES:
        rows.append(
            {
                "key": c.key,
                "name": c.name,
                "volume": c.weekly_volume,
                "volume_share": c.weekly_volume / vol,
                "misroutes": c.misroutes,
                "misroute_share": c.misroutes / mis,
                "ticket_hours": c.ticket_hours,
                "hours_share": c.ticket_hours / hours,
                "hours_above_target": c.hours_above(TARGET_RESOLUTION_H),
                "repeats": c.repeats,
                "repeat_share": c.repeats / rep,
                "privileged": c.privileged,
            }
        )
    x = np.array([c.misroute_pct for c in CATEGORIES])
    y = np.array([c.avg_resolution_h for c in CATEGORIES])
    z = np.array([c.repeat_contact_pct for c in CATEGORIES])
    slope, intercept = np.polyfit(x, y, 1)
    return {
        "total_weekly_volume": vol,
        "total_ticket_hours": hours,
        "volume_weighted_mean_resolution_h": weighted_mean,
        "stated_baseline_h": STATED_BASELINE_H,
        "gap_note": (
            "Volume-weighted mean from the table is %.2f h vs the stated 18 h. The 0.95 h gap is "
            "plausibly reopened/repeat-contact time or a different averaging window. We use the "
            "table for relative comparisons and re-measure the true baseline in pilot week 1."
            % weighted_mean
        ),
        "hours_to_cut_for_target": hours_needed_cut,
        "hours_to_cut_pct": hours_needed_cut / hours,
        "total_misroutes": mis,
        "overall_misroute_rate": mis / vol,
        "total_repeats": rep,
        "overall_repeat_rate": rep / vol,
        "corr_misroute_vs_resolution": float(np.corrcoef(x, y)[0, 1]),
        "corr_misroute_vs_repeat": float(np.corrcoef(x, z)[0, 1]),
        "ols_resolution_on_misroute": {"slope_h_per_pt": float(slope), "intercept_h": float(intercept)},
        "rows": rows,
    }


# ----------------------------------------------------------------------------
# Layer 1 - selection
# ----------------------------------------------------------------------------

# Feasibility for a 3-month, 3-person pilot (0..1). Judgement, stated and stress-tested.
FEASIBILITY = {
    "password_reset": (1.0, "Well-defined, non-privileged; but little routing/time pain to fix"),
    "vpn_access": (0.8, "Well-defined; privileged sub-flow keeps a human approval, automation goes around it"),
    "laptop_performance": (1.0, "Well-defined, non-privileged; diagnostics/remediation are reversible"),
    "software_installation": (0.8, "Privileged (admin rights/licences); approval stays human"),
    "travel_expense": (0.7, "Owned by Finance, not IT: pilot team cannot change policy/approvals"),
    "finance_system_access": (0.5, "Privileged AND regulated (SoX-type controls), low volume, audit-heavy"),
    "email_issue": (1.0, "Well-defined, non-privileged; already near target"),
    "other_unclear": (0.2, "Not a category: a mix of every type; fixing it needs the full taxonomy"),
}

DEFAULT_WEIGHTS = {"misroutes": 0.30, "hours_above_target": 0.30, "repeats": 0.20, "feasibility": 0.20}


def _minmax(vals: np.ndarray) -> np.ndarray:
    lo, hi = vals.min(), vals.max()
    return (vals - lo) / (hi - lo) if hi > lo else np.zeros_like(vals)


def criteria_matrix(feas: dict[str, float] | None = None) -> tuple[list[str], np.ndarray]:
    feas = feas or {k: v[0] for k, v in FEASIBILITY.items()}
    keys = [c.key for c in CATEGORIES]
    m = np.column_stack(
        [
            _minmax(np.array([c.misroutes for c in CATEGORIES])),
            _minmax(np.array([c.hours_above(TARGET_RESOLUTION_H) for c in CATEGORIES])),
            _minmax(np.array([c.repeats for c in CATEGORIES])),
            np.array([feas[k] for k in keys]),
        ]
    )
    return keys, m


def score_pairs(weights: np.ndarray, feas: dict[str, float] | None = None) -> list[tuple[tuple[str, str], float]]:
    keys, m = criteria_matrix(feas)
    # impact criteria are multiplied by feasibility so an infeasible giant cannot win on size alone
    impact = m[:, :3] @ weights[:3] / max(weights[:3].sum(), 1e-9)
    s = (1 - weights[3]) * impact * m[:, 3] + weights[3] * m[:, 3]
    per = dict(zip(keys, s))
    pairs = [((a, b), per[a] + per[b]) for a, b in itertools.combinations(keys, 2)]
    return sorted(pairs, key=lambda p: -p[1])


def selection() -> dict:
    w = np.array(list(DEFAULT_WEIGHTS.values()))
    keys, m = criteria_matrix()
    ranked = score_pairs(w)
    per_cat = {}
    impact = m[:, :3] @ w[:3] / w[:3].sum()
    for i, k in enumerate(keys):
        per_cat[k] = {
            "norm_misroutes": m[i, 0],
            "norm_hours_above_target": m[i, 1],
            "norm_repeats": m[i, 2],
            "feasibility": m[i, 3],
            "feasibility_reason": FEASIBILITY[k][1],
            "score": (1 - w[3]) * impact[i] * m[i, 3] + w[3] * m[i, 3],
        }

    # Robustness: random weights + feasibility jitter (+/-0.15, clipped)
    n = 20000
    wins: dict[tuple[str, str], int] = {}
    top3: dict[tuple[str, str], int] = {}
    for _ in range(n):
        ww = RNG.dirichlet(np.ones(4))
        feas = {k: float(np.clip(v[0] + RNG.uniform(-0.15, 0.15), 0, 1)) for k, v in FEASIBILITY.items()}
        r = score_pairs(ww, feas)
        wins[r[0][0]] = wins.get(r[0][0], 0) + 1
        for p, _ in r[:3]:
            top3[p] = top3.get(p, 0) + 1
    wins_sorted = sorted(wins.items(), key=lambda kv: -kv[1])
    top3_sorted = sorted(top3.items(), key=lambda kv: -kv[1])

    chosen = ranked[0][0]
    vpn, lap = BY_KEY[chosen[0]], BY_KEY[chosen[1]]
    concrete_vol = sum(c.weekly_volume for c in CATEGORIES if c.key != "other_unclear")
    other = BY_KEY["other_unclear"]
    hidden_share = (vpn.weekly_volume + lap.weekly_volume) / concrete_vol
    return {
        "weights": DEFAULT_WEIGHTS,
        "per_category": per_cat,
        "pair_ranking_top8": [{"pair": list(p), "score": s} for p, s in ranked[:8]],
        "robustness_runs": n,
        "robustness_wins": [{"pair": list(p), "win_rate": c / n} for p, c in wins_sorted[:6]],
        "robustness_top3": [{"pair": list(p), "top3_rate": c / n} for p, c in top3_sorted[:6]],
        "chosen": list(chosen),
        "chosen_facts": {
            "volume": vpn.weekly_volume + lap.weekly_volume,
            "volume_share": (vpn.weekly_volume + lap.weekly_volume) / 12000,
            "ticket_hours": vpn.ticket_hours + lap.ticket_hours,
            "hours_share": (vpn.ticket_hours + lap.ticket_hours) / sum(c.ticket_hours for c in CATEGORIES),
            "misroutes": vpn.misroutes + lap.misroutes,
            "misroute_share": (vpn.misroutes + lap.misroutes) / sum(c.misroutes for c in CATEGORIES),
            "repeats": vpn.repeats + lap.repeats,
            "repeat_share": (vpn.repeats + lap.repeats) / sum(c.repeats for c in CATEGORIES),
            "hours_above_target": vpn.hours_above(10) + lap.hours_above(10),
            "hidden_in_other_share_assumption": hidden_share,
            "hidden_in_other_tickets": other.weekly_volume * hidden_share,
        },
    }


# ----------------------------------------------------------------------------
# Layer 2 - impact projection (Monte Carlo)
# ----------------------------------------------------------------------------

# name: (low, high) - uniform ranges. Every one is an assumption to be validated in discovery.
ASSUMPTIONS = {
    "handoff_penalty_h": (6.0, 14.0),  # extra hours a misrouted ticket spends (wrong queue + re-triage)
    "misroute_reduction": (0.50, 0.75),  # relative cut from text-based intake + classifier + abstention
    "info_completeness_gain": (0.10, 0.25),  # cut in remaining handling time from structured intake + diagnostics
    "approval_wait_share": (0.35, 0.55),  # share of correctly-routed privileged time spent waiting for approval
    "approval_wait_cut": (0.40, 0.70),  # one-click approval, right approver first time, reminders, auto-provision
    "zero_touch_h": (0.3, 1.0),
    "other_capture_rate": (0.50, 0.80),  # share of 'Other' tickets of a treated type the text classifier catches  # resolution time when the employee self-resolves via a guided fix
    # zero-touch share of tickets per category (guided fix / self-service / auto-provision).
    # v1.3 anchor (Z_BENCHMARK): MetricNet's benchmark puts the average service desk's self-service completion
    # rate at 8.9% of incidents (0% to 48%), "the vast majority" password resets (J. Rumburg, "Metric of the Month:
    # User Self-Service", HDI, 2018). Every non-password category is therefore capped at 9-25%: low end at that
    # average, high end judgement (about half the best desk). Finance access and Other keep their lower ranges.
    # Password reset stays 55-80% (judgement; the benchmark says self-fixes are mostly password resets).
    "z_password_reset": (0.55, 0.80),
    "z_vpn_access": (0.09, 0.25),
    "z_laptop_performance": (0.09, 0.25),
    "z_software_installation": (0.09, 0.25),
    "z_travel_expense": (0.09, 0.25),
    "z_finance_system_access": (0.03, 0.10),
    "z_email_issue": (0.09, 0.25),
    "z_other_unclear": (0.05, 0.15),
    # privileged share of each category's tickets
    "p_vpn_access": (0.50, 0.70),  # new-access requests; consistent with the synthetic intent mix (62%)
    "p_software_installation": (0.60, 0.90),
    "p_finance_system_access": (1.0, 1.0),
    "p_other_unclear": (0.10, 0.30),
}


def _draw() -> dict[str, float]:
    return {k: float(RNG.uniform(lo, hi)) for k, (lo, hi) in ASSUMPTIONS.items()}


def new_resolution(key: str, a: dict[str, float]) -> tuple[float, float]:
    """Return (new mean resolution h, new misroute rate) for a category under treatment."""
    c = BY_KEY[key]
    m = c.misroute_pct / 100
    pen = a["handoff_penalty_h"]
    clean = max(c.avg_resolution_h - m * pen, 0.5)  # time if routed right first time
    m_new = m * (1 - a["misroute_reduction"])
    z = a.get(f"z_{key}", 0.0)
    p = a.get(f"p_{key}", 0.0)
    worked = clean * (1 - a["info_completeness_gain"])
    if p > 0:
        approval = clean * a["approval_wait_share"] * a["approval_wait_cut"]
        worked_priv = max(worked - approval, 0.5)
    else:
        worked_priv = worked
    # zero-touch only applies to the non-privileged part of the category
    nonpriv = 1 - p
    z_eff = min(z, nonpriv)
    mean = z_eff * a["zero_touch_h"] + (nonpriv - z_eff) * worked + p * worked_priv + m_new * pen
    return mean, m_new


def project(waves: list[list[str]], runs: int = 20000) -> dict:
    """Org-level mean resolution after each cumulative wave."""
    other = BY_KEY["other_unclear"]
    concrete_vol = sum(c.weekly_volume for c in CATEGORIES if c.key != "other_unclear")
    out = {"waves": waves, "per_wave": []}
    samples = [[] for _ in waves]
    cat_samples: dict[str, list[float]] = {c.key: [] for c in CATEGORIES}
    mis_samples = [[] for _ in waves]
    for _ in range(runs):
        a = _draw()
        treated: set[str] = set()
        for wi, wave in enumerate(waves):
            treated |= set(wave)
            hours = 0.0
            mis = 0.0
            other_vol = other.weekly_volume
            for c in CATEGORIES:
                if c.key == "other_unclear":
                    continue
                if c.key in treated:
                    r, mr = new_resolution(c.key, a)
                    # tickets hidden in "Other" whose true intent is this category get pulled in
                    hidden = other.weekly_volume * c.weekly_volume / concrete_vol * a["other_capture_rate"]
                    other_vol -= hidden
                    hours += (c.weekly_volume + hidden) * r
                    mis += (c.weekly_volume + hidden) * mr
                    if wi == len(waves) - 1:
                        cat_samples[c.key].append(r)
                else:
                    hours += c.ticket_hours
                    mis += c.misroutes
            if "other_unclear" in treated:
                r, mr = new_resolution("other_unclear", a)
                hours += other_vol * r
                mis += other_vol * mr
                if wi == len(waves) - 1:
                    cat_samples["other_unclear"].append(r)
            else:
                hours += other_vol * other.avg_resolution_h
                mis += other_vol * other.misroute_pct / 100
            samples[wi].append(hours / 12000)
            mis_samples[wi].append(mis / 12000)
    for wi, wave in enumerate(waves):
        s = np.array(samples[wi])
        ms = np.array(mis_samples[wi])
        out["per_wave"].append(
            {
                "cumulative_categories": sorted(set().union(*waves[: wi + 1])),
                "org_mean_resolution_h": {q: float(np.percentile(s, p)) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))},
                "prob_below_target": float((s < TARGET_RESOLUTION_H).mean()),
                "org_misroute_rate": {q: float(np.percentile(ms, p)) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))},
            }
        )
    out["category_new_resolution_h"] = {
        k: {q: float(np.percentile(v, p)) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))}
        for k, v in cat_samples.items()
        if v
    }
    return out


def pilot_category_projection(keys: list[str], runs: int = 20000) -> dict:
    res = {k: [] for k in keys}
    mis = {k: [] for k in keys}
    for _ in range(runs):
        a = _draw()
        for k in keys:
            r, m = new_resolution(k, a)
            res[k].append(r)
            mis[k].append(m)
    pct = lambda v: {q: float(np.percentile(v, p)) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))}  # noqa: E731
    return {
        k: {
            "baseline_h": BY_KEY[k].avg_resolution_h,
            "baseline_misroute": BY_KEY[k].misroute_pct / 100,
            "new_resolution_h": pct(res[k]),
            "new_misroute": pct(mis[k]),
            "prob_resolution_halved": float((np.array(res[k]) <= BY_KEY[k].avg_resolution_h / 2).mean()),
        }
        for k in keys
    }


def tornado(keys: list[str]) -> list[dict]:
    """One-at-a-time sensitivity of the pilot-scope mean resolution to each assumption."""
    mid = {k: (lo + hi) / 2 for k, (lo, hi) in ASSUMPTIONS.items()}
    vol = {k: BY_KEY[k].weekly_volume for k in keys}

    def scope_mean(a: dict[str, float]) -> float:
        return sum(vol[k] * new_resolution(k, a)[0] for k in keys) / sum(vol.values())

    base = scope_mean(mid)
    rows = []
    for name, (lo, hi) in ASSUMPTIONS.items():
        if lo == hi:
            continue
        a_lo, a_hi = dict(mid, **{name: lo}), dict(mid, **{name: hi})
        v_lo, v_hi = scope_mean(a_lo), scope_mean(a_hi)
        if abs(v_hi - v_lo) < 1e-6:
            continue
        rows.append({"assumption": name, "low": v_lo, "high": v_hi, "swing": abs(v_hi - v_lo)})
    rows.sort(key=lambda r: -r["swing"])
    return [{"base": base}] + rows


# ----------------------------------------------------------------------------
# Experiment design - sample size for the A/B in pilot
# ----------------------------------------------------------------------------


def sample_size_mean(mu: float, rel_effect: float, cv: float = 1.0, alpha_z: float = 1.96, power_z: float = 0.8416) -> int:
    sigma = cv * mu
    delta = mu * rel_effect
    return math.ceil(2 * (alpha_z + power_z) ** 2 * sigma**2 / delta**2)


def sample_size_prop(p1: float, p2: float, alpha_z: float = 1.96, power_z: float = 0.8416) -> int:
    pbar = (p1 + p2) / 2
    num = (alpha_z * math.sqrt(2 * pbar * (1 - pbar)) + power_z * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return math.ceil(num / (p1 - p2) ** 2)


def experiment(keys: list[str]) -> dict:
    out = {}
    for k in keys:
        c = BY_KEY[k]
        n_mean = sample_size_mean(c.avg_resolution_h, 0.20)
        n_prop = sample_size_prop(c.misroute_pct / 100, c.misroute_pct / 200)
        per_arm_week = c.weekly_volume / 2
        out[k] = {
            "n_per_arm_detect_20pct_resolution": n_mean,
            "n_per_arm_detect_halved_misroute": n_prop,
            "weeks_needed_50_50": max(n_mean, n_prop) / per_arm_week,
        }
    return out


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    b = baseline()
    sel = selection()
    chosen = sel["chosen"]
    pilot = pilot_category_projection(chosen)
    waves = [
        chosen,
        ["software_installation", "travel_expense", "finance_system_access"],
        ["password_reset", "email_issue", "other_unclear"],
    ]
    proj = project(waves)
    tor = tornado(chosen)
    exp = experiment(chosen)
    out = {
        "baseline": b,
        "selection": sel,
        "pilot_projection": pilot,
        "scale_out_projection": proj,
        "tornado": tor,
        "experiment_design": exp,
        "assumptions": {k: list(v) for k, v in ASSUMPTIONS.items()},
        "categories": [asdict(c) for c in CATEGORIES],
    }
    (RESULTS / "analysis.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps({k: out[k] for k in ("selection",)}, indent=1, default=float)[:3000])
    print("pilot", json.dumps(pilot, indent=1))
    print("waves", json.dumps(proj["per_wave"], indent=1))
    print("cat new", json.dumps(proj["category_new_resolution_h"], indent=1))
    print("tornado", json.dumps(tor[:6], indent=1))
    print("exp", json.dumps(exp, indent=1))
    print("baseline", {k: v for k, v in b.items() if k != "rows"})


if __name__ == "__main__":
    main()


# ----------------------------------------------------------------------------
# v1.1 levers (post-build optimisation review, 2026-11-29)
# ----------------------------------------------------------------------------
# Routing is near its ceiling (94.6% vs 96.6% Bayes ceiling; team-level aggregation adds 0 coverage),
# so further gains must come from the flow. Two levers, each with a stated range:
#   queue discipline: size-aware dispatch (shortest predicted work first + 8 h SLA guard).
#     Discrete-event simulation (analysis/queue_sim.py): mean wait -23% at utilisation 0.85, -31% at 0.75.
#   approvals v2: approve from the Teams/e-mail notification, reminder at 4 h, named backup approver.
ENHANCED = {
    # share of remaining handling time that is queue wait (measured in discovery). v1.3: low end 25% from a real
    # ServiceNow log, where 26.4% of open hours are in state New (not yet picked up) and 43.4% of the hours the desk
    # holds the ticket (analysis/handoff_evidence.py); queueing inside "Active" cannot be separated, so the high end
    # stays judgement.
    "queue_wait_share": (0.25, 0.60),
    "queue_wait_cut": (0.15, 0.30),     # from the queue simulation, utilisation 0.75-0.92
    "approval_wait_cut_v2": (0.55, 0.80),
}


def new_resolution_enhanced(key: str, a: dict[str, float]) -> float:
    a2 = dict(a, approval_wait_cut=a["approval_wait_cut_v2"])
    base, _ = new_resolution(key, a2)
    z = min(a.get(f"z_{key}", 0.0), 1 - a.get(f"p_{key}", 0.0))
    zero_touch_part = z * a["zero_touch_h"]
    worked_part = base - zero_touch_part
    return zero_touch_part + worked_part * (1 - a["queue_wait_share"] * a["queue_wait_cut"])


def enhanced_projection(keys: list[str], runs: int = 20000) -> dict:
    out = {k: {"v1": [], "v1_1": []} for k in keys}
    for _ in range(runs):
        a = _draw()
        a.update({k: float(RNG.uniform(lo, hi)) for k, (lo, hi) in ENHANCED.items()})
        for k in keys:
            out[k]["v1"].append(new_resolution(k, a)[0])
            out[k]["v1_1"].append(new_resolution_enhanced(k, a))
    pct = lambda v: {q: float(np.percentile(v, p)) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))}  # noqa: E731
    return {k: {"baseline_h": BY_KEY[k].avg_resolution_h, "v1": pct(v["v1"]), "v1_1": pct(v["v1_1"])} for k, v in out.items()}


if __name__ == "__main__" and "--enhanced" in __import__("sys").argv:
    res = enhanced_projection(["vpn_access", "laptop_performance"])
    (RESULTS / "enhanced.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=1))

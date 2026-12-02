"""Sensitivity ranking (tornado) of every projection assumption on the month-6 result of plan C.

Run after editing assumptions:  python -m analysis.tornado_month6   (writes analysis/results/tornado_month6.json)

For each assumption, one at a time:
- month-6 company mean with that assumption at its low and at its high end, every other assumption at its midpoint;
- P(company mean < 10 h at month 6) with that assumption held at its low (high) end and every other assumption drawn
  from its range (RUNS draws, the same random draws for every assumption, so differences are not noise).
Ranked by the swing in hours. The top of the list is what pilot weeks 1-2 must measure first.
"""

from __future__ import annotations

import json

import numpy as np

from analysis.data import TARGET_RESOLUTION_H
from analysis.pilot_selection import ASSUMPTIONS, ENHANCED, RESULTS
from analysis.plan_18h import PLANS, company_mean

RUNS = 5000
SEED = 20261202
MONTH6 = set(PLANS["C"][0]) | set(PLANS["C"][1])
LABELS = {
    "handoff_penalty_h": "Extra hours per misroute",
    "misroute_reduction": "Misroute cut",
    "info_completeness_gain": "Handling cut, complete fields",
    "approval_wait_share": "Approval wait share",
    "approval_wait_cut": "Approval wait cut (v1)",
    "approval_wait_cut_v2": "Approval wait cut",
    "zero_touch_h": "Self-fix time",
    "other_capture_rate": "'Other' tickets caught",
    "queue_wait_share": "Queue wait share",
    "queue_wait_cut": "Queue wait cut",
}


def label(key: str) -> str:
    if key in LABELS:
        return LABELS[key]
    kind, _, cat = key.partition("_")
    name = cat.replace("_", " ").capitalize()
    return f"Self-fix share: {name}" if kind == "z" else f"Privileged share: {name}"


def main() -> None:
    ranges = {k: v for k, v in {**ASSUMPTIONS, **ENHANCED}.items() if v[0] != v[1]}
    mid = {k: (lo + hi) / 2 for k, (lo, hi) in {**ASSUMPTIONS, **ENHANCED}.items()}
    base = company_mean(MONTH6, mid, v11=True)
    rng = np.random.default_rng(SEED)
    draws = [{k: float(rng.uniform(lo, hi)) for k, (lo, hi) in {**ASSUMPTIONS, **ENHANCED}.items()} for _ in range(RUNS)]

    def p_below(fixed: dict[str, float]) -> float:
        return float(np.mean([company_mean(MONTH6, {**d, **fixed}, v11=True) < TARGET_RESOLUTION_H for d in draws]))

    p_all = p_below({})
    rows = []
    for k, (lo, hi) in ranges.items():
        m_lo = company_mean(MONTH6, {**mid, k: lo}, v11=True)
        m_hi = company_mean(MONTH6, {**mid, k: hi}, v11=True)
        p_lo, p_hi = p_below({k: lo}), p_below({k: hi})
        rows.append({
            "assumption": k,
            "label": label(k),
            "range": [lo, hi],
            "month6_h_at_low": round(m_lo, 3),
            "month6_h_at_high": round(m_hi, 3),
            "swing_h": round(abs(m_hi - m_lo), 3),
            "p_below_10h_at_low": round(p_lo, 4),
            "p_below_10h_at_high": round(p_hi, 4),
            "p_swing": round(abs(p_hi - p_lo), 4),
        })
    rows.sort(key=lambda r: -r["swing_h"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    out = {
        "plan": "C, month 6 (pilot + wave 2), v1.1 levers",
        "month6_h_all_midpoints": round(base, 3),
        "p_below_10h_all_drawn": round(p_all, 4),
        "runs_per_bar": RUNS,
        "seed": SEED,
        "ranking": rows,
        "p_ranking": [r["assumption"] for r in sorted(rows, key=lambda r: -r["p_swing"])],
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "tornado_month6.json").write_text(json.dumps(out, indent=2))
    print(f"month 6 at midpoints {base:.2f} h; P(<10 h) {p_all:.1%}")
    for r in rows:
        print(f"{r['rank']:>2} {r['label']:<40} {r['month6_h_at_low']:.2f} .. {r['month6_h_at_high']:.2f} h (swing {r['swing_h']:.2f})"
              f"  P {r['p_below_10h_at_low']:.1%} .. {r['p_below_10h_at_high']:.1%}")


if __name__ == "__main__":
    main()

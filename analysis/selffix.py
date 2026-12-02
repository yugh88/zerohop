"""Self-fix check: does the pilot result depend on self-fixes lowering the average?

Run:  python -m analysis.selffix      (writes analysis/results/selffix.json)

Two views, both on the v1.1 model and the same assumption ranges as the deck (20,000 runs):
  people   - mean resolution of the tickets a person handles (self-fixed requests excluded):
             (mean - z * self_fix_h) / (1 - z), where z is the effective self-fix share
  no_self  - the whole pilot result with the self-fix share set to 0 (every request handled)
The committed M1 (all tickets) is unchanged; the people-handled guard is the P90 rounded up to
the next whole hour, the same 9-in-10 rule used for every committed value.
Measurement rule: a self-fix counts as resolved only if the employee confirms it or does not
reopen within 72 h; a reopened self-fix counts at its full time, including the reopen.
"""

from __future__ import annotations

import json
import math

import numpy as np

from analysis.pilot_selection import (
    ASSUMPTIONS,
    ENHANCED,
    RESULTS,
    new_resolution_enhanced,
)

# committed M1, all tickets: read from kpi_tiers.json (run analysis.kpi_tiers first)
PILOT = {k: float(v["committed"]) for k, v in json.loads((RESULTS / "kpi_tiers.json").read_text())["M1"].items()}
RUNS = 20000
SEED = 20261202


def views(key: str, a: dict[str, float]) -> tuple[float, float, float]:
    mean = new_resolution_enhanced(key, a)
    z = min(a.get(f"z_{key}", 0.0), 1 - a.get(f"p_{key}", 0.0))
    people = (mean - z * a["zero_touch_h"]) / (1 - z)
    no_self = new_resolution_enhanced(key, dict(a, **{f"z_{key}": 0.0}))
    return mean, people, no_self


def tiers(v: list[float]) -> dict[str, float]:
    return {q: float(np.percentile(v, p)) for q, p in (("p10", 10), ("p50", 50), ("p90", 90))}


def main() -> None:
    rng = np.random.default_rng(SEED)
    ranges = {**ASSUMPTIONS, **ENHANCED}
    s = {k: {"all": [], "people": [], "no_self": []} for k in PILOT}
    for _ in range(RUNS):
        a = {k: float(rng.uniform(lo, hi)) for k, (lo, hi) in ranges.items()}
        for k in PILOT:
            for name, val in zip(("all", "people", "no_self"), views(k, a), strict=True):
                s[k][name].append(val)
    mid = {k: (lo + hi) / 2 for k, (lo, hi) in ranges.items()}
    out: dict[str, dict] = {}
    for k, commit in PILOT.items():
        guard = float(math.ceil(np.percentile(s[k]["people"], 90)))
        m_all, m_people, m_none = views(k, mid)
        out[k] = {
            "committed_all_h": commit,
            "committed_people_h": guard,
            "midpoint": {"all": m_all, "people": m_people, "no_self": m_none},
            **{name: tiers(v) for name, v in s[k].items()},
            "share_all_meets_commit": float((np.array(s[k]["all"]) <= commit).mean()),
            "share_people_meets_commit": float((np.array(s[k]["people"]) <= commit).mean()),
            "share_no_self_meets_commit": float((np.array(s[k]["no_self"]) <= commit).mean()),
            "share_people_meets_guard": float((np.array(s[k]["people"]) <= guard).mean()),
        }
    out["runs"] = RUNS
    (RESULTS / "selffix.json").write_text(json.dumps(out, indent=2))
    for k in PILOT:
        o = out[k]
        print(f"{k:<20} all {o['all']['p50']:.1f} ({o['all']['p10']:.1f}-{o['all']['p90']:.1f})  "
              f"people {o['people']['p50']:.1f} ({o['people']['p10']:.1f}-{o['people']['p90']:.1f})  "
              f"no self-fix {o['no_self']['p50']:.1f} ({o['no_self']['p10']:.1f}-{o['no_self']['p90']:.1f})  "
              f"guard <= {o['committed_people_h']:.0f} h holds {o['share_people_meets_guard']:.1%}")


if __name__ == "__main__":
    main()

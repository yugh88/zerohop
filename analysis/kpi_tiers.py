"""Committed / Expected / Stretch tiers for every pilot KPI (M1-M6).

Run after analysis.plan_18h:  python -m analysis.kpi_tiers   (writes analysis/results/kpi_tiers.json)

Tier rules
- COMMITTED: what we promise. Beaten in >= ~90% of simulations or by every evidence case;
  for M4 and M6 it is a guardrail (no worse than control) or the stated target.
- EXPECTED: the P50 of the Monte Carlo (analysis/plan_18h.py) or the midpoint of the
  real-data evidence (ml-service/results/real_eval.json).
- STRETCH: the P10 (P90 for "higher is better") or the best realistic evidence case.
  Never presented as a promise.
Every figure here also appears in the KPI_Tiers sheet of the calculations workbook.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from analysis.data import BY_KEY, CATEGORIES
from analysis.pilot_selection import RESULTS

ROOT = Path(__file__).resolve().parents[1]
PILOT = ["vpn_access", "laptop_performance"]

# Human misroute rate for tickets the model does not auto-route (they get one clarifying question
# or go to Service Desk triage with top-3 suggestions). Low end 8%: the best rate people reach today
# when the request type is clear (Password reset). High end 15%: between Email (12%) and Travel (18%),
# deliberately well above 8% because these are exactly the ambiguous tickets the model declined.
HUMAN_MISROUTE = (0.08, 0.15)
# Synthetic evidence: pilot-scope auto-routed share and wrong-team rate of auto-routed tickets, read from
# ml-service's report.json (deterministic training run); 2.8% wrong team on an independent sample (docs/11).
_SYNTH = json.loads((Path(__file__).resolve().parents[1] / "ml-service/zerohop_ml/ml/artifacts/report.json").read_text())["pilot_scope"]
SYNTH_AUTO, SYNTH_WRONG, SYNTH_WRONG_INDEP = _SYNTH["auto_coverage"], 1 - _SYNTH["auto_team_precision"], 0.028
# M6: survey assumptions for the minimum detectable effect.
SURVEY_RESPONSE, CSAT_SD, AB_WEEKS = 0.20, 1.0, 6
Z_ALPHA, Z_POWER = 1.959964, 0.841621


def expected_misroute(auto: float, wrong_auto: float, human: float) -> float:
    """auto-routed share x its wrong-team rate + human-handled share x the human misroute rate."""
    return auto * wrong_auto + (1 - auto) * human


def main() -> None:
    plan = json.loads((RESULTS / "plan_18h.json").read_text())
    real = json.loads((ROOT / "ml-service/results/real_eval.json").read_text())["holdout_80_20"]
    pk, pilot = plan["pilot_kpis"], plan["pilot"]
    h_lo, h_hi = HUMAN_MISROUTE
    h_mid = (h_lo + h_hi) / 2

    # M2: expected pilot misroute rate from evidence
    r_auto, r_wrong = real["auto_route_share"], 1 - real["auto_route_precision"]
    m2 = {
        "human_misroute_range": [h_lo, h_hi],
        "real": {"auto": r_auto, "wrong_auto": r_wrong,
                 "low": expected_misroute(r_auto, r_wrong, h_lo),
                 "mid": expected_misroute(r_auto, r_wrong, h_mid),
                 "high": expected_misroute(r_auto, r_wrong, h_hi)},
        "synthetic": {"auto": SYNTH_AUTO, "wrong_auto": SYNTH_WRONG,
                      "low": expected_misroute(SYNTH_AUTO, SYNTH_WRONG, h_lo),
                      "mid": expected_misroute(SYNTH_AUTO, SYNTH_WRONG, h_mid),
                      "high": expected_misroute(SYNTH_AUTO, SYNTH_WRONG_INDEP, h_hi)},
        "planning_model_pilot_p50": pk["misroute_after"]["p50"],
        "company_today": plan["company_misroute_today"],
        "company_month6_plan_c": plan["plans"]["C"]["misroute"][1],
    }
    m2["committed"] = {"vpn_access": 0.12, "laptop_performance": 0.09}
    m2["expected"] = m2["real"]["mid"]
    m2["stretch"] = m2["synthetic"]["mid"]
    m2["scale_up_floor"] = {k: BY_KEY[k].misroute_pct / 200 for k in PILOT}

    # M3: repeat contacts follow misrouting across the 8 categories (r = 0.93). Scale each pilot
    # category's repeat rate by the fitted line: repeat_new = repeat_today x fit(m_new) / fit(m_today).
    x = np.array([c.misroute_pct / 100 for c in CATEGORIES])
    y = np.array([c.repeat_contact_pct / 100 for c in CATEGORIES])
    slope, intercept = np.polyfit(x, y, 1)

    def repeat_at(key: str, m_new: float) -> float:
        c = BY_KEY[key]
        m0 = c.misroute_pct / 100
        return c.repeat_contact_pct / 100 * (intercept + slope * m_new) / (intercept + slope * m0)

    m3 = {
        "slope": float(slope), "intercept": float(intercept),
        "expected": {k: repeat_at(k, m2["expected"]) for k in PILOT},
        "stretch": {k: repeat_at(k, m2["stretch"]) for k in PILOT},
        "committed_repeat": 0.10,
        "questions_per_ticket_max": {"real": 1 - r_auto, "synthetic": 1 - SYNTH_AUTO},
    }

    # M6: minimum detectable effect on a 1-5 satisfaction score
    n_arm = sum(BY_KEY[k].weekly_volume for k in PILOT) * AB_WEEKS * 0.5 * SURVEY_RESPONSE
    mde = (Z_ALPHA + Z_POWER) * math.sqrt(2 / n_arm) * CSAT_SD

    no_agent = np.array([pk["no_agent_share"][q] for q in ("p10", "p50", "p90")])
    out = {
        "M1": {k: {"today": BY_KEY[k].avg_resolution_h, "committed": {"vpn_access": 11, "laptop_performance": 13}[k],
                   "expected": pilot[k]["v1_1"]["p50"], "stretch": pilot[k]["v1_1"]["p10"], "p90": pilot[k]["v1_1"]["p90"]}
               for k in PILOT},
        "M2": m2,
        "M3": m3,
        "M4": {"today_model": pk["open48_today"]["p50"], "after_model": pk["open48_after"]["p50"],
               "expected_reduction": pk["open48_reduction"]["p50"], "stretch_reduction": pk["open48_reduction"]["p90"],
               "p10_reduction": pk["open48_reduction"]["p10"],
               "method": "lognormal resolution time per category, same CV before and after (CV 0.8-1.5), means from the v1.1 Monte Carlo"},
        "M5": {"fur_today_h": pk["fur_today_h"]["p50"], "fur_after_h": pk["fur_after_h"]["p50"],
               "fur_expected_reduction": pk["fur_reduction"]["p50"], "fur_stretch_reduction": pk["fur_reduction"]["p90"],
               "fur_p10_reduction": pk["fur_reduction"]["p10"], "fur_committed_reduction": 0.30,
               "no_agent_committed": 0.20, "no_agent_expected": float(no_agent[1]), "no_agent_stretch": float(no_agent[2]),
               "no_agent_p10": float(no_agent[0]), "prob_no_agent_at_least_20pct": plan["prob_no_agent_at_least_20pct"]},
        "M6": {"committed_delta": 0.5, "mde": mde, "n_per_arm": n_arm, "survey_response": SURVEY_RESPONSE, "sd": CSAT_SD,
               "expected": None, "note": "no honest model of satisfaction; measured against control"},
        "resolution_path": {
            "committed_plan_c_m6": plan["plans"]["C"]["v1_1"][1],
            "expected_m9": plan["plans"]["D"]["v1_1"][2],
            "plan_d_m6": plan["plans"]["D"]["v1_1"][1],
            "floor": plan["floor"],
        },
    }
    (RESULTS / "kpi_tiers.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("M2", "M3", "M4", "M5", "M6")}, indent=1, default=float)[:4000])


if __name__ == "__main__":
    main()

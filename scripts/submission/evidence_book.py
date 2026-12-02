"""v1.3 evidence round, workbook part: real-data evidence, anchored assumptions, tornado, decision table.

Run from the repo root after the analysis chain (see apply_evidence.py, which calls this first):
    python -m analysis.pilot_selection && python -m analysis.pilot_selection --enhanced && python -m analysis.plan_18h \
        && python -m analysis.levers && python -m analysis.kpi_tiers && python -m analysis.selffix \
        && python -m analysis.tornado_month6 && python -m analysis.handoff_evidence
    (cd ml-service && python -m zerohop_ml.ml.real_evidence)
then recalculate the workbook (LibreOffice).

Every value written here is read from analysis/results/*.json or ml-service/results/*.json; every cited figure
carries its source and URL in the cell next to it. Simulation outputs keep the lilac fill.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from analysis.pilot_selection import ENHANCED

BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
RES = ROOT / "analysis/results"
PLAN = json.loads((RES / "plan_18h.json").read_text())
KPI = json.loads((RES / "kpi_tiers.json").read_text())
SELF = json.loads((RES / "selffix.json").read_text())
LEV = json.loads((RES / "levers.json").read_text())
TOR = json.loads((RES / "tornado_month6.json").read_text())
HAND = json.loads((RES / "handoff_evidence.json").read_text())
REAL = json.loads((ROOT / "ml-service/results/real_evidence.json").read_text())
EVAL = json.loads((ROOT / "ml-service/results/real_eval.json").read_text())
ASSUME = json.loads((RES / "analysis.json").read_text())["assumptions"]

LILAC = PatternFill("solid", fgColor="F3E8FF")
HEAD = PatternFill("solid", fgColor="5C3A2B")
LABEL_FILL = {
    "Real": PatternFill("solid", fgColor="DCEFD9"),
    "Real (published)": PatternFill("solid", fgColor="E6F2E3"),
    "Case data": PatternFill("solid", fgColor="E3ECF7"),
    "Judgement": PatternFill("solid", fgColor="FFF2CC"),
    "Synthetic": PatternFill("solid", fgColor="F3E8FF"),
}
THIN = Border(*(Side(style="thin", color="D8CBC2"),) * 4)
WRAP = Alignment(wrap_text=True, vertical="top")

# --------------------------------------------------------------------------- cited sources (verified 2 Dec 2026)
SRC = {
    "kaggle": "Adison Goh, 'IT Service Ticket Classification Dataset', Kaggle, CC0 · kaggle.com/datasets/adisongoh/it-service-ticket-classification-dataset",
    "zenodo": "L. S. B. Pereira (IFSC), 'Classification of IT Support Tickets', Zenodo, CC BY 4.0 · doi.org/10.5281/zenodo.7648117",
    "uci": "Amaral, Fantinato, Peres, 'Incident management process enriched event log', UCI ML Repository, CC BY 4.0 · doi.org/10.24432/C57S4H",
    "hdi": "J. Rumburg (MetricNet), 'Metric of the Month: User Self-Service', HDI, 2018 · thinkhdi.com/library/supportworld/2018/metric-of-month-user-self-service.aspx",
    "msft": "J. Chen et al., 'An Empirical Investigation of Incident Triage for Online Service Systems', ICSE-SEIP 2019 (Microsoft) · microsoft.com/en-us/research/wp-content/uploads/2019/04/incidenttriage_cameraReady.pdf",
    "happy": "HappySignals x ISG, 'The Global IT Benchmark 2026' (vendor report) · happysignals.com/global-it-benchmark-2026",
    "gartner": "Gartner press release, 19 Aug 2024, survey of ~5,700 customers (customer service, not IT) · gartner.com/en/newsroom/press-releases/2024-08-19-gartner-survey-finds-only-14-percent-of-customer-service-issues-are-fully-resolved-in-self-service",
    "volvo": "A. D. Bautista et al., 'Process Mining in IT Incident Management: A Case Study at Volvo Belgium', BPIC 2013, CEUR-WS Vol-1052 · ceur-ws.org/Vol-1052/paper2.pdf",
}


def pc(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def fl(x: float) -> str:
    """Model metric as a percent with one decimal, never rounded up (as in check_submission.floor1)."""
    import math
    return f"{math.floor(x * 1000 + 1e-9) / 10:.1f}%"


def h1(x: float) -> str:
    return f"{x:.1f} h"


def put(ws, ref: str, value, fill: PatternFill | None = None, bold: bool = False, fmt: str | None = None, color: str | None = None) -> None:
    c = ws[ref]
    c.value = value
    c.font = Font(name="Arial", size=10, bold=bold, color=color or ("FFFFFF" if fill is HEAD else "2A1E18"))
    c.alignment = WRAP
    if fill is not None:
        c.fill = fill
    if fmt:
        c.number_format = fmt


# --------------------------------------------------------------------------- numbers used in several places
k_pilot = REAL["kaggle"]["pilot_type_tickets"]
k_all = REAL["kaggle"]["all_tickets"]
z_oof = REAL["zenodo"]["out_of_fold_5"]
z_pub = REAL["zenodo"]["publisher_split"]
ood = REAL["out_of_domain"]
ho = EVAL["holdout_80_20"]
WT = "human_0.115"
pilot_misroute = (512 + 336) / 3000  # case table: VPN + laptop misroutes / volume
real_cut_lo = 1 - KPI["M2"]["real"]["high"] / pilot_misroute
real_cut_hi = 1 - KPI["M2"]["real"]["low"] / pilot_misroute
other_auto_right = k_pilot["model"]["auto_route_share"] * k_pilot["model"]["auto_route_precision"]
z_range = ASSUME["z_laptop_performance"]
q_range = ENHANCED["queue_wait_share"]
rank = {r["assumption"]: r for r in TOR["ranking"]}
top3 = TOR["ranking"][:3]

BASIS = {  # row: (basis text, label)
    5: ((f"Judgement, kept low on purpose. A real ServiceNow log goes with +{HAND['extra_h_per_reassignment_fixed_effects']:.0f} h per "
        f"reassignment (same category, priority and channel), close to the case table's ~57 h slope; both mix in harder tickets, so "
        f"neither is the cost of a misroute. A higher value would raise the saving (Evidence rows 60+)."), ("Judgement", "Judgement")),
    6: ((f"Judgement, below the real-data figure: 69.1% of real public tickets routed alone at 96.3% precision, with people at 8–15% "
        f"on the rest, gives a {real_cut_lo:.0%}–{real_cut_hi:.0%} cut from today's {pilot_misroute:.0%} (KPI_Tiers rows 23–25)."), ("Judgement", "Judgement")),
    7: ((f"Judgement, bounded by real data: in a real ServiceNow log {pc(HAND['open_hours_share_by_state']['Awaiting User Info'], 0)} of "
        f"open hours wait on the user and {pc(HAND['share_entering_awaiting_user_info'], 0)} of incidents enter that state. Ranked #{rank['info_completeness_gain']['rank']} "
        f"for month 6: measured first."), ("Judgement", "Judgement")),
    8: ("Judgement. No open dataset with approval timestamps was found; measured from approval timestamps in week 1.", ("Judgement", "Judgement")),
    9: ("Judgement (v1 only; not used in the v1.1 results).", ("Judgement", "Judgement")),
    10: ("Judgement; higher than v1 because it adds approve-from-notification, a 4 h reminder and a backup approver.", ("Judgement", "Judgement")),
    11: ("Judgement.", ("Judgement", "Judgement")),
    12: ((f"Judgement. Real proxy: on {k_pilot['tickets']} public tickets that read as VPN or laptop problems the model routed "
         f"{other_auto_right:.0%} alone and right, {fl(k_pilot['model']['accuracy'])} right overall. Ranked #{rank['other_capture_rate']['rank']}."), ("Judgement", "Judgement")),
    13: ((f"Low end from real data: in a real ServiceNow log {pc(HAND['open_hours_share_by_state']['New'], 0)} of open hours are 'New' "
         f"(not yet picked up), {pc(HAND['new_share_of_new_plus_active'], 0)} of the hours the desk holds the ticket; queueing inside "
         f"'Active' can't be separated, so the high end is judgement. Was 40–60%."), ("Real", "Judgement")),
    14: ("Our queue simulation: wait −8% to −31% depending on load (Evidence!F33:F37).", ("Synthetic", "Synthetic")),
    15: ("Judgement; the benchmark says most self-resolved incidents are password resets.", ("Judgement", "Judgement")),
    16: (("Benchmark: the average desk self-resolves 8.9% of incidents, the best 48% (MetricNet via HDI, 2018). Low end = that average, "
         "high end judgement (about half the best). Was 12–25%."), ("Real (published)", "Judgement")),
    17: (("Same benchmark (8.9% average, best 48%). Low end = average, high end judgement. Was 20–40%; the people-handled check "
         "(Projection rows 23–29) shows the result without self-fixes."), ("Real (published)", "Judgement")),
    18: ("Same benchmark (8.9% average, best 48%). Was 20–40%.", ("Real (published)", "Judgement")),
    19: ("Same benchmark (8.9% average, best 48%). Was 30–50%.", ("Real (published)", "Judgement")),
    20: ("Judgement, below the 8.9% benchmark average: regulated access.", ("Judgement", "Judgement")),
    21: ("Same benchmark (8.9% average, best 48%). Was 20–35%.", ("Real (published)", "Judgement")),
    22: ("Judgement, below the 8.9% benchmark average: mixed tickets.", ("Judgement", "Judgement")),
    23: ("Judgement.", ("Judgement", "Judgement")),
    24: ("Judgement.", ("Judgement", "Judgement")),
    25: ("Judgement: every finance access request is an access grant.", ("Judgement", "Judgement")),
    26: ("Judgement.", ("Judgement", "Judgement")),
    28: ("Judgement (reasons on Scoring!K5:K12); tested ±0.15 with random weights: VPN + Laptop first in 92%.", ("Judgement", "Judgement")),
    29: (("Judgement inside the case table: Password reset's 8% to midway between Email 12% and Travel 18%. Ceiling = today's rate in "
         "the pilot categories (VPN 32%, laptop 24%). Real logs count reassignments, not misroutes (49% in the UCI log; 4–92% across "
         "20 Microsoft services). Breach: laptop above 21%, VPN above 31%."), ("Case data", "Case data")),
}


def assumptions(wb) -> None:
    ws = wb["Assumptions"]
    for row in (16, 17, 18, 19, 21):
        ws[f"B{row}"].value, ws[f"C{row}"].value = z_range
    ws["B13"].value, ws["C13"].value = q_range
    ws["E6"].value = "Relative cut in misrouting from text intake + classifier + asking · offline eval week 2, Silent trial weeks 3–4"
    ws["E12"].value = "Share of 'Other' tickets of a treated type caught by the classifier · classify historical 'Other' in week 2"
    ws["A2"].value = ("Each is a range (uniform in the Monte Carlo); midpoints drive the deterministic sheets. Column F says why each "
                      "range was chosen; columns G and H label the evidence for the low and the high end: Real (measured on public data), Real (published) (a cited "
                      "benchmark), Case data, Synthetic (our simulation) or Judgement (ours). All are measured in pilot weeks 1–2.")
    put(ws, "G4", "Low end: evidence", HEAD, bold=True)
    put(ws, "H4", "High end: evidence", HEAD, bold=True)
    ws.column_dimensions["G"].width = ws.column_dimensions["H"].width = 16
    for row, (text, (lo, hi)) in BASIS.items():
        ws[f"F{row}"].value = text
        ws[f"F{row}"].alignment = WRAP
        put(ws, f"G{row}", lo, LABEL_FILL[lo])
        put(ws, f"H{row}", hi, LABEL_FILL[hi])


def projection(wb) -> None:
    ws = wb["Projection"]
    for row, key in ((16, "vpn_access"), (17, "laptop_performance")):
        p = PLAN["pilot"][key]
        for col, v in zip("CDEFGH", [p["v1"]["p10"], p["v1"]["p50"], p["v1"]["p90"], p["v1_1"]["p10"], p["v1_1"]["p50"], p["v1_1"]["p90"]]):
            ws[f"{col}{row}"].value = v
    for row, key in ((28, "vpn_access"), (29, "laptop_performance")):
        s = SELF[key]
        vals = [s["all"]["p10"], s["all"]["p50"], s["all"]["p90"], s["people"]["p10"], s["people"]["p50"], s["people"]["p90"],
                s["no_self"]["p10"], s["no_self"]["p50"], s["no_self"]["p90"], s["share_people_meets_guard"]]
        for col, v in zip("BCDEFGHIJK", vals):
            ws[f"{col}{row}"].value = round(v, 4)
    ws["H23"].value = SELF["vpn_access"]["committed_people_h"]
    ws["H24"].value = SELF["laptop_performance"]["committed_people_h"]


def _plan_cell(w: dict) -> str:
    p = w["prob_below_target"]
    return f"{w['p50']:.1f} h · {'> 99.9%' if p >= 0.9995 else pc(p)}"


def rollout(wb) -> None:
    ws = wb["Rollout"]
    plan = None
    for row in range(1, ws.max_row + 1):
        a = ws[f"A{row}"].value
        if isinstance(a, str) and a.startswith("Plan ") and " · " in a and len(a.split(" · ")[0]) <= 7:
            plan = a.split(" · ")[0].replace("Plan ", "").strip()
        if not isinstance(a, str) or plan not in PLAN["plans"]:
            continue
        v11, v1 = PLAN["plans"][plan]["v1_1"], PLAN["plans"][plan]["v1"]
        if a.startswith("Monte Carlo v1.1: P50"):
            for col, w in zip("IJK", v11):
                ws[f"{col}{row}"].value = _plan_cell(w)
        elif a.startswith("Monte Carlo v1: P50"):
            for col, w in zip("IJK", v1):
                ws[f"{col}{row}"].value = _plan_cell(w)
        elif a.startswith("Monte Carlo v1.1: P10"):
            for col, w in zip("IJK", v11):
                ws[f"{col}{row}"].value = h1(w["p10"])
    c, c2 = PLAN["plans"]["C"]["v1_1"], PLAN["plans"]["C2"]["v1_1"]
    ws["B57"].value, ws["B58"].value, ws["B59"].value = c[1]["prob_below_target"], c2[1]["prob_below_target"], c[2]["prob_below_target"]
    f = PLAN["floor"]
    ws["I123"].value = f"{f['p50']:.1f} h ({f['p10']:.1f}–{f['p90']:.1f})"
    for row, plan in ((128, "C"), (129, "D")):
        for col, w in zip("BCD", PLAN["plans"][plan]["misroute"]):
            ws[f"{col}{row}"].value = round(w["p50"], 6)
    ws["B130"].value, ws["C130"].value, ws["D130"].value = (
        f"{pc(w['p10'])} · {pc(w['p90'])}" for w in PLAN["plans"]["C"]["misroute"])


def value(wb) -> None:
    ws = wb["Value"]
    w = PLAN["waiting_hours_removed_per_week"]
    ws["B7"].value = round(w["p50"])
    ws["A7"].value = f"…Monte Carlo P50 (P10–P90 {w['p10']:,.0f}–{w['p90']:,.0f}), analysis/plan_18h.py"


def kpi(wb) -> None:
    ws = wb["KPI_Tiers"]
    m2, m4, m5 = KPI["M2"], KPI["M4"], KPI["M5"]
    ws["A29"].value = "Stretch = real-data low case (people at 8%); synthetic rows 19–21 are a stress-test reference only"
    ws["B29"].value = "=B25"
    ws["B31"].value = round(m2["planning_model_pilot_p50"], 6)
    cm6 = PLAN["plans"]["C"]["misroute"][1]
    ws["B33"].value, ws["C33"].value = round(cm6["p50"], 6), f"{pc(cm6['p10'])}–{pc(cm6['p90'])}"
    ws["B53"].value, ws["C53"].value = round(m4["today_model"], 6), round(m4["after_model"], 6)
    ws["B54"].value, ws["C54"].value, ws["D54"].value = (round(m4[k], 6) for k in ("p10_reduction", "expected_reduction", "stretch_reduction"))
    ws["B61"].value, ws["C61"].value = round(m5["fur_today_h"], 5), round(m5["fur_after_h"], 6)
    ws["B62"].value, ws["C62"].value, ws["D62"].value = (round(m5[k], 6) for k in ("fur_p10_reduction", "fur_expected_reduction", "fur_stretch_reduction"))
    ws["B63"].value = m5["fur_committed_reduction"]
    ws["B65"].value, ws["C65"].value, ws["D65"].value = (round(m5[k], 6) for k in ("no_agent_p10", "no_agent_expected", "no_agent_stretch"))
    ws["B66"].value, ws["C66"].value = m5["no_agent_committed"], round(m5["prob_no_agent_at_least_committed"], 5)
    ws["A66"].value = ("Committed no-support analyst share · probability it is met (v1.3: 20% held in only "
                       f"{pc(m5['prob_no_agent_at_least_20pct'], 0)} of simulations after the benchmark anchor, so it moved to the P10)")
    rp = KPI["resolution_path"]
    c = PLAN["plans"]["C"]["v1_1"]
    ws["A78"].value = "Plan C, month 6: likely value (P50) and P(< 10 h). v1.3: below 90%, so no longer the commitment"
    ws["B78"].value, ws["C78"].value = round(c[1]["p50"], 6), round(c[1]["prob_below_target"], 4)
    ws["A79"].value = "Committed: plan C, month 9 (all live): P50 · P(< 10 h) in column C"
    ws["B79"].value, ws["C79"].value = round(c[2]["p50"], 6), round(c[2]["prob_below_target"], 4)
    ws["B80"].value = round(c[2]["p10"], 6)
    ws["B81"].value = round(rp["plan_d_m6"]["p50"], 6)
    ws["B82"].value, ws["C82"].value = round(rp["floor"]["p50"], 6), f"P10–P90 {rp['floor']['p10']:.1f}–{rp['floor']['p90']:.1f} h"
    ws["B86"].value, ws["C86"].value = KPI["M1"]["vpn_access"]["committed"], KPI["M1"]["laptop_performance"]["committed"]
    ws["A86"].value = "Committed (VPN · Laptop) = Monte Carlo P90 rounded up, or the v1.2 value if it still holds 9 in 10"
    for row, k in zip(range(99, 104), ["self_fix", "info", "queue", "routing", "approval"]):
        ws[f"B{row}"].value = round(LEV["shapley_hours"][k], 1)
    for ref in ("B31", "B33", "B53", "C53", "B54", "C54", "D54", "B61", "C61", "B62", "C62", "D62", "B65", "C65", "D65", "C66",
                "B78", "C78", "B79", "C79", "B80", "B81", "B82"):
        ws[ref].fill = LILAC


def evidence(wb) -> None:
    ws = wb["Evidence"]
    ws["A2"].value = ("v1.3: real data first (rows 51–90). The synthetic history in rows 4–27 is used only for volume and stress "
                      "testing; no headline number rests on it.")
    ws["A4"].value = "Synthetic stress test only: classifier on 36,000 generated tickets (ml-service/zerohop_ml/ml/train.py)"
    r = 51
    for row in ws.iter_rows(min_row=r, max_row=ws.max_row):
        for cell in row:
            cell.value = None
    put(ws, f"A{r}", "Real-data evidence (v1.3) · ml-service/zerohop_ml/ml/real_evidence.py, analysis/handoff_evidence.py", bold=True)
    r += 1
    put(ws, f"A{r}", "Protocol: 5-fold stratified out-of-fold, seed 7, production model settings; keyword rules learned on the same "
        "training folds; filters and label mapping written down in ml-service/zerohop_ml/ml/evidence_config.json.")
    r += 2
    head = ["Test", "Tickets", "Accuracy", "Routed alone", "Right when routed alone", "Calibration error", "Wrong team: model",
            "Wrong team: keyword rules", "Model better by (pts)", "Rules at model's coverage: better by (pts)"]
    for i, t in enumerate(head):
        put(ws, f"{chr(65 + i)}{r}", t, HEAD, bold=True)
    rows = [
        ("Kaggle, all tickets (" + SRC["kaggle"].split(",")[0] + ")", k_all),
        ("Kaggle, pilot-type tickets (VPN / remote access, laptop performance)", k_pilot),
        ("Kaggle, pilot-type tickets, strict filter", REAL["kaggle"]["pilot_type_tickets_strict_filter"]),
        ("Kaggle, VPN / remote access only (too few for a fair test)", REAL["kaggle"]["vpn_remote_access"]),
        ("Kaggle, laptop performance only", REAL["kaggle"]["laptop_performance"]),
        ("Zenodo, second company, all tickets", z_oof),
    ]
    for name, s in rows:
        r += 1
        w = s["wrong_team"][WT]
        vals = [name, s["tickets"], s["model"]["accuracy"], s["model"]["auto_route_share"], s["model"]["auto_route_precision"],
                s["model"]["ece"], w["model"], w["keyword_rules"], w["model_better_by_pp"] / 100,
                w["model_better_than_coverage_matched_rules_pp"] / 100]
        for i, v in enumerate(vals):
            put(ws, f"{chr(65 + i)}{r}", v, LILAC if i else None, fmt="0.0%" if 2 <= i else ("#,##0" if i == 1 else None))
    r += 1
    put(ws, f"A{r}", f"Wrong team = routed alone to the wrong team, plus tickets left to people at {float(WT.split('_')[1]):.1%} (the human "
        "rate midpoint). 95% intervals and the 8% / 15% cases are in ml-service/results/real_evidence.json.")
    r += 2
    put(ws, f"A{r}", "Second real dataset, publisher's own train / test split", bold=True)
    r += 1
    for i, t in enumerate(["Test", "Tickets", "Accuracy", "Routed alone", "Right when routed alone", "Calibration error", "Publisher's own model"]):
        put(ws, f"{chr(65 + i)}{r}", t, HEAD, bold=True)
    r += 1
    for i, v in enumerate(["Zenodo test split", z_pub["test"], z_pub["accuracy"], z_pub["auto_route_share"], z_pub["auto_route_precision"],
                           z_pub["ece"], z_pub["publisher_reported_accuracy"]]):
        put(ws, f"{chr(65 + i)}{r}", v, LILAC if i else None, fmt="0.0%" if i >= 2 else None)
    r += 2
    put(ws, f"A{r}", "Out-of-domain: train on one real dataset, test on the other (3 label pairs that mean the same thing)", bold=True)
    r += 1
    for i, t in enumerate(["Test", "Tickets", "Accuracy", "Accuracy, shared labels only", "Routed alone", "Right when routed alone"]):
        put(ws, f"{chr(65 + i)}{r}", t, HEAD, bold=True)
    for name, s in [("Trained on Kaggle, tested on Zenodo", ood["kaggle_to_zenodo"]),
                    ("In-domain reference: Zenodo on Zenodo (out-of-fold)", ood["in_domain_zenodo_shared_labels"]),
                    ("Trained on Zenodo, tested on Kaggle", ood["zenodo_to_kaggle"]),
                    ("In-domain reference: Kaggle on Kaggle (out-of-fold)", ood["in_domain_kaggle_shared_labels"])]:
        r += 1
        vals = [name, s["tickets"], s["accuracy_all_labels"], s["accuracy_shared_labels_only"], s["auto_route_share"], s.get("auto_route_precision")]
        for i, v in enumerate(vals):
            put(ws, f"{chr(65 + i)}{r}", v if v is not None else "—", LILAC if i else None, fmt="0.0%" if i >= 2 else ("#,##0" if i == 1 else None))
    r += 2
    put(ws, f"A{r}", "Hand-offs and waiting in a real ServiceNow log (" + SRC["uci"] + ")", bold=True)
    hand = [
        ("Incidents with a resolution time", HAND["dataset"]["incidents_with_resolution_time"], "#,##0"),
        ("Reassigned at least once (not the same as misrouted: includes planned escalation)", HAND["reassigned_at_least_once"], "0.0%"),
        ("Reassigned two or more times", HAND["reassigned_two_or_more"], "0.0%"),
        ("Extra hours per reassignment, same category / priority / channel (association, not cause)",
         HAND["extra_h_per_reassignment_fixed_effects"], "0.0"),
        ("One vs no reassignment, same stratum: extra median hours", HAND["one_vs_no_reassignment_within_strata"]["median_extra_h"], "0.0"),
        ("Share of open hours: New (not yet picked up)", HAND["open_hours_share_by_state"]["New"], "0.0%"),
        ("Share of open hours: Awaiting User Info", HAND["open_hours_share_by_state"]["Awaiting User Info"], "0.0%"),
        ("Share of open hours: Active", HAND["open_hours_share_by_state"]["Active"], "0.0%"),
        ("New as a share of hours the desk holds the ticket (New + Active)", HAND["new_share_of_new_plus_active"], "0.0%"),
        ("Median resolution (h); mean (h)", f"{HAND['resolution_h']['median']} h; {HAND['resolution_h']['mean']} h", None),
    ]
    for label, v, fmt in hand:
        r += 1
        put(ws, f"A{r}", label)
        put(ws, f"B{r}", v, LILAC, fmt=fmt)
    ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width or 0, 58)


def tornado_sheet(wb) -> None:
    if "Tornado" in wb.sheetnames:
        del wb["Tornado"]
    ws = wb.create_sheet("Tornado", index=wb.sheetnames.index("KPI_Tiers") + 1)
    put(ws, "A1", "Which single assumption moves the month-6 result most (plan C, pilot + wave 2) · analysis/tornado_month6.py", bold=True)
    put(ws, "A2", (f"Each assumption at its low and high end, every other at its midpoint (month-6 mean at all midpoints "
                   f"{TOR['month6_h_all_midpoints']:.2f} h). P(< 10 h): that assumption fixed, the rest drawn, {TOR['runs_per_bar']:,} "
                   f"shared draws (all drawn: {pc(TOR['p_below_10h_all_drawn'])}). Top 3 are measured first (Decision_Table)."))
    ws.merge_cells("A2:J2")
    ws.row_dimensions[2].height = 42
    head = ["Rank", "Assumption", "Range", "Month 6 at low (h)", "Month 6 at high (h)", "Swing (h)", "P(< 10 h) at low",
            "P(< 10 h) at high", "Low − midpoint (h)", "High − midpoint (h)"]
    for i, t in enumerate(head):
        put(ws, f"{chr(65 + i)}4", t, HEAD, bold=True)
    rows = [r for r in TOR["ranking"] if r["swing_h"] > 0.005]
    base = TOR["month6_h_all_midpoints"]
    for j, t in enumerate(rows, start=5):
        lo, hi = t["range"]
        fmt_r = f"{lo:g}–{hi:g} h" if t["assumption"].endswith("_h") else f"{lo:.0%}–{hi:.0%}"
        vals = [t["rank"], t["label"], fmt_r, t["month6_h_at_low"], t["month6_h_at_high"], t["swing_h"],
                t["p_below_10h_at_low"], t["p_below_10h_at_high"], f"=D{j}-{base}", f"=E{j}-{base}"]
        for i, v in enumerate(vals):
            fmt = {3: "0.00", 4: "0.00", 5: "0.00", 6: "0.0%", 7: "0.0%", 8: "+0.00;-0.00", 9: "+0.00;-0.00"}.get(i)
            put(ws, f"{chr(65 + i)}{j}", v, LILAC if 3 <= i <= 7 else None, fmt=fmt)
    last = 4 + len(rows)
    zero = [r["label"] for r in TOR["ranking"] if r["swing_h"] <= 0.005]
    put(ws, f"A{last + 1}", "No effect at month 6: " + "; ".join(zero) + ". The human misroute rate moves M2, not hours (KPI_Tiers rows 88–91).")
    ws.merge_cells(f"A{last + 1}:J{last + 1}")
    ws.row_dimensions[last + 1].height = 30
    ws["A1"].alignment = Alignment(wrap_text=False, vertical="top")
    ws.column_dimensions["B"].width = 38
    for col in "ACDEFGHIJ":
        ws.column_dimensions[col].width = 13
    chart = BarChart()
    chart.type = "bar"
    chart.grouping = "clustered"
    chart.overlap = 100
    chart.title = "Month-6 company mean: change from the midpoint result (h)"
    chart.y_axis.title = "hours vs midpoint (negative = better)"
    chart.x_axis.title = None
    data = Reference(ws, min_col=9, max_col=10, min_row=4, max_row=last)
    cats = Reference(ws, min_col=2, min_row=5, max_row=last)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.x_axis.scaling.orientation = "maxMin"
    chart.series[0].graphicalProperties.solidFill = "B5651D"
    chart.series[1].graphicalProperties.solidFill = "5C3A2B"
    for ser in chart.series:
        ser.invertIfNegative = False  # otherwise the 'high end' bars (negative) are drawn white
    chart.x_axis.tickLblPos = "low"  # category names at the left edge, clear of the bars
    chart.height, chart.width = 11, 22
    chart.roundedCorners = False
    chart.legend.position = "b"
    chart.legend.overlay = False
    chart.title.overlay = False
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    ws.add_chart(chart, f"A{last + 3}")


DECISIONS = [
    # assumption, measure, system, carry on, change plan, the change, when
    (f"1 · Handling cut from complete fields ({ASSUME['info_completeness_gain'][0]:.0%}–{ASSUME['info_completeness_gain'][1]:.0%})",
     "Share of open hours waiting on the employee; 'info requested' loops per ticket", "ITSM state history (timestamps)",
     "≥ 10% of pilot ticket hours wait on the employee", "< 10%",
     "Set the lever to the measured share, re-run month 6, move effort to approvals and queue order", "Week 2"),
    (f"2 · 'Other' tickets of pilot type caught ({ASSUME['other_capture_rate'][0]:.0%}–{ASSUME['other_capture_rate'][1]:.0%})",
     "Share of historical 'Other' tickets of VPN / laptop type the model routes right (final team as truth)", "ITSM text + final resolving team",
     "≥ 50%", "< 50%", "Other stays in human triage with top-3 suggestions; plan D off; re-run months 6 and 9", "Week 2"),
    ("3 · Queue wait share (25–60%)", "Unassigned and queued time ÷ open time, pilot categories", "Assignment timestamps",
     "≥ 25%", "< 25%", "Drop quickest-first order from the projection (v1 values) and say so", "Week 2"),
    ("Model vs simple baseline", "Precision of tickets routed alone; wrong-team rate vs form + keyword rules", "Week-2 replay, then Silent trial",
     "≥ 95% precision and ≥ 5 points fewer wrong-team tickets", "Either fails in a category", "That category runs on form + keyword rules only",
     "Week 2, confirmed weeks 3–4"),
    ("Human misroute rate (8–15%)", "Re-routes of tickets people triaged, by reason code", "ITSM reassignment log (Assist)",
     "≤ 15%", "> 21% (laptop) or > 31% (VPN): M2 commitment breached", "Keep that category in Assist, raise thresholds, ask one more question",
     "Week 6"),
    (f"Self-fix share ({z_range[0]:.0%}–{z_range[1]:.0%})", "Guided fixes confirmed or not reopened within 72 h", "Self-service portal + ITSM",
     f"≥ {z_range[0]:.0%}", f"< {z_range[0]:.0%}", "Drop self-fixes from the headline; commit only the people-handled times (≤ 12 h · ≤ 17 h)", "Week 6"),
    ("Pilot result (M1, M2)", "A/B by employee: resolution time and wrong-team rate", "ITSM, both arms",
     "M1 and M2 meet committed; M4 no worse", "Misrouting not halved (16% · 12%) or M4 worse",
     "Stop or adjust within wave-2 time (fallback table, report section 8)", "Week 12"),
]


def decision_sheet(wb) -> None:
    if "Decision_Table" in wb.sheetnames:
        del wb["Decision_Table"]
    ws = wb.create_sheet("Decision_Table", index=wb.sheetnames.index("Tornado") + 1)
    put(ws, "A1", "What we measure, where, and what each number means for the plan (tripwires: week 2, week 6, week 12)", bold=True)
    put(ws, "A2", "Rows 1–3 are the top 3 of the Tornado sheet. Breach thresholds come from KPI_Tiers!B91:C91.")
    for i, t in enumerate(["Assumption", "What we measure", "From which system", "Carry on if", "Change plan if", "The change", "Tripwire"]):
        put(ws, f"{chr(65 + i)}4", t, HEAD, bold=True)
    for j, row in enumerate(DECISIONS, start=5):
        for i, v in enumerate(row):
            put(ws, f"{chr(65 + i)}{j}", v)
    for col, w in zip("ABCDEFG", (30, 34, 24, 24, 24, 40, 14)):
        ws.column_dimensions[col].width = w


EVIDENCE_ROWS = [
    # claim, evidence, label, source and licence, size
    ("The model routes pilot-type tickets well",
     f"{fl(k_pilot['model']['accuracy'])} right; {fl(k_pilot['model']['auto_route_share'])} routed alone, {fl(k_pilot['model']['auto_route_precision'])} of those right; calibration error {fl(k_pilot['model']['ece'])}",
     "Real", SRC["kaggle"], f"{k_pilot['tickets']} of 47,837 tickets (filter: ~9 of 20 sampled clearly pilot-type)"),
    ("The precision guard holds on all tickets", f"{fl(ho['auto_route_share'])} routed alone at {fl(ho['auto_route_precision'])} (80/20); 5-fold {fl(k_all['model']['auto_route_share'])} at {fl(k_all['model']['auto_route_precision'])}",
     "Real", SRC["kaggle"], "47,837 tickets"),
    ("The model beats simple keyword rules by ≥ 5 points (the gate)",
     (f"Holds on one dataset, fails on the other. Rules routing the same share of tickets alone: model "
      f"{k_pilot['wrong_team'][WT]['model_better_than_coverage_matched_rules_pp']:.1f} points fewer wrong-team tickets (pilot-type, Kaggle); "
      f"only {z_oof['wrong_team'][WT]['model_better_than_coverage_matched_rules_pp']:.1f} points (second company)"),
     "Real", SRC["kaggle"] + "; " + SRC["zenodo"], f"{k_pilot['tickets']} and {z_oof['tickets']:,} tickets"),
    ("It works on a second company's tickets", f"{fl(z_pub['accuracy'])} right (publisher's model 79%); only {fl(z_pub['auto_route_share'])} routed alone, {fl(z_pub['auto_route_precision'])} right",
     "Real", SRC["zenodo"], "2,229 tickets"),
    ("It transfers to another company without retraining",
     (f"No: {fl(ood['kaggle_to_zenodo']['accuracy_all_labels'])} vs {fl(ood['in_domain_zenodo_shared_labels']['accuracy_all_labels'])} in-domain; "
     f"right when routed alone {fl(ood['kaggle_to_zenodo']['auto_route_precision'])}, below the 95% guard"),
     "Real", "Both datasets above", f"{ood['kaggle_to_zenodo']['tickets']} tickets"),
    ("A hand-off costs time", (f"+{HAND['extra_h_per_reassignment_fixed_effects']:.0f} h per reassignment (same category, priority, channel; association); "
     f"{pc(HAND['reassigned_at_least_once'], 0)} reassigned at least once"), "Real", SRC["uci"], "24,918 incidents"),
    ("Waiting is a large share of open time", (f"{pc(HAND['open_hours_share_by_state']['Awaiting User Info'], 0)} of open hours waiting on the user; "
     f"{pc(HAND['open_hours_share_by_state']['New'], 0)} not yet picked up"), "Real", SRC["uci"], "141,712 events"),
    ("Self-fix share", "Average desk 8.9% of incidents, best 48%, mostly password resets", "Real (published)", SRC["hdi"], "MetricNet database (size not stated)"),
    ("Self-service resolves few issues (context)", "14% fully resolved in self-service; customer service, not IT", "Real (published)", SRC["gartner"], "~5,700 customers"),
    ("Reassignment is common in industry", "4.11%–91.58% of incidents reassigned at least once across 20 services", "Real (published)", SRC["msft"], "20 online services"),
    ("Reassignment rate (vendor claim)", "13.3% of tickets reassigned 2+ times", "Real (published)", SRC["happy"] + " · vendor claim", "860k incidents"),
    ("Misroute, volume, hours by category", "24.4% misrouted, 18 h stated mean, the 8-category table", "Case data", "Case study brief", "12,000 tickets a week"),
    ("Queue order cuts waiting", "Wait −8% to −31% depending on load", "Synthetic", "analysis/queue_sim.py (our simulation)", "5 support analysts, 3 loads"),
    ("Volume and stress testing", "Generated tickets, used only for volume and stress testing", "Synthetic", "ml-service/zerohop_ml/ml/synth.py", "36,000 generated tickets"),
    ("Projected hours, month 6 / 9", f"{PLAN['plans']['C']['v1_1'][1]['p50']:.1f} h / {PLAN['plans']['C']['v1_1'][2]['p50']:.1f} h; ranges partly judgement, partly anchored (Assumptions!G)",
     "Judgement", "analysis/plan_18h.py over the Assumptions ranges", "20,000 runs"),
    ("Feasibility, approval waiting, privileged share, handling cut", "Stated ranges with reasons", "Judgement", "Assumptions sheet, Scoring!K5:K12", "—"),
]


def evidence_table_sheet(wb) -> None:
    if "Evidence_Table" in wb.sheetnames:
        del wb["Evidence_Table"]
    ws = wb.create_sheet("Evidence_Table", index=wb.sheetnames.index("Evidence") + 1)
    put(ws, "A1", "Evidence table: every claim, its evidence, and whether it is real data, synthetic or judgement", bold=True)
    put(ws, "A2", "Labels: Real (measured by our scripts on public data) · Real (published) (cited, not re-measured) · Case data · "
        "Synthetic (our simulation or generated data) · Judgement (ours). Sources checked 2 Dec 2026.")
    for i, t in enumerate(["Claim", "Evidence", "Label", "Source and licence", "Size"]):
        put(ws, f"{chr(65 + i)}4", t, HEAD, bold=True)
    for j, row in enumerate(EVIDENCE_ROWS, start=5):
        for i, v in enumerate(row):
            put(ws, f"{chr(65 + i)}{j}", v, LABEL_FILL[v] if i == 2 else None)
    j = 5 + len(EVIDENCE_ROWS) + 1
    put(ws, f"A{j}", "Not used: BPI Challenge 2013 (Volvo IT) and 2014 (Rabobank) incident logs. Their 4TU terms allow non-commercial use "
        "only, which is unclear for a company case study, so they were left out.")
    for col, w in zip("ABCDE", (34, 52, 14, 60, 26)):
        ws.column_dimensions[col].width = w


def readme(wb) -> None:
    ws = wb["README"]
    rows = {"Evidence_Table": "Every claim with its evidence, labelled Real / Real (published) / Case data / Synthetic / Judgement, with sources and licences.",
            "Tornado": "Which single assumption moves the month-6 result and P(< 10 h) most; native bar chart.",
            "Decision_Table": "For each top assumption: what we measure, from which system, carry-on and change-plan numbers, tripwire week."}
    have = {ws[f"A{r}"].value for r in range(12, 40)}
    r = max(rr for rr in range(12, 40) if ws[f"A{rr}"].value and rr < 23) + 1
    for name, text in rows.items():
        if name in have:
            continue
        ws.insert_rows(r)
        ws[f"A{r}"].value, ws[f"B{r}"].value = name, text
        ws[f"A{r}"].font = Font(name="Arial", size=10, bold=True)
        ws[f"B{r}"].font = Font(name="Arial", size=10)
        r += 1
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("Classifier evaluation (synthetic"):
                c.value = "Real-data evidence first (public tickets, a ServiceNow log), then the synthetic stress test and the queue simulation."


def main() -> None:
    wb = openpyxl.load_workbook(BOOK)
    assumptions(wb)
    projection(wb)
    rollout(wb)
    value(wb)
    kpi(wb)
    evidence(wb)
    evidence_table_sheet(wb)
    tornado_sheet(wb)
    decision_sheet(wb)
    readme(wb)
    wb.save(BOOK)
    print("workbook: v1.3 evidence applied")


if __name__ == "__main__":
    main()

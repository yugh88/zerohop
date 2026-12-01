"""Add plan D, the floor, the misroute path and the KPI_Tiers sheet to the calculations workbook.

Run from the repo root after analysis.plan_18h and analysis.kpi_tiers:
    python scripts/submission/build_workbook_tiers.py
then recalculate (LibreOffice) so cached values exist.

Every tier is either a live formula or a script output in a lilac cell whose label names the
script. Rows written here are cleared first, so the build can be re-run.
"""

from __future__ import annotations

import json
import re
from copy import copy
from pathlib import Path

import openpyxl
from openpyxl.formula.translate import Translator
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parents[2]
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
PLAN = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())
KPI = json.loads((ROOT / "analysis/results/kpi_tiers.json").read_text())
SELF = json.loads((ROOT / "analysis/results/selffix.json").read_text())

BLUE, GREEN, NOTE, HEAD_FILL = "0000FF", "008000", "5C463A", "5C3A2B"
YELLOW = PatternFill("solid", fgColor="FFF2CC")
LILAC = PatternFill("solid", fgColor="F3E8FF")


def font(**k) -> Font:
    return Font(name="Arial", size=k.pop("size", 10), **k)


def put(ws, ref: str, value, kind: str = "label", fmt: str | None = None) -> None:
    """kind: label | note | title | input | link | formula | key | script"""
    c = ws[ref]
    c.value = value
    c.font = {
        "label": font(), "note": font(italic=True, color=NOTE), "title": font(bold=True),
        "input": font(color=BLUE), "link": font(color=GREEN), "formula": font(), "key": font(), "script": font(),
        "head": font(bold=True, color="FFFFFF"),
    }[kind]
    if kind == "key":
        c.fill = YELLOW
    if kind == "script":
        c.fill = LILAC
    if kind == "head":
        c.fill = PatternFill("solid", fgColor=HEAD_FILL)
    if fmt:
        c.number_format = fmt


def mc(w: dict) -> str:
    p = w["prob_below_target"]
    return f"{w['p50']:.1f} h · {'> 99.9%' if p > 0.999 else f'{p:.1%}'}"


def rollout(wb) -> None:
    ws = wb["Rollout"]
    for row in ws.iter_rows(min_row=90, max_row=140):
        for c in row:
            c.value = None
    c_v11, d = PLAN["plans"]["C"]["v1_1"], PLAN["plans"]["D"]
    # P10 row for plan C
    put(ws, "A54", "Monte Carlo v1.1: P10 (stretch)")
    for col, w in zip("IJK", c_v11):
        put(ws, f"{col}54", f"{w['p10']:.1f} h", "script")

    # Plan D: copy plan C's block (rows 41-53) 50 rows down, then put Other / unclear into wave 2
    for r in range(41, 54):
        for col in range(1, 12):
            src = ws.cell(r, col)
            dst = ws.cell(r + 50, col)
            v = src.value
            if isinstance(v, str) and v.startswith("="):
                v = Translator(v, origin=src.coordinate).translate_formula(dst.coordinate)
            dst.value = v
            dst.font, dst.fill, dst.number_format, dst.alignment = copy(src.font), copy(src.fill), src.number_format, copy(src.alignment)
    put(ws, "A91", "Plan D · plan C with Other / unclear in wave 2 (expected path; extra dependency)", "title")
    ws["C100"].value = 1  # Other / unclear treated from wave 2
    for col, w in zip("IJK", d["v1_1"]):
        put(ws, f"{col}102", mc(w), "script")
    for col, w in zip("IJK", d["v1"]):
        put(ws, f"{col}103", mc(w), "script")
    put(ws, "A104", "Monte Carlo v1.1: P10 (stretch)")
    for col, w in zip("IJK", d["v1_1"]):
        put(ws, f"{col}104", f"{w['p10']:.1f} h", "script")
    put(ws, "A105", ("Other tickets carry an intent; once every concrete intent is live they are routed by intent, and the residual "
                     "goes to Service Desk triage with top-3 suggestions. Plan D needs all five wave-2 intents and the triage change "
                     "in the same 13 weeks, so plan C stays the committed plan."), "note")
    put(ws, "A106", "Plan D: wave-2 onboardings incl. the Other triage change")
    put(ws, "B106", "=B73+1", "formula", "0")
    put(ws, "A107", "Plan D: weeks to onboard all (same team)")
    put(ws, "B107", "=ROUNDUP(B106/B79,0)*B77", "formula", "0")
    put(ws, "A108", "Plan D: share of team capacity used")
    put(ws, "B108", "=B106*B76/((B63-B72)*B71)", "formula", "0%")

    # Floor
    put(ws, "A110", "Floor: company mean with zero misroutes and zero waiting (the limit no routing change can beat)", "title")
    put(ws, "A111", ("Every waiting lever at 100%: no misroutes, no queue wait, no approval wait. Left: hands-on work, self-fix time, "
                     "the approval decision itself and the 0.95 h gap. Midpoints here; Monte Carlo in analysis/plan_18h.py."), "note")
    put(ws, "A112", "Approval decision time per privileged ticket (h; range 0.1–0.5)")
    put(ws, "B112", 0.3, "input", "0.0")
    for col, h in zip("ABCDEFGHI", ["Request type", "Volume incl. caught Other", "Zero-touch z", "Privileged p", "Clean h",
                                    "Worked h", "Worked h, privileged, no approval wait", "Floor h", "Hours / week"]):
        put(ws, f"{col}113", h, "head")
    for i in range(8):
        r, cd = 114 + i, 5 + i
        put(ws, f"A{r}", f"=Case_Data!A{cd}", "link")
        if cd < 12:
            put(ws, f"B{r}", f"=Case_Data!B{cd}+$B$6*Case_Data!B{cd}/$B$7*$B$8", "formula", "#,##0")
        else:
            put(ws, f"B{r}", "=$B$6*(1-$B$8)", "formula", "#,##0")
        put(ws, f"C{r}", f"=Projection!K{cd}", "link", "0.0%")
        put(ws, f"D{r}", f"=N(Projection!F{cd})", "link", "0%")
        put(ws, f"E{r}", f"=Projection!G{cd}", "link", "0.0")
        put(ws, f"F{r}", f"=Projection!I{cd}", "link", "0.0")
        put(ws, f"G{r}", f"=MAX(F{r}-E{r}*Assumptions!$D$8,0.5)", "formula", "0.0")
        put(ws, f"H{r}", f"=C{r}*Assumptions!$D$11+((1-D{r}-C{r})*F{r}+D{r}*G{r})*(1-Assumptions!$D$13)+D{r}*$B$112", "formula", "0.00")
        put(ws, f"I{r}", f"=B{r}*H{r}", "formula", "#,##0")
    put(ws, "A122", "Floor company mean (h) = hours / 12,000 + gap, midpoints")
    put(ws, "I122", "=SUM(I114:I121)/Case_Data!$B$13+$B$5", "key", "0.00")
    f = PLAN["floor"]
    put(ws, "A123", "Floor, Monte Carlo P50 (P10–P90) · analysis/plan_18h.py")
    put(ws, "I123", f"{f['p50']:.1f} h ({f['p10']:.1f}–{f['p90']:.1f})", "script")

    # Company-wide misroute path
    put(ws, "A125", "Company-wide misroute rate (planning model: 50–75% relative cut in treated categories)", "title")
    put(ws, "A126", "Today (case table)")
    put(ws, "B126", "=Baseline!B23", "link", "0.0%")
    for col, h in zip("BCD", ["Month 3", "Month 6", "Month 9"]):
        put(ws, f"{col}127", h, "head")
    put(ws, "A128", "Plan C, Monte Carlo P50 · analysis/plan_18h.py")
    put(ws, "A129", "Plan D, Monte Carlo P50 · analysis/plan_18h.py")
    put(ws, "A130", "Plan C, P10 · P90")
    for col, wc, wd in zip("BCD", PLAN["plans"]["C"]["misroute"], PLAN["plans"]["D"]["misroute"]):
        put(ws, f"{col}128", round(wc["p50"], 6), "script", "0.0%")
        put(ws, f"{col}129", round(wd["p50"], 6), "script", "0.0%")
        put(ws, f"{col}130", f"{wc['p10']:.1%} · {wc['p90']:.1%}", "script")


def kpi_sheet(wb) -> None:
    if "KPI_Tiers" in wb.sheetnames:
        del wb["KPI_Tiers"]
    ws = wb.create_sheet("KPI_Tiers")
    ws.column_dimensions["A"].width = 58
    for col in "BCDEF":
        ws.column_dimensions[col].width = 22
    m2, m4, m5, m6 = (KPI[k] for k in ("M2", "M4", "M5", "M6"))
    pk = PLAN["pilot_kpis"]
    put(ws, "A1", "Pilot KPIs in three tiers: Committed · Expected · Stretch", "title")
    ws["A1"].font = font(bold=True, size=14, color="2A1E18")
    put(ws, "A2", ("Committed = what we promise (beaten in ~90% of simulations or by every evidence case; M4 and M6 are a stop rule "
                   "and the stated target). Expected = Monte Carlo P50 or real-data midpoint. Stretch = P10 (P90 where higher is "
                   "better) or best realistic evidence; never a promise. Pilot categories VPN · Laptop, treatment arm."), "note")
    # ---------------- inputs and calculations (rows 13+) ----------------
    put(ws, "A13", "Inputs", "title")
    rows = [
        (14, "Human misroute rate, low (best today: Password reset)", 0.08, "input", "0%"),
        (15, "Human misroute rate, high (between Email 12% and Travel 18%)", 0.15, "input", "0%"),
        (16, "Human misroute rate, midpoint", "=AVERAGE(B14:B15)", "formula", "0.0%"),
        (17, "Real data: auto-routed share (Evidence)", "=Evidence!B48", "link", "0.0%"),
        (18, "Real data: precision of auto-routed tickets (Evidence)", "=Evidence!B49", "link", "0.0%"),
        (19, "Synthetic: auto-routed share, pilot scope (Evidence)", "=Evidence!B12", "link", "0.0%"),
        (20, "Synthetic: wrong-team rate of auto-routed (Evidence)", "=Evidence!B13", "link", "0.0%"),
        (21, "Synthetic: wrong-team rate, independent sample (docs/11)", 0.028, "input", "0.0%"),
    ]
    for r, lab, v, kind, fmt in rows:
        put(ws, f"A{r}", lab)
        put(ws, f"B{r}", v, kind, fmt)

    put(ws, "A23", "M2 · expected pilot misroute = auto × (1 − precision) + (1 − auto) × human rate", "title")
    for col, h in zip("BCD", ["Low", "Mid", "High"]):
        put(ws, f"{col}24", h, "head")
    put(ws, "A25", "Real-data evidence")
    put(ws, "B25", "=B17*(1-B18)+(1-B17)*B14", "formula", "0.0%")
    put(ws, "C25", "=B17*(1-B18)+(1-B17)*B16", "formula", "0.0%")
    put(ws, "D25", "=B17*(1-B18)+(1-B17)*B15", "formula", "0.0%")
    put(ws, "A26", "Synthetic evidence (high end uses the independent 2.8%)")
    put(ws, "B26", "=B19*B20+(1-B19)*B14", "formula", "0.0%")
    put(ws, "C26", "=B19*B20+(1-B19)*B16", "formula", "0.0%")
    put(ws, "D26", "=B19*B21+(1-B19)*B15", "formula", "0.0%")
    put(ws, "A27", "Committed (VPN · Laptop) = planning model P50")
    put(ws, "B27", 0.12, "input", "0%")
    put(ws, "C27", 0.09, "input", "0%")
    put(ws, "A28", "Expected = real-data midpoint")
    put(ws, "B28", "=C25", "key", "0.0%")
    put(ws, "A29", "Stretch = synthetic midpoint")
    put(ws, "B29", "=C26", "key", "0.0%")
    put(ws, "A30", "Scale-up floor: at least halved (VPN · Laptop)")
    put(ws, "B30", "=Case_Data!C6/2", "link", "0%")
    put(ws, "C30", "=Case_Data!C7/2", "link", "0%")
    put(ws, "A31", "Planning model, pilot P50 · analysis/plan_18h.py")
    put(ws, "B31", round(m2["planning_model_pilot_p50"], 6), "script", "0.0%")
    put(ws, "A32", "Company-wide today")
    put(ws, "B32", "=Baseline!B23", "link", "0.0%")
    put(ws, "A33", "Company-wide month 6, plan C: P50 · P10–P90 · analysis/plan_18h.py")
    put(ws, "B33", round(m2["company_month6_plan_c"]["p50"], 6), "script", "0.0%")
    put(ws, "C33", f"{m2['company_month6_plan_c']['p10']:.1%}–{m2['company_month6_plan_c']['p90']:.1%}", "script")

    put(ws, "A35", "M3 · repeat contacts follow misrouting across the 8 categories (r = 0.93)", "title")
    put(ws, "A36", "Slope: repeat rate per unit of misroute rate")
    put(ws, "B36", "=SLOPE(Case_Data!E5:E12,Case_Data!C5:C12)", "formula", "0.000")
    put(ws, "A37", "Intercept")
    put(ws, "B37", "=INTERCEPT(Case_Data!E5:E12,Case_Data!C5:C12)", "formula", "0.000")
    for col, h in zip("BC", ["VPN", "Laptop"]):
        put(ws, f"{col}38", h, "head")
    put(ws, "A39", "Repeat contacts today")
    put(ws, "B39", "=Case_Data!E6", "link", "0%")
    put(ws, "C39", "=Case_Data!E7", "link", "0%")
    put(ws, "A40", "Expected = today × fit(expected misroute) / fit(today's misroute)")
    put(ws, "B40", "=B39*($B$37+$B$36*$B$28)/($B$37+$B$36*Case_Data!C6)", "key", "0.0%")
    put(ws, "C40", "=C39*($B$37+$B$36*$B$28)/($B$37+$B$36*Case_Data!C7)", "key", "0.0%")
    put(ws, "A41", "Stretch = same at the stretch misroute rate")
    put(ws, "B41", "=B39*($B$37+$B$36*$B$29)/($B$37+$B$36*Case_Data!C6)", "key", "0.0%")
    put(ws, "C41", "=C39*($B$37+$B$36*$B$29)/($B$37+$B$36*Case_Data!C7)", "key", "0.0%")
    put(ws, "A42", "Committed repeat-contact rate")
    put(ws, "B42", 0.10, "input", "0%")
    put(ws, "A43", "Clarifying questions per ticket, at most (= share not auto-routed): real · synthetic")
    put(ws, "B43", "=1-B17", "formula", "0.00")
    put(ws, "C43", "=1-B19", "formula", "0.00")

    put(ws, "A45", "M4 · tickets open > 48 h: lognormal resolution time, same CV before and after", "title")
    put(ws, "A46", "CV at the midpoint (Monte Carlo range 0.8–1.5)")
    put(ws, "B46", 1.15, "input", "0.00")
    for col, h in zip("BCD", ["VPN", "Laptop", "Pilot"]):
        put(ws, f"{col}47", h, "head")
    put(ws, "A48", "Mean today (h)")
    put(ws, "B48", "=Case_Data!D6", "link", "0.0")
    put(ws, "C48", "=Case_Data!D7", "link", "0.0")
    put(ws, "A49", "Mean after, v1.1 midpoints (h)")
    put(ws, "B49", "=Projection!O6", "link", "0.0")
    put(ws, "C49", "=Projection!O7", "link", "0.0")
    sig = "SQRT(LN(1+$B$46^2))"
    for r, src in ((50, 48), (51, 49)):
        put(ws, f"A{r}", "Share open > 48 h " + ("today" if r == 50 else "after"))
        for col in "BC":
            put(ws, f"{col}{r}", f"=1-LOGNORMDIST(48,LN({col}{src})-LN(1+$B$46^2)/2,{sig})", "formula", "0.0%")
        put(ws, f"D{r}", f"=(B{r}*Case_Data!$B$6+C{r}*Case_Data!$B$7)/(Case_Data!$B$6+Case_Data!$B$7)", "formula", "0.0%")
    put(ws, "A52", "Reduction at midpoints")
    put(ws, "D52", "=1-D51/D50", "formula", "0%")
    put(ws, "A53", "Monte Carlo · analysis/plan_18h.py: share today P50 · after P50")
    put(ws, "B53", round(pk["open48_today"]["p50"], 6), "script", "0.0%")
    put(ws, "C53", round(pk["open48_after"]["p50"], 6), "script", "0.0%")
    put(ws, "A54", "Monte Carlo reduction: P10 · P50 (expected) · P90 (stretch)")
    put(ws, "B54", round(m4["p10_reduction"], 6), "script", "0%")
    put(ws, "C54", round(m4["expected_reduction"], 6), "script", "0%")
    put(ws, "D54", round(m4["stretch_reduction"], 6), "script", "0%")

    put(ws, "A56", "M5 · time to first useful response and fixes with no agent", "title")
    for col, h in zip("BCD", ["VPN", "Laptop", "Pilot"]):
        put(ws, f"{col}57", h, "head")
    put(ws, "A58", "First useful response today (h) = queue share × clean h + misroute × penalty")
    put(ws, "A59", "After (h) = (1 − z) × (queue share × clean h × (1 − queue cut) + misroute × (1 − cut) × penalty)")
    for col, pr in (("B", 6), ("C", 7)):
        put(ws, f"{col}58", f"=Assumptions!$D$13*Projection!G{pr}+Case_Data!C{pr}*Assumptions!$D$5", "formula", "0.0")
        put(ws, f"{col}59", (f"=(1-Projection!K{pr})*(Assumptions!$D$13*Projection!G{pr}*(1-Assumptions!$D$14)"
                             f"+Case_Data!C{pr}*(1-Assumptions!$D$6)*Assumptions!$D$5)"), "formula", "0.0")
    for r in (58, 59):
        put(ws, f"D{r}", f"=(B{r}*Case_Data!$B$6+C{r}*Case_Data!$B$7)/(Case_Data!$B$6+Case_Data!$B$7)", "formula", "0.0")
    put(ws, "A60", "Reduction at midpoints")
    put(ws, "D60", "=1-D59/D58", "formula", "0%")
    put(ws, "A61", "Monte Carlo · analysis/plan_18h.py: hours today P50 · after P50")
    put(ws, "B61", round(m5["fur_today_h"], 6), "script", "0.0")
    put(ws, "C61", round(m5["fur_after_h"], 6), "script", "0.0")
    put(ws, "A62", "Monte Carlo reduction: P10 · P50 (expected) · P90 (stretch)")
    put(ws, "B62", round(m5["fur_p10_reduction"], 6), "script", "0%")
    put(ws, "C62", round(m5["fur_expected_reduction"], 6), "script", "0%")
    put(ws, "D62", round(m5["fur_stretch_reduction"], 6), "script", "0%")
    put(ws, "A63", "Committed reduction (below the P10, because first-response timing is not measured yet)")
    put(ws, "B63", 0.30, "input", "0%")
    put(ws, "A64", "Fixed with no agent, midpoints (self-fix share)")
    put(ws, "B64", "=Projection!K6", "link", "0.0%")
    put(ws, "C64", "=Projection!K7", "link", "0.0%")
    put(ws, "D64", "=(B64*Case_Data!$B$6+C64*Case_Data!$B$7)/(Case_Data!$B$6+Case_Data!$B$7)", "formula", "0.0%")
    put(ws, "A65", "Monte Carlo no-agent share: P10 · P50 (expected) · P90 (stretch)")
    put(ws, "B65", round(m5["no_agent_p10"], 6), "script", "0.0%")
    put(ws, "C65", round(m5["no_agent_expected"], 6), "script", "0.0%")
    put(ws, "D65", round(m5["no_agent_stretch"], 6), "script", "0.0%")
    put(ws, "A66", "Committed no-agent share · probability it is met (Monte Carlo)")
    put(ws, "B66", 0.20, "input", "0%")
    put(ws, "C66", round(m5["prob_no_agent_at_least_20pct"], 6), "script", "0%")

    put(ws, "A68", "M6 · satisfaction (1–5): minimum detectable effect", "title")
    for r, lab, v, kind, fmt in [
        (69, "Survey response rate", m6["survey_response"], "input", "0%"),
        (70, "Standard deviation of the 1–5 score", m6["sd"], "input", "0.0"),
        (71, "A/B weeks", 6, "input", "0"),
        (72, "Responses per arm", "=(Case_Data!B6+Case_Data!B7)*B71*0.5*B69", "formula", "#,##0"),
        (73, "Minimum detectable effect (α 5%, power 80%)", "=(AB_Sizing!B8+AB_Sizing!B9)*SQRT(2/B72)*B70", "key", "0.00"),
        (74, "Committed: points above control", m6["committed_delta"], "input", "0.0"),
    ]:
        put(ws, f"A{r}", lab)
        put(ws, f"B{r}", v, kind, fmt)
    put(ws, "A75", ("+0.5 is about the smallest change employees notice on a 5-point scale. It is measured against control, it is a "
                    "secondary measure and not a go/no-go gate, and it is not modelled, so there is no likely or best-realistic value."), "note")

    rp = KPI["resolution_path"]
    put(ws, "A77", "Company mean vs the stated 18 h · analysis/plan_18h.py", "title")
    for r, lab, v in [
        (78, "Plan C, month 6: likely value (P50); the commitment is below 10 h", rp["committed_plan_c_m6"]["p50"]),
        (79, "Expected: month 9, P50 (plans C and D)", rp["expected_m9"]["p50"]),
        (80, "Stretch: month 9, P10", rp["expected_m9"]["p10"]),
        (81, "Plan D at month 6, P50 (three months earlier)", rp["plan_d_m6"]["p50"]),
        (82, "Floor: zero misroutes and zero waiting, P50", rp["floor"]["p50"]),
    ]:
        put(ws, f"A{r}", lab)
        put(ws, f"B{r}", round(v, 6), "script", "0.0")
    put(ws, "C78", round(rp["committed_plan_c_m6"]["prob_below_target"], 6), "script", "0.0%")
    put(ws, "D78", "P(< 10 h)")
    put(ws, "C82", f"P10–P90 {rp['floor']['p10']:.1f}–{rp['floor']['p90']:.1f} h", "script")
    put(ws, "A83", "Floor at midpoints (Rollout sheet)")
    put(ws, "B83", "=Rollout!I122", "link", "0.0")

    put(ws, "A85", "M1 · pilot mean resolution (h)", "title")
    put(ws, "A86", "Committed (VPN · Laptop), beyond the Monte Carlo P90")
    put(ws, "B86", 11, "input", "0")
    put(ws, "C86", 13, "input", "0")

    # ---------------- the tier table (rows 4-10), all text formulas ----------------
    for col, h in zip("ABCDE", ["Measure (VPN · Laptop, treatment arm)", "Today", "Committed", "Likely (expected)", "Best realistic (stretch)"]):
        put(ws, f"{col}4", h, "head")
    pct = lambda ref, f="0%": f'TEXT({ref},"{f}")'
    table = [
        ("M1 Resolution time",
         '=TEXT(Case_Data!D6,"0")&" h · "&TEXT(Case_Data!D7,"0")&" h"',
         '="≤ "&TEXT(B86,"0")&" h · ≤ "&TEXT(C86,"0")&" h"',
         '=TEXT(Projection!G16,"0.0")&" h · "&TEXT(Projection!G17,"0.0")&" h"',
         '=TEXT(Projection!F16,"0.0")&" h · "&TEXT(Projection!F17,"0.0")&" h"'),
        ("M2 Sent to the wrong team",
         f'={pct("Case_Data!C6")}&" · "&{pct("Case_Data!C7")}',
         f'="≤ "&{pct("B27")}&" · ≤ "&{pct("C27")}',
         f'={pct("B28", "0.0%")}&" both"', f'={pct("B29", "0.0%")}&" both"'),
        ("M3 Repeat contacts · clarifying questions",
         f'={pct("Case_Data!E6")}&" · "&{pct("Case_Data!E7")}',
         f'="≤ "&{pct("B42")}&" repeats; ≤ 1 question"',
         '=TEXT(Case_Data!E5*100,"0")&"–"&TEXT(Case_Data!E11,"0%")&" both"',
         f'={pct("Case_Data!E5")}&" both"'),
        ("M4 Open > 48 h and reopens (guardrail)",
         f'="≈ "&{pct("B53", "0.0%")}&" (model estimate)"', '="no worse than control"',
         f'="−"&{pct("C54")}', f'="−"&{pct("D54")}'),
        ("M5 First useful response · fixed with no agent",
         '="≈ "&TEXT(B61,"0.0")&" h (model estimate)"',
         f'="first answer −"&{pct("B63")}&"; self-fix ≥ "&{pct("B66")}',
         f'="−"&{pct("C62")}&"; self-fix "&{pct("C65", "0.0%")}',
         f'="−"&{pct("D62")}&"; self-fix "&{pct("D65", "0.0%")}'),
        ("M6 Satisfaction (1–5)", '="baseline survey, wk 1–4"', '="+"&TEXT(B74,"0.0")&" vs control"', '="not modelled"', '="—"'),
    ]
    for i, (lab, *cells) in enumerate(table):
        r = 5 + i
        put(ws, f"A{r}", lab, "title")
        for col, f in zip("BCDE", cells):
            put(ws, f"{col}{r}", f, "key")
    put(ws, "A11", ("M2: we scale only if misrouting at least halves (B30:C30). M4 and M5 'today' values are model estimates until week 1 measures them."), "note")


def readme(wb) -> None:
    ws = wb["README"]
    for r in range(12, 30):
        if ws[f"A{r}"].value == "Evidence":
            ws.insert_rows(r + 1)
            put(ws, f"A{r + 1}", "KPI_Tiers")
            put(ws, f"B{r + 1}", "Every pilot KPI in three tiers (Committed · Expected · Stretch), with the formula or script behind each.")
            ws[f"A{r + 1}"].font = copy(ws[f"A{r}"].font)
            ws[f"B{r + 1}"].font = copy(ws[f"B{r}"].font)
            break
    for r in range(1, 40):
        v = ws[f"B{r}"].value
        if isinstance(v, str) and v.startswith("Company-wide mean against the stated 18 h"):
            ws[f"B{r}"].value = v + " Also plan D, the floor (zero misroutes, zero waiting) and the misroute path."


LEVERS = json.loads((ROOT / "analysis/results/levers.json").read_text())
LEVER_NAMES = {"routing": "Routing: fewer misroutes", "info": "Complete information: right fields and diagnostics",
               "approval": "Shorter approval waiting", "self_fix": "Self-fix: guided fix, no support analyst",
               "queue": "Quickest-first queue order"}


def hardening(wb) -> None:
    """Plan B -> C breakdown, lever split, M2 sensitivity, M3 anchor and the A/B design."""
    ro = wb["Rollout"]
    for row in ro.iter_rows(min_row=132, max_row=145):
        for c in row:
            c.value = None
    put(ro, "A132", "Plan B -> plan C at month 6: adding Email to wave 2 (midpoints)", "title")
    rows = [
        ("Email tickets per week", "=Case_Data!B11", "#,##0"),
        ("Email resolution today (h)", "=Case_Data!D11", "0.0"),
        ("Email resolution with the new flow (h)", "=Projection!O11", "0.00"),
        ("Hours saved on Email's own tickets per week", "=B133*(B134-B135)", "#,##0"),
        ("Email tickets hidden in Other and now caught, per week", "=G49", "#,##0"),
        ("Other / unclear resolution today (h)", "=Case_Data!D12", "0.0"),
        ("Hours saved on those caught tickets per week", "=B137*(B138-B135)", "#,##0"),
        ("Total saving per week (= plan B hours - plan C hours)", "=B136+B139", "#,##0"),
        ("Check: plan B minus plan C hours from the plan tables", "=SUM(J28:J35)-SUM(J43:J50)", "#,##0"),
        ("Company mean change (h)", "=B140/Case_Data!B13", "0.00"),
    ]
    for i, (lab, f, fmt) in enumerate(rows):
        put(ro, f"A{133 + i}", lab)
        put(ro, f"B{133 + i}", f, "key" if i in (7, 9) else "formula", fmt)
    put(ro, "A143", ("Not a bug: Email's own tickets drop from 10 h to about 5.2 h, and about 160 email tickets a week that sit in "
                     "Other at 26 h today are recognised as email once email is live."), "note")

    k = wb["KPI_Tiers"]
    for row in k.iter_rows(min_row=88, max_row=125):
        for c in row:
            c.value = None
    put(k, "A88", "M2 sensitivity: human misroute rate on the tickets the model does not route alone", "title")
    for col, h in zip("BCDE", [0.08, 0.15, 0.25, 0.35]):
        put(k, f"{col}89", h, "input", "0%")
        put(k, f"{col}90", f"=$B$17*(1-$B$18)+(1-$B$17)*{col}89", "formula", "0.0%")
    put(k, "A89", "Human misroute rate on that ~31%")
    put(k, "A90", "Expected pilot misroute rate")
    put(k, "A91", "Breached when the human rate exceeds: VPN (≤ 12%) · Laptop (≤ 9%)")
    put(k, "B91", "=(B27-$B$17*(1-$B$18))/(1-$B$17)", "key", "0%")
    put(k, "C91", "=(C27-$B$17*(1-$B$18))/(1-$B$17)", "key", "0%")

    put(k, "A93", "M3 anchor: repeat contacts on clear categories today", "title")
    put(k, "A94", "Password reset · Email (case table)")
    put(k, "B94", "=Case_Data!E5", "link", "0%")
    put(k, "C94", "=Case_Data!E11", "link", "0%")
    put(k, "A95", "The regression in rows 36-41 is a supporting check only.", "note")

    put(k, "A97", "Where the pilot hours come from (Shapley split over all lever orders, midpoints) · analysis/levers.py", "title")
    for col, h in zip("BC", ["Hours / week", "Share"]):
        put(k, f"{col}98", h, "head")
    put(k, "A98", "Lever", "head")
    for i, lever in enumerate(["self_fix", "info", "queue", "routing", "approval"]):
        r = 99 + i
        put(k, f"A{r}", LEVER_NAMES[lever])
        put(k, f"B{r}", round(LEVERS["shapley_hours"][lever], 1), "script", "#,##0")
        put(k, f"C{r}", f"=B{r}/B$104", "formula", "0%")
    put(k, "A104", "Total pilot saving (= Value!B6)")
    put(k, "B104", "=SUM(B99:B103)", "key", "#,##0")
    put(k, "C104", "=Value!B6", "link", "#,##0")

    ab = wb["AB_Sizing"]
    for row in ab.iter_rows(min_row=24, max_row=40):
        for c in row:
            c.value = None
    put(ab, "A24", "Robustness of the A/B size: more variable times and repeat requesters", "title")
    put(ab, "A25", "Tickets per employee in the 6 A/B weeks (assumed upper bound)")
    put(ab, "B25", 2, "input", "0")
    put(ab, "A26", "Similarity of tickets from the same employee (ICC), low · high")
    put(ab, "B26", 0.05, "input", "0.00")
    put(ab, "C26", 0.2, "input", "0.00")
    put(ab, "A27", "Design effect at the high ICC = 1 + (tickets - 1) × ICC")
    put(ab, "B27", "=1+(B25-1)*C26", "formula", "0.00")
    for col, h in zip("ABCDE", ["Variability (CV)", "n per arm", "n with design effect", "Weeks: VPN", "Weeks: Laptop"]):
        put(ab, f"{col}28", h, "head")
    for i, cv in enumerate([1.0, 1.5, 2.0]):
        r = 29 + i
        put(ab, f"A{r}", cv, "input", "0.0")
        put(ab, f"B{r}", f"=ROUNDUP(2*($B$8+$B$9)^2*A{r}^2/$B$7^2,0)", "formula", "#,##0")
        put(ab, f"C{r}", f"=ROUNDUP(B{r}*$B$27,0)", "formula", "#,##0")
        put(ab, f"D{r}", f"=C{r}/(Case_Data!$B$6/2)", "formula", "0.0")
        put(ab, f"E{r}", f"=C{r}/(Case_Data!$B$7/2)", "formula", "0.0")
    put(ab, "A33", ("Spillover: one queue rule for both groups, so the A/B measures intake, routing, fixes and approvals; queue order "
                    "is judged before and after. Analysis can also be done per employee."), "note")


def support_analyst(wb) -> None:
    """'agent' means a person on the support desk: call it a support analyst everywhere."""
    def swap(m: re.Match) -> str:
        w = m.group(0)
        new = "support analysts" if w.lower().endswith("s") else "support analyst"
        return new[0].upper() + new[1:] if w[0].isupper() else new
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and not c.value.startswith("="):
                    c.value = re.sub(r"\b[Aa]gents?\b", swap, c.value)
                elif isinstance(c.value, str) and c.value.startswith("=") and "agent" in c.value:
                    c.value = re.sub(r"\b([Aa])gent\b", lambda m: "Support analyst" if m.group(1) == "A" else "support analyst", c.value)


def selffix(wb) -> None:
    """Self-fix check: M1 for tickets handled by people, and the pilot with no self-fixes (analysis/selffix.py)."""
    ws = wb["Projection"]
    for row in ws.iter_rows(min_row=19, max_row=34):
        for c in row:
            c.value = None
    put(ws, "A19", "Self-fix check: tickets handled by people, and the pilot with no self-fixes (analysis/selffix.py)", "title")
    put(ws, "A20", ("Rule: a self-fix counts as resolved only if the employee confirms it or does not reopen within 72 h; a reopened "
                    "self-fix counts at its full time, including the reopen."), "note")
    for col, h in zip("ABCDEFGH", ["Pilot category", "Self-fix share z", "Self-fix time (h)", "All tickets (h)",
                                   "Handled by people (h)", "No self-fixes (h)", "Committed: all", "Committed: by people"]):
        put(ws, f"{col}22", h, "head")
    keys = [("vpn_access", 6, "B86"), ("laptop_performance", 7, "C86")]
    for i, (key, r, commit) in enumerate(keys):
        row = 23 + i
        put(ws, f"A{row}", f"=A{r}", "formula")
        put(ws, f"B{row}", f"=K{r}", "formula", "0%")
        put(ws, f"C{row}", "=Assumptions!$D$11", "link", "0.00")
        put(ws, f"D{row}", f"=O{r}", "formula", "0.0")
        put(ws, f"E{row}", f"=(O{r}-K{r}*Assumptions!$D$11)/(1-K{r})", "key", "0.0")
        put(ws, f"F{row}", (f"=((1-F{r})*I{r}+F{r}*MAX(I{r}-M{r},0.5)+H{r}*Assumptions!$D$5)"
                            "*(1-Assumptions!$D$13*Assumptions!$D$14)"), "key", "0.0")
        put(ws, f"G{row}", f"=KPI_Tiers!{commit}", "link", "0")
        put(ws, f"H{row}", SELF[key]["committed_people_h"], "script", "0")
    put(ws, "A25", "Midpoints. Handled by people = (all - z × self-fix time) / (1 - z). No self-fixes = the v1.1 formula with z = 0.", "note")
    heads = ["Pilot category", "All P10", "All P50", "All P90", "People P10", "People P50", "People P90",
             "No self-fix P10", "No self-fix P50", "No self-fix P90", "Share ≤ committed: by people"]
    for col, h in zip("ABCDEFGHIJK", heads):
        put(ws, f"{col}27", h, "head")
    for i, (key, r, _) in enumerate(keys):
        row = 28 + i
        o = SELF[key]
        put(ws, f"A{row}", f"=A{r}", "formula")
        vals = [o["all"][q] for q in ("p10", "p50", "p90")] + [o["people"][q] for q in ("p10", "p50", "p90")] + \
               [o["no_self"][q] for q in ("p10", "p50", "p90")]
        for col, v in zip("BCDEFGHIJ", vals):
            put(ws, f"{col}{row}", round(v, 4), "script", "0.0")
        put(ws, f"K{row}", round(o["share_people_meets_guard"], 4), "script", "0.0%")
    put(ws, "A31", ("Monte Carlo, 20,000 runs, same ranges as rows 16-17. Committed by people = P90 rounded up to a whole hour "
                    "(the 9-in-10 rule)."), "note")
    put(ws, "A32", ("Laptop's headline depends on self-fixes: without them laptop tickets handled by people still fall from 22 h to "
                    "about 15.5 h (-30%), above the all-ticket 13 h, so the people-handled commitment is 17 h. VPN: 20 h to about 10.3 h."),
        "note")
    k = wb["KPI_Tiers"]
    put(k, "C5", '="≤ "&TEXT(B86,"0")&" h · ≤ "&TEXT(C86,"0")&" h; by people ≤ "&TEXT(Projection!H23,"0")&" h · ≤ "'
                 '&TEXT(Projection!H24,"0")&" h"', "formula")
    put(k, "D5", '=TEXT(Projection!G16,"0.0")&" h · "&TEXT(Projection!G17,"0.0")&" h; by people "&TEXT(Projection!F28,"0.0")'
                 '&" h · "&TEXT(Projection!F29,"0.0")&" h"', "formula")
    put(k, "E5", '=TEXT(Projection!F16,"0.0")&" h · "&TEXT(Projection!F17,"0.0")&" h; by people "&TEXT(Projection!E28,"0.0")'
                 '&" h · "&TEXT(Projection!E29,"0.0")&" h"', "formula")


def payback(wb) -> None:
    """Pilot cost in person-weeks against the re-triage effort it frees (no money figures)."""
    ws = wb["Value"]
    for row in ws.iter_rows(min_row=15, max_row=24):
        for c in row:
            c.value = None
    put(ws, "A15", "Pilot cost and payback (effort only; no money figures)", "title")
    rows = [
        ("Pilot team (people)", 3, "input", "0"),
        ("Pilot length (weeks)", 12, "input", "0"),
        ("Pilot cost (person-weeks)", "=B16*B17", "formula", "0"),
        ("Support analyst minutes per re-triage, low · high (assumption)", 10, "input", "0"),
        ("Support analyst FTE freed, low · high (re-triage only)", "=B9*B19/60/B12", "formula", "0.0"),
        ("Payback after full switch-on (weeks), fast · slow", "=B18/C20", "key", "0"),
    ]
    for i, (lab, v, kind, fmt) in enumerate(rows):
        put(ws, f"A{16 + i}", lab)
        put(ws, f"B{16 + i}", v, kind, fmt)
    put(ws, "C19", 20, "input", "0")
    put(ws, "C20", "=B9*C19/60/B12", "formula", "0.0")
    put(ws, "C21", "=B18/B20", "key", "0")
    put(ws, "A22", ("Counts re-triage effort only. Employee waiting time, hands-on time saved by self-fixes and complete tickets, "
                    "and platform costs are left out."), "note")


def self_fix_words(wb) -> None:
    """'zero-touch' -> 'self-fix' in every text cell (formulas untouched)."""
    swaps = [("Zero-touch", "Self-fix"), ("zero-touch", "self-fix"), ("zero_touch_h", "self_fix_h")]
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and not c.value.startswith("="):
                    for a, b in swaps:
                        c.value = c.value.replace(a, b)


def main() -> None:
    wb = openpyxl.load_workbook(BOOK)
    rollout(wb)
    kpi_sheet(wb)
    hardening(wb)
    selffix(wb)
    payback(wb)
    support_analyst(wb)
    self_fix_words(wb)
    if "KPI_Tiers" not in [wb["README"][f"A{r}"].value for r in range(12, 30)]:
        readme(wb)
    wb.save(BOOK)
    print("workbook updated")


if __name__ == "__main__":
    main()

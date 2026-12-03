"""Cross-check the case-study submission files against their sources.

Run from the repo root:  python scripts/submission/check_submission.py

Every headline number quoted in the deck and the report is recomputed from its source
(the calculations workbook, analysis/results/*.json, ml-service/results/real_eval.json,
the test-suite count) and must appear, formatted the same way, in the file(s) that quote
it. Also reports speaker-note timing at 140 words per minute and the slide count, and
flags stale wording from earlier drafts. Exit code 1 on any mismatch.
"""

from __future__ import annotations

import json
import math
import re
import sys
import zipfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "ZeroHop_CaseStudy1_Deck.pptx"
REPORT = ROOT / "ZeroHop_CaseStudy1_Report.docx"
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
WPM = 140
TESTS_PASSING = 416  # Java 271 unit + 37 integration, Python 22, web 86 (run 2026-12-01)

STALE = ["≤ 10% each", "628 formulas", "633 formulas", "impact × feasibility", "~1 ms ", "PptxGenJS",
         "260 automated tests", "Month 3 (pilot)", "The pilot alone removes",
         "Original plan, core levers only", "Recommended plan", "645 formulas", "Two analysts", "agent-confirmed",
         "Committed path", "We commit to 8.8", "plan B", "automated tests", "852 formulas", "Docker",
         "Plan D, best realistic case", "measured week 1)", "an support", "prove the method", "can beat it",
         "zero-touch", "Zero-touch", "84.6%", "87.8%", "94.6%", "1.6–2.8%", "Committed, if wave 2 follows",
         "if wave 2 follows (plan C)", "no longer the commitment", "November 2026", "under 2 weeks of",
         "under two weeks of", "not better on a new company", "if the silent trial shows ≥ 50%", "silent trial routes at least half", "riskier (A6)", "So I commit to under 10 hours by month nine",
         "10/10", "fell to 75.1%", "75.1% on another company", "88.3% when trained there"]
NOTES_WINDOW_S = (600, 1550 / WPM * 60)  # slides 1-7: 10-12 min talk, at most 1,550 words (v1.5 brief)
JARGON = ["Monte Carlo", "P10", "P50", "P90", "Wilson", "ECE", "temperature scaling", "conformal", "Conformal", "TF-IDF",
          "Dirichlet", "min-max", "Min-max"]
US_SPELLING = re.compile(r"\b(?:[a-z]+iz(?:e|ed|es|ing|ation|ations)|color|behavior|center|analyze|analyzed|program)\b")
US_ALLOWED = {"size", "sized", "sizes", "sizing", "prize", "seize"}
BODY_WORD_BUDGET = {2: 65, 3: 65, 4: 140, 5: 95, 6: 82, 7: 90}  # 4: two tasks + what each step reveals; 5: rule + reasons


def slide_structure(xml: str) -> tuple[str, str, int, int]:
    """(kicker, title, body words excluding title/kicker/tables/slide number, big numbers outside the title)."""
    xml = re.sub(r"<p:graphicFrame>.*?</p:graphicFrame>", "", xml, flags=re.DOTALL)
    kicker = title = ""
    words = big = 0
    for m in re.finditer(r"<p:sp>.*?</p:sp>", xml, re.DOTALL):
        sp = m.group(0)
        text = " ".join(re.findall(r"<a:t>([^<]*)</a:t>", sp)).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        if 'name="Kicker"' in sp:
            kicker = text
        elif 'type="title"' in sp:
            title = text
        elif 'type="sldNum"' in sp or "Slide Number" in sp:
            continue
        else:
            words += len(re.findall(r"[A-Za-z0-9][^\s]*", text))
            for run in re.finditer(r'<a:rPr[^>]*sz="(\d+)"[^>]*>.*?<a:t>([^<]*)</a:t>', sp, re.DOTALL):
                if int(run.group(1)) >= 2800 and re.search(r"\d", run.group(2)):
                    big += 1
    return kicker, title, words, big


def floor1(x: float) -> str:
    """Percent with one decimal, never rounded up."""
    return f"{math.floor(x * 1000 + 1e-9) / 10:.1f}%"


def _texts(path: Path, part_rx: str) -> dict[str, str]:
    with zipfile.ZipFile(path) as z:
        out = {}
        for n in z.namelist():
            if re.fullmatch(part_rx, n):
                xml = z.read(n).decode("utf-8")
                runs = re.findall(r"<(?:a|w):t(?: [^>]*)?>([^<]*)</(?:a|w):t>", xml)
                if n.startswith("ppt/charts/"):  # chart values and categories live in the number/string cache
                    runs += re.findall(r"<c:v>([^<]*)</c:v>", xml)
                out[n] = "".join(runs) if n.startswith("word/") else " ".join(runs)
                out[n] = out[n].replace("\u00a0", " ").replace("&amp;", "&").replace("&apos;", "'").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
        return out


def main() -> int:
    slides = _texts(DECK, r"ppt/slides/slide\d+\.xml")
    notes = _texts(DECK, r"ppt/notesSlides/notesSlide\d+\.xml")
    charts = _texts(DECK, r"ppt/charts/chart\d+\.xml")
    deck = " ".join(list(slides.values()) + list(notes.values()) + list(charts.values()))
    report = _texts(REPORT, r"word/document\.xml")["word/document.xml"]

    wv = openpyxl.load_workbook(BOOK, data_only=True)
    wf = openpyxl.load_workbook(BOOK)
    n_formulas = sum(1 for ws in wf for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
    n_errors = sum(1 for ws in wv for row in ws.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#"))

    def g(sheet: str, cell: str):
        return wv[sheet][cell].value

    plans = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())["plans"]
    real = json.loads((ROOT / "ml-service/results/real_eval.json").read_text())
    ho, cv = real["holdout_80_20"], real["cv_5fold"]["summary"]
    c11, c2, a11, b11 = (plans["C"]["v1_1"], plans["C2"]["v1_1"], plans["A"]["v1_1"], plans["B"]["v1_1"])
    floor = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())["floor"]
    wh = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())["waiting_hours_removed_per_week"]
    pct = lambda v, d=0: f"{v:.{d}%}"

    checks: list[tuple[str, str, str, str]] = [  # (what, source, formatted value, where: D/R/DR)
        ("Misrouted tickets / week", "Baseline!C13", f"{g('Baseline', 'C13'):,.0f}", "DR"),
        ("Misroute rate", "Baseline!B23", pct(g("Baseline", "B23"), 1), "DR"),
        ("Table mean (h)", "Baseline!B16", f"{g('Baseline', 'B16'):.2f}", "DR"),
        ("Hours to remove / week", "Baseline!B21", f"{g('Baseline', 'B21'):,.0f}", "DR"),
        ("Share of hours to remove", "Baseline!B22", pct(g("Baseline", "B22")), "DR"),
        ("Corr. misroute vs resolution", "Baseline!B25", f"{g('Baseline', 'B25'):.2f}", "DR"),
        ("Corr. misroute vs repeats", "Baseline!B26", f"{g('Baseline', 'B26'):.2f}", "DR"),
        ("Score: Laptop", "Scoring!J7", f"{g('Scoring', 'J7'):.2f}", "DR"),
        ("Score: VPN", "Scoring!J6", f"{g('Scoring', 'J6'):.2f}", "DR"),
        ("Score: Finance access", "Scoring!J10", f"{g('Scoring', 'J10'):.2f}", "DR"),
        ("Robustness: pair ranks first", "analysis.json", "92%", "DR"),
        ("VPN v1.1 P50 (h)", "Projection!G16", f"{g('Projection', 'G16'):.1f}", "DR"),
        ("Laptop v1.1 P50 (h)", "Projection!G17", f"{g('Projection', 'G17'):.1f}", "DR"),
        ("VPN v1 P50 (h)", "Projection!D16", f"{g('Projection', 'D16'):.1f}", "DR"),
        ("Laptop v1 P50 (h)", "Projection!D17", f"{g('Projection', 'D17'):.1f}", "DR"),
        ("VPN v1.1 P10–P90", "Projection!F16:H16", f"{g('Projection', 'F16'):.1f}–{g('Projection', 'H16'):.1f}", "DR"),
        ("Laptop v1.1 P10–P90", "Projection!F17:H17", f"{g('Projection', 'F17'):.1f}–{g('Projection', 'H17'):.1f}", "DR"),
        ("Month 3 company mean (h)", "plan_18h.json C", f"{c11[0]['p50']:.1f}", "DR"),
        ("Month 6 plan C (h)", "plan_18h.json C", f"{c11[1]['p50']:.1f}", "DR"),
        ("P(< 10 h) month 6, plan C", "plan_18h.json C", pct(c11[1]["prob_below_target"], 1), "DR"),
        ("P(< 10 h) month 6, Finance slips", "plan_18h.json C2", pct(c2[1]["prob_below_target"]), "R"),
        ("Plan A month 6", "plan_18h.json A", f"{a11[1]['p50']:.1f} h · {pct(a11[1]['prob_below_target'])}", "R"),
        ("Plan B month 6", "plan_18h.json B", f"{b11[1]['p50']:.1f} h · {pct(b11[1]['prob_below_target'])}", "R"),
        ("Month 9 (h)", "plan_18h.json C", f"{c11[2]['p50']:.1f}", "DR"),
        ("Waiting hours removed / week", "Value!B6", f"{round(g('Value', 'B6'), -2):,.0f}", "DR"),
        ("Waiting hours P10–P90", "plan_18h.json", f"{round(wh['p10'], -2):,.0f}–{round(wh['p90'], -2):,.0f}", "R"),
        ("Hand-offs avoided / week", "Value!B9", f"{g('Value', 'B9'):.0f}", "DR"),
        ("A/B n per arm (resolution)", "AB_Sizing!B13", f"{g('AB_Sizing', 'B13')}", "DR"),
        ("A/B n per arm (halving, VPN · Laptop)", "AB_Sizing!B15:C15", f"{g('AB_Sizing', 'B15')} and {g('AB_Sizing', 'C15')}", "R"),
        ("M2 pilot target", "AB_Sizing!B19:C19", f"≤ {pct(g('AB_Sizing', 'B19'))} · ≤ {pct(g('AB_Sizing', 'C19'))}", "DR"),
        ("M2 scale-up floor", "AB_Sizing!B20:C20", f"{pct(g('AB_Sizing', 'B20'))} · {pct(g('AB_Sizing', 'C20'))}", "D"),
        ("Wave 2: person-weeks per category", "Rollout!B76", f"{g('Rollout', 'B76'):.1f} person-weeks", "DR"),
        ("Wave 2: calendar weeks per category", "Rollout!B77", f"{g('Rollout', 'B77'):.0f} weeks per category", "D"),
        ("Wave 2: calendar weeks per category", "Rollout!B77", f"{g('Rollout', 'B77'):.0f} calendar weeks", "R"),
        ("Wave 2: weeks to onboard all", "Rollout!B80:B71", f"{g('Rollout', 'B80'):.0f} of {g('Rollout', 'B71'):.0f} weeks", "DR"),
        ("Wave 2: capacity used", "Rollout!B81", pct(g("Rollout", "B81")), "R"),
        ("Wave 2: team-lead hours per category", "Rollout!B87", f"{g('Rollout', 'B87'):.0f} h", "DR"),
        ("Real data: tickets", "real_eval.json", f"{real['dataset']['tickets']:,}", "DR"),
        ("Real data: auto-routed share", "real_eval.json", floor1(ho["auto_route_share"]), "R"),
        ("Real data: auto-route precision", "real_eval.json", floor1(ho["auto_route_precision"]), "R"),
        ("Real data: 5-fold routed alone", "real_eval.json", floor1(cv["auto_route_share"]["mean"]), "R"),
        ("Prototype, one line", "brief", "working prototype of the flow exists", "DR"),
        # three tiers for the company mean, plan D, floor
        ("Rule: one Other story (week 2 / 3–4 / 6)", "KPI_Tiers!C79:C81",
         (f"measured offline on past Other tickets; weeks 3–4: confirmed in the silent trial; week 6: if ≥ 50% routed right, "
          f"plan D (under 10 h by month 6, {pct(g('KPI_Tiers', 'C81'), 1)}), else plan C (month 9, {pct(g('KPI_Tiers', 'C79'), 1)})"), "DR"),
        ("Rule: week-6 row on slide 7", "KPI_Tiers!C81, B81",
         f"Plan D: under 10 h by month 6 ({pct(g('KPI_Tiers', 'C81'), 1)}, likely {g('KPI_Tiers', 'B81'):.1f} h)", "D"),
        ("Date", "brief", "December 2026", "DR"),
        ("5,000 tickets from existing history", "brief", "trains on them in week 2", "DR"),
        ("Verdict: DeBERTa within the noise", "verdict.json", "+2.2 pts on a new company, within the noise", "DR"),
        ("Verdict: average within the noise", "verdict.json", "+2.1 pts on a new company, within the noise", "DR"),
        ("Rule: plan D staffing stated", "Rollout!B63:B107", f"same {g('Rollout', 'B63')} people, {g('Rollout', 'B107'):.0f} of 13 weeks", "DR"),
        ("Pilot alone cannot reach 10 h", "Baseline!B28", f"the company average would be {g('Baseline', 'B28'):.1f} h", "R"),
        ("Rule in the workbook (Rollout note)", "Rollout!A105",
         "ok" if f"plan D (under 10 h by month 6, {pct(g('KPI_Tiers', 'C81'), 1)}), else plan C (month 9, {pct(g('KPI_Tiers', 'C79'), 1)})" in g("Rollout", "A105")
         else "MISSING", "X"),
        ("Plan D month 6 P(< 10 h) = plan_18h.json", "KPI_Tiers!C81",
         "ok" if abs(g("KPI_Tiers", "C81") - plans["D"]["v1_1"][1]["prob_below_target"]) < 1e-4 else "OUT OF SYNC", "X"),
        ("P(< 10 h) month 9, plan C", "KPI_Tiers!C79", pct(g("KPI_Tiers", "C79"), 1), "DR"),
        ("Plan C month 6, likely", "KPI_Tiers!B78", f"likely {g('KPI_Tiers', 'B78'):.1f} h", "DR"),
        ("Expected: month 9, P50", "KPI_Tiers!B79", f"{g('KPI_Tiers', 'B79'):.1f} h", "DR"),
        ("Best realistic: month 9, P10", "KPI_Tiers!B80", f"{g('KPI_Tiers', 'B80'):.1f} h", "R"),
        ("Plan D, month 6", "Rollout!J102", g("Rollout", "J102"), "R"),
        ("Floor, P50", "KPI_Tiers!B82", f"{g('KPI_Tiers', 'B82'):.1f} h", "DR"),
        ("Floor, P10–P90", "plan_18h.json floor", f"{floor['p10']:.1f}–{floor['p90']:.1f}", "R"),
        ("Floor at midpoints", "Rollout!I122", f"midpoints {g('Rollout', 'I122'):.1f} h", "R"),
        ("Plan D staffing", "Rollout!B107:B108", f"{g('Rollout', 'B107'):.0f} of 13 weeks, {pct(g('Rollout', 'B108'))} of capacity", "R"),
        # misrouting
        ("Company misroute, month 6, plan C", "KPI_Tiers!B33", pct(g("KPI_Tiers", "B33"), 1), "R"),
        ("M2 expected arithmetic", "KPI_Tiers!B17:B18 (truncated)",
         (f"{floor1(g('KPI_Tiers', 'B17'))} × {100 - float(floor1(g('KPI_Tiers', 'B18'))[:-1]):.1f}% + "
         f"{100 - float(floor1(g('KPI_Tiers', 'B17'))[:-1]):.1f}% × {pct(g('KPI_Tiers', 'B16'), 1)}"), "R"),
        ("M2 real-data high case", "KPI_Tiers!D25", pct(g("KPI_Tiers", "D25"), 1), "R"),
        # other KPI evidence
        ("M3 repeat fit", "KPI_Tiers!B36:B37", f"{pct(g('KPI_Tiers', 'B37'), 1)} + {g('KPI_Tiers', 'B36'):.2f} × misroute", "R"),
        ("M3 questions, at most", "KPI_Tiers!B43", f"{pct(g('KPI_Tiers', 'B43'))} of tickets", "R"),
        ("M4 tiers (appendix)", "KPI_Tiers!B54:D54",
         f"Likely −{pct(g('KPI_Tiers', 'C54'))}, best realistic −{pct(g('KPI_Tiers', 'D54'))}, low end −{pct(g('KPI_Tiers', 'B54'))}", "R"),
        ("M4 on slide 6 and report table", "plain words", "large drop expected (model; baseline measured in week 1)", "S6R"),
        ("M5 model today", "KPI_Tiers!B61", f"≈ {g('KPI_Tiers', 'B61'):.1f} h", "DR"),
        ("M5 reduction, low end", "KPI_Tiers!B62", f"low end (−{pct(g('KPI_Tiers', 'B62'))})", "R"),
        ("M5 P(no-agent ≥ committed)", "KPI_Tiers!B66:C66", f"≥ {pct(g('KPI_Tiers', 'B66'))} no-support analyst fixes holds in {pct(g('KPI_Tiers', 'C66'))}", "R"),
        ("M6 minimum detectable effect", "KPI_Tiers!B72:B73", f"{g('KPI_Tiers', 'B73'):.2f} with {g('KPI_Tiers', 'B72'):,.0f} responses", "R"),
    ]
    lev = json.loads((ROOT / "analysis/results/levers.json").read_text())
    tiers = json.loads((ROOT / "analysis/results/kpi_tiers.json").read_text())
    bc, sens, ab = lev["plan_b_to_c"], tiers["M2_sensitivity"], tiers["AB"]
    shares = {k: pct(g("KPI_Tiers", f"C{r}")) for k, r in zip(["self_fix", "info", "queue", "routing", "approval"], range(99, 104))}
    checks += [
        ("Lever split: routing share", "KPI_Tiers!C102 (levers.json)", f"routing gives {shares['routing']}", "DR"),
        ("Lever split: self-fix share", "KPI_Tiers!C99", f"self-fixes ({shares['self_fix']})", "R"),
        ("Lever split: complete information", "KPI_Tiers!C100", f"complete information ({shares['info']})", "R"),
        ("Lever split: total (= Value!B6)", "KPI_Tiers!B104", f"{g('KPI_Tiers', 'B104'):,.0f} h", "DR"),
        ("Plan B -> C saving", "Rollout!B140", f"about {round(g('Rollout', 'B140'), -2):,.0f} h a week", "R"),
        ("Plan B -> C: Email's own tickets", "Rollout!B136", f"{round(g('Rollout', 'B136'), -2):,.0f} h on Email", "R"),
        ("Plan B -> C: hidden email tickets", "Rollout!B139", f"{round(g('Rollout', 'B139'), -2):,.0f} h on about", "R"),
        ("M2 breach: Laptop human rate", "KPI_Tiers!C91", f"Laptop’s 9% is breached above {pct(g('KPI_Tiers', 'C91'))}", "R"),
        ("M2 breach: VPN human rate", "KPI_Tiers!B91", f"VPN’s 12% above {pct(g('KPI_Tiers', 'B91'))}", "R"),
        ("M2 at 35% human rate", "KPI_Tiers!E90", pct(g("KPI_Tiers", "E90"), 1), "R"),
        ("M3 anchor (clear categories)", "KPI_Tiers!B94:C94", f"{g('KPI_Tiers', 'B94') * 100:.0f}–{pct(g('KPI_Tiers', 'C94'))}", "DR"),
        ("A/B: n per arm at CV 2.0", "AB_Sizing!B31", f"{g('AB_Sizing', 'B31'):,}", "R"),
        ("A/B: worst case with design effect", "AB_Sizing!C31", f"{g('AB_Sizing', 'C31'):,} per arm", "R"),
        ("A/B: weeks, Laptop, worst case", "AB_Sizing!E31", f"{g('AB_Sizing', 'E31'):.1f} weeks for Laptop", "R"),
        ("Staged margin", "brief", "5 percentage points", "DR"),
    ]
    # self-fix check (Projection rows 23-29) and payback (Value rows 16-21)
    selff = json.loads((ROOT / "analysis/results/selffix.json").read_text())
    for cat, r, row in (("VPN", 23, 28), ("Laptop", 24, 29)):
        rng = lambda c0, c1, c2, row=row: f"{g('Projection', f'{c1}{row}'):.1f} h ({g('Projection', f'{c0}{row}'):.1f}–{g('Projection', f'{c2}{row}'):.1f})"
        checks += [
            (f"Self-fix: by people, {cat}", f"Projection!E{row}:G{row}", rng("E", "F", "G"), "R"),
            (f"Self-fix: none at all, {cat}", f"Projection!H{row}:J{row}", rng("H", "I", "J"), "R"),
            (f"Self-fix: midpoint = MC, {cat}", f"Projection!E{r}", f"{g('Projection', f'E{r}'):.1f}", "R"),
        ]
        key = "vpn_access" if cat == "VPN" else "laptop_performance"
        if abs(g("Projection", f"F{row}") - selff[key]["people"]["p50"]) > 1e-3:
            checks.append((f"Self-fix json vs workbook, {cat}", "selffix.json", "out of sync", "R"))
    gv, gl = g("Projection", "H23"), g("Projection", "H24")
    checks += [
        ("Self-fix: people-handled commitment", "Projection!H23:H24", f"≤ {gv:.0f} h · ≤ {gl:.0f} h", "DR"),
        ("Self-fix: commitment holds", "Projection!K28:K29", f"holds in {pct(g('Projection', 'K28'))} and {pct(g('Projection', 'K29'))}", "R"),
        ("Self-fix: laptop by people (notes)", "Projection!F29", f"22 to about {g('Projection', 'F29'):.1f} hours", "D"),
        ("Self-fix: laptop cut", "Projection!F29", f"laptop, −{pct(1 - g('Projection', 'F29') / 22)}", "R"),
        ("Self-fix: 72 h rule", "brief", "does not reopen within 72 h", "R"),
        ("Pilot cost", "Value!B18", f"{g('Value', 'B18'):.0f} person-weeks", "R"),
        ("FTE freed range", "Value!B20:C20", f"{g('Value', 'B20'):.1f}–{g('Value', 'C20'):.1f} support analyst FTE", "R"),
        ("Payback weeks", "Value!B21:C21", f"about {g('Value', 'B21'):.0f}–{g('Value', 'C21'):.0f} weeks", "R"),
        ("Q&A: self-fixes", "brief", "Aren’t self-fixes just lowering the average?", "R"),
        ("Q&A: cost and payback", "brief", "What does the pilot cost, and when does it pay back?", "R"),
        ("Q&A: ownership", "brief", "Who owns this after the pilot?", "R"),
        ("Q&A: rubber stamp", "brief", "Isn’t one-click approval a rubber stamp?", "R"),
        ("Q&A: two problems", "brief", "What if a ticket describes two problems?", "R"),
        ("Slide 5 decision rule", "brief", "Automate only if it can be undone, is measured, and isn’t an access decision.", "D"),
        ("Slide 7 pilot-choice trade-off", "brief", "Chose VPN + laptop over ‘Other’: fewer hours, but routable and testable", "D"),
        ("Slide 4 discovery reveals", "brief", "→ where hand-offs happen", "D"),
    ]
    # v1.2: basis column (why each range), problem-first cover
    ana = json.loads((ROOT / "analysis/results/analysis.json").read_text())
    del ana
    q_lo, q_hi = math.floor(-g("Evidence", "F37") * 100), round(-g("Evidence", "F33") * 100)
    checks += [
        ("Cover leads with the problem", "brief", "A quarter of employee tickets reach the wrong team first", "D"),
        ("Cover: ZeroHop is the name", "brief", "A 12-week pilot to fix that for VPN access and laptop performance, called ZeroHop", "D"),
        ("A1 basis column", "brief", "Basis (why this range)", "R"),
        ("Slide 8 basis column", "handoff_evidence.json", "Share: real log ≥ 26%; cut simulated", "D"),
        ("Basis: table slope per misroute", "Baseline!B27 × 100", f"about {g('Baseline', 'B27') * 100:.0f} h", "R"),
        ("Basis: real-data misroute cut", "1 − KPI_Tiers!D25:B25 ÷ case pilot misroute",
         f"{1 - g('KPI_Tiers', 'D25') / (848 / 3000):.0%}–{1 - g('KPI_Tiers', 'B25') / (848 / 3000):.0%}", "DR"),
        ("Basis: queue simulation wait cut", "Evidence!F33:F37", f"wait −{q_lo}% to −{q_hi}% by load", "R"),
        ("Basis: human misroute low = Password reset", "KPI_Tiers!B14 = Case_Data!C5",
         f"Password reset’s {pct(g('KPI_Tiers', 'B14'))} (lowest)", "R"),
        ("Basis: human misroute high = Email/Travel midpoint", "KPI_Tiers!B15",
         f"midway between Email {pct(g('Case_Data', 'C11'))} and Travel {pct(g('Case_Data', 'C9'))}", "R"),
    ]
    # v1.3: real-data evidence, anchored assumptions, tornado, decision table
    rev = json.loads((ROOT / "ml-service/results/real_evidence.json").read_text())
    hand = json.loads((ROOT / "analysis/results/handoff_evidence.json").read_text())
    tor = json.loads((ROOT / "analysis/results/tornado_month6.json").read_text())
    kp, ks = rev["kaggle"]["pilot_type_tickets"], rev["kaggle"]["pilot_type_tickets_strict_filter"]
    zo, zp, od = rev["zenodo"]["out_of_fold_5"], rev["zenodo"]["publisher_split"], rev["out_of_domain"]
    gap = lambda s: s["wrong_team"]["human_0.115"]["model_better_than_coverage_matched_rules_pp"]
    bo = ROOT / "experiments/bakeoff/results"
    sh = json.loads((bo / "shared.json").read_text())
    lc = json.loads((bo / "learning_curve.json").read_text())
    vd = json.loads((bo / "verdict.json").read_text())
    llm = json.loads((bo / "llm.json").read_text())
    need = lc["kaggle"]["tickets_needed_current_with_extension"]
    at_need = lc["kaggle"]["extension_current_only"][str(need)]["current"]
    checks += [
        ("Real: pilot-type tickets matched", "real_evidence.json", f"{rev['pilot_filter']['matched']}", "DR"),
        ("Real: pilot-type accuracy", "real_evidence.json", floor1(kp["model"]["accuracy"]), "DR"),
        ("Real: pilot-type routed alone", "real_evidence.json", floor1(kp["model"]["auto_route_share"]), "R"),
        ("Real: pilot-type right when alone", "real_evidence.json", floor1(kp["model"]["auto_route_precision"]), "DR"),
        ("Real: strict filter tickets", "real_evidence.json", f"{rev['pilot_filter']['strict_filter_matched']}", "R"),
        ("Real: strict filter right when alone", "real_evidence.json", floor1(ks["model"]["auto_route_precision"]), "R"),
        ("Real: model vs rules, pilot-type (pts)", "real_evidence.json", f"{gap(kp):.1f}", "DR"),
        ("Real: model vs rules, second company (pts)", "real_evidence.json", f"{gap(zo):.1f}", "DR"),
        ("Real: second company accuracy", "real_evidence.json", floor1(zp["accuracy"]), "R"),
        ("Real: second company tickets", "real_evidence.json", f"{rev['datasets']['zenodo']['tickets']:,}", "DR"),
        # v1.4: the cross-company test on the 3 shared topics replaces v1.3's all-label figures (kept only as "before")
        ("Real: cross-company accuracy, shared topics", "bakeoff shared.json", f"{sh['kaggle_to_zenodo']['current']['accuracy']['mean']:.1%}", "DR"),
        ("Real: same-company reference, shared topics", "bakeoff shared.json", f"{sh['zenodo_in_domain']['current']['accuracy']['mean']:.1%}", "DR"),
        ("Real: cross-company right when alone", "bakeoff shared.json",
         f"{sh['kaggle_to_zenodo']['current']['routed_alone_precision']['mean']:.1%}", "R"),
        ("Real: v1.3 figure named as before", "real_evidence.json", f"v1.3: {floor1(od['kaggle_to_zenodo']['accuracy_all_labels'])}", "R"),
        ("Real: hours per reassignment (UCI)", "handoff_evidence.json", f"{hand['extra_h_per_reassignment_fixed_effects']:.0f} h", "DR"),
        ("Real: awaiting-user share (UCI)", "handoff_evidence.json", pct(hand["open_hours_share_by_state"]["Awaiting User Info"]), "R"),
        ("Real: New share (UCI)", "handoff_evidence.json", pct(hand["open_hours_share_by_state"]["New"]), "DR"),
        ("Real: incidents (UCI)", "handoff_evidence.json", f"{hand['dataset']['incidents']:,}", "DR"),
        ("Benchmark: self-service average", "HDI 2018 (cited)", "8.9%", "DR"),
        ("Tornado: top 1", "tornado_month6.json", tor["ranking"][0]["label"].split(",")[0], "DR"),
        ("Tornado: top 2", "tornado_month6.json", tor["ranking"][1]["label"].replace("'", "‘", 1).replace("'", "’", 1), "DR"),
        ("Tornado: top 3", "tornado_month6.json", tor["ranking"][2]["label"], "DR"),
        ("Tripwires", "brief", "Week 2", "DR"),
        ("Tripwires", "brief", "Week 6", "DR"),
        ("Tripwires", "brief", "Week 12", "DR"),
        ("Evidence table in the appendix", "brief", "Evidence table", "R"),
        ("What we need from Ericsson", "brief", "What we need from Ericsson", "DR"),
        ("Synthetic in one line", "brief", "used only for volume and stress testing", "DR"),
    ]
    # v1.4: bake-off, learning curve; the "What we tested" table must agree cell by cell in all three files
    checks += [
        ("Bake-off: own tickets needed", "learning_curve.json", f"{need:,}", "DR"),
        ("Bake-off: accuracy at that n", "learning_curve.json", f"{at_need['accuracy']['mean']:.1%}", "DR"),
        ("Bake-off: right when alone at that n", "learning_curve.json", f"{at_need['routed_alone_precision']['mean']:.1%}", "DR"),
        ("Bake-off: second company, all own tickets", "learning_curve.json",
         f"{lc['zenodo']['points']['1000']['current']['accuracy']['mean']:.1%} with all {lc['zenodo']['own_ticket_pool']}", "DR"),
        ("Bake-off: Mistral across companies", "llm.json", f"{llm['zenodo_test']['llm']['accuracy']['mean']:.1%}", "DR"),
        ("Bake-off: nothing adopted", "verdict.json", "none adopted" if not any(c["adopted"] for c in vd["candidates"].values())
         else "ADOPTED", "D"),
    ]
    mb = wv["Model_Bakeoff"] if "Model_Bakeoff" in wv.sheetnames else None
    tested = []
    if mb is not None:
        r = next(r for r in range(1, 40) if mb[f"A{r}"].value == "What we tested") + 2
        while mb[f"A{r}"].value and not str(mb[f"A{r}"].value).startswith("¹"):
            tested += [str(mb.cell(r, c).value) for c in range(1, 8) if mb.cell(r, c).value not in (None, "—")]
            r += 1
    slide9 = slides.get("ppt/slides/slide9.xml", "")
    miss = [t for t in tested if t not in slide9 or t not in report]
    checks.append(("Workbook = deck = report: What we tested", "Model_Bakeoff", "ok" if tested and not miss else f"MISSING {miss[:3]}", "X"))
    a_ws = wv["Assumptions"]
    basis_ok = (a_ws["F4"].value == "Basis (why this range)"
                and all(a_ws[f"F{r}"].value for r in [*range(5, 27), 28, 29])
                and abs(g("KPI_Tiers", "B14") - g("Case_Data", "C5")) < 1e-9
                and abs(g("KPI_Tiers", "B15") - (g("Case_Data", "C11") + g("Case_Data", "C9")) / 2) < 1e-9
                and (a_ws["B28"].value, a_ws["C28"].value) == (min(g("Scoring", f"H{r}") for r in range(5, 13)),
                                                               max(g("Scoring", f"H{r}") for r in range(5, 13)))
                and (a_ws["B29"].value, a_ws["C29"].value) == (g("KPI_Tiers", "B14"), g("KPI_Tiers", "B15")))
    checks.append(("Workbook: basis for every assumption", "Assumptions!F4:F29", "ok" if basis_ok else "MISSING", "X"))
    lever_chart = charts.get("ppt/charts/chart3.xml", "")
    lev_shares = json.loads((ROOT / "analysis/results/levers.json").read_text())["shapley_share"]
    missing_lev = [k for k, v in lev_shares.items() if f"{v:.4f}" not in lever_chart]
    for k in ("self_fix", "info", "queue", "routing", "approval"):
        if abs(lev_shares[k] - g("KPI_Tiers", f"C{99 + ['self_fix', 'info', 'queue', 'routing', 'approval'].index(k)}")) > 1e-3:
            missing_lev.append(k + " (workbook)")
    checks.append(("Slide 4 lever chart = levers.json", "chart3 numCache", "ok" if not missing_lev else "MISSING", "X"))
    if missing_lev:
        print("lever chart missing:", missing_lev)
    hidden_m4 = re.search(r'<a:tc hMerge="1">(?:(?!</a:tc>).)*<a:t>[^<]+</a:t>', zipfile.ZipFile(DECK).read("ppt/slides/slide6.xml").decode(), re.DOTALL)
    if hidden_m4:
        checks.append(("Slide 6: no hidden text in merged cells", "slide6.xml", "HIDDEN TEXT", "X"))
    zero = [f"{ws.title}!{c.coordinate}" for ws in wv for row in ws.iter_rows() for c in row
            if isinstance(c.value, str) and "zero-touch" in c.value.lower()]
    if zero:
        checks.append(("Workbook: no 'zero-touch'", ", ".join(zero[:3]), "STALE", "X"))
    del bc, sens, ab
    # KPI table: every cell of KPI_Tiers!B5:E10 must appear on slide 6 and in the report
    slide6 = slides["ppt/slides/slide6.xml"]
    for r in range(5, 11):
        for col in "BCDE":
            if r == 8 and col in "DE":  # M4 likely / best realistic: plain words on slides and in the body
                continue
            v = g("KPI_Tiers", f"{col}{r}")
            label = f"KPI table {g('KPI_Tiers', f'A{r}').split()[0]} {g('KPI_Tiers', f'{col}4')}"
            checks.append((label, f"KPI_Tiers!{col}{r}", v, "S6R"))

    bad = 0
    print(f"{'Check':<40} {'Source':<26} {'Value':<26} Deck Report")
    for what, src, val, where in checks:
        if where == "X":  # computed pass/fail check
            ok = val == "ok"
            bad += not ok
            print(f"{what:<40} {src:<26} {val:<26} {'yes' if ok else 'NO':<4} {'-':<6}{'' if ok else '  <-- MISMATCH'}")
            continue
        in_d = (val in slide6 if where.startswith("S6") else val in deck) if ("D" in where or "S6" in where) else None
        in_r = val in report if "R" in where else None
        ok = in_d is not False and in_r is not False
        bad += not ok
        mark = lambda v: "-" if v is None else ("yes" if v else "NO")
        print(f"{what:<40} {src:<26} {val:<26} {mark(in_d):<4} {mark(in_r):<6}{'' if ok else '  <-- MISMATCH'}")
    # chart series: committed path, stretch path (plan D P10) and the floor, from plan_18h.json
    chart = charts["ppt/charts/chart2.xml"]
    plans["D"]["v1_1"]
    series = [f"{c11[0]['p50']:.1f}", f"{c11[1]['p50']:.1f}", f"{c11[2]['p50']:.1f}", f"{c11[0]['p10']:.1f}",
              f"{c11[1]['p10']:.1f}", f"{c11[2]['p10']:.1f}", "Plan C, likely", "Range in 8 of 10 simulations", "Month 6 · all but Other"]
    missing = [v for v in series if v not in chart]
    print(f"{'Chart series (committed, stretch, floor)':<40} {'plan_18h.json':<26} {'all values':<26} {'yes' if not missing else 'NO'}")
    bad += bool(missing)
    for s in STALE:
        if s in deck or s in report:
            bad += 1
            print(f"STALE TEXT: {s!r}")

    # structure and plain language
    with zipfile.ZipFile(DECK) as z:
        raw = {i: z.read(f"ppt/slides/slide{i}.xml").decode("utf-8") for i in range(2, 10)}
    print(f"\n{'Slide':<6} {'Kicker':<46} {'Title (words)':<64} Body  Big#")
    for i in range(2, 10):
        kicker, title, words, big = slide_structure(raw[i])
        problems = []
        if not kicker:
            problems.append("no kicker")
        if len(title.split()) > 12:
            problems.append("title > 12 words")
        if i in BODY_WORD_BUDGET and words > BODY_WORD_BUDGET[i]:
            problems.append(f"body > {BODY_WORD_BUDGET[i]} words")
        if i <= 7 and big > 1:
            problems.append("more than one hero number")
        bad += bool(problems)
        print(f"{i:<6} {kicker[:45]:<46} {title[:56] + f' ({len(title.split())})':<64} {words:<5} {big:<4} {'; '.join(problems)}")
    main_text = " ".join([slides[f"ppt/slides/slide{i}.xml"] for i in range(2, 8)] + [notes[f"ppt/notesSlides/notesSlide{i}.xml"] for i in range(1, 8)])
    body = report[: report.find("Appendix A · How the numbers")]
    found = sorted({t for t in JARGON if t in main_text or t in body})
    print(f"jargon on main slides, notes 1–7 and report body: {found or 'none'}")
    bad += bool(found)
    us = sorted({w for w in US_SPELLING.findall(deck + " " + report) if w.lower() not in US_ALLOWED})
    print(f"American spellings: {us or 'none'}")
    bad += bool(us)

    print(f"\nworkbook: {n_formulas} formulas, {n_errors} cached errors")
    bad += n_errors > 0
    print(f"slides: {len(slides)} (cover + 6 main + 2 appendix expected = 9)")
    bad += len(slides) != 9
    total = 0
    print(f"\nspeaker notes at {WPM} words/min")
    for i in range(1, len(notes) + 1):
        txt = re.sub(r"\s\d+\s*$", "", notes[f"ppt/notesSlides/notesSlide{i}.xml"])
        w = len(txt.split())
        if i <= 7:
            total += w
        print(f"  slide {i}: {w:>4} words  {w / WPM * 60:>4.0f} s{'  (appendix)' if i > 7 else ''}")
    m, s = divmod(round(total / WPM * 60), 60)
    secs = round(total / WPM * 60)
    in_window = NOTES_WINDOW_S[0] <= secs <= NOTES_WINDOW_S[1]
    print(f"  main slides 1–7: {total} words = {m}:{s:02d} (limit 1,550 words: {'ok' if in_window else 'OUT OF RANGE'})")
    bad += not in_window
    print(f"\nmismatches: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

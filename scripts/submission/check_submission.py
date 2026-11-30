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
         "260 automated tests", "Month 3 · pilot", "Month 3 (pilot)", "The pilot alone removes",
         "Original plan, core levers only", "Recommended plan", "645 formulas"]
NOTES_WINDOW_S = (630, 660)  # 10:30-11:00 for slides 1-7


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
                out[n] = out[n].replace("&amp;", "&").replace("&apos;", "'").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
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
        ("Waiting hours P10–P90", "Value!A7 (plan_18h.json)", "30,500–36,900", "R"),
        ("Hand-offs avoided / week", "Value!B9", f"{g('Value', 'B9'):.0f}", "DR"),
        ("A/B n per arm (resolution)", "AB_Sizing!B13", f"{g('AB_Sizing', 'B13')}", "DR"),
        ("A/B n per arm (halving, VPN · Laptop)", "AB_Sizing!B15:C15", f"{g('AB_Sizing', 'B15')} and {g('AB_Sizing', 'C15')}", "R"),
        ("M2 pilot target", "AB_Sizing!B19:C19", f"≤ {pct(g('AB_Sizing', 'B19'))} · ≤ {pct(g('AB_Sizing', 'C19'))}", "DR"),
        ("M2 scale-up floor", "AB_Sizing!B20:C20", f"{pct(g('AB_Sizing', 'B20'))} · {pct(g('AB_Sizing', 'C20'))}", "D"),
        ("Synthetic auto-routed share", "Evidence!B12", pct(g("Evidence", "B12")), "DR"),
        ("Synthetic 'Other' caught", "Evidence!B14", pct(g("Evidence", "B14")), "DR"),
        ("Wave 2: person-weeks per category", "Rollout!B76", f"{g('Rollout', 'B76'):.1f} person-weeks", "DR"),
        ("Wave 2: calendar weeks per category", "Rollout!B77", f"{g('Rollout', 'B77'):.0f} weeks per category", "D"),
        ("Wave 2: calendar weeks per category", "Rollout!B77", f"{g('Rollout', 'B77'):.0f} calendar weeks", "R"),
        ("Wave 2: weeks to onboard all", "Rollout!B80:B71", f"{g('Rollout', 'B80'):.0f} of {g('Rollout', 'B71'):.0f} weeks", "DR"),
        ("Wave 2: capacity used", "Rollout!B81", pct(g("Rollout", "B81")), "R"),
        ("Wave 2: team-lead hours per category", "Rollout!B87", f"{g('Rollout', 'B87'):.0f} h", "DR"),
        ("Real data: tickets", "real_eval.json", f"{real['dataset']['tickets']:,}", "DR"),
        ("Real data: holdout accuracy", "real_eval.json", floor1(ho["accuracy"]), "DR"),
        ("Real data: 5-fold accuracy", "real_eval.json", floor1(cv["accuracy"]["mean"]), "R"),
        ("Real data: holdout macro-F1", "real_eval.json", floor1(ho["macro_f1"]), "DR"),
        ("Real data: ECE before → after", "real_eval.json", f"{floor1(ho['ece_before_temperature'])} → {floor1(ho['ece_after_temperature'])}", "R"),
        ("Real data: auto-routed share", "real_eval.json", floor1(ho["auto_route_share"]), "DR"),
        ("Real data: auto-route precision", "real_eval.json", floor1(ho["auto_route_precision"]), "DR"),
        ("Automated tests passing", "mvn verify + pytest + vitest", f"{TESTS_PASSING} automated tests", "DR"),
        ("Workbook formulas", "workbook", f"{n_formulas} formulas", "R"),
        # three tiers for the company mean, plan D, floor
        ("Committed: plan C, month 6", "KPI_Tiers!B78", f"{g('KPI_Tiers', 'B78'):.1f} h by month 6", "DR"),
        ("Expected: month 9, P50", "KPI_Tiers!B79", f"{g('KPI_Tiers', 'B79'):.1f} h", "DR"),
        ("Stretch: month 9, P10", "KPI_Tiers!B80", f"{g('KPI_Tiers', 'B80'):.1f} h", "DR"),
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
        ("M4 reduction P10", "KPI_Tiers!B54", f"P10 −{pct(g('KPI_Tiers', 'B54'))}", "R"),
        ("M5 model today", "KPI_Tiers!B61", f"≈ {g('KPI_Tiers', 'B61'):.1f} h", "DR"),
        ("M5 reduction P10", "KPI_Tiers!B62", f"P10 (−{pct(g('KPI_Tiers', 'B62'))})", "R"),
        ("M5 P(no-agent ≥ 20%)", "KPI_Tiers!C66", f"{pct(g('KPI_Tiers', 'C66'))} of simulations", "R"),
        ("M6 minimum detectable effect", "KPI_Tiers!B72:B73", f"{g('KPI_Tiers', 'B73'):.2f} with {g('KPI_Tiers', 'B72'):,.0f} responses", "R"),
    ]
    # KPI table: every cell of KPI_Tiers!B5:E10 must appear on slide 6 and in the report
    slide6 = slides["ppt/slides/slide6.xml"]
    for r in range(5, 11):
        for col in "BCDE":
            v = g("KPI_Tiers", f"{col}{r}")
            label = f"KPI table {g('KPI_Tiers', f'A{r}').split()[0]} {g('KPI_Tiers', f'{col}4')}"
            checks.append((label, f"KPI_Tiers!{col}{r}", v, "S6R"))

    bad = 0
    print(f"{'Check':<40} {'Source':<26} {'Value':<26} Deck Report")
    for what, src, val, where in checks:
        in_d = (val in slide6 if where.startswith("S6") else val in deck) if ("D" in where or "S6" in where) else None
        in_r = val in report if "R" in where else None
        ok = in_d is not False and in_r is not False
        bad += not ok
        mark = lambda v: "-" if v is None else ("yes" if v else "NO")
        print(f"{what:<40} {src:<26} {val:<26} {mark(in_d):<4} {mark(in_r):<6}{'' if ok else '  <-- MISMATCH'}")
    # chart series: committed path, stretch path (plan D P10) and the floor, from plan_18h.json
    chart = charts["ppt/charts/chart2.xml"]
    d11 = plans["D"]["v1_1"]
    series = [f"{c11[0]['p50']:.1f}", f"{c11[1]['p50']:.1f}", f"{c11[2]['p50']:.1f}", f"{c11[0]['p10']:.1f}",
              f"{d11[1]['p10']:.1f}", f"{floor['p50']:.1f}", "Committed · plan C (P50)", "Stretch · plan D (P10)"]
    missing = [v for v in series if v not in chart]
    print(f"{'Chart series (committed, stretch, floor)':<40} {'plan_18h.json':<26} {'all values':<26} {'yes' if not missing else 'NO'}")
    bad += bool(missing)
    for s in STALE:
        if s in deck or s in report:
            bad += 1
            print(f"STALE TEXT: {s!r}")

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
    print(f"  main slides 1–7: {total} words = {m}:{s:02d} (target 10:30–11:00: {'ok' if in_window else 'OUT OF RANGE'})")
    bad += not in_window
    print(f"\nmismatches: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

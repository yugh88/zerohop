"""v1.4.2: turn the under-10 h commitment into a decision rule between plan D (month 6) and plan C (month 9).

Run from the repo root on the v1.4 working copies (each anchor must occur exactly once, so a second run stops):
    python scripts/submission/apply_decision_rule.py
then recalculate the workbook (LibreOffice) and run check_submission.py.

What changes and why:
- analysis/plan_18h.py re-run with its fixed seed reproduces analysis/results/plan_18h.json exactly, so no assumption
  moves. Plan D (Other in wave 2) is under 10 h at month 6 in 92.3% of runs, the same 9-in-10 standard the month-9
  commitment uses. Plan D depends on one thing we cannot know yet: whether at least half of past Other tickets route
  right (the low end of the 50-80% range the projection draws from). The week-2 replay measures it, the silent trial
  confirms it on live tickets, and the plan is set in week 6.
- The rule only stands if plan D's month-6 P(< 10 h) is at least 85%; otherwise this script stops.
- One line on why the pilot cannot reach 10 h alone: with VPN and laptop at zero hours the company average is still
  (ticket-hours - VPN - laptop) / 12,000 + 0.95 h gap, a live formula in Baseline!B28.
- Fixes the plan-D request-type labels on the Rollout sheet (A93:A100 pointed at empty rows).
Every number is read from analysis/results/plan_18h.json or the workbook.
"""

from __future__ import annotations

import json
import re
import sys
import textwrap
from copy import copy
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_clarity import EMU, find, once, replace_shape, rewrite, set_text
from apply_evidence import edit_table, rep, report_table_cell

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "ZeroHop_CaseStudy1_Deck.pptx"
REPORT = ROOT / "ZeroHop_CaseStudy1_Report.docx"
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
README = ROOT / "README.txt"

PLAN = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())
C6, C9 = PLAN["plans"]["C"]["v1_1"][1], PLAN["plans"]["C"]["v1_1"][2]
D6 = PLAN["plans"]["D"]["v1_1"][1]
BAR = 0.85
if D6["prob_below_target"] < BAR:
    sys.exit(f"plan D month-6 P(< 10 h) = {D6['prob_below_target']:.1%} < {BAR:.0%}: rule not applied")

_v = openpyxl.load_workbook(BOOK, data_only=True)
D_WEEKS, D_CAP = _v["Rollout"]["B107"].value, _v["Rollout"]["B108"].value
WAVE_WEEKS = _v["Rollout"]["B71"].value
TEAM = _v["Rollout"]["B63"].value
cd = _v["Case_Data"]
_hours = sum(cd[f"B{r}"].value * cd[f"D{r}"].value for r in range(5, 13))
ZERO_PILOT = (_hours - cd["B6"].value * cd["D6"].value - cd["B7"].value * cd["D7"].value) / cd["B13"].value \
    + (_v["Baseline"]["B17"].value - _hours / cd["B13"].value)


def pc(x: float) -> str:
    return f"{x * 100:.1f}%"


PD, PC = pc(D6["prob_below_target"]), pc(C9["prob_below_target"])
GATE = "the silent trial shows ≥ 50% of past Other tickets routed right"
RULE = f"Under 10 h by month 6 if {GATE} (plan D, {PD}); otherwise by month 9 (plan C, {PC})."
STAFF = f"same {TEAM} people, {D_WEEKS:.0f} of {WAVE_WEEKS:.0f} weeks"
ZERO_LINE = (f"Even if VPN and laptop fell to zero hours, the company average would be {ZERO_PILOT:.1f} h, so the pilot "
             "proves the method and the rollout reaches the target.")


# ============================================================================= deck
def add_table_row(x: str, name: str, copy_row: int, at: int) -> str:
    """Insert a copy of row `copy_row` at position `at` in a native table and grow the frame by that row's height."""
    m = re.search(rf'<p:graphicFrame>(?:(?!</p:graphicFrame>).)*name="{name}".*?</p:graphicFrame>', x, re.DOTALL)
    frame = m.group(0)
    rows = list(re.finditer(r"<a:tr .*?</a:tr>", frame, re.DOTALL))
    new_row = rows[copy_row].group(0)
    h = int(re.search(r'<a:tr h="(\d+)"', new_row).group(1))
    pos = rows[at].start()
    frame = frame[:pos] + new_row + frame[pos:]
    g = re.search(r'(<a:ext cx="\d+" cy=")(\d+)("/>)', frame)
    frame = frame[:g.start()] + g.group(1) + str(int(g.group(2)) + h) + g.group(3) + frame[g.end():]
    return x[:m.start()] + frame + x[m.end():]


def slide7(x: str) -> str:
    x = set_text(x, "s7", "Under 10 h: month 6 if Other routes right, else month 9", name="Text 1", text='type="title"')
    x = set_text(x, "s7", "Committed: month 6 or month 9", name="Text 2")
    x = set_text(x, "s7", [RULE.replace(f"(plan C, {PC}).", f"(plan C, {PC}; month 6 likely {C6['p50']:.1f} h, {pc(C6['prob_below_target'])}).")
                           + f" Plan D: {STAFF}. Floor {PLAN['floor']['p50']:.1f} h."], name="Text 3")
    x = add_table_row(x, "plan b table", copy_row=2, at=1)
    x = edit_table(x, "plan b table", {
        (1, 0): "Week 6: Other routed right ≥\u00a050%",
        (1, 1): f"Plan D: Other joins wave 2; under 10 h by month 6 (likely {D6['p50']:.1f} h)",
        (2, 0): "Week 6: misrouting flat",
        (2, 1): "Relabel from re-route reasons; fix team boundaries",
        (3, 0): "Week 12: misrouting down, time flat",
        (3, 1): "Move effort to approvals or capacity",
    })
    # make room for the new row: shorter minimum row height, table into the gap above it, both cards 0.15" lower
    x = frame_rows(x, "plan b table", row_h=0.3, y=3.5)
    dy = 0.15
    for name, h in (("impact card", 1.53), ("trade-off card", 1.53), ("Text 3", 1.03), ("trade-off list", 1.10)):
        x = shift(x, name, dy, h - dy)
    for name in ("Text 2", "Text 5"):
        x = shift(x, name, dy)
    return x


def frame_rows(x: str, name: str, row_h: float, y: float) -> str:
    m = re.search(rf'<p:graphicFrame>(?:(?!</p:graphicFrame>).)*name="{name}".*?</p:graphicFrame>', x, re.DOTALL)
    frame = re.sub(r'<a:tr h="\d+"', f'<a:tr h="{round(row_h * EMU)}"', m.group(0))
    n = len(re.findall(r"<a:tr ", frame))
    frame = re.sub(r'<a:off x="(\d+)" y="\d+"/>\s*<a:ext cx="(\d+)" cy="\d+"/>',
                   lambda g: f'<a:off x="{g.group(1)}" y="{round(y * EMU)}"/><a:ext cx="{g.group(2)}" cy="{round(n * row_h * EMU)}"/>',
                   frame, count=1)
    return x[:m.start()] + frame + x[m.end():]


def shift(x: str, name: str, dy: float, h: float | None = None) -> str:
    m = find(x, "s7", name=name)
    sp = m.group(0)
    g = re.search(r'<a:off x="(\d+)" y="(\d+)"/>\s*<a:ext cx="(\d+)" cy="(\d+)"/>', sp)
    y0 = int(g.group(2)) + round(dy * EMU)
    cy = round(h * EMU) if h is not None else int(g.group(4))
    sp = sp[:g.start()] + f'<a:off x="{g.group(1)}" y="{y0}"/><a:ext cx="{g.group(3)}" cy="{cy}"/>' + sp[g.end():]
    return replace_shape(x, m, sp)


S7_NOTE_OLD = ("Anchoring my assumptions in real data made this worse: month six is likely 9.7 hours, under 10 in only two "
               "of three runs. So I commit to under 10 hours by month nine, when every category is live: likely 9.1 hours, "
               "in 92.3% of simulations.")
S7_NOTE_NEW = (f"Anchoring in real data made this worse: month six is likely {C6['p50']:.1f} hours, under 10 in two of three "
               "runs. The commitment: if the silent trial routes at least half of past Other tickets right, "
               f"under 10 hours by month six, plan D, {PD}; otherwise by month nine, plan C, {PC}.")


def deck_part(name: str, data: bytes) -> bytes:
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    if name == "ppt/slides/slide7.xml":
        x = slide7(x)
    elif name == "ppt/notesSlides/notesSlide7.xml":
        x = once(x, S7_NOTE_OLD, S7_NOTE_NEW, "notes 7")
    return x.encode("utf-8")


# ============================================================================= report
EXEC_OLD = ("Rolled out to every concrete category by month 6, the company average falls from the stated 18 h to a likely "
            "9.7 h by month 6 (67.5% of simulations under 10 h) and below 10 h by month 9 (committed; likely 9.1 h, 92.3%), "
            "against a modelled floor of 5.4 h.")
EXEC_NEW = (f"Rolled out company-wide, the average falls from the stated 18 h towards a modelled floor of "
            f"{PLAN['floor']['p50']:.1f} h. Committed: {RULE[0].lower()}{RULE[1:]}")
S8_OLD = ("Two categories cannot remove 44% of hours alone. Committed, if wave 2 follows: below 10 h by month 9 (plan C; "
          "likely 9.1 h, 92.3% of simulations). Month 6 is likely 9.7 h (67.5%), no longer the commitment. Best realistic "
          "8.3 h; floor 5.4 h; plan D 9.1 h by month 6, riskier (A6).")
S8_NEW = (f"Two categories cannot remove 44% of hours alone. Committed: under 10 h by month 6 if {GATE} (plan D, {PD} of "
          f"simulations; {STAFF}); otherwise by month 9 (plan C, {PC}; month 6 likely {C6['p50']:.1f} h, "
          f"{pc(C6['prob_below_target'])}). Other has no single owner, so the measure decides, not us. Best realistic "
          f"{C9['p10']:.1f} h; floor {PLAN['floor']['p50']:.1f} h (A6).")
S1_OLD = "Eight points cannot prove cause, so the correlation sets the hypothesis that discovery tests in weeks 1–2."
QA_OLD = ("92.3% of simulated futures are under 10 h by month 9 for plan C; month 6 only 67.5%, after we anchored self-fix "
          "and queue assumptions in real data. If Finance access slips, month 6 falls to 14%. The pilot alone does not claim it.")
QA_NEW = (f"{PD} of simulated futures are under 10 h by month 6 with plan D (needs ≥ 50% of past Other routed right), "
          f"else by month 9 with plan C ({PC}); plan C's month 6 is {pc(C6['prob_below_target'])}. If Finance access slips, "
          "month 6 falls to 14%. The pilot alone does not claim it.")


def report(x: str) -> str:
    x = rep(x, EXEC_OLD, EXEC_NEW, "exec summary")
    x = rep(x, S8_OLD, S8_NEW, "section 8 objective")
    x = rep(x, S1_OLD, S1_OLD + " " + ZERO_LINE, "section 1")
    x = rep(x, QA_OLD, QA_NEW, "Q&A how sure")
    x = report_table_cell(x, "Other stays with people; plan D off", "Other stays with people; plan C, month 9", "s8 table")
    x = report_table_cell(x, "C · all concrete categories by wave 2 (recommended)",
                          "C · all concrete categories by wave 2 (if Other < 50%)", "A6 plan C")
    x = report_table_cell(x, "D · plan C with Other / unclear in wave 2", "D · plan C plus Other in wave 2 (if ≥ 50%)", "A6 plan D")
    return x


def report_part(name: str, data: bytes) -> bytes:
    return report(data.decode("utf-8")).encode("utf-8") if name == "word/document.xml" else data


# ============================================================================= workbook
def workbook() -> None:
    wb = openpyxl.load_workbook(BOOK)
    b = wb["Baseline"]
    assert b["A28"].value is None and b["A29"].value is None
    b["A28"] = "Company mean if VPN access and Laptop performance fell to 0 h (h, incl. the gap)"
    b["B28"] = "=(E13-E6-E7)/B13+B19"
    b["B28"].number_format = "0.0"
    b["A29"] = ("Still above the 10 h target: the pilot proves the method, and the rollout (Rollout sheet) reaches the "
                "target.")
    for c in ("A28", "B28", "A29"):
        b[c].font = Font(name="Arial", size=10, italic=c == "A29")

    r = wb["Rollout"]
    for i, row in enumerate(range(93, 101)):  # plan D labels pointed at empty rows (Case_Data!A55:A62)
        assert r[f"A{row}"].value == f"=Case_Data!A{55 + i}", r[f"A{row}"].value
        r[f"A{row}"] = f"=Case_Data!A{5 + i}"
    r["A41"] = once(r["A41"].value, "(recommended)", "(committed if the Other gate fails: month 9)", "Rollout A41")
    r["A91"] = once(r["A91"].value, "(expected path; extra dependency)", "(committed if the Other gate passes: month 6)",
                    "Rollout A91")
    r["A105"] = once(r["A105"].value, ", so plan C stays the committed plan.",
                     f": the same {TEAM} people, B107 of 13 weeks at B108 of capacity. Decision rule (v1.4.2): {RULE} The "
                     "week-2 replay measures the Other share, the silent trial confirms it on live tickets, and the plan "
                     "is set in week 6 (Decision_Table row 6).", "Rollout A105")
    r["A105"] = r["A105"].value.replace("B107 of 13 weeks at B108 of capacity",
                                        f"{D_WEEKS:.0f} of {WAVE_WEEKS:.0f} weeks at {D_CAP:.0%} of capacity (B107:B108)")

    k = wb["KPI_Tiers"]
    k["A79"] = "Committed if the Other gate fails: plan C, month 9 (all live): P50 · P(< 10 h) in column C"
    k["A81"] = "Committed if the Other gate passes: plan D, month 6: P50 · P(< 10 h) in column C"
    assert k["C81"].value is None
    k["C81"] = round(D6["prob_below_target"], 4)
    k["C81"].number_format = k["C79"].number_format
    k["C81"].font = copy(k["C79"].font)
    k["C81"].fill = copy(k["C79"].fill)

    d = wb["Decision_Table"]
    d["D6"] = once(d["D6"].value, "≥ 50%", "≥ 50%: plan D, under 10 h by month 6", "DT D6")
    d["F6"] = once(d["F6"].value, "plan D off; re-run months 6 and 9", "plan D off: under 10 h by month 9 (plan C)", "DT F6")
    d["G6"] = once(d["G6"].value, "Week 2", "Week 2 replay; silent trial confirms; plan set in week 6", "DT G6")

    rd = wb["README"]
    rd["B17"] = once(rd["B17"].value, "and the misroute path.",
                     "and the misroute path. Decision rule between plan C and plan D: note in A105.", "README B17")
    wb.save(BOOK)


def readme_txt() -> None:
    t = README.read_text()
    anchor = "Technical terms are explained in plain words in report Appendix A5.\n"
    new = (f"Commitment (v1.4.2): {RULE[0].lower()}{RULE[1:]} Plan D uses the {STAFF}. {ZERO_LINE.replace('h, so', 'h (workbook Baseline!B28), so')}")
    t = once(t, anchor, anchor + "\n" + "\n".join(textwrap.wrap(new, 120)) + "\n", "README")
    README.write_text(t)


def main() -> None:
    rewrite(DECK, deck_part)
    rewrite(REPORT, report_part)
    workbook()
    readme_txt()
    print(f"v1.4.2 applied: plan D month 6 {D6['p50']:.2f} h, P {PD}; plan C month 6 {C6['p50']:.2f} h, "
          f"P {pc(C6['prob_below_target'])}; plan C month 9 {C9['p50']:.2f} h, P {PC}; zero-pilot mean {ZERO_PILOT:.2f} h")


if __name__ == "__main__":
    main()

"""v1.3 evidence round: real data first for Task 3, anchored assumptions and a decision table for Task 6.

Run from the repo root on the v1.2 working copies, after the analysis chain and evidence_book.py + recalculation:
    python scripts/submission/evidence_book.py && <recalculate workbook> && python scripts/submission/apply_evidence.py

What changes and why (details in docs/decisions or the final report to the author):
- Task 3: the model is re-tested on real tickets restricted to VPN / laptop-type text, on a second real dataset and
  across datasets, against learned keyword rules. Synthetic data drops to one line ("used only for volume and stress
  testing"). The 5-point claim is reported as measured: it holds on one dataset and fails on the other.
- Task 6: self-fix shares are anchored to a published benchmark (8.9% average) and the queue-wait share to a real
  ServiceNow log (26%). Both made the projection worse: laptop 11.0 h -> 13.0 h, month 6 8.8 h -> 9.7 h with 67.5% under
  10 h, so the company commitment moves to month 9 (92.3%). A tornado ranks the assumptions; the top 3 go on the risks
  slide with week-2 carry-on / change-plan numbers; the fallback table gets tripwire weeks (2, 6, 12).
Every number is read from analysis/results/*.json, ml-service/results/*.json or the recalculated workbook. Every anchor
must occur exactly once, so a second run on patched files stops instead of editing twice.
"""

from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_clarity import esc, find, once, paras, replace_shape, rewrite, set_text

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "ZeroHop_CaseStudy1_Deck.pptx"
REPORT = ROOT / "ZeroHop_CaseStudy1_Report.docx"
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
RES = ROOT / "analysis/results"
PLAN = json.loads((RES / "plan_18h.json").read_text())
KPI = json.loads((RES / "kpi_tiers.json").read_text())
SELF = json.loads((RES / "selffix.json").read_text())
LEV = json.loads((RES / "levers.json").read_text())
TOR = json.loads((RES / "tornado_month6.json").read_text())
HAND = json.loads((RES / "handoff_evidence.json").read_text())
REAL = json.loads((ROOT / "ml-service/results/real_evidence.json").read_text())
WV = openpyxl.load_workbook(BOOK, data_only=True)


def g(sheet: str, ref: str):
    return WV[sheet][ref].value


def f1(x: float) -> str:
    """Percent with one decimal, never rounded up (the convention of check_submission.floor1)."""
    import math
    return f"{math.floor(x * 1000 + 1e-9) / 10:.1f}%"


def pp(x: float) -> str:
    """Probability with one decimal, rounded as quoted since v1.0."""
    return f"{x:.1%}"


def p0(x: float) -> str:
    return f"{x:.0%}"


# ----------------------------------------------------------------------------- the numbers
P = PLAN["pilot"]
VPN, LAP = P["vpn_access"]["v1_1"], P["laptop_performance"]["v1_1"]
VPN1, LAP1 = P["vpn_access"]["v1"], P["laptop_performance"]["v1"]
C = PLAN["plans"]["C"]["v1_1"]
D = PLAN["plans"]["D"]["v1_1"]
C2 = PLAN["plans"]["C2"]["v1_1"]
A_, B_ = PLAN["plans"]["A"]["v1_1"], PLAN["plans"]["B"]["v1_1"]
FL = PLAN["floor"]
WH = PLAN["waiting_hours_removed_per_week"]
SAVE = g("KPI_Tiers", "B104")
SH = {k: g("KPI_Tiers", f"C{r}") for k, r in zip(["self_fix", "info", "queue", "routing", "approval"], range(99, 104))}
HRS = {k: g("KPI_Tiers", f"B{r}") for k, r in zip(["self_fix", "info", "queue", "routing", "approval"], range(99, 104))}
SV, SL = SELF["vpn_access"], SELF["laptop_performance"]
M1C = {k: KPI["M1"][k]["committed"] for k in KPI["M1"]}
KP = REAL["kaggle"]["pilot_type_tickets"]
KS = REAL["kaggle"]["pilot_type_tickets_strict_filter"]
KA = REAL["kaggle"]["all_tickets"]
ZO, ZP = REAL["zenodo"]["out_of_fold_5"], REAL["zenodo"]["publisher_split"]
OD = REAL["out_of_domain"]
GAP_K = KP["wrong_team"]["human_0.115"]["model_better_than_coverage_matched_rules_pp"]
GAP_Z = ZO["wrong_team"]["human_0.115"]["model_better_than_coverage_matched_rules_pp"]
GAP_KS = KS["wrong_team"]["human_0.115"]["model_better_than_coverage_matched_rules_pp"]
N_PILOT, N_STRICT = REAL["pilot_filter"]["matched"], REAL["pilot_filter"]["strict_filter_matched"]
TOP = TOR["ranking"][:3]
HO = json.loads((ROOT / "ml-service/results/real_eval.json").read_text())["holdout_80_20"]
CUT_LO = 1 - g("KPI_Tiers", "D25") / (848 / 3000)
CUT_HI = 1 - g("KPI_Tiers", "B25") / (848 / 3000)
UCI_H = HAND["extra_h_per_reassignment_fixed_effects"]
UCI_NEW = HAND["open_hours_share_by_state"]["New"]
UCI_USER = HAND["open_hours_share_by_state"]["Awaiting User Info"]
OTHER_ALONE = KP["model"]["auto_route_share"] * KP["model"]["auto_route_precision"]
M5 = KPI["M5"]
M4 = KPI["M4"]
LEVER_ORDER = sorted(SH, key=lambda k: -SH[k])
LEVER_NAME = {"self_fix": "Self-fix", "info": "Complete info", "queue": "Queue order", "routing": "Routing", "approval": "Approval wait"}

# one-line labels for the top 3 assumptions (deck and report)
TOP_LABEL = {
    "info_completeness_gain": "Handling cut, complete fields",
    "other_capture_rate": "‘Other’ tickets caught",
    "queue_wait_share": "Queue wait share",
}
assert [t["assumption"] for t in TOP] == list(TOP_LABEL), [t["assumption"] for t in TOP]
TOP_ROWS = [  # label (range), carry on if (week 2), else
    (f"{TOP_LABEL['info_completeness_gain']} (10–25%)", "≥ 10% of hours wait on the employee", "re-run with the measured share"),
    (f"{TOP_LABEL['other_capture_rate']} (50–80%)", "≥ 50% of past Other routed right", "Other stays with people"),
    (f"{TOP_LABEL['queue_wait_share']} (25–60%)", "≥ 25% of open time is queueing", "drop queue order from the plan"),
]


def plan_cell(w: dict) -> str:
    p = w["prob_below_target"]
    return f"{w['p50']:.1f} h · {'&gt; 99.9%' if p >= 0.9995 else p0(p)}"


# ============================================================================= deck
def table_cells(xml: str, name: str) -> tuple[re.Match, list[list[str]]]:
    m = re.search(rf'<p:graphicFrame>(?:(?!</p:graphicFrame>).)*name="{name}".*?</p:graphicFrame>', xml, re.DOTALL)
    rows = [re.findall(r"<a:tc[ >].*?</a:tc>", tr, re.DOTALL) for tr in re.findall(r"<a:tr .*?</a:tr>", m.group(0), re.DOTALL)]
    return m, rows


def set_cell(tc: str, text: str) -> str:
    """Replace the text of a table cell, keeping the first run's formatting."""
    runs = re.findall(r"<a:r>.*?</a:r>", tc, re.DOTALL)
    first = runs[0]
    new_run = re.sub(r"<a:t>[^<]*</a:t>", f"<a:t>{esc(text)}</a:t>", first)
    body = re.search(r"(<a:p>.*</a:p>)", tc, re.DOTALL).group(1)
    ppr = re.search(r"<a:pPr[^>]*/>|<a:pPr[^>]*>.*?</a:pPr>", body, re.DOTALL)
    end = re.search(r"<a:endParaRPr[^>]*/>", body)
    new_body = f"<a:p>{ppr.group(0) if ppr else ''}{new_run}{end.group(0) if end else ''}</a:p>"
    return tc.replace(body, new_body)


def edit_table(xml: str, name: str, edits: dict[tuple[int, int], str]) -> str:
    """Edit cells by (row, column) position; identical cell texts elsewhere are left alone."""
    m, _ = table_cells(xml, name)
    frame = m.group(0)
    out, pos = [], 0
    for r, tr in enumerate(re.finditer(r"<a:tr .*?</a:tr>", frame, re.DOTALL)):
        out.append(frame[pos:tr.start()])
        row, cpos, parts = tr.group(0), 0, []
        for c, tc in enumerate(re.finditer(r"<a:tc[ >].*?</a:tc>", row, re.DOTALL)):
            parts.append(row[cpos:tc.start()])
            parts.append(set_cell(tc.group(0), edits[(r, c)]) if (r, c) in edits else tc.group(0))
            cpos = tc.end()
        parts.append(row[cpos:])
        out.append("".join(parts))
        pos = tr.end()
    out.append(frame[pos:])
    return xml[: m.start()] + "".join(out) + xml[m.end():]


def notes_set(x: str, old: str, new: str, where: str) -> str:
    return once(x, esc(old), esc(new), where)


def slide3(x: str) -> str:
    return set_text(x, "s3", f"VPN 20 → {VPN['p50']:.1f} h  ·  Laptop 22 → {LAP['p50']:.0f} h", name="Text 6")


def slide4(x: str) -> str:
    x = set_text(x, "s4", [(f"Start with a clearer form plus keyword rules; the model replaces them per category only if it cuts "
                           f"wrong-team tickets by ≥ 5 percentage points. Real tickets: {GAP_K:.1f} points on one company, "
                           f"{GAP_Z:.1f} on another.")], name="Text 50")
    return set_text(x, "s4", f"Of the hours saved, routing gives {p0(SH['routing'])}; reading the text also enables self-fixes "
                             "and complete tickets.", name="lever sentence")


def slide6(x: str) -> str:
    edits = {}
    for r, row in enumerate(range(5, 11), start=1):
        for c, col in enumerate("BCDE", start=1):
            if row == 8 and col in "DE":  # M4 likely / best realistic: plain words in merged cells
                continue
            edits[(r, c)] = str(g("KPI_Tiers", f"{col}{row}")).replace(" h", "\u00a0h")
    return edit_table(x, "kpi table", edits)


def slide7(x: str) -> str:
    x = set_text(x, "s7", "Under 10 h by month 9 if wave 2 follows (plan C)", name="Text 1", text='type="title"')
    x = set_text(x, "s7", "Committed: under 10 h by month 9, if wave 2 follows", name="Text 2")
    x = set_text(x, "s7", [
        (f"Plan C: all but Other live by month 6: likely {C[1]['p50']:.1f} h ({pp(C[1]['prob_below_target'])} of runs under 10 h); "
         f"all live by month 9: {C[2]['p50']:.1f} h ({pp(C[2]['prob_below_target'])}). Plan D, Other in wave 2: {D[1]['p50']:.1f} h by "
         f"month 6, riskier. Floor {FL['p50']:.1f} h.")], name="Text 3")
    # risk table -> the top 3 assumptions of the tornado, with week-2 numbers
    edits = {(0, 0): "Measure first (top 3 swings, month 6)", (0, 1): "Week 2: carry on if … else"}
    for i, (lab, ok, alt) in enumerate(TOP_ROWS, start=1):
        edits[(i, 0)] = lab
        edits[(i, 1)] = f"{ok}; else {alt}"
    edits[(4, 0)] = "Other risks"
    edits[(4, 1)] = "Noisy labels, confident errors, approver delays, adoption: report §8"
    x = edit_table(x, "risk table", edits)
    x = edit_table(x, "plan b table", {
        (0, 0): "When · if we see…",
        (1, 0): "Week 12: misrouting down, time flat",
        (2, 0): "Week 6: misrouting flat",
        (3, 0): "Any week: unresolved tickets up",
    })
    return x


def slide8(x: str) -> str:
    rows = {
        1: (None, "Judgement; real log +59 h"),
        2: (None, f"Judgement; real data {p0(CUT_LO)}–{p0(CUT_HI)}"),
        3: (None, f"Judgement; real log {p0(UCI_USER)} waits on user"),
        5: ("9–25% · 9–25%", "Low end: benchmark 8.9%"),
        6: ("25–60% · 15–30%", f"Share: real log ≥ {p0(UCI_NEW)}; cut simulated"),
        7: (None, f"Judgement; real {p0(OTHER_ALONE)} alone"),
    }
    assert f"+{UCI_H:.0f} h" == "+59 h", UCI_H
    edits = {}
    for r, (rng, basis) in rows.items():
        if rng:
            edits[(r, 1)] = rng
        edits[(r, 2)] = basis
    x = edit_table(x, "assumption table", edits)
    x = edit_table(x, "monte carlo table", {
        (1, 2): f"{VPN1['p50']:.1f} ({VPN1['p10']:.1f}–{VPN1['p90']:.1f})", (1, 3): f"{VPN['p50']:.1f} ({VPN['p10']:.1f}–{VPN['p90']:.1f})",
        (2, 2): f"{LAP1['p50']:.1f} ({LAP1['p10']:.1f}–{LAP1['p90']:.1f})", (2, 3): f"{LAP['p50']:.1f} ({LAP['p10']:.1f}–{LAP['p90']:.1f})",
    })
    x = once(x, "hands-on work + self-fix + approval decision + 0.95 h = 4.4 h",
             f"hands-on work + self-fix + approval decision + 0.95 h = {FL['p50']:.1f} h", "s8 floor")
    x = once(x, "v1 = core flow · v1.1 = core flow + quickest-first queue order + approve-from-notification (both in the pilot) · 20,000 simulation runs",
             "v1 = core flow · v1.1 = + quickest-first queue order + approve-from-notification (both in the pilot) · 20,000 runs; "
             "P50 = middle result, P10–P90 = 8 of 10 runs", "s8 caption")
    # waterfall: rows re-ordered by size, bar widths and offsets from levers.json
    left, width = 8732520, 2240280
    labels = ["Waterfall 28", "Waterfall 31", "Waterfall 34", "Waterfall 37", "Waterfall 40"]
    bars = ["Waterfall 29", "Waterfall 32", "Waterfall 35", "Waterfall 38", "Waterfall 41"]
    vals = ["Waterfall 30", "Waterfall 33", "Waterfall 36", "Waterfall 39", "Waterfall 42"]
    start = left
    for k, lab, bar, val in zip(LEVER_ORDER, labels, bars, vals):
        x = set_text(x, "s8", LEVER_NAME[k], name=lab)
        x = set_text(x, "s8", f"{HRS[k]:,.0f} h · {p0(SH[k])}", name=val)
        m = find(x, "s8", name=bar)
        w = round(width * SH[k])
        sp = re.sub(r'<a:off x="\d+" y="(\d+)"/>\s*<a:ext cx="\d+"', lambda mm, start=start, w=w: f'<a:off x="{start}" y="{mm.group(1)}"/><a:ext cx="{w}"', m.group(0))
        x = replace_shape(x, m, sp)
        start += w
    return set_text(x, "s8", f"{SAVE:,.0f} h", name="Waterfall 45")


EVIDENCE_STATS = [
    ("Text 2", "Text 3", f1(KP["model"]["accuracy"]),
     f"of {N_PILOT} real VPN / laptop-type tickets routed right; {f1(KP['model']['auto_route_precision'])} when routed alone"),
    ("Text 5", "Text 6", f"{GAP_K:.1f} pts",
     f"fewer wrong-team tickets than keyword rules; only {GAP_Z:.1f} on a second company"),
    ("Text 8", "Text 9", f1(OD["kaggle_to_zenodo"]["accuracy_all_labels"]),
     f"on another company’s tickets without retraining ({f1(OD['in_domain_zenodo_shared_labels']['accuracy_all_labels'])} when trained there)"),
    ("Text 11", "Text 12", f"{UCI_H:.0f} h",
     f"extra per reassignment in a real ServiceNow log ({HAND['dataset']['incidents']:,} incidents; association)"),
]


def slide9(x: str) -> str:
    x = set_text(x, "s9", "Appendix B · Evidence: real data first, and what we need", name="Text 1", text='type="title"')
    for big, small, a, b in EVIDENCE_STATS:
        x = set_text(x, "s9", a, name=big)
        x = set_text(x, "s9", b, name=small)
    x = set_text(x, "s9", [
        (f"Real data: Kaggle IT tickets (CC0, 47,837), an IT company’s tickets (Zenodo, CC BY 4.0, {REAL['datasets']['zenodo']['tickets']:,}) "
        f"and a ServiceNow incident log (UCI, CC BY 4.0). Self-fix ranges start at the published average: 8.9% of incidents "
        f"self-resolved (MetricNet via HDI, 2018). Synthetic tickets are used only for volume and stress testing. Evidence table: "
        f"report Appendix C. A working prototype of the flow exists (zerohop-zeta.vercel.app) to show the plan is buildable.")],
        name="Text 13")
    x = set_text(x, "s9", "What we need from Ericsson", name="Text 16")
    x = set_text(x, "s9", [
        "12 months of VPN, laptop and Other tickets: the text as typed and the category picked",
        "Every hand-off with its timestamp, and the final resolving team",
        "Time in each state: queued, waiting on the employee, waiting on approval",
        "Closure codes (self-service, reopened) and a hashed requester ID",
        ("Week-1 test: replay 12 weeks, train on 8, test on 4: model vs keyword rules, time by state, "
        "misroutes and self-fix share. Each assumption becomes a measured number."),
    ], name="prototype list")
    return x


NOTES = {
    3: [("the likely result is VPN from 20 hours to about 8.5, and laptop from 22 to about 11.",
         f"the likely result is VPN from 20 hours to about {VPN['p50']:.1f}, and laptop from 22 to about {LAP['p50']:.0f}.")],
    4: [("And routing is not the whole story: it gives about 15% of the hours saved. Reading the text also picks the guided fix and the right fields, which together give more than half.",
         (f"And routing is not the whole story: it gives about {p0(SH['routing'])} of the hours saved. Reading the text also picks the "
         f"guided fix and the right fields, which together give about half. On real tickets it beat keyword rules by about "
         f"{GAP_K:.0f} points for one company and under 1 for another, so the gate matters."))],
    6: [("laptop tickets handled by people fall from 22 to about 15.5 hours and VPN from 20 to about 10.3",
         f"laptop tickets handled by people fall from 22 to about {SL['people']['p50']:.1f} hours and VPN from 20 to about {SV['people']['p50']:.1f}")],
}
NOTES7 = (
    "Finally, the path to the company target, the risks and the fallbacks. Two categories cannot reach 10 hours alone, so the "
    "pilot proves the method and the rollout decides when we get there. Wave two, months four to six, reuses both pilot patterns "
    "for every other concrete category: about 2.7 person-weeks and 4 weeks per category, two at a time, so the same three people "
    "finish in 12 of 13 weeks, plus about 14 h from each team lead. The chart shows plan C: the line is the likely path and the "
    "shaded band shows where 8 of 10 simulations land. Anchoring my assumptions in real data made this worse: month six is "
    f"likely {C[1]['p50']:.1f} hours, under 10 in only two of three runs. So I "
    f"commit to under 10 hours by month nine, when every category is live: likely {C[2]['p50']:.1f} hours, in {pp(C[2]['prob_below_target'])} "
    f"of simulations. The floor, with no misroutes or waiting, is about {FL['p50']:.1f} hours. Three assumptions move month six "
    "most: complete fields, Other tickets caught and queueing. Each gets a week-two number that says carry on or change plan; "
    f"weeks six and twelve are the next tripwires. Fully switched on, the pilot categories save about {round(SAVE, -2):,.0f} waiting "
    "hours and 530 hand-offs a week. My ask: approve the 12-week pilot, with discovery as the go or no-go gate."
)
NOTES8 = (
    "Appendix A, for questions. Every assumption is a range, not a point. The basis column says why: real data or a published "
    "benchmark where I found one, my judgement where I did not, and each says how pilot weeks 1-2 validate it. The projection "
    "formula and the company-mean formula are both live in the Excel workbook: change any assumption and the result updates. "
    "The biggest swing factors at month six are complete fields, Other tickets caught and the queue share, so those are measured first."
)
NOTES9 = (
    f"Appendix B, for questions. Real data first: {N_PILOT} public tickets that read as VPN or laptop problems, a second company’s "
    f"{REAL['datasets']['zenodo']['tickets']:,} tickets, and a real ServiceNow log of {HAND['dataset']['incidents']:,} incidents. The weak "
    f"spot: trained on one company and tested on another, accuracy fell from {f1(OD['in_domain_zenodo_shared_labels']['accuracy_all_labels'])} "
    f"to {f1(OD['kaggle_to_zenodo']['accuracy_all_labels'])}, so the model must learn from Ericsson’s own history, which is what week "
    "two does. Synthetic tickets are used only for volume and stress testing. The AI-use note is required by the case."
)


def notes_whole(x: str, text: str, where: str) -> str:
    """Replace the notes body (the paragraph that is not the slide number)."""
    m = re.search(r"(<p:sp>(?:(?!</p:sp>).)*?type=\"body\".*?</p:sp>)", x, re.DOTALL)
    if not m:
        sys.exit(f"{where}: no notes body")
    return x[: m.start()] + paras(m.group(1), [text]) + x[m.end():]


def chart2(x: str) -> str:
    """Slide 7 path chart: likely line (P50), invisible base (P10) and band (P90 - P10)."""
    p50 = ["18", *(f"{w['p50']:.1f}" for w in C)]
    p10 = ["18.0", *(f"{w['p10']:.1f}" for w in C)]
    band = ["0.0", *(f"{w['p90'] - w['p10']:.1f}" for w in C)]
    sers = list(re.finditer(r"<c:ser>.*?</c:ser>", x, re.DOTALL))
    for s, vals in zip(sers[:3], (p10, band, p50)):
        seg = s.group(0)
        num = re.search(r"<c:val>.*?</c:val>", seg, re.DOTALL)
        new = num.group(0)
        for i, v in enumerate(vals):
            new = re.sub(rf'(<c:pt idx="{i}"><c:v>)[^<]*(</c:v>)', rf"\g<1>{v}\g<2>", new)
        x = x.replace(seg, seg.replace(num.group(0), new), 1)
    return x


def chart2_book(data: bytes) -> bytes:
    wb = openpyxl.load_workbook(io.BytesIO(data))
    ws = wb.active
    for r, i in zip(range(3, 6), range(3)):
        ws[f"B{r}"].value = round(C[i]["p50"], 1)
        ws[f"C{r}"].value = round(C[i]["p10"], 1)
        ws[f"D{r}"].value = round(C[i]["p90"] - C[i]["p10"], 1)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def chart3(x: str) -> str:
    """Slide 4 lever chart: categories and shares, largest first."""
    ser = re.search(r"<c:ser>.*?</c:ser>", x, re.DOTALL).group(0)
    cat = re.search(r"<c:cat>.*?</c:cat>", ser, re.DOTALL).group(0)
    val = re.search(r"<c:val>.*?</c:val>", ser, re.DOTALL).group(0)
    new_cat, new_val = cat, val
    for i, k in enumerate(LEVER_ORDER):
        new_cat = re.sub(rf'(<c:pt idx="{i}"><c:v>)[^<]*(</c:v>)', rf"\g<1>{LEVER_NAME[k]}\g<2>", new_cat)
        new_val = re.sub(rf'(<c:pt idx="{i}"><c:v>)[^<]*(</c:v>)', rf"\g<1>{LEV['shapley_share'][k]:.4f}\g<2>", new_val)
    new_ser = ser.replace(cat, new_cat).replace(val, new_val)
    new_ser = once(new_ser, '<c:dPt><c:idx val="3"/>', f'<c:dPt><c:idx val="{LEVER_ORDER.index("routing")}"/>', "chart3 highlight")
    return x.replace(ser, new_ser, 1)


def chart3_book(data: bytes) -> bytes:
    wb = openpyxl.load_workbook(io.BytesIO(data))
    ws = wb.active
    for r, k in enumerate(LEVER_ORDER, start=2):
        ws[f"A{r}"].value, ws[f"B{r}"].value = LEVER_NAME[k], round(LEV["shapley_share"][k], 4)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def deck_part(name: str, data: bytes) -> bytes:
    if name == "ppt/embeddings/Microsoft_Excel_Worksheet2.xlsx":
        return chart2_book(data)
    if name == "ppt/embeddings/Microsoft_Excel_Worksheet3.xlsx":
        return chart3_book(data)
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    edits = {"ppt/slides/slide3.xml": slide3, "ppt/slides/slide4.xml": slide4, "ppt/slides/slide6.xml": slide6,
             "ppt/slides/slide7.xml": slide7, "ppt/slides/slide8.xml": slide8, "ppt/slides/slide9.xml": slide9,
             "ppt/charts/chart2.xml": chart2, "ppt/charts/chart3.xml": chart3}
    if name in edits:
        x = edits[name](x)
    m = re.fullmatch(r"ppt/notesSlides/notesSlide(\d+)\.xml", name)
    if m:
        i = int(m.group(1))
        for old, new in NOTES.get(i, []):
            x = notes_set(x, old, new, f"notes {i}")
        if i == 7:
            x = notes_whole(x, NOTES7, "notes 7")
        if i == 8:
            x = notes_whole(x, NOTES8, "notes 8")
        if i == 9:
            x = notes_whole(x, NOTES9, "notes 9")
    return x.encode("utf-8")


# ============================================================================= report
def wt(text: str) -> str:
    return esc(text)


def rep(x: str, old: str, new: str, where: str) -> str:
    return once(x, wt(old), wt(new), where)


def report_table_cell(x: str, old: str, new: str, where: str) -> str:
    """Replace one table cell's text; tries the text as given and with non-breaking spaces before 'h'."""
    nb = old.replace(" h", "\u00a0h")
    if x.count(f">{wt(old)}</w:t>") != 1 and x.count(f">{wt(nb)}</w:t>") == 1:
        return once(x, f">{wt(nb)}</w:t>", f">{wt(new).replace(' h', chr(160) + 'h')}</w:t>", where)
    return once(x, f">{wt(old)}</w:t>", f">{wt(new)}</w:t>", where)


AFTER_TABLE = '<w:spacing w:before="80" w:after="100" w:line="264"/>'


def para_xml(runs: list[tuple[str, bool]], spacing: str = '<w:spacing w:after="100" w:line="264"/>', keep_next: bool = False) -> str:
    out = f"<w:p><w:pPr>{'<w:keepNext/>' if keep_next else ''}{spacing}</w:pPr>"
    for t, b in runs:
        rpr = "<w:rPr><w:b/><w:bCs/></w:rPr>" if b else ""
        out += f'<w:r>{rpr}<w:t xml:space="preserve">{wt(t)}</w:t></w:r>'
    return out + "</w:p>"


def table_xml(widths: list[int], rows: list[list[str]], head_fill: str = "5C3A2B", sz: int = 16, keep_together: bool = False) -> str:
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    border = ('<w:tblBorders>' + "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="D8CBC2"/>'
                                          for s in ("top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders>")
    out = (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/>{border}<w:tblLayout w:type="fixed"/>'
           '<w:tblCellMar><w:top w:w="25" w:type="dxa"/><w:left w:w="80" w:type="dxa"/><w:bottom w:w="25" w:type="dxa"/>'
           f'<w:right w:w="80" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>{grid}</w:tblGrid>')
    for ri, row in enumerate(rows):
        out += "<w:tr>" + ('<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' if ri == 0 else "<w:trPr><w:cantSplit/></w:trPr>")
        for ci, (w, text) in enumerate(zip(widths, row)):
            shade = f'<w:shd w:val="clear" w:color="auto" w:fill="{head_fill}"/>' if ri == 0 else ""
            color = "FFFFFF" if ri == 0 else "2A1E18"
            bold = "<w:b/><w:bCs/>" if ri == 0 or ci == 0 else ""
            keep = "<w:keepNext/>" if keep_together and ri < len(rows) - 1 else ""
            out += (f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shade}</w:tcPr><w:p><w:pPr>{keep}<w:spacing w:after="0" w:line="240"/>'
                    f'</w:pPr><w:r><w:rPr>{bold}<w:color w:val="{color}"/><w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/></w:rPr>'
                    f'<w:t xml:space="preserve">{wt(text)}</w:t></w:r></w:p></w:tc>')
        out += "</w:tr>"
    return out + "</w:tbl>"


def paragraph_bounds(x: str, anchor: str) -> tuple[int, int]:
    i = x.find(wt(anchor))
    if i < 0 or x.count(wt(anchor)) != 1:
        sys.exit(f"paragraph anchor {anchor[:60]!r}: found {x.count(wt(anchor))}")
    s = x.rfind("<w:p>", 0, i)
    s2 = x.rfind("<w:p ", 0, i)
    s = max(s, s2)
    e = x.find("</w:p>", i) + len("</w:p>")
    return s, e


def report(x: str) -> str:
    v, lp = VPN, LAP
    # --- summary
    x = rep(x, "Likely pilot result: VPN 20 h → 8.5 h and Laptop 22 h → 11.0 h",
            f"Likely pilot result: VPN 20 h → {v['p50']:.1f} h and Laptop 22 h → {lp['p50']:.1f} h", "summary")
    x = rep(x, "the company average falls from the stated 18 h to below 10 h by month 6 (committed; likely 8.8 h, below 10 h in 98.6% of "
               "simulations under our assumed ranges) and to a likely 8.1 h by month 9, against a modelled floor of 4.4 h (no misroutes, no waiting).",
            f"the company average falls from the stated 18 h to a likely {C[1]['p50']:.1f} h by month 6 ({pp(C[1]['prob_below_target'])} of "
            f"simulations under 10 h) and below 10 h by month 9 (committed; likely {C[2]['p50']:.1f} h, {pp(C[2]['prob_below_target'])}), "
            f"against a modelled floor of {FL['p50']:.1f} h. Anchoring assumptions in evidence made these figures worse; we report them as they are.",
            "summary 2")
    # --- section 2
    x = rep(x, "VPN 20 h → 8.5 h likely (best realistic 7.3 h), Laptop 22 h → 11.0 h (9.7 h)",
            f"VPN 20 h → {v['p50']:.1f} h likely (best realistic {v['p10']:.1f} h), Laptop 22 h → {lp['p50']:.1f} h ({lp['p10']:.1f} h)", "s2")
    # --- section 4: options table + evidence paragraph
    x = report_table_cell(x, "84.6% routed alone, 1.6–2.8% wrong (synthetic); 96% right on public tickets",
                          f"Real tickets: {f1(KP['model']['accuracy'])} right; {f1(KP['model']['auto_route_share'])} routed alone, "
                          f"{f1(KP['model']['auto_route_precision'])} of those right", "options table")
    s, e = paragraph_bounds(x, "Evidence so far: ")
    x = x[:s] + para_xml(spacing=AFTER_TABLE, runs=[
        ("Simple first. ", True),
        ("Form plus keyword rules run first; per category the model goes on only if the silent trial shows 5 percentage points "
         "fewer wrong-team tickets. ", False),
        ("Real tickets: ", True),
        ((f"on {N_PILOT} public VPN / laptop-type tickets the model was right on {f1(KP['model']['accuracy'])} and routed "
          f"{f1(KP['model']['auto_route_share'])} alone, {f1(KP['model']['auto_route_precision'])} of them right, with {GAP_K:.1f} points fewer "
          f"wrong-team tickets than keyword rules learned from the same data; on a second company’s {REAL['datasets']['zenodo']['tickets']:,} "
          f"tickets only {GAP_Z:.1f}, so the gate is a real test. Trained on one company and tested on the other: "
          f"{f1(OD['kaggle_to_zenodo']['accuracy_all_labels'])}, so it must learn from the company’s own history (week 2). Synthetic tickets "
          "are used only for volume and stress testing (Appendix C). "), False),
        ("Hours saved: ", True),
        ((f"routing gives {p0(SH['routing'])}; complete information ({p0(SH['info'])}) and self-fixes ({p0(SH['self_fix'])}), which reading "
          f"the text enables, about half; queue order and approvals ({p0(SH['queue'])}, {p0(SH['approval'])}) need no model."), False),
    ]) + x[e:]
    # --- section 6
    for col, row in (("C", 5), ("D", 5), ("E", 5), ("E", 6), ("B", 9), ("C", 9), ("D", 9), ("E", 9)):
        old = {("C", 5): "≤ 11 h · ≤ 13 h; by people ≤ 12 h · ≤ 17 h", ("D", 5): "8.5 h · 11.0 h; by people 10.3 h · 15.5 h",
               ("E", 5): "7.3 h · 9.7 h; by people 9.0 h · 14.3 h", ("E", 6): "3.1% both", ("B", 9): "≈ 11.9 h (model estimate)",
               ("C", 9): "first answer −30%; self-fix ≥ 20%", ("D", 9): "−49%; self-fix 23.9%", ("E", 9): "−54%; self-fix 28.4%"}[(col, row)]
        x = report_table_cell(x, old, g("KPI_Tiers", f"{col}{row}"), f"KPI {col}{row}")
    x = rep(x, "Handled by people, tickets still fall from 20 h to about 10.3 h (VPN) and 22 h to about 15.5 h (laptop, −30%)",
            f"Handled by people, tickets still fall from 20 h to about {SV['people']['p50']:.1f} h (VPN) and 22 h to about "
            f"{SL['people']['p50']:.1f} h (laptop, −{p0(1 - g('Projection', 'F29') / 22)})", "s6 self-fix")
    x = rep(x, "6.1% on real-ticket evidence (3.1% on synthetic; formula in Appendix A2)",
            f"6.1% on real-ticket evidence ({g('KPI_Tiers', 'E6').split()[0]} if people misroute only 8%; formula in Appendix A2)", "s6 M2")
    x = rep(x, "Repeat contacts: password reset and email already run at 6–9%, so ≤ 10% is within what the desk achieves today. "
               "Misrouting stays within commitment unless people misroute more than about 1 in 5 of the hard tickets the model leaves "
               "to them (Laptop, 21%; VPN at 31%). ", "", "s6 cut (both in Appendix A and the decision table)")
    # risks: merge the two adoption rows into one
    x = report_table_cell(x, "Support analysts or employees do not adopt", "Staff do not adopt; triage desk overloaded", "risk adopt")
    x = report_table_cell(x, "Every decision shows its evidence; Assist phase first; the new path is faster",
                          "Every decision shows its evidence; Assist first; triage queue sized in discovery; staff involved from week 1",
                          "risk adopt fix")
    i = x.find(wt("Triage desk overloaded, staff worried"))
    row_s = x.rfind("<w:tr>", 0, i)
    row_e = x.find("</w:tr>", i) + len("</w:tr>")
    x = x[:row_s] + x[row_e:]
    # --- section 8: tripwire weeks in the fallback table, decision table, tiers
    for old, new in (("Misrouting down, time flat", "Week 12: misrouting down, time flat"),
                     ("Misrouting flat", "Week 6: misrouting flat"),
                     ("Unresolved tickets up (M4)", "Any week: unresolved tickets up (M4)"),
                     ("Model service down", "Week 2: model fails the gate")):
        x = report_table_cell(x, old, new, f"fallback {old}")
    x = report_table_cell(x, "Automatic fallback to today’s routing; kill switch for a full rollback",
                          "That category runs on form + keyword rules; if the model service is down, today’s routing", "fallback model")
    x = report_table_cell(x, "If we see…", "When · if we see…", "fallback head")
    s, e = paragraph_bounds(x, "Two categories cannot remove 44% of hours alone")
    s2, e2 = paragraph_bounds(x, "Committed, if wave 2 follows the pilot")
    s3, e3 = paragraph_bounds(x, "adds only Email yet saves about")
    assert e <= s2 and e2 <= s3, "section 8 order"
    tiers = para_xml([
        ("From pilot to the 18 h → < 10 h objective. ", True),
        ((f"Two categories cannot remove 44% of hours alone. Committed, if wave 2 follows: below 10 h by month 9 (plan C; likely "
          f"{C[2]['p50']:.1f} h, {pp(C[2]['prob_below_target'])} of simulations). Month 6 is likely {C[1]['p50']:.1f} h "
          f"({pp(C[1]['prob_below_target'])}), no longer the commitment: anchoring self-fix and queue shares in evidence moved it from 8.8 h. "
          f"Best realistic {C[2]['p10']:.1f} h; floor {FL['p50']:.1f} h; plan D {D[1]['p50']:.1f} h by month 6, riskier (A6). Full switch-on "
          f"removes about {round(SAVE, -2):,.0f} h of employee waiting and 530 hand-offs a week."), False),
    ])
    tor_line = para_xml([
        ("What moves month 6 most ", True),
        ((f"(Tornado sheet): complete fields {TOP[0]['swing_h']:.1f} h, ‘Other’ caught {TOP[1]['swing_h']:.1f} h, queue share "
          f"{TOP[2]['swing_h']:.1f} h. Each gets a week-2 number:"), False),
    ], keep_next=True)
    dec = table_xml([2300, 2700, 2100, 2650], [
        ["Assumption (range)", "What we measure · system", "Carry on if (week 2)", "Else, the change"],
        [TOP_ROWS[0][0], "Hours waiting on the employee · ITSM state history", TOP_ROWS[0][1], "Set the lever to the measured share; re-run"],
        [TOP_ROWS[1][0], "Past ‘Other’ routed right · ticket text + final team", TOP_ROWS[1][1], "Other stays with people; plan D off"],
        [TOP_ROWS[2][0], "Queued ÷ open time · assignment timestamps", TOP_ROWS[2][1], "Drop queue order from the projection"],
        ["Human misroute (8–15%)", "Re-routes of tickets people triaged · Assist", "≤ 15% (week 6)", "> 21% laptop / > 31% VPN: stay in Assist"],
    ], keep_together=True)
    tail = para_xml(spacing=AFTER_TABLE, runs=[("Trade-offs we chose: ", True),
                     ("one question when unsure, not a 10 h misroute; a six-week A/B for causal proof; human approval kept.", False)])
    x = x[:s] + tiers + tor_line + dec + tail + x[e3:]
    # --- appendix A1 (table cells)
    a1 = {
        "Judgement, far below the table’s slope (about 57 h, inflated by harder types); moves the result least (0.4 h)":
            f"Judgement, kept low: a real ServiceNow log goes with +{UCI_H:.0f} h per reassignment, close to the table’s slope (about 57 h); both mix in harder tickets",
        "Judgement, below the model’s cut on synthetic tickets (about 90%)":
            f"Judgement, below the real-data cut ({p0(CUT_LO)}–{p0(CUT_HI)}: 69.1% routed alone at 96.3%, people 8–15% on the rest)",
        "Judgement; moves the result most (2.1 h), so measured first":
            f"Judgement; a real log has {p0(UCI_USER)} of open hours waiting on the user; #1 swing at month 6, so measured first",
        "12–25% · 20–40%": "9–25% · 9–25%",
        "Judgement; the people-handled check (A2) shows the result without self-fixes":
            "Low end: published average 8.9% (MetricNet via HDI, 2018; best 48%); high end judgement. Was 12–25% · 20–40%",
        "40–60% · 15–30%": "25–60% · 15–30%",
        "Share: judgement. Cut: our queue simulation (wait −8% to −31% by load)":
            f"Share: low end from a real log ({p0(UCI_NEW)} not yet picked up), high end judgement; was 40–60%. Cut: our simulation (wait −8% to −31% by load)",
        "Judgement, below what the model caught on synthetic tickets (87.8%)":
            f"Judgement; real proxy: {p0(OTHER_ALONE)} of {N_PILOT} VPN / laptop-type tickets routed alone and right",
        "Case table: Password reset’s 8% (lowest) to midway between Email 12% and Travel 18%":
            "Case table: Password reset’s 8% (lowest) to midway between Email 12% and Travel 18%; ceiling today 24% · 32%",
    }
    for old, new in a1.items():
        x = report_table_cell(x, old, new, f"A1 {old[:20]}")
    # --- appendix A2
    x = rep(x, "waiting hours = 1,600 × (20 − 8.5) + 1,400 × (22 − 11.0) ≈ 33,800 h/week (P10–P90 30,500–36,900)",
            f"waiting hours = 1,600 × (20 − {v['p50']:.1f}) + 1,400 × (22 − {lp['p50']:.1f}) ≈ {round(SAVE, -2):,.0f} h/week "
            f"(P10–P90 {round(WH['p10'], -2):,.0f}–{round(WH['p90'], -2):,.0f})", "A2 value")
    lev_txt = ", ".join(f"{ {'self_fix': 'self-fix', 'info': 'complete information', 'queue': 'queue order', 'routing': 'routing', 'approval': 'approval waiting'}[k]} "
                        f"{HRS[k]:,.0f} h ({p0(SH[k])})" for k in LEVER_ORDER)
    x = rep(x, "self-fix 10,928 h (32%), complete information 7,903 h (23%), queue order 5,300 h (16%), routing 5,002 h (15%), "
               "approval waiting 4,623 h (14%); total 33,756 h a week",
            f"{lev_txt}; total {SAVE:,.0f} h a week", "A2 shapley")
    x = rep(x, "M1 is 10.3 h (9.0–11.6) for VPN and 15.5 h (14.3–16.7) for laptop; with no self-fixes at all, the pilot gives "
               "10.6 h (9.4–11.9) and 15.1 h (14.0–16.4). So laptop’s ≤ 13 h depends on self-fixes; the people-handled commitment "
               "is ≤ 12 h · ≤ 17 h (P90 rounded up; holds in 96% and 95% of simulations).",
            f"M1 is {SV['people']['p50']:.1f} h ({SV['people']['p10']:.1f}–{SV['people']['p90']:.1f}) for VPN and {SL['people']['p50']:.1f} h "
            f"({SL['people']['p10']:.1f}–{SL['people']['p90']:.1f}) for laptop; with no self-fixes at all, the pilot gives "
            f"{SV['no_self']['p50']:.1f} h ({SV['no_self']['p10']:.1f}–{SV['no_self']['p90']:.1f}) and {SL['no_self']['p50']:.1f} h "
            f"({SL['no_self']['p10']:.1f}–{SL['no_self']['p90']:.1f}). Laptop’s ≤ {M1C['laptop_performance']} h still leans on self-fixes; the "
            f"people-handled commitment is ≤ {SV['committed_people_h']:.0f} h · ≤ {SL['committed_people_h']:.0f} h (P90 rounded up; holds in "
            f"{p0(SV['share_people_meets_guard'])} and {p0(SL['share_people_meets_guard'])} of simulations).", "A2 self-fix")
    x = rep(x, "4.4 h likely, range 3.8–5.1 h (midpoints 4.4 h). Plan D (Other / unclear in wave 2): 8.1 h at month 6 against 8.8 h for plan C",
            f"{FL['p50']:.1f} h likely, range {FL['p10']:.1f}–{FL['p90']:.1f} h (midpoints {g('Rollout', 'I122'):.1f} h). Plan D (Other / unclear "
            f"in wave 2): {D[1]['p50']:.1f} h at month 6 against {C[1]['p50']:.1f} h for plan C", "A2 floor")
    # --- A3 table
    for old, new in (("10.1 h (8.8–11.4)", f"{VPN1['p50']:.1f} h ({VPN1['p10']:.1f}–{VPN1['p90']:.1f})"),
                     ("8.5 h (7.3–9.7)", f"{v['p50']:.1f} h ({v['p10']:.1f}–{v['p90']:.1f})"),
                     ("12.4 h (11.0–13.9)", f"{LAP1['p50']:.1f} h ({LAP1['p10']:.1f}–{LAP1['p90']:.1f})"),
                     ("11.0 h (9.7–12.4)", f"{lp['p50']:.1f} h ({lp['p10']:.1f}–{lp['p90']:.1f})")):
        x = report_table_cell(x, old, new, f"A3 {old}")
    # --- A4
    x = rep(x, "Likely −84%, best realistic −91%, low end −76%",
            f"Likely −{p0(M4['expected_reduction'])}, best realistic −{p0(M4['stretch_reduction'])}, low end −{p0(M4['p10_reduction'])}", "A4 M4")
    x = rep(x, "(model today ≈ 11.9 h). Committed −30%, below the low end (−43%), because timing is not measured yet; ≥ 20% "
               "no-support analyst fixes holds in 86% of simulations.",
            f"(model today ≈ {M5['fur_today_h']:.1f} h). Committed −{p0(M5['fur_committed_reduction'])}, below the low end "
            f"(−{p0(M5['fur_p10_reduction'])}), because timing is not measured yet; ≥ {p0(M5['no_agent_committed'])} no-support analyst "
            f"fixes holds in {p0(M5['prob_no_agent_at_least_committed'])} of simulations (was ≥ 20%, which the benchmark anchor no longer supports).",
            "A4 M5")
    # --- A6 rollout table + plan B -> C sentence moved here
    rows = {"A": A_, "B": B_, "C": C, "C2": C2, "D": D}
    old_rows = {"A": ("10.7 h · 7%", "8.1 h · &gt; 99.9%"), "B": ("9.6 h · 79%", "8.1 h · &gt; 99.9%"),
                "C": ("8.8 h · 98.6%", "8.1 h · &gt; 99.9%"), "C2": ("9.7 h · 73%", "8.1 h · &gt; 99.9%"),
                "D": ("8.1 h · &gt; 99.9%", "8.1 h · &gt; 99.9%")}
    seg_s = x.find(wt("A6 · Rollout options"))
    seg_e = x.find(wt("Appendix B · Defending"))
    seg = x[seg_s:seg_e]
    seg = seg.replace(">14.7 h<", f">{C[0]['p50']:.1f} h<")
    for k, (m6, m9) in old_rows.items():
        w = rows[k]
        one_dp = k in ("C", "D")  # the plans quoted elsewhere with one decimal
        new6 = f"{w[1]['p50']:.1f} h · {pp(w[1]['prob_below_target'])}" if one_dp else plan_cell(w[1])
        new9 = f"{w[2]['p50']:.1f} h · {pp(w[2]['prob_below_target'])}" if one_dp else plan_cell(w[2])
        seg = seg.replace(f">{m6}</w:t>", f">{new6}</w:t>", 1)
        seg = seg.replace(f">{m9}</w:t>", f">{new9}</w:t>", 1)
    bc = LEV["plan_b_to_c"]
    seg_end = seg.rfind("</w:tbl>") + len("</w:tbl>")
    seg = seg[:seg_end] + para_xml(spacing=AFTER_TABLE, runs=[("Plan B → C ", True), (
        (f"adds only Email yet saves about {round(g('Rollout', 'B140'), -2):,.0f} h a week: {round(g('Rollout', 'B136'), -2):,.0f} h on Email’s "
        f"own tickets and {round(g('Rollout', 'B139'), -2):,.0f} h on about {bc['hidden_email_tickets']:.0f} email tickets now hidden in "
        "“Other” (Rollout sheet)."), False)]) + seg[seg_end:]
    x = x[:seg_s] + seg + x[seg_e:]
    # --- appendix B (Q&A)
    x = rep(x, "98.6% of simulated futures are under 10 h at month 6 for plan C, with every assumption a range. The main dependency is "
               "Finance access in wave 2 (73% if it slips; above 99.9% by month 9 either way). The pilot alone does not claim it.",
            f"{pp(C[2]['prob_below_target'])} of simulated futures are under 10 h by month 9 for plan C; month 6 only "
            f"{pp(C[1]['prob_below_target'])}, after we anchored self-fix and queue assumptions in real data. If Finance access slips, "
            f"month 6 falls to {p0(C2[1]['prob_below_target'])}. The pilot alone does not claim it.", "Q < 10 h")
    x = report_table_cell(x, "Model accuracy is from synthetic data. Why trust it?", "Will the model work on our tickets?", "Q model")
    x = rep(x, "We don’t, yet; a public real-ticket check is in Appendix C. It shows the method works on data matched to the case. Week 2 "
               "re-measures on real history with the same harness, and nothing auto-routes until precision ≥ 95% on real tickets.",
            f"Not without training on them. On real public tickets it is {f1(KP['model']['accuracy'])} right on VPN / laptop-type text, but "
            f"trained on one company and tested on another it fell to {f1(OD['kaggle_to_zenodo']['accuracy_all_labels'])}, and tickets it "
            f"routed alone were right only {f1(OD['kaggle_to_zenodo']['auto_route_precision'])} of the time. So week 2 trains and tests on "
            "the company’s own history, and nothing routes alone below 95% there (Appendix C).", "A model")
    x = rep(x, "Without self-fixes, tickets handled by people still fall from 22 h to about 15.5 h (laptop) and from 20 h to about 10.3 h (VPN)",
            f"Without self-fixes, tickets handled by people still fall from 22 h to about {SL['people']['p50']:.1f} h (laptop) and from 20 h "
            f"to about {SV['people']['p50']:.1f} h (VPN)", "Q self-fix")
    # --- appendix C: evidence table, out-of-domain, what we need
    s = x.find(wt("Appendix C · Evidence, prototype and use of AI"))
    s = x.rfind("<w:p>", 0, s)
    note = x.find(wt("Note on generative-AI use."))
    note = x.rfind("<w:p>", 0, note)
    heading = x[s: x.find("</w:p>", s) + 6].replace(wt("Appendix C · Evidence, prototype and use of AI"),
                                                     wt("Appendix C · Evidence table, what we need from Ericsson, use of AI"))
    heading = once(heading, '<w:pStyle w:val="Heading1"/>', '<w:pStyle w:val="Heading1"/><w:pageBreakBefore/>', "appendix C page break")
    ev = WV["Evidence_Table"]
    ev_rows = [["Claim", "Evidence", "Label", "Source and licence", "Size"]]
    for r in range(5, ev.max_row + 1):
        if ev[f"A{r}"].value and ev[f"C{r}"].value:
            src = str(ev[f"D{r}"].value)
            ev_rows.append([ev[f"A{r}"].value, ev[f"B{r}"].value, ev[f"C{r}"].value, src, str(ev[f"E{r}"].value)])
    body = para_xml([("Evidence table ", True), (("(also the Evidence_Table sheet). Real = measured by our scripts on public data; "
                     "Real (published) = cited, not re-measured; Synthetic = our simulation or generated data, used only for volume and "
                     "stress testing; Judgement = ours. Not used: the BPI Challenge 2013 and 2014 incident logs (non-commercial terms)."), False)])
    body += table_xml([1700, 2600, 900, 3000, 1450], ev_rows, sz=14)
    body += para_xml(spacing=AFTER_TABLE, runs=[("Out-of-domain test: ", True), (
        (f"trained on the Kaggle tickets and tested on the second company’s {OD['kaggle_to_zenodo']['tickets']} tickets with the same "
        f"meaning (file shares, devices, accounts), accuracy was {f1(OD['kaggle_to_zenodo']['accuracy_all_labels'])} against "
        f"{f1(OD['in_domain_zenodo_shared_labels']['accuracy_all_labels'])} when trained there; tickets routed alone were right "
        f"{f1(OD['kaggle_to_zenodo']['auto_route_precision'])} of the time, below the 95% guard. The reverse (2,229 training tickets) "
        f"reached only {f1(OD['zenodo_to_kaggle']['accuracy_all_labels'])}. The method transfers; a trained model does not. The pilot "
        f"filter matched {N_PILOT} tickets (about 9 in 20 clearly VPN or laptop in a sample); a stricter filter ({N_STRICT} tickets, about "
        f"18 in 20) gives {f1(KS['model']['accuracy'])} right and {f1(KS['model']['auto_route_precision'])} when routed alone."), False)])
    body += para_xml([("What we need from Ericsson. ", True), (
        ("Twelve months of VPN, laptop and Other tickets with: the text as typed; the category picked; every hand-off with its timestamp "
        "and the final resolving team; time in each state (queued, waiting on the employee, waiting on approval) and approval timestamps; "
        "closure codes (self-service, reopened); a hashed requester ID. First-week test: replay the last 12 weeks, train on 8 and test on 4 "
        "for the model and the keyword rules; split time by state; compare picked and final team; compare re-routed and first-time-right "
        "tickets in the same category; count self-fixes from closure codes. Each remaining assumption becomes a measured number."), False)])
    body += para_xml([("Prototype: ", True), (("a working prototype of the flow exists (zerohop-zeta.vercel.app, simulated data) to show the "
                                              "plan is buildable."), False)])
    x = x[:s] + heading + body + x[note:]
    return x


def report_part(name: str, data: bytes) -> bytes:
    return report(data.decode("utf-8")).encode("utf-8") if name == "word/document.xml" else data


def main() -> None:
    rewrite(DECK, deck_part)
    rewrite(REPORT, report_part)
    print("deck and report: v1.3 evidence applied")


if __name__ == "__main__":
    main()

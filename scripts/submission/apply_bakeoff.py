"""v1.4 bake-off round: what we tested, the corrected cross-company test, the learning curve, the datasets checked.

Run from the repo root on the v1.3 working copies (each anchor must occur exactly once, so a second run stops):
    python scripts/submission/apply_bakeoff.py
then recalculate the workbook (LibreOffice) and run check_submission.py.

What changes and why:
- The v1.3 cross-company figure (75.1%, 84.1% right when routed alone) let a model predict labels the other company's
  tickets never carry. Re-tested on the 3 shared topics: 79.8% against 92.5% when trained there, 81.1% right when
  routed alone (slightly worse than v1.3 said). The conclusion (train on the company's own tickets) stands.
- A pre-registered bake-off (experiments/bakeoff/DECISION_RULE.md): DeBERTa, a probability average, a cascade and a
  local LLM (Mistral 7B, zero-shot). None is adopted; Mistral is better across companies but too slow.
- Learning curve: how many of its own tickets a company needs before the model is within 2 points of one trained there.
- Datasets: one more real log for the time side (Abdellatif, CC BY 4.0); no new routing set passed the checks.
- M2 and the projection do not change: they rest on the current model's in-domain evaluation (real_eval.json), which is
  unchanged, and neither new real log moves a projection range (BAKEOFF.md, time side).
Every number is read from experiments/bakeoff/results/*.json, experiments/deberta/results/*.json or
analysis/results/*.json.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_clarity import (
    EMU,
    delete,
    esc,
    find,
    move,
    once,
    replace_shape,
    rewrite,
    set_text,
)
from apply_evidence import (
    notes_whole,
    para_xml,
    paragraph_bounds,
    rep,
    report_table_cell,
    table_xml,
)

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "ZeroHop_CaseStudy1_Deck.pptx"
REPORT = ROOT / "ZeroHop_CaseStudy1_Report.docx"
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
README = ROOT / "README.txt"
BO = ROOT / "experiments/bakeoff"
J = lambda p: json.loads(Path(p).read_text())

SH, IND, LLM, LAT = (J(BO / f"results/{n}.json") for n in ("shared", "indomain", "llm", "latency"))
LC, V, CL, MAP = (J(BO / f"results/{n}.json") for n in ("learning_curve", "verdict", "cleanlab_check", "label_mapping"))
FIN = J(ROOT / "experiments/deberta/results/final.json")
H2 = J(ROOT / "analysis/results/handoff_evidence_2.json")
CVR = J(BO / "results/cv_report.json") if (BO / "results/cv_report.json").exists() else None
sys.path.insert(0, str(ROOT))
from analysis.data import BY_KEY


def p(x: float) -> str:
    return f"{x:.1%}"


def p0(x: float) -> str:
    return f"{x:.0%}"


def ci(m: dict) -> str:
    return f"{m['ci95'][0]:.1%}–{m['ci95'][1]:.1%}"


# ----------------------------------------------------------------------------- the numbers
KZ = SH["kaggle_to_zenodo"]
ZIN = SH["zenodo_in_domain"]
XKZ = V["cross_company"]["kaggle_to_zenodo"]
CUR_X, CUR_SAME = KZ["current"]["accuracy"]["mean"], ZIN["current"]["accuracy"]["mean"]
CUR_X_PREC = KZ["current"]["routed_alone_precision"]["mean"]
OLD = MAP["kaggle_to_zenodo"]["current"]  # re-run of the all-label test (share of predictions outside the shared labels)
V13 = json.loads((ROOT / "ml-service/results/real_evidence.json").read_text())["out_of_domain"]  # the published v1.3 figures


def fl(x: float) -> str:
    """v1.3 quoted these figures rounded down to one decimal (check_submission.floor1)."""
    return f"{math.floor(x * 1000 + 1e-9) / 10:.1f}%"


V13_ACC, V13_PREC = fl(V13["kaggle_to_zenodo"]["accuracy_all_labels"]), fl(V13["kaggle_to_zenodo"]["auto_route_precision"])
V13_ZK = fl(V13["zenodo_to_kaggle"]["accuracy_all_labels"])
assert (V13_ACC, V13_PREC, V13_ZK) == ("75.1%", "84.1%", "21.2%")
KAG = LC["kaggle"]
NEED = KAG["tickets_needed_current_with_extension"]
AT_NEED = KAG["extension_current_only"][str(NEED)]["current"]
ZEN = LC["zenodo"]
ZEN_MAX = ZEN["points"]["1000"]  # capped at the pool
ZEN_POOL = ZEN["own_ticket_pool"]
ZEN_BAR = ZEN["same_company_current"]["accuracy"]["mean"] - 0.02
FIFTY = min(LC[t]["points"]["50"]["current"]["routed_alone_precision"]["mean"] for t in ("kaggle", "zenodo"))
assert FIFTY >= 0.95 and ZEN["tickets_needed"]["current"] is None
PILOT_WEEK = BY_KEY["vpn_access"].weekly_volume + BY_KEY["laptop_performance"].weekly_volume
WEEKS_NEEDED = NEED / PILOT_WEEK
assert WEEKS_NEEDED < 2
MIS = V["candidates"]["mistral_7b_zero_shot"]
LZ = LLM["zenodo_test"]
MIS_X = LZ["llm"]["accuracy"]["mean"]
assert MIS["1_pass"] and not MIS["3_pass"] and not any(c["adopted"] for c in V["candidates"].values())
MIS_S = MIS["3_cpu_median_ms"] / 1000
CEIL_LO, CEIL_HI = CL["ceiling_if_ambiguous_also_unwinnable"], CL["ceiling_accuracy_label_errors_only"]
LAT_D = LAT["deberta"]


def datasets() -> tuple[list[tuple[str, str, str, str]], int]:
    """(name, licence, decision, url) per dataset in datasets.md, and the number rejected other than BPI."""
    rows, used, out = [], set(), []
    for r in (BO / "results/datasets.md").read_text().splitlines():
        if r.startswith("| ") and "---" not in r and not r.startswith("| Dataset"):
            rows.append([x.strip() for x in r.strip("|").split("|")])
    for c in rows:
        if "**used**" in c[-1] or c[-1].startswith("used"):
            used.update(re.findall(r"https?://[^\s;|]+", c[1]))
    rejected = 0
    for c in rows:
        urls = re.findall(r"https?://[^\s;|]+", c[1])
        dec = c[-1].replace("**", "")
        out.append((c[0], c[2], dec, urls[0] if urls else ""))
        if dec.startswith("not used") and not set(urls) & used and "BPI" not in c[0]:
            rejected += 1
    return out, rejected


DATASETS, N_REJECTED = datasets()


SPEED = LAT_D["cpu_batch1_ms"]["median"] / LAT_D["current_model_cpu_batch1_ms"]["median"]


def tested_rows() -> list[list[str]]:
    """The 'What we tested' table (deck Appendix B, report Appendix C, workbook Model_Bakeoff)."""
    fr, ca = FIN["frozen_embeddings_lr"]["kaggle_8_topics"], FIN["cascade_current_then_deberta"]["kaggle_8_topics"]
    kw, sz = IND["keyword_rules"], V["sizes"]
    deb_ms, deb_mb = f"{LAT_D['cpu_batch1_ms']['median']:.0f} ms", f"{sz['deberta_mb_fp32']:.0f} MB"
    gain = IND["ensemble"]["accuracy"]["mean"] - IND["current"]["accuracy"]["mean"]
    return [
        ["Keyword rules (learned)", "—", "—", f"{p(kw['right_when_fires'])} (fire on {p0(kw['fires_share'])})", "< 1 ms", "tiny",
         "Baseline: the model must beat it by 5 pts"],
        ["Current model (kept)", p(IND["current"]["accuracy"]["mean"]), p(XKZ["current"]["accuracy"]["mean"]),
         p(IND["current"]["routed_alone_precision"]["mean"]), f"{LAT_D['current_model_cpu_batch1_ms']['median']:.0f} ms",
         f"{sz['current_model_mb_joblib']:.0f} MB", f"Kept: about as accurate, {SPEED:.0f}× faster"],
        ["DeBERTa, fine-tuned", p(IND["deberta"]["accuracy"]["mean"]), p(XKZ["deberta"]["accuracy"]["mean"]),
         p(IND["deberta"]["routed_alone_precision"]["mean"]), deb_ms, deb_mb, "No: not better on a new company"],
        ["DeBERTa, frozen + linear", p(fr["accuracy"]["mean"]), "—", p(fr["routed_alone_precision"]["mean"]), deb_ms, deb_mb,
         f"No: routes only {p0(fr['routed_alone']['mean'])} alone"],
        ["Cascade: current, then DeBERTa", p(ca["accuracy"]["mean"]), p(XKZ["cascade"]["accuracy"]["mean"]),
         p(ca["routed_alone_precision"]["mean"]), deb_ms, deb_mb, "No: loses precision"],
        ["Average of current + DeBERTa", p(IND["ensemble"]["accuracy"]["mean"]), p(XKZ["ensemble"]["accuracy"]["mean"]),
         p(IND["ensemble"]["routed_alone_precision"]["mean"]), f"{LAT['ensemble_cpu_ms_median']:.0f} ms", deb_mb,
         f"No: +{gain * 100:.1f} pts same company only"],
        ["Mistral 7B, zero-shot, local", "—", p(MIS_X), "—", f"{MIS_S:.1f} s", sz["mistral_ollama_list"],
         f"No: best on a new company, but {MIS_S:.1f} s and routes none alone"],
    ]


HEADER = ["Approach", "Same company¹", "New company²", "Right when routed alone³", "CPU per ticket", "Size", "Verdict"]
LC_LINE = (f"With {NEED:,} of its own tickets (under 2 weeks of VPN + laptop volume) the model came within 2 points of one "
           f"trained on that company: {p(AT_NEED['accuracy']['mean'])} right, {p(AT_NEED['routed_alone_precision']['mean'])} "
           f"when routed alone; from 50 tickets, routed-alone precision was ≥ 95%. Second company: "
           f"{p(ZEN_MAX['current']['accuracy']['mean'])} with all {ZEN_POOL} it had (bar {p(ZEN_BAR)}).")


# ============================================================================= deck
def tbl_cell(text: str, head: bool, first: bool, w: int) -> str:
    fill = "5C3A2B" if head else ("FBF7F4" if not first else "F6E3D9")
    color = "FFFFFF" if head else "2A1E18"
    b = ' b="1"' if head or first else ""
    ln = "".join(f'<a:{s} w="6350"><a:solidFill><a:srgbClr val="E4D8CF"/></a:solidFill></a:{s}>' for s in ("lnL", "lnR", "lnT", "lnB"))
    return (f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr marL="0" indent="0"><a:buNone/></a:pPr><a:r>'
            f'<a:rPr lang="en-GB" sz="1000"{b} dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr>'
            f'<a:t>{esc(text)}</a:t></a:r></a:p></a:txBody><a:tcPr marL="54864" marR="54864" marT="27432" marB="27432" '
            f'anchor="ctr">{ln}<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr></a:tc>')


def deck_table(x0: float, y0: float, widths_in: list[float], rows: list[list[str]], row_h: float, head_h: float) -> str:
    ws = [round(w * EMU) for w in widths_in]
    grid = "".join(f'<a:gridCol w="{w}"/>' for w in ws)
    trs = ""
    for ri, r in enumerate(rows):
        h = round((head_h if ri == 0 else row_h) * EMU)
        trs += f'<a:tr h="{h}">' + "".join(tbl_cell(t, ri == 0, ci == 0, w) for ci, (t, w) in enumerate(zip(r, ws))) + "</a:tr>"
    cy = round((head_h + row_h * (len(rows) - 1)) * EMU)
    return (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="40" name="tested table" descr="What we tested on real tickets"/>'
            f'<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm><a:off x="{round(x0 * EMU)}" y="{round(y0 * EMU)}"/><a:ext cx="{sum(ws)}" cy="{cy}"/></p:xfrm>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl>'
            f'<a:tblPr firstRow="1"/><a:tblGrid>{grid}</a:tblGrid>{trs}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')


def text_box(name: str, sid: int, x: float, y: float, w: float, h: float, text: str, sz: int, color: str, bold=False, italic=False) -> str:
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>'
            f'<a:off x="{round(x * EMU)}" y="{round(y * EMU)}"/><a:ext cx="{round(w * EMU)}" cy="{round(h * EMU)}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln/></p:spPr><p:txBody><a:bodyPr wrap="square" '
            'lIns="0" tIns="0" rIns="0" bIns="0" rtlCol="0" anchor="t"/><a:lstStyle/><a:p><a:pPr indent="0" marL="0"><a:buNone/>'
            f'</a:pPr><a:r><a:rPr lang="en-GB" sz="{sz}"{" b=\"1\"" if bold else ""}{" i=\"1\"" if italic else ""} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr><a:t>{esc(text)}</a:t></a:r></a:p></p:txBody></p:sp>')


REV = json.loads((ROOT / "ml-service/results/real_evidence.json").read_text())
KP = REV["kaggle"]["pilot_type_tickets"]["model"]
UCI_N = json.loads((ROOT / "analysis/results/handoff_evidence.json").read_text())["dataset"]["incidents"]
DATA_LINE = ("¹ Kaggle test split, 8 topics, 9,568 tickets. ² Trained on Kaggle, tested on 228 Zenodo tickets, 3 shared topics "
             f"({p(CUR_SAME)} when trained on Zenodo). ³ Kaggle; for rules, when they fire. Rule set before testing: better on a "
             f"new company, no loss of precision, ≤ 100 ms. Current model on {REV['pilot_filter']['matched']} real VPN / "
             f"laptop-type tickets: {fl(KP['accuracy'])} right, {fl(KP['auto_route_precision'])} when routed alone. Real data: "
             "Kaggle IT tickets (CC0, 47,837), Zenodo IT tickets (CC BY 4.0, 2,229), a ServiceNow log (UCI, "
             f"{UCI_N:,} incidents) and a helpdesk log (Mendeley), both CC BY 4.0; {N_REJECTED + 1} other sets checked and left "
             "out. Synthetic tickets are used only for volume and stress testing. A working prototype of the flow exists "
             "(zerohop-zeta.vercel.app).")

NEEDS = [
    "12 months of VPN, laptop and Other tickets: the text as typed and the category picked",
    f"At least {NEED:,} labelled pilot-type tickets: the learning curve’s bar (under 2 weeks of volume)",
    "Every hand-off with its timestamp, and the final resolving team",
    "Time in each state: queued, waiting on the employee, waiting on approval",
    "Closure codes (self-service, reopened) and a hashed requester ID",
    "Week-1 test: replay 12 weeks, train on 8, test on 4: model vs keyword rules, time by state, misroutes and self-fix share.",
]

NOTES9 = ("Appendix B, for questions. The table is everything we tested on real tickets, judged by one rule written down "
          "before the test: a new model had to beat the current one on another company's tickets, without losing precision, "
          f"in under 100 milliseconds. None did. Mistral, a local language model, was clearly better on a new company, "
          f"{p0(MIS_X)} against {p0(CUR_X)}, but it takes about {MIS_S:.1f} seconds a ticket and could not route anything "
          f"alone at our 95% guard. The useful number is the learning curve: with {NEED:,} of a company's own tickets, under "
          "two weeks of VPN and laptop volume, the simple model came within 2 points of one trained there. The AI-use note "
          "is required by the case.")

S4_OLD_NOTE = "On real tickets it beat keyword rules by about 20 points for one company and under 1 for another, so the gate matters."
S4_NEW_NOTE = ("On real tickets it beat keyword rules by about 20 points for one company and under 1 for another, so the gate "
               "matters; bigger models tested the same way did not earn a place.")
S4_LINE = "Bigger models: none adopted (Appendix B)."
S4_BOX_OLD = ("Start with a clearer form plus keyword rules; the model replaces them per category only if it cuts wrong-team "
              "tickets by ≥ 5 percentage points. Real tickets: 19.7 points on one company, 0.8 on another.")
S4_BOX_NEW = ("Start with a clearer form plus keyword rules; the model replaces them per category only if it cuts wrong-team "
              "tickets by ≥ 5 percentage points: 19.7 on one company, 0.8 on another.")
S4_LEVER_OLD = "Of the hours saved, routing gives 17%; reading the text also enables self-fixes and complete tickets."
S4_LEVER_NEW = "Of hours saved, routing gives 17%; reading text also enables self-fixes and complete tickets."


def slide4(x: str) -> str:
    x = once(x, esc(S4_BOX_OLD), esc(S4_BOX_NEW), "s4 box")
    x = once(x, esc(S4_LEVER_OLD), esc(S4_LEVER_NEW), "s4 lever")
    m = find(x, "s4", name="Text 50")
    sp = m.group(0)
    last = sp.rfind("</a:p>") + len("</a:p>")
    para = re.search(r"<a:p>.*?</a:p>", sp, re.DOTALL).group(0)
    new_para = re.sub(r"<a:t>[^<]*</a:t>", f"<a:t>{esc(S4_LINE)}</a:t>", para, count=1)
    new_para = re.sub(r'(<a:rPr[^>]*?)( dirty="0")', r'\1 b="1"\2', new_para, count=1)
    sp = sp[:last] + new_para + sp[last:]
    x = replace_shape(x, m, sp)
    x = move(x, "s4", "Text 50", h=0.72)
    x = move(x, "s4", "lever sentence", y=5.34)
    m = re.search(r'(<p:graphicFrame>(?:(?!</p:graphicFrame>).)*?name="lever chart".*?</p:graphicFrame>)', x, re.DOTALL)
    gf = m.group(1)
    gf2 = re.sub(r'<a:off x="(\d+)" y="\d+"/>\s*<a:ext cx="(\d+)" cy="\d+"/>',
                 lambda mm: f'<a:off x="{mm.group(1)}" y="{round(5.58 * EMU)}"/><a:ext cx="{mm.group(2)}" cy="{round(1.1 * EMU)}"/>',
                 gf, count=1)
    return x.replace(gf, gf2)


def slide9(x: str) -> str:
    x = set_text(x, "s9", "Appendix B · What we tested, and what we need", name="Text 1", text='type="title"')
    x = delete(x, "s9", "evidence 1", "Text 2", "Text 3", "evidence 2", "Text 5", "Text 6", "evidence 3", "Text 8", "Text 9",
               "evidence 4", "Text 11", "Text 12")
    rows = [HEADER] + tested_rows()
    table = deck_table(0.5, 1.2, [2.45, 1.2, 1.2, 1.55, 1.0, 0.8, 4.1], rows, row_h=0.255, head_h=0.3)
    stat = text_box("learning curve", 41, 0.5, 3.41, 12.3, 0.42, LC_LINE, 1100, "B4532A", bold=True)
    x = set_text(x, "s9", DATA_LINE, name="Text 13", sz=900, y=3.87, h=0.5)
    anchor = find(x, "s9", name="Text 13")
    x = x[:anchor.start()] + table + stat + x[anchor.start():]
    dy = 4.47 - 3.5
    for n, y in (("prototype card", 3.5), ("prototype circle", 3.68), ("prototype icon", 3.8), ("Text 16", 3.72),
                 ("prototype list", 4.3), ("ai note card", 3.5), ("ai note circle", 3.68), ("ai note icon", 3.8),
                 ("Text 20", 3.72), ("Text 21", 4.3)):
        x = move(x, "s9", n, y=y + dy)
    for n in ("prototype card", "ai note card"):
        x = move(x, "s9", n, h=2.43)
    x = move(x, "s9", "prototype list", h=1.7)
    x = move(x, "s9", "Text 21", h=1.7)
    x = set_text(x, "s9", NEEDS, name="prototype list")
    return x


def notes_set(x: str, old: str, new: str, where: str) -> str:
    return once(x, esc(old), esc(new), where)


def deck_part(name: str, data: bytes) -> bytes:
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    if name == "ppt/slides/slide4.xml":
        x = slide4(x)
    elif name == "ppt/slides/slide9.xml":
        x = slide9(x)
    elif name.startswith("ppt/notesSlides/"):
        if S4_OLD_NOTE in x.replace("’", "'") or esc(S4_OLD_NOTE) in x:
            x = notes_set(x, S4_OLD_NOTE, S4_NEW_NOTE, "notes 4")
        if "Appendix B, for questions." in x:
            x = notes_whole(x, NOTES9, "notes 9")
    return x.encode("utf-8")


# ============================================================================= report
S4_SENT_OLD = "Trained on one company and tested on the other: 75.1%, so it must learn from the company’s own history (week 2). "
S4_SENT_NEW = (f"Trained on one company and tested on another: {p(CUR_X)} (shared topics; {p(CUR_SAME)} trained there); with "
               f"{NEED:,} own tickets it came within 2 points, and bigger models did not help (week 2). ")

QA_OLD = ("Not without training on them. On real public tickets it is 88.9% right on VPN / laptop-type text, but trained on one "
          "company and tested on another it fell to 75.1%, and tickets it routed alone were right only 84.1% of the time. So "
          "week 2 trains and tests on the company’s own history, and nothing routes alone below 95% there (Appendix C).")
QA_NEW = ("Not without training on them. On real public tickets it is 88.9% right on VPN / laptop-type text, but trained on one "
          f"company and tested on another it fell to {p(CUR_X)} ({p(CUR_SAME)} when trained there), and tickets it routed alone "
          f"were right only {p(CUR_X_PREC)} of the time. With {NEED:,} of the company’s own tickets it came within 2 points. So "
          "week 2 trains and tests on the company’s own history, and nothing routes alone below 95% there (Appendix C).")

ROW_OLD = ("It transfers to another company without retraining",
           f"No: {V13_ACC} vs 88.3% in-domain; right when routed alone {V13_PREC}, below the 95% guard", "923 tickets")
ROW_NEW = ("It transfers to another company without retraining",
           (f"No: {p(CUR_X)} vs {p(CUR_SAME)} trained there (3 shared topics); right when routed alone {p(CUR_X_PREC)}, below "
            f"the 95% guard. v1.3’s {V13_ACC} let the model predict labels the other company never uses"),
           f"{KZ['tickets']} tickets (Zenodo test split)")

SRC_BO = "experiments/bakeoff (rule committed before testing)"
SRC_H2 = "M. Abdellatif, 'Help Desk Tickets', Mendeley Data v3, CC BY 4.0 · doi.org/10.17632/btm76zndnt.3"
NEW_ROWS = [
    ("Bigger models route better",
     (f"No, by a rule set before testing: DeBERTa, an average and a cascade were not better on a new company; a local LLM "
      f"was ({p(MIS_X)} vs {p(CUR_X)}) but takes {MIS_S:.1f} s a ticket and routes none alone at 95%"),
     "Real", "Both datasets above; " + SRC_BO, "9,568, 228 and 4,704 tickets"),
    ("How many own tickets the model needs",
     (f"{NEED:,} to come within 2 points of training on that company ({p(AT_NEED['accuracy']['mean'])}; "
      f"{p(AT_NEED['routed_alone_precision']['mean'])} right when routed alone); precision ≥ 95% from 50. Second company: "
      f"{p(ZEN_MAX['current']['accuracy']['mean'])} with all {ZEN_POOL} (bar {p(ZEN_BAR)})"),
     "Real", "Both datasets above; " + SRC_BO, "learning curve, 3–5 seeds"),
    ("Label noise is not what limits the model",
     (f"About {p(CL['estimated_mislabelled_share'])}–{p(CL['estimated_mislabelled_share_incl_ambiguous'])} of labels wrong "
      f"(100 flagged tickets read): best reachable ≈ {p(CEIL_LO)}–{p(CEIL_HI)} vs {p(CL['oof_accuracy_current_model'])} now"),
     "Real", "Kaggle dataset above (cleanlab)", "47,837 tickets"),
]
o2 = H2["one_vs_no_handoff_within_strata"]
H2_ROW = ("A hand-off costs time (second log)",
          (f"+{H2['extra_h_per_handoff_fixed_effects']:.0f} h per hand-off (slope; one vs none: median "
           f"+{o2['median_extra_h']:.0f} h, mean {o2['mean_extra_h']:.0f} h, so mixed); queue "
           f"{p0(H2['open_hours_share']['queue_not_picked_up'])} of open hours; customer-facing software helpdesk"),
          "Real", SRC_H2, f"{H2['dataset']['helpdesk_tickets_used']:,} tickets")

NOTUSED_OLD = "Not used: the BPI Challenge 2013 and 2014 incident logs (non-commercial terms)."
NOTUSED_NEW = ("Not used: the BPI Challenge 2013 and 2014 incident logs (non-commercial terms) and "
               f"{N_REJECTED} other ticket sets checked in v1.4: synthetic, copies of the sets above, unclear licence or no "
               "topic label (list: experiments/bakeoff/results/datasets.md).")

NEED_OLD = "a hashed requester ID. First-week test:"
NEED_NEW = (f"a hashed requester ID; at least {NEED:,} labelled pilot-type tickets (the learning curve’s bar). "
            "First-week test:")


def bakeoff_paragraphs() -> str:
    zk = SH["zenodo_to_kaggle"]["current"]["accuracy"]["mean"]
    body = para_xml(spacing=AFTER, runs=[("Cross-company test, corrected (v1.4). ", True), (
        (f"v1.3 trained on all of one company’s labels and tested on the other’s, so the model could predict labels the other "
        f"company never uses. Trained and tested on the 3 "
        f"shared topics only: Kaggle → Zenodo {p(CUR_X)} [{ci(KZ['current']['accuracy'])}] on the 228-ticket test split "
        f"against {p(CUR_SAME)} when trained on Zenodo, right when routed alone {p(CUR_X_PREC)} "
        f"(v1.3: {V13_ACC} and {V13_PREC}); Zenodo → Kaggle {p(zk)} (v1.3: {V13_ZK}). The conclusion "
        "stands: a model must learn from the company’s own tickets."), False)])
    body += para_xml(runs=[("What we tested. ", True), (
        ("One rule, committed before any test was read: a new model is adopted only if its 95% interval on another company’s "
        "tickets lies wholly above the current model’s, it loses no precision on the same company, and it answers in ≤ 100 ms "
        "on a CPU. None passed (experiments/bakeoff/BAKEOFF.md)."), False)], keep_next=True)
    widths = [2050, 1000, 1000, 1250, 850, 750, 3020]
    body += table_xml(widths, [HEADER] + tested_rows(), sz=15, keep_together=True)
    zs = J(BO / "results/zsmall.json")
    fn = ("¹ Kaggle test split, 8 topics, 9,568 tickets. ² Trained on Kaggle, tested on 228 Zenodo tickets, 3 shared topics. "
          "³ Kaggle; for rules, when they fire. DeBERTa on Zenodo with small-data settings reached "
          f"{p(zs['deberta_small_data']['accuracy']['mean'])} (first test {p(zs['deberta_first_test']['accuracy']['mean'])}; "
          f"current model {p(zs['current']['accuracy']['mean'])}): the first result was under-training, but it still does "
          "not beat the current model.")
    body += ('<w:p><w:pPr><w:spacing w:before="40" w:after="100" w:line="240"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/>'
             f'<w:szCs w:val="17"/></w:rPr><w:t xml:space="preserve">{esc(fn)}</w:t></w:r></w:p>')
    lc = ("Learning curve. ", True), (
        (f"Trained on the other company plus n of the company’s own tickets. Kaggle: {p(AT_NEED['accuracy']['mean'])} with "
        f"{NEED:,} own tickets against {p(KAG['same_company_current']['accuracy']['mean'])} when trained only there "
        f"(within 2 points; {p(AT_NEED['routed_alone_precision']['mean'])} right when routed alone). Zenodo: "
        f"{p(ZEN_MAX['current']['accuracy']['mean'])} with all {ZEN_POOL} it has (bar {p(ZEN_BAR)}). From 50 own tickets, "
        f"routed-alone precision was ≥ 95% on both. {NEED:,} is under 2 weeks of VPN + laptop volume; points above "
        "1,000 were added after the grid was read."), False)
    body += para_xml(runs=list(lc))
    cv = ""
    if CVR:
        pt = CVR["pilot_type_742"]
        dd, de = pt["deberta_minus_current"]["accuracy"], pt["ensemble_minus_current"]["accuracy"]
        within = lambda d: "within the noise" if d["ci95"][0] <= 0 <= d["ci95"][1] else "outside the noise"
        both = within(dd) if within(dd) == within(de) else None
        cv = (f" Five-fold, same folds: current {p(pt['current']['accuracy']['mean'])} [{ci(pt['current']['accuracy'])}]; "
              f"DeBERTa {dd['diff'] * 100:+.1f}, average {de['diff'] * 100:+.1f} points"
              + (f", both {both}." if both else f" ({within(dd)}; {within(de)})."))
    body += para_xml(spacing=AFTER, runs=[("Pilot-type tickets. ", True), (
        "742 tickets matched the pilot filter (about 9 in 20 clearly VPN or laptop); a stricter filter (256, about 18 in "
        "20) gives 91.8% right and 99.0% when routed alone." + cv, False)])
    return body


AFTER = '<w:spacing w:before="80" w:after="100" w:line="264"/>'


def table_row(x: str, claim: str) -> tuple[int, int]:
    i = x.find(esc(claim))
    s, e = x.rfind("<w:tr>", 0, i), x.find("</w:tr>", i) + len("</w:tr>")
    s2 = x.rfind("<w:tr ", 0, i)
    return max(s, s2), e


def clone_row(row: str, values: tuple[str, ...]) -> str:
    cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.DOTALL)
    assert len(cells) == len(values), (len(cells), values[0])
    out = []
    for c, v in zip(cells, values):
        texts = re.findall(r"<w:t(?: [^>]*)?>[^<]*</w:t>", c)
        c2 = c.replace(texts[0], f'<w:t xml:space="preserve">{esc(v)}</w:t>', 1)
        for t in texts[1:]:
            c2 = c2.replace(t, "<w:t></w:t>", 1)
        out.append(c2)
    head = row[: row.find("<w:tc>")]
    return head + "".join(out) + "</w:tr>"


def report(x: str) -> str:
    x = rep(x, S4_SENT_OLD, S4_SENT_NEW, "s4 sentence")
    x = rep(x, QA_OLD, QA_NEW, "Q&A model")
    # page-5 word cuts (the body must end on page 5 with at least 4 lines spare)
    x = rep(x, "Monday KPI review with team leads, Wednesday", "Monday KPI review, Wednesday", "rhythm")
    x = rep(x, "After week 12 the same three people run wave 2 (section 8).", "", "team")
    x = rep(x, "(routing, integrations from week 1, weekly retraining)", "(routing, integrations, weekly retraining)", "team 2")
    x = rep(x, "Month 6 is likely 9.7 h (67.5%), no longer the commitment: anchoring self-fix and queue shares in evidence moved it from 8.8 h.",
            "Month 6 is likely 9.7 h (67.5%), no longer the commitment.", "objective")
    x = rep(x, "queue share 0.6 h. Each gets a week-2 number:", "queue share 0.6 h.", "tornado lead-in")
    x = rep(x, "a six-week A/B for causal proof; human approval kept.", "a six-week A/B; human approval kept.", "trade-offs")
    # Appendix C evidence table
    x = report_table_cell(x, ROW_OLD[1], ROW_NEW[1], "row transfer")
    x = report_table_cell(x, ROW_OLD[2], ROW_NEW[2], "row transfer size")
    s, e = table_row(x, ROW_NEW[0])
    row = x[s:e]
    new = "".join(clone_row(row, r) for r in NEW_ROWS)
    x = x[:e] + new + x[e:]
    s, e = table_row(x, "Waiting is a large share of open time")
    x = x[:e] + clone_row(x[s:e], H2_ROW) + x[e:]
    x = rep(x, NOTUSED_OLD, NOTUSED_NEW, "not used")
    # out-of-domain paragraph -> bake-off paragraphs and table
    s, e = paragraph_bounds(x, "Out-of-domain test: ")
    x = x[:s] + bakeoff_paragraphs() + x[e:]
    x = rep(x, NEED_OLD, NEED_NEW, "what we need")
    return x


def report_part(name: str, data: bytes) -> bytes:
    return report(data.decode("utf-8")).encode("utf-8") if name == "word/document.xml" else data


# ============================================================================= workbook
LILAC = "F3E8FF"


def model_bakeoff_sheet(wb) -> None:
    from evidence_book import HEAD, put
    from openpyxl.styles import PatternFill
    lil = PatternFill("solid", fgColor=LILAC)
    if "Model_Bakeoff" in wb.sheetnames:
        del wb["Model_Bakeoff"]
    ws = wb.create_sheet("Model_Bakeoff", index=wb.sheetnames.index("Evidence_Table") + 1)
    r = 1
    put(ws, "A1", "Model bake-off (v1.4): every approach tested on real tickets, under one rule set before testing", bold=True)
    put(ws, "A2", "Rule (experiments/bakeoff/DECISION_RULE.md, commit aec737f): adopt only if (1) its 95% CI on another "
        "company's tickets lies wholly above the current model's, (2) no loss of precision on the same company, (3) median "
        "CPU latency ≤ 100 ms. Values are model-evaluation outputs (lilac) from experiments/bakeoff/stages.py; 95% bootstrap "
        "CIs, seeds pooled.")
    r = 4

    def table(title: str, head: list[str], rows: list[list], pct_cols: set[int] = frozenset()) -> None:
        nonlocal r
        put(ws, f"A{r}", title, bold=True)
        r += 1
        for i, h in enumerate(head):
            put(ws, f"{chr(65 + i)}{r}", h, HEAD, bold=True)
        r += 1
        for row in rows:
            for i, v in enumerate(row):
                put(ws, f"{chr(65 + i)}{r}", v, lil if isinstance(v, (int, float)) else None,
                    fmt="0.0%" if i in pct_cols and isinstance(v, float) else None)
            r += 1
        r += 1

    table("What we tested", HEADER, tested_rows())
    put(ws, f"A{r - 1}", DATA_LINE.split(" Rule set")[0])
    r += 1
    cand = V["candidates"]
    yn = lambda b: "n/a" if b is None else ("yes" if b else "no")
    table("Rule check", ["Candidate", "1. Better on a new company", "2. No precision loss", "3. CPU ms (median)", "3. ≤ 100 ms", "Adopted"],
          [[k, yn(c["1_pass"]), yn(c["2_pass"]), c["3_cpu_median_ms"], yn(c["3_pass"]), yn(c["adopted"])] for k, c in cand.items()])
    rows = []
    for t, name in (("kaggle_to_zenodo", "Kaggle → Zenodo (228)"), ("kaggle_to_zenodo_all923", "Kaggle → Zenodo (all 923)"),
                    ("zenodo_in_domain", "Zenodo, same company (228)"), ("zenodo_to_kaggle", "Zenodo → Kaggle (4,704)"),
                    ("kaggle_in_domain", "Kaggle, same company (4,704)")):
        for k in ("current", "deberta", "ensemble"):
            m = SH[t][k]
            rows.append([name, k, m["accuracy"]["mean"], m["accuracy"]["ci95"][0], m["accuracy"]["ci95"][1],
                         m["routed_alone"]["mean"], m["routed_alone_precision"]["mean"]])
    for t, name in (("zenodo_test", "Kaggle → Zenodo (228), Mistral"), ("kaggle_test", "Zenodo → Kaggle (600 sample), Mistral")):
        for k, lab in (("llm", "mistral 7B zero-shot"), ("current_same_tickets", "current, same tickets")):
            m = LLM[t][k]
            rows.append([name, lab, m["accuracy"]["mean"], m["accuracy"]["ci95"][0], m["accuracy"]["ci95"][1],
                         m["routed_alone"]["mean"], m["routed_alone_precision"]["mean"] if m["routed_alone"]["mean"] else "—"])
    table("Cross-company test on the 3 shared topics (v1.3's 75.1% mixed in labels the other company never uses)",
          ["Test", "Model", "Accuracy", "CI low", "CI high", "Routed alone", "Right when routed alone"], rows, {2, 3, 4, 5, 6})
    rows = []
    for tgt in ("kaggle", "zenodo"):
        L = LC[tgt]
        for n, pt in L["points"].items():
            for k in ("current", "current_plus_deberta", "setfit"):
                m = pt[k]
                prec = m["routed_alone_precision"]["mean"]
                rows.append([tgt, pt["own_tickets_used"], k, m["accuracy"]["mean"], m["routed_alone"]["mean"],
                             prec if not math.isnan(prec) else "none routed"])
        for n, e in L.get("extension_current_only", {}).items():
            m = e["current"]
            rows.append([tgt, int(n), "current (extension)", m["accuracy"]["mean"], m["routed_alone"]["mean"],
                         m["routed_alone_precision"]["mean"]])
    table(f"Learning curve: held-out company, trained on the other + n own tickets (bar: same-company accuracy − 2 pts; "
          f"Kaggle {p(KAG['same_company_current']['accuracy']['mean'])}, Zenodo {p(ZEN['same_company_current']['accuracy']['mean'])})",
          ["Held out", "Own tickets", "Model", "Accuracy", "Routed alone", "Right when routed alone"], rows, {3, 4, 5})
    table("Label noise (Kaggle, cleanlab + 100 tickets read)", ["Measure", "Value"],
          [["Flagged share", CL["flagged_share"]], ["Confirmed mislabelled among 100 read", CL["confirmed_share"]],
           ["Estimated mislabelled share", CL["estimated_mislabelled_share"]],
           ["Including ambiguous", CL["estimated_mislabelled_share_incl_ambiguous"]],
           ["Best reachable accuracy (range)", f"{p(CEIL_LO)}–{p(CEIL_HI)}"],
           ["Current model, out-of-fold", CL["oof_accuracy_current_model"]]], {1})
    if CVR:
        rows = []
        for sub in ("pilot_type_742", "strict_256", "all_47837"):
            for k in ("current", "deberta", "ensemble"):
                m = CVR[sub][k]
                rows.append([sub, k, m["accuracy"]["mean"], m["accuracy"]["ci95"][0], m["accuracy"]["ci95"][1],
                             m["routed_alone"]["mean"], m["routed_alone_precision"]["mean"]])
        table("5-fold cross-validation, same folds for every model", ["Tickets", "Model", "Accuracy", "CI low", "CI high",
              "Routed alone", "Right when routed alone"], rows, {2, 3, 4, 5, 6})
    table("Datasets checked (experiments/bakeoff/results/datasets.md)", ["Dataset", "Licence", "Decision", "URL"],
          [list(d) for d in DATASETS])
    for col, w in zip("ABCDEFG", (34, 18, 16, 22, 14, 12, 40)):
        ws.column_dimensions[col].width = w


def workbook() -> None:
    import evidence_book as EB
    wb = openpyxl.load_workbook(BOOK)
    rows = []
    for row in EB.EVIDENCE_ROWS:
        if row[0] == ROW_NEW[0]:
            rows.append((ROW_NEW[0], ROW_NEW[1], row[2], row[3], ROW_NEW[2]))
            rows += NEW_ROWS
        elif row[0] == "Waiting is a large share of open time":
            rows += [row, H2_ROW]
        else:
            rows.append(row)
    assert len(rows) == len(EB.EVIDENCE_ROWS) + len(NEW_ROWS) + 1
    EB.EVIDENCE_ROWS[:] = rows
    EB.evidence_table_sheet(wb)
    ws = wb["Evidence_Table"]
    j = 5 + len(rows) + 1
    assert str(ws[f"A{j}"].value).startswith("Not used: BPI")
    ws[f"A{j}"].value = ws[f"A{j}"].value + f" v1.4: {N_REJECTED} other ticket sets checked and left out (Model_Bakeoff sheet)."
    ev = wb["Evidence"]
    assert str(ev["A67"].value).startswith("Out-of-domain")
    ev["A67"].value = ev["A67"].value + " · v1.3 all-label test; corrected shared-topic test in Model_Bakeoff"
    model_bakeoff_sheet(wb)
    rd = wb["README"]
    have = {rd[f"A{r}"].value for r in range(12, 40)}
    if "Model_Bakeoff" not in have:
        r = next(rr for rr in range(12, 40) if rd[f"A{rr}"].value == "Evidence_Table") + 1
        rd.insert_rows(r)
        rd[f"A{r}"].value = "Model_Bakeoff"
        rd[f"B{r}"].value = ("v1.4: every model tested on real tickets under one rule set before testing; corrected cross-company "
                             "test; learning curve (own tickets needed); label-noise ceiling; datasets checked.")
        rd[f"A{r}"].font = Font(name="Arial", size=10, bold=True)
        rd[f"B{r}"].font = Font(name="Arial", size=10)
    wb.save(BOOK)


def readme_txt() -> None:
    import textwrap
    t = README.read_text()
    i = t.index("Evidence (v1.3): real public data first.")
    j = t.index("Synthetic tickets are used only for volume and stress testing.", i) + len(
        "Synthetic tickets are used only for volume and stress testing.")
    new = ("Evidence (v1.4): real public data first. Ticket routing was tested on two openly licensed real ticket sets and "
           "across them (on the topics both share). Every model tried (keyword rules, the current model, DeBERTa, an average, "
           "a cascade, a local LLM) is in one table, judged by one rule set before testing; none beat the current model on a "
           f"new company within 100 ms. With {NEED:,} of its own tickets the model came within 2 points of one trained on "
           "that company. Hand-off delay and waiting were measured in two public logs; self-fix ranges start at a published "
           "benchmark. Every claim is labelled Real, Real (published), Case data, Synthetic or Judgement in report Appendix C "
           "and the workbook's Evidence_Table and Model_Bakeoff sheets. Synthetic tickets are used only for volume and stress "
           "testing.")
    README.write_text(t[:i] + "\n".join(textwrap.wrap(new, 120)) + t[j:])


def main() -> None:
    rewrite(DECK, deck_part)
    rewrite(REPORT, report_part)
    workbook()
    readme_txt()
    print(f"v1.4 applied: tickets needed {NEED:,}; cross-company {V13_ACC} -> {p(CUR_X)}; "
          f"routed-alone precision {V13_PREC} -> {p(CUR_X_PREC)}; CV {'included' if CVR else 'PENDING'}")


if __name__ == "__main__":
    main()

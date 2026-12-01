"""Last fixes (v1.1), applied after apply_hardening.py.

Run from the repo root, after analysis.selffix and the workbook build + recalculation:
    python scripts/submission/apply_clarity.py && python scripts/submission/apply_review_fixes.py \
        && python scripts/submission/apply_hardening.py && python scripts/submission/apply_final.py

- Self-fix check: M1 for tickets handled by people and the pilot with no self-fixes (analysis/selffix.py),
  a people-handled commitment in the KPI table, a 72 h integrity rule, report section 6, Appendix A and B.
- Slide 4: what each discovery step reveals; a native bar chart of the lever split.
- Slide 5: the decision rule as a visible line; a reason after each "a person decides" item.
- Slide 6: plain bottom note; no hidden text under the merged M4 cells.
- Slide 7: the 8.8 label below its point; the pilot-choice trade-off.
- Report Appendix B: cost and payback, ownership, rubber-stamp approvals, two-problem tickets.
"""

from __future__ import annotations

import io
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_clarity as ac
import apply_hardening as ah

ROOT = ac.ROOT
SELF = json.loads((ROOT / "analysis/results/selffix.json").read_text())
LEV = json.loads((ROOT / "analysis/results/levers.json").read_text())
WB = openpyxl.load_workbook(ac.BOOK, data_only=True)
KPI_M1 = {col: WB["KPI_Tiers"][f"{col}5"].value for col in "CDE"}
OLD_M1 = {"C": "≤ 11 h · ≤ 13 h", "D": "8.5 h · 11.0 h", "E": "7.3 h · 9.7 h"}
V, L = SELF["vpn_access"], SELF["laptop_performance"]
VAL = WB["Value"]
FTE_LO, FTE_HI = VAL["B20"].value, VAL["C20"].value
PILOT_PERSON_WEEKS = VAL["B18"].value
PAYBACK = (VAL["B21"].value, VAL["C21"].value)


def h(x: float) -> str:
    return f"{x:.1f}"


def rng(d: dict) -> str:
    return f"{h(d['p50'])} h ({h(d['p10'])}–{h(d['p90'])})"


G_V, G_L = int(V["committed_people_h"]), int(L["committed_people_h"])
CUT_L = 1 - L["people"]["p50"] / 22
SELF_CLAUSE = (f"laptop’s headline depends on them, so a self-fix counts only if confirmed or not reopened within 72 h. "
               f"Handled by people, tickets still fall from 20 h to about {h(V['people']['p50'])} h (VPN) and 22 h to about "
               f"{h(L['people']['p50'])} h (laptop, −{CUT_L:.0%}); committed ≤ {G_V} h · ≤ {G_L} h (Appendix A). ")

# ----------------------------------------------------------------------------- deck
DISCOVERY = [("Text 5", "→ where hand-offs happen"), ("Text 9", "→ which stage holds the hours"),
             ("Text 13", "→ how coarse each category is"), ("Text 17", "→ why tickets go wrong"),
             ("Text 21", "→ what to fix first; go / no-go")]
LEVER_ORDER = ["self_fix", "info", "queue", "routing", "approval"]
LEVER_LABEL = {"self_fix": "Self-fix", "info": "Complete info", "queue": "Queue order", "routing": "Routing",
               "approval": "Approval wait"}
CHART_SENTENCE = (f"Of the hours saved, routing gives {LEV['shapley_share']['routing']:.0%}; reading the text also enables "
                  "self-fixes and complete tickets.")
RULE = "Automate only if it can be undone, is measured, and isn’t an access decision."
PERSON = [("Granting access (line manager)", ["Granting access (line manager): privileged"]),
          ("Unclear tickets (service desk)", ["Unclear tickets (service desk): judgement"]),
          ("Hardware swaps, security incidents", ["Hardware swaps: irreversible", "Security incidents: safety"]),
          ("Switching on a retrained model", ["Switching on a retrained model: affects every ticket"])]
NOTE6 = ("Committed = what we promise (holds in 9 of 10 simulations or under every evidence case). Scale if M1 and M2 meet it; "
         "stop if wrong-team routing isn’t at least halved (16% · 12%).")
TRADE_OFF = "Chose VPN + laptop over ‘Other’: fewer hours, but routable and testable"


def notes6() -> str:
    t = ah.NOTES[6]
    for old, new in (("In weeks five and six, the Assist phase, support analysts confirm the suggestions. ", ""),
                     ("best realistic is the optimistic case, never a promise. ",
                      ("best realistic is the optimistic case, never a promise. One honest point: laptop’s headline depends on "
                      "self-fixes, and a self-fix only counts if the employee confirms it or doesn’t reopen within 72 hours. Even "
                      f"without self-fixes, laptop tickets handled by people fall from 22 to about {h(L['people']['p50'])} hours and "
                      f"VPN from 20 to about {h(V['people']['p50'])}, so we also commit to {G_V} and {G_L} hours for those. ")),
                     ("Repeat contacts are anchored in today's data: password reset and email already run at 6 to 9%. ", "")):
        if t.count(old) != 1:
            sys.exit(f"notes 6: {old[:50]!r} not found once")
        t = t.replace(old, new)
    return t


def next_id(x: str) -> int:
    return max(int(i) for i in re.findall(r'<p:cNvPr id="(\d+)"', x)) + 1


def clone_text(x: str, src: str, name: str, text: str, y: float, hgt: float, sz: int, bold: bool, color: str,
               xpos: float | None = None, wdt: float | None = None) -> str:
    sp = ac.find(x, "slide", name=src).group(0)
    sp = re.sub(r'<p:cNvPr id="\d+" name="[^"]*"', f'<p:cNvPr id="{next_id(x)}" name="{name}"', sp, count=1)
    sp = ac.paras(sp, [text], sz=sz)
    sp = re.sub(r' b="1"', "", sp) if not bold else (sp if ' b="1"' in sp else sp.replace(f'sz="{sz}"', f'sz="{sz}" b="1"', 1))
    sp = re.sub(r"<a:solidFill><a:(?:schemeClr|srgbClr) val=\"[^\"]*\"/></a:solidFill></a:rPr>",
                f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr>', sp)
    sp = ac.geom(sp, x=xpos, y=y, w=wdt, h=hgt)
    end = x.rfind("</p:spTree>")
    return x[:end] + sp + x[end:]


def chart3_xml() -> str:
    share = LEV["shapley_share"]
    cats = "".join(f'<c:pt idx="{i}"><c:v>{LEVER_LABEL[k]}</c:v></c:pt>' for i, k in enumerate(LEVER_ORDER))
    vals = "".join(f'<c:pt idx="{i}"><c:v>{share[k]:.4f}</c:v></c:pt>' for i, k in enumerate(LEVER_ORDER))
    rpr = '<a:defRPr sz="{sz}" b="{b}"><a:solidFill><a:srgbClr val="{c}"/></a:solidFill><a:latin typeface="+mn-lt"/></a:defRPr>'
    hi = LEVER_ORDER.index("routing")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<c:date1904 val="0"/><c:roundedCorners val="0"/><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>'
        '<c:barChart><c:barDir val="bar"/><c:grouping val="clustered"/><c:varyColors val="0"/><c:ser><c:idx val="0"/>'
        '<c:order val="0"/><c:tx><c:strRef><c:f>Sheet1!$B$1</c:f><c:strCache><c:ptCount val="1"/><c:pt idx="0">'
        '<c:v>Share of hours saved</c:v></c:pt></c:strCache></c:strRef></c:tx>'
        '<c:spPr><a:solidFill><a:srgbClr val="D9A184"/></a:solidFill><a:ln><a:noFill/></a:ln></c:spPr>'
        '<c:invertIfNegative val="0"/>'
        f'<c:dPt><c:idx val="{hi}"/><c:invertIfNegative val="0"/><c:bubble3D val="0"/><c:spPr><a:solidFill>'
        '<a:srgbClr val="B4532A"/></a:solidFill><a:ln><a:noFill/></a:ln></c:spPr></c:dPt>'
        '<c:dLbls><c:numFmt formatCode="0%" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
        f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr>{rpr.format(sz=900, b=1, c="5C3A2B")}</a:pPr>'
        '<a:endParaRPr lang="en-US"/></a:p></c:txPr><c:dLblPos val="outEnd"/><c:showLegendKey val="0"/><c:showVal val="1"/>'
        '<c:showCatName val="0"/><c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls>'
        '<c:cat><c:strRef><c:f>Sheet1!$A$2:$A$6</c:f><c:strCache><c:ptCount val="5"/>' + cats + '</c:strCache></c:strRef></c:cat>'
        '<c:val><c:numRef><c:f>Sheet1!$B$2:$B$6</c:f><c:numCache><c:formatCode>0%</c:formatCode><c:ptCount val="5"/>'
        + vals + '</c:numCache></c:numRef></c:val></c:ser><c:gapWidth val="45"/>'
        '<c:axId val="301001"/><c:axId val="301002"/></c:barChart>'
        '<c:catAx><c:axId val="301001"/><c:scaling><c:orientation val="maxMin"/></c:scaling><c:delete val="0"/>'
        '<c:axPos val="l"/><c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/>'
        '<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:spPr><a:ln w="9525"><a:solidFill>'
        '<a:srgbClr val="C9BBB0"/></a:solidFill></a:ln></c:spPr>'
        f'<c:txPr><a:bodyPr rot="0" vert="horz"/><a:lstStyle/><a:p><a:pPr>{rpr.format(sz=900, b=0, c="2A1E18")}</a:pPr>'
        '<a:endParaRPr lang="en-US"/></a:p></c:txPr><c:crossAx val="301002"/><c:crosses val="autoZero"/><c:auto val="1"/>'
        '<c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:noMultiLvlLbl val="1"/></c:catAx>'
        '<c:valAx><c:axId val="301002"/><c:scaling><c:orientation val="minMax"/><c:max val="0.4"/><c:min val="0"/></c:scaling>'
        '<c:delete val="1"/><c:axPos val="b"/><c:numFmt formatCode="0%" sourceLinked="0"/><c:majorTickMark val="none"/>'
        '<c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:crossAx val="301001"/><c:crosses val="autoZero"/>'
        '<c:crossBetween val="between"/></c:valAx><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr></c:plotArea>'
        '<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>'
        '<c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
        '<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>')


def chart3_book() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws["A1"], ws["B1"] = "Lever", "Share of hours saved"
    for i, k in enumerate(LEVER_ORDER):
        ws[f"A{i + 2}"] = LEVER_LABEL[k]
        ws[f"B{i + 2}"] = round(LEV["shapley_share"][k], 4)
        ws[f"B{i + 2}"].number_format = "0%"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


CHART3_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships '
               'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" '
               'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/package" '
               'Target="../embeddings/Microsoft_Excel_Worksheet3.xlsx"/></Relationships>')


def slide4(x: str) -> str:
    w = "slide4"
    for src, text in DISCOVERY:
        off = re.search(r'<a:off x="\d+" y="(\d+)"/>', ac.find(x, w, name=src).group(0))
        y = int(off.group(1)) / ac.EMU + 0.32
        x = clone_text(x, src, f"{src} reveals", text, y=y, hgt=0.30, sz=1100, bold=False, color="5C463A")
    x = ac.set_text(x, w, [ah.STAGED], name="Text 50", sz=1200)
    x = ac.move(x, w, "Text 50", y=4.58, h=0.50)
    m = ac.find(x, w, name="Text 50")
    x = ac.replace_shape(x, m, m.group(0).replace("<a:spcAft><a:spcPts val=\"900\"/></a:spcAft>", ""))
    x = clone_text(x, "Text 50", "lever sentence", CHART_SENTENCE, y=5.14, hgt=0.26, sz=1100, bold=True, color="B4532A")
    frame = (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{next_id(x)}" name="lever chart" '
             'descr="Share of the hours saved by each lever: self-fix, complete information, queue order, routing, approval wait"/>'
             '<p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
             f'<p:xfrm><a:off x="{round(5.40 * ac.EMU)}" y="{round(5.40 * ac.EMU)}"/><a:ext cx="{round(7.25 * ac.EMU)}" '
             f'cy="{round(1.30 * ac.EMU)}"/></p:xfrm><a:graphic><a:graphicData '
             'uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart '
             'xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="rIdLever"/></a:graphicData></a:graphic>'
             "</p:graphicFrame>")
    end = x.rfind("</p:spTree>")
    return x[:end] + frame + x[end:]


def slide5(x: str) -> str:
    w = "slide5"
    for card in ("Automated", "A person decides"):
        x = ac.move(x, w, f"{card} card", y=1.88, h=3.72)
        x = ac.move(x, w, f"{card} circle", y=2.06)
        x = ac.move(x, w, f"{card} icon", y=2.19)
        x = ac.move(x, w, f"{card} list", y=2.72, h=2.80)
    x = ac.move(x, w, "Text 3", y=2.11)
    x = ac.move(x, w, "Text 7", y=2.11)
    x = clone_text(x, "Text 3", "decision rule", RULE, y=1.36, hgt=0.38, sz=1600, bold=True, color="2A1E18", xpos=0.5, wdt=12.35)
    m = ac.find(x, w, name="A person decides list")
    sp = m.group(0)
    for old, new in PERSON:
        p = next(p for p in re.findall(r"<a:p>.*?</a:p>", sp, re.DOTALL) if f"<a:t>{ac.esc(old)}</a:t>" in p)
        sp = sp.replace(p, "".join(p.replace(f"<a:t>{ac.esc(old)}</a:t>", f"<a:t>{ac.esc(t)}</a:t>") for t in new), 1)
    return ac.replace_shape(x, m, sp)


def slide6(x: str) -> str:
    w = "slide6"
    x = ac.set_text(x, w, NOTE6, name="Text 28")
    for col, old in OLD_M1.items():  # apply_review_fixes already copies the workbook cells; only patch if it did not
        if f"<a:t>{ac.esc(KPI_M1[col])}</a:t>" not in x:
            x = ac.once(x, f"<a:t>{ac.esc(old)}</a:t>", f"<a:t>{ac.esc(KPI_M1[col])}</a:t>", w)
    for col in "CDE":  # keep each "h" with its number when the cell wraps
        v = ac.esc(KPI_M1[col])
        x = ac.once(x, f"<a:t>{v}</a:t>", f"<a:t>{v.replace(' h', chr(0xA0) + 'h')}</a:t>", w)
    cell = re.search(r'<a:tc hMerge="1">.*?</a:tc>', x, re.DOTALL)
    if not cell or "−91%" not in cell.group(0):
        sys.exit("slide6: merged M4 cell not found")
    return x.replace(cell.group(0), cell.group(0).replace("<a:t>−91%</a:t>", "<a:t></a:t>"), 1)


def slide7(x: str) -> str:
    m = ac.find(x, "slide7", name="trade-off list")
    sp = m.group(0)
    last = re.findall(r"<a:p>.*?</a:p>", sp, re.DOTALL)[-1]
    new = re.sub(r"<a:t>[^<]*</a:t>", f"<a:t>{ac.esc(TRADE_OFF)}</a:t>", last, count=1)
    return ac.replace_shape(x, m, ac.geom(sp.replace(last, last + new, 1), h=1.10))


def chart2(x: str) -> str:
    i = x.find("Plan C, likely")
    s, e = x.rfind("<c:ser>", 0, i), x.find("</c:ser>", i)
    ser = x[s:e]
    lbl = re.search(r'<c:dLbl><c:idx val="2"/>.*?</c:dLbl>', ser, re.DOTALL)
    if not lbl:
        sys.exit("chart2: 8.8 label not found")
    return x[:s] + ser.replace(lbl.group(0), lbl.group(0).replace('<c:dLblPos val="t"/>', '<c:dLblPos val="b"/>')) + x[e:]


def deck_part(name: str, data: bytes) -> bytes:
    if name == "[Content_Types].xml":
        t = data.decode("utf-8")
        return t.replace("</Types>", '<Override PartName="/ppt/charts/chart3.xml" '
                         'ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/></Types>').encode("utf-8")
    if name == "ppt/slides/_rels/slide4.xml.rels":
        return data.decode("utf-8").replace("</Relationships>", '<Relationship Id="rIdLever" '
                                            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart" '
                                            'Target="/ppt/charts/chart3.xml"/></Relationships>').encode("utf-8")
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    edit = {"ppt/slides/slide4.xml": slide4, "ppt/slides/slide5.xml": slide5, "ppt/slides/slide6.xml": slide6,
            "ppt/slides/slide7.xml": slide7, "ppt/charts/chart2.xml": chart2}.get(name)
    if edit:
        x = edit(x)
    elif name == "ppt/notesSlides/notesSlide6.xml":
        x = ac.notes_edit(x, notes6())
    return zero_touch(x).encode("utf-8")


def zero_touch(x: str) -> str:
    """'zero-touch' -> 'self-fix' everywhere."""
    return x.replace("Zero-touch", "Self-fix").replace("zero-touch", "self-fix")


# ----------------------------------------------------------------------------- report
QA = [
    ("Aren’t self-fixes just lowering the average?",
     (f"Partly, for laptop. A self-fix counts only if the employee confirms it or does not reopen within 72 h, and a reopened one "
     f"counts at its full time. Without self-fixes, tickets handled by people still fall from 22 h to about {h(L['people']['p50'])} h "
     f"(laptop) and from 20 h to about {h(V['people']['p50'])} h (VPN), and we commit to ≤ {G_V} h · ≤ {G_L} h for them too (Appendix A).")),
    ("What does the pilot cost, and when does it pay back?",
     (f"Three people for 12 weeks: {PILOT_PERSON_WEEKS:.0f} person-weeks. Fully switched on, the pilot categories avoid about 530 "
     f"re-triages a week at 10–20 min each, which frees {FTE_LO:.1f}–{FTE_HI:.1f} support analyst FTE (37.5 h weeks), so the "
     f"{PILOT_PERSON_WEEKS:.0f} person-weeks are recovered in about {PAYBACK[0]:.0f}–{PAYBACK[1]:.0f} "
     "weeks. This counts re-triage effort only; employee waiting time and platform costs are left out.")),
    ("Who owns this after the pilot?",
     ("A process owner in the support organisation owns the routing rules, fix content and approvers; resolver team leads own their "
     "categories and the weekly misroute review. The model is retrained weekly but goes live only through the Wednesday retrain and "
     "promotion gate, signed off by the process owner.")),
    ("Isn’t one-click approval a rubber stamp?",
     ("The approver sees the pre-checks and the reason for the request next to the button, and approver, requester and assignee are "
     "always different people. Every decision is logged for audit, and the process owner is alerted when an approver’s approve "
     "rate and decision time look automatic.")),
    ("What if a ticket describes two problems?",
     ("The system asks one question (which to fix first) or splits it into two tickets, each routed on its own. Splits are counted, "
     "so we see whether they become common.")),
]
APPX_A = (f"for tickets handled by people (self-fixes excluded), M1 is {rng(V['people'])} for VPN and {rng(L['people'])} for "
          f"laptop; with no self-fixes at all, the pilot gives {rng(V['no_self'])} and {rng(L['no_self'])}. So laptop’s ≤ 13 h "
          f"depends on self-fixes; the people-handled commitment is ≤ {G_V} h · ≤ {G_L} h (P90 rounded up; holds in "
          f"{V['share_people_meets_guard']:.0%} and {L['share_people_meets_guard']:.0%} of simulations). Formula: (all − z × "
          "self-fix time) ÷ (1 − z), Projection sheet.")


def report(x: str) -> str:
    # section 6 clause, bold lead-in like the other clauses
    anchor = "best realistic is the optimistic case, beaten only 1 time in 10, and never a promise. </w:t></w:r>"
    x = ac.once(x, anchor, anchor + '<w:r><w:rPr><w:b/><w:bCs/></w:rPr><w:t xml:space="preserve">Self-fixes: </w:t></w:r>'
                f'<w:r><w:t xml:space="preserve">{ac.esc(SELF_CLAUSE)}</w:t></w:r>', "report")
    # page budget: the body must end on page 5
    x = ac.once(x, "Two categories cannot remove 44% of all hours, so the pilot proves the mechanism and the rollout order decides "
                "when the target is met; the five rollout options are compared in Appendix A6.",
                "Two categories cannot remove 44% of hours alone, so the rollout decides when (options: Appendix A6).", "report")
    x = ac.once(x, "Plan C works because wave 2 reuses both pilot patterns with the same three people (Appendix A6). ", "", "report")
    for old, new in (("Emails and phone numbers masked before the model; data stays on company servers; access logged",
                      "Personal data masked before the model; kept on company servers; access logged"),
                     ("Size the triage queue in discovery; Assist first; involve team leads and staff representatives from week 1",
                      "Triage queue sized in discovery; Assist first; staff involved from week 1"),
                     ("Misrouting down, resolution time flat", "Misrouting down, time flat"),
                     ("Triage desk overloaded or staff worried", "Triage desk overloaded, staff worried")):
        x = ac.once(x, f">{ac.esc(old)}</w:t>", f">{ac.esc(new)}</w:t>", "report")
    # a page-break paragraph after the last body table makes a blank page when the table ends at the page foot;
    # start Appendix A on a new page with pageBreakBefore instead
    x = ac.once(x, '</w:tbl><w:p><w:r><w:br w:type="page"/></w:r></w:p><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
                '<w:r><w:t xml:space="preserve">Appendix A',
                '</w:tbl><w:p><w:pPr><w:pStyle w:val="Heading1"/><w:pageBreakBefore/></w:pPr>'
                '<w:r><w:t xml:space="preserve">Appendix A', "report")
    # KPI table, M1 row (each "h" kept with its number when the cell wraps)
    for col, old in OLD_M1.items():
        if f">{ac.esc(KPI_M1[col])}</w:t>" not in x:
            x = ac.once(x, f">{ac.esc(old)}</w:t>", f">{ac.esc(KPI_M1[col])}</w:t>", "report")
        v = ac.esc(KPI_M1[col])
        x = ac.once(x, f">{v}</w:t>", f">{v.replace(' h', chr(0xA0) + 'h')}</w:t>", "report")
    # section 7, first exit gate on two lines so the table can start on page 4
    x = ac.once(x, "Go if more than half of the 400 labelled misroutes trace to coarse categories; effort split agreed with team leads",
                "Go if over half of the 400 labelled misroutes trace to coarse categories; effort split agreed", "report")
    # Appendix A4 and the self-fix bullet
    x = ac.once(x, "the same way in both A/B groups.", "the same way in both A/B groups, and only if confirmed or not reopened "
                "within 72 h.", "report")
    s, e, _ = ah.paragraph_at(x, "Misrouting if people do worse: ")
    p = x[s:e]
    new = p.replace("Misrouting if people do worse: ", "Self-fix check: ")
    new = re.sub(r'(<w:t xml:space="preserve">)with people misrouting[^<]*(</w:t>)', rf"\g<1>{ac.esc(APPX_A)}\g<2>", new)
    if new == p or APPX_A[:20] not in new:
        sys.exit("report: self-fix bullet not built")
    x = x[:e] + new + x[e:]
    # Appendix B rows
    i = x.find("What if unresolved tickets rise?")
    t0, t1 = x.rfind("<w:tr>", 0, i), x.find("</w:tr>", i) + len("</w:tr>")
    row = x[t0:t1]
    rows = ""
    for q, a in QA:
        r = row.replace("What if unresolved tickets rise?", ac.esc(q))
        r = re.sub(r'(<w:t xml:space="preserve">)M4 is a stop criterion[^<]*(</w:t>)', rf"\g<1>{ac.esc(a)}\g<2>", r)
        rows += r
    return x[:t1] + rows + x[t1:]


# ----------------------------------------------------------------------------- package
def rewrite(path: Path, edit, extra: dict[str, bytes] | None = None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / path.name
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                zout.writestr(item, edit(item.filename, zin.read(item.filename)))
            for nm, d in (extra or {}).items():
                zout.writestr(nm, d)
        shutil.copyfile(out, path)


def main() -> None:
    with zipfile.ZipFile(ac.DECK) as z:
        if "ppt/charts/chart3.xml" in z.namelist():
            sys.exit("deck already has chart3: re-run the chain from the pre-clarity files")
    rewrite(ac.DECK, deck_part, {"ppt/charts/chart3.xml": chart3_xml().encode("utf-8"),
                                 "ppt/charts/_rels/chart3.xml.rels": CHART3_RELS.encode("utf-8"),
                                 "ppt/embeddings/Microsoft_Excel_Worksheet3.xlsx": chart3_book()})
    rewrite(ac.REPORT, lambda nme, d: zero_touch(report(d.decode("utf-8"))).encode("utf-8") if nme == "word/document.xml" else d)
    print("final fixes applied; notes 6 words", len(notes6().split()))


if __name__ == "__main__":
    main()

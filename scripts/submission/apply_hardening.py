"""Final hardening of the deck and report, applied after apply_clarity.py and apply_review_fixes.py.

Run from the repo root:
    python scripts/submission/apply_clarity.py && python scripts/submission/apply_review_fixes.py \
        && python scripts/submission/apply_hardening.py

Every number comes from analysis/results/{plan_18h,kpi_tiers,levers}.json or the recalculated workbook.
- Simple first: a form-plus-rules baseline; the model is switched on per category only if it beats
  the baseline by 5 points on wrong-team rate in the silent trial. Options table in report section 4.
- Where the hours come from (Shapley split): one line on slide 4, a waterfall on appendix slide A,
  a bullet in report Appendix A.
- M2 sensitivity to the human misroute rate, M3 anchored in today's clear categories, A/B robustness
  (variability, repeat requesters, one queue rule), integrations from week 1, satisfaction basis.
- Plain model-evidence statement; one prototype line instead of the stack and test counts.
- Slide 7 chart: plan C likely with a best-to-worst band and the target; plan D as one line of text.
- "agent" -> "support analyst"; the pilot's analyst is the "data analyst".
"""

from __future__ import annotations

import io
import json
import re
import sys
import zipfile
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_clarity as ac

ROOT = ac.ROOT
PLAN = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())
KPI = json.loads((ROOT / "analysis/results/kpi_tiers.json").read_text())
LEV = json.loads((ROOT / "analysis/results/levers.json").read_text())
WB = openpyxl.load_workbook(ac.BOOK, data_only=True)
MARGIN_PTS = 5  # the model must beat the form-plus-rules baseline by this many points of wrong-team rate

SHARE = LEV["shapley_share"]
HOURS = LEV["shapley_hours"]
BC = LEV["plan_b_to_c"]
SENS = KPI["M2_sensitivity"]
AB = KPI["AB"]
CLEAR = KPI["M3_anchor"]
C11 = PLAN["plans"]["C"]["v1_1"]
D11 = PLAN["plans"]["D"]["v1_1"]


def pct(x: float) -> str:
    return f"{x:.0%}"


def n(x: float) -> str:
    return f"{x:,.0f}"


BREACH_L = SENS["breach_human_rate"]["laptop_performance"]
BREACH_V = SENS["breach_human_rate"]["vpn_access"]
LEVER_LINE = (f"Of the hours saved, routing gives {pct(SHARE['routing'])}; self-fixes ({pct(SHARE['self_fix'])}) and "
              f"complete information ({pct(SHARE['info'])}) give over half.")
STAGED = (f"Start with a clearer form plus keyword rules; the model replaces them per category only if it cuts "
          f"wrong-team tickets by ≥ {MARGIN_PTS} percentage points in the silent trial.")
NEW_CATS = ["Today", "Month 3 · after pilot", "Month 6 · all but Other", "Month 9 · all live"]
OLD_CATS = ["Today", "Month 3 · full switch-on", "Month 6 · wave 2", "Month 9 · wave 3"]
BAND_NAME = "Range in 8 of 10 simulations"
BASE_NAME = "\u200b"  # invisible legend text for the transparent base of the band


def agent_to_support_analyst(text: str) -> str:
    def swap(m: re.Match) -> str:
        w = m.group(0)
        new = "support analysts" if w.lower().endswith("s") else "support analyst"
        return new[0].upper() + new[1:] if w[0].isupper() else new
    text = re.sub(r"\b([Aa])n agent\b", lambda m: ("A" if m.group(1) == "A" else "a") + " agent", text)
    return re.sub(r"\b[Aa]gents?\b", swap, text)


def text_runs(xml: str, tag: str) -> str:
    """Apply the agent swap inside every <a:t> / <w:t> text run only."""
    return re.sub(rf"(<{tag}(?: [^>]*)?>)([^<]*)(</{tag}>)", lambda m: m.group(1) + agent_to_support_analyst(m.group(2)) + m.group(3), xml)


# ----------------------------------------------------------------------------- notes
NOTES = {
    4: ("This slide answers two tasks: how we find out why tickets go wrong, and what the new flow looks like. On the left, weeks "
        "one and two are for discovery, before we change anything. We rebuild every ticket's journey from the assignment history. "
        "We split the time by stage: queue, hand-off, waiting for the employee, waiting for approval and actual work. We compare the "
        "category picked with the team that finally solved it. The data analyst and a team lead label 400 misroutes by cause, "
        "separately, and compare. Then we rank the causes by hours lost and decide go or no-go. On the right is the new flow in six "
        "steps: the employee describes the problem in their own words; the system routes on its own only when it is at least 95% "
        "sure, otherwise it asks one question; a guided fix comes first; the ticket arrives with diagnostics; a person approves "
        "access, and only then is it set up; and every correction teaches the model. The box at the bottom matters most: simple "
        "first. We start with a clearer form and keyword rules built from the teams that actually solved past tickets. The model "
        f"replaces them in a category only if, in the silent trial, it sends at least {MARGIN_PTS} percentage points fewer tickets "
        f"to the wrong team. And routing is not the whole story: it gives about {pct(SHARE['routing'])} of the hours saved. Reading "
        "the text also picks the guided fix and the right fields, which together give more than half."),
    6: ("Now implementation and measures. We have three people for twelve weeks: a pilot lead who owns the process and the go or "
        "no-go, an automation engineer, and a data analyst. The engineer starts the integrations in week one, in parallel with "
        "discovery, and the silent trial in weeks three and four only needs read access. Approval and provisioning write-back is "
        "needed only when we go automatic in week seven. In weeks five and six, the Assist phase, support analysts confirm the "
        "suggestions. Weeks seven to twelve are a fair A/B test, randomised by employee, with one queue rule for both groups. 393 "
        "tickets per group are enough to see a 20% change; even if times vary twice as much as I assume, and allowing for people "
        "who raise several tickets, we still have enough within three weeks per category. Every measure has three levels. Committed is "
        "what I promise: it holds in nine out of ten simulations or under every evidence case. Likely is the middle estimate, and "
        "best realistic is the optimistic case, never a promise. Take wrong-team routing: we commit to 12% and 9%, and we expect "
        "about 6% on real-ticket evidence. That holds while people misroute fewer than about one in five of the hard tickets the "
        "model leaves to them. Repeat contacts are anchored in today's data: password reset and email already run at 6 to 9%. "
        "Satisfaction, half a point above control, is a target, not a forecast, and not a go or no-go gate."),
    7: ("Finally, the path to the company target, the risks and the fallbacks. Two categories cannot reach 10 hours alone, so the "
        "pilot proves the method and the rollout decides when we get there. Wave two, months four to six, reuses both pilot "
        "patterns for every other concrete category: about 2.7 person-weeks and 4 weeks per category, two at a time, so the same "
        "three people finish in 12 of 13 weeks, plus about 14 h from each team lead. The chart shows plan C: the line is the likely "
        "path and the shaded band shows where 8 of 10 simulations land. If wave two follows the pilot, I commit "
        "to under 10 hours by month six. The likely value is 8.8 hours, and 98.6% of simulations land under 10 with my assumed "
        "ranges; by month nine it is 8.1 hours. Even with no misroutes and no waiting, tickets would still take about 4.4 hours, so "
        "that is the floor. Plan D would add Other in wave two and get there sooner, but it depends on more things at once, so I "
        "commit to plan C. Fully switched on, the pilot categories save about 33,800 waiting hours and 530 "
        "hand-offs a week. If the numbers do not move, the weekly time breakdown shows why. The trade-offs are deliberate: we ask instead of guessing, we wait for a fair test, and the approval stays "
        "human. My ask: approve the 12-week pilot, with discovery as the go or no-go gate."),
}


# ----------------------------------------------------------------------------- slide 7 chart
def chart2(xml: str) -> str:
    for group in re.findall(r"<c:lineChart>.*?</c:lineChart>", xml, re.DOTALL):  # pptxgenjs: one group per series
        if "Plan D, best realistic case" in group:
            xml = xml.replace(group, "", 1)
    sers = re.findall(r"<c:ser>.*?</c:ser>", xml, re.DOTALL)
    names = [re.search(r"<c:tx>.*?<c:v>([^<]*)</c:v>", s, re.DOTALL).group(1) for s in sers]
    keep_c, keep_t = sers[names.index("Plan C, likely")], sers[names.index("Target &lt; 10 h")]
    for s in sers:
        if s not in (keep_c, keep_t):
            xml = xml.replace(s, "", 1)
    for old, new in zip(OLD_CATS, NEW_CATS):
        xml = xml.replace(f"<c:v>{old}</c:v>", f"<c:v>{new}</c:v>")
    xml = xml.replace(keep_t, keep_t.replace("Sheet1!$D$1", "Sheet1!$E$1").replace("Sheet1!$D$2:$D$5", "Sheet1!$E$2:$E$5"))
    cat = re.search(r"<c:cat>.*?</c:cat>", keep_c, re.DOTALL).group(0)
    for old, new in zip(OLD_CATS, NEW_CATS):
        cat = cat.replace(f"<c:v>{old}</c:v>", f"<c:v>{new}</c:v>")
    lo = [18.0] + [round(w["p10"], 1) for w in C11]
    hi = [18.0] + [round(w["p90"], 1) for w in C11]
    width = [round(h - b, 1) for h, b in zip(hi, lo)]

    def ser(idx: int, name: str, col: str, vals: list[float], fill: str) -> str:
        pts = "".join(f'<c:pt idx="{i}"><c:v>{v:.1f}</c:v></c:pt>' for i, v in enumerate(vals))
        return (f'<c:ser><c:idx val="{idx}"/><c:order val="{idx}"/><c:tx><c:strRef><c:f>Sheet1!${col}$1</c:f><c:strCache>'
                f'<c:ptCount val="1"/><c:pt idx="0"><c:v>{name}</c:v></c:pt></c:strCache></c:strRef></c:tx>'
                f"<c:spPr>{fill}<a:ln><a:noFill/></a:ln></c:spPr>{cat}<c:val><c:numRef><c:f>Sheet1!${col}$2:${col}$5</c:f>"
                f'<c:numCache><c:formatCode>General</c:formatCode><c:ptCount val="4"/>{pts}</c:numCache></c:numRef></c:val></c:ser>')

    fill = '<a:solidFill><a:srgbClr val="C98B6B"><a:alpha val="60000"/></a:srgbClr></a:solidFill>'
    # stacked areas stack in series order: the transparent base (P10) first, then the band (P90 - P10) on top
    base = ser(4, BASE_NAME, "C", lo, "<a:noFill/>").replace('<c:order val="4"/>', '<c:order val="3"/>')
    band = ser(3, ac.esc(BAND_NAME), "D", width, fill).replace('<c:order val="3"/>', '<c:order val="4"/>')
    area = ('<c:areaChart><c:grouping val="stacked"/><c:varyColors val="0"/>' + base + band
            + '<c:dLbls><c:showLegendKey val="0"/><c:showVal val="0"/><c:showCatName val="0"/><c:showSerName val="0"/>'
            '<c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls><c:axId val="2094734554"/><c:axId val="2094734552"/>'
            "</c:areaChart>")
    cat_ax = re.search(r"<c:catAx>.*?</c:catAx>", xml, re.DOTALL).group(0)
    xml = xml.replace(cat_ax, cat_ax.replace("<c:txPr><a:bodyPr/>", '<c:txPr><a:bodyPr rot="0" vert="horz"/>', 1), 1)
    if xml.count("<c:lineChart>") != 2:
        sys.exit("chart2: expected the plan C and target line groups")
    return xml.replace("<c:lineChart>", area + "<c:lineChart>", 1)


def chart2_book(data: bytes) -> bytes:
    lo = [18.0] + [round(w["p10"], 1) for w in C11]
    hi = [18.0] + [round(w["p90"], 1) for w in C11]
    likely = [18.0] + [round(w["p50"], 1) for w in C11]
    strings = ["Column1", "Plan C, likely", BASE_NAME, BAND_NAME, "Target < 10 h", *NEW_CATS]
    ss = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          f'count="{len(strings)}" uniqueCount="{len(strings)}">' + "".join(f"<si><t>{ac.esc(s)}</t></si>" for s in strings) + "</sst>")
    rows = ['<row r="1" spans="1:5">' + "".join(f'<c r="{c}1" t="s"><v>{i}</v></c>' for i, c in enumerate("ABCDE")) + "</row>"]
    for i in range(4):
        r = i + 2
        rows.append(f'<row r="{r}" spans="1:5"><c r="A{r}" t="s"><v>{5 + i}</v></c><c r="B{r}"><v>{likely[i]:g}</v></c>'
                    f'<c r="C{r}"><v>{lo[i]:g}</v></c><c r="D{r}"><v>{round(hi[i] - lo[i], 1):g}</v></c><c r="E{r}"><v>10</v></c></row>')
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as zi, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            d = zi.read(it.filename)
            if it.filename == "xl/sharedStrings.xml":
                d = ss.encode("utf-8")
            elif it.filename == "xl/worksheets/sheet1.xml":
                d = re.sub(r"<sheetData>.*</sheetData>", "<sheetData>" + "".join(rows) + "</sheetData>", d.decode("utf-8"),
                           flags=re.DOTALL).encode("utf-8")
            elif it.filename == "xl/tables/table1.xml":
                cols = "".join(f'<tableColumn id="{i + 1}" name="{ac.esc(s) or "Base"}"/>' for i, s in enumerate(
                    ["Column1", "Plan C, likely", "Band base", BAND_NAME, "Target < 10 h"]))
                d = re.sub(r'<tableColumns count="\d+">.*</tableColumns>', f'<tableColumns count="5">{cols}</tableColumns>',
                           d.decode("utf-8"), flags=re.DOTALL).encode("utf-8")
            zo.writestr(it, d)
    return buf.getvalue()


# ----------------------------------------------------------------------------- slide 8 waterfall
def waterfall(xml: str) -> str:
    w = "slide8"
    m = ac.find(xml, w, name="formula list")
    sp = m.group(0)
    paras = re.findall(r"<a:p>.*?</a:p>", sp, re.DOTALL)
    drop = False
    keep = []
    for p in paras:
        t = "".join(re.findall(r"<a:t>([^<]*)</a:t>", p))
        if t in ("New resolution per category", "Company mean"):
            drop = True
            continue
        if drop:
            drop = False
            continue
        keep.append(p)
    body = re.search(r"(<a:lstStyle/>)(.*)(</p:txBody>)", sp, re.DOTALL)
    sp = sp[:body.start(2)] + "".join(keep) + sp[body.end(2):]
    xml = ac.replace_shape(xml, m, sp)
    next_id = max(int(i) for i in re.findall(r'<p:cNvPr id="(\d+)"', xml)) + 1
    emu = ac.EMU
    shapes = []

    def box(x, y, cx, cy, fill=None, text=None, sz=900, bold=False, color="2A1E18", align="l"):
        nonlocal next_id
        geo = f'<a:off x="{round(x * emu)}" y="{round(y * emu)}"/><a:ext cx="{round(cx * emu)}" cy="{round(cy * emu)}"/>'
        fill_xml = f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>"
        tx = ""
        if text is not None:
            tx = ('<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"/><a:lstStyle/>'
                  f'<a:p><a:pPr algn="{align}" indent="0" marL="0"><a:buNone/></a:pPr><a:r><a:rPr lang="en-GB" sz="{sz}"'
                  f'{" b=\"1\"" if bold else ""} dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:rPr>'
                  f"<a:t>{ac.esc(text)}</a:t></a:r></a:p></p:txBody>")
        shapes.append(f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id}" name="Waterfall {next_id}"/><p:cNvSpPr{" txBox=\"1\"" if text else ""}/>'
                      f'<p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>{geo}</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
                      f"{fill_xml}<a:ln><a:noFill/></a:ln></p:spPr>{tx}</p:sp>")
        next_id += 1

    total = LEV["pilot_saving_hours_midpoints"]
    x0, x_bar, bar_w, y = 8.10, 9.55, 2.45, 4.62
    box(x0, y, 4.60, 0.26, text="Where the pilot hours come from (likely case)", sz=1100, bold=True, color="B4532A")
    y += 0.34
    names = {"self_fix": "Self-fix", "info": "Complete info", "queue": "Queue order", "routing": "Routing", "approval": "Approval wait"}
    start = 0.0
    for lever in ["self_fix", "info", "queue", "routing", "approval"]:
        h = HOURS[lever]
        box(x0, y, 1.40, 0.22, text=names[lever], sz=900)
        box(x_bar + bar_w * start / total, y + 0.03, max(bar_w * h / total, 0.02), 0.16, fill="D9A184")
        box(x_bar + bar_w + 0.06, y, 0.95, 0.22, text=f"{n(h)} h · {pct(h / total)}", sz=900)
        start += h
        y += 0.26
    box(x0, y, 1.40, 0.22, text="Total saving", sz=900, bold=True)
    box(x_bar, y + 0.03, bar_w, 0.16, fill="5C3A2B")
    box(x_bar + bar_w + 0.06, y, 0.95, 0.22, text=f"{n(total)} h", sz=900, bold=True)
    sptree_end = xml.rfind("</p:spTree>")
    return xml[:sptree_end] + "".join(shapes) + xml[sptree_end:]


# ----------------------------------------------------------------------------- deck
def deck(name: str, data: bytes) -> bytes:
    if name == "ppt/embeddings/Microsoft_Excel_Worksheet2.xlsx":
        return chart2_book(data)
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    w = name
    if name == "ppt/slides/slide4.xml":
        x = ac.set_text(x, w, "The model must earn its place", name="Text 49")
        x = ac.set_text(x, w, [STAGED, LEVER_LINE], name="Text 50")
        for shape_name, t in (("Text 30", "Only if sure"), ("Text 34", "Before any person"),
                              ("Text 38", "Diagnostics attached"), ("Text 42", "Human yes first"),
                              ("Text 46", "Corrections retrain")):
            x = ac.set_text(x, w, t, name=shape_name)
        # shorter flow cards, taller "earn its place" box
        for i in (1, 2, 3):
            x = ac.move(x, w, f"flow card {i}", h=1.20)
        for i, (card, circ, icon, title) in enumerate([("flow card 4", "flow 4 circle", "flow 4 icon", "Text 37"),
                                                      ("flow card 5", "flow 5 circle", "flow 5 icon", "Text 41"),
                                                      ("flow card 6", "flow 6 circle", "flow 6 icon", "Text 45")]):
            x = ac.move(x, w, card, y=2.70, h=1.20)
            desc = {"flow card 4": "Text 38", "flow card 5": "Text 42", "flow card 6": "Text 46"}[card]
            x = ac.move(x, w, desc, y=3.48, h=0.36)
            for shape_name, y in ((circ, 2.88), (icon, None), (title, 2.94)):
                m = ac.find(x, w, name=shape_name)
                off = re.search(r'<a:off x="\d+" y="(\d+)"/>', m.group(0))
                new_y = y if y is not None else int(off.group(1)) / ac.EMU - 0.70
                x = ac.replace_shape(x, m, ac.geom(m.group(0), y=new_y))
        for shape_name, g in (("evidence card", {"y": 4.05, "h": 2.70}), ("evidence frame", {"y": 4.05, "h": 2.70}),
                              ("Text 49", {"y": 4.22}), ("Text 50", {"y": 4.62, "h": 1.95})):
            x = ac.move(x, w, shape_name, **g)
        m = ac.find(x, w, name="Text 50")
        x = ac.replace_shape(x, m, m.group(0).replace('sz="1150"', 'sz="1400"').replace(
            '<a:pPr indent="0" marL="0">', '<a:pPr indent="0" marL="0"><a:spcAft><a:spcPts val="900"/></a:spcAft>'))
    elif name == "ppt/slides/slide6.xml":
        for old, new in (("Find causes; go / no-go", "Find causes; integrations start"), ("Build; Silent trial", "Silent trial, read-only"),
                         ("Assist: staff confirm", "Assist: analysts confirm"), ("Auto for half of employees", "Auto for half; access set-up on"),
                         ("Owns process and go / no-go", "Process, go / no-go"), ("Analyst / QA", "Data analyst / QA"),
                         ("large drop expected (model; measured week 1)", "large drop expected (model; baseline measured in week 1)")):
            x = ac.once(x, f"<a:t>{old}</a:t>", f"<a:t>{ac.esc(new)}</a:t>", w)
        x = ac.set_text(x, w, "Committed: M1, M5 hold in 9 of 10 simulations; M2 above all evidence; M4 stop rule; M6 target. Scale if "
                              "M1–M2 meet it; stop if misrouting not halved (16% · 12%). One queue rule for both groups.",
                        name="Text 28")
    elif name == "ppt/slides/slide7.xml":
        x = ac.set_text(x, w, ("Plan C: every type but Other live by month 6 (wave 2 = months 4–6); likely 8.8 h, then 8.1 h. Plan D "
                               "(also Other) could reach 8.1 h sooner, with more risk. Floor 4.4 h: no misroutes or waiting.").replace(" h", " h"),
                        name="Text 3")
        x = ac.once(x, "<a:t>Analyst-corrected set of 2,000; test on clean labels only</a:t>",
                    "<a:t>Data analyst corrects 2,000 tickets; test on clean labels only</a:t>", w)
    elif name == "ppt/charts/chart2.xml":
        x = chart2(x)
    elif name == "ppt/slides/slide8.xml":
        x = waterfall(x)
    elif name == "ppt/slides/slide9.xml":
        x = ac.set_text(x, w, ("Synthetic results (36,000 tickets built to match the case) show the method works on case-shaped data. On 47,837 public real "
                               "tickets with other labels it routed 69.1% on its own and 96.3% of those were right. The decisive "
                               "test is week 2 on the company’s own history: nothing routes on its own unless precision reaches 95% "
                               f"there and the model beats the form-plus-rules baseline by {MARGIN_PTS} percentage points. A working prototype of "
                               "the flow exists (zerohop-zeta.vercel.app) to show the plan is buildable."), name="Text 13")
    else:
        m = re.fullmatch(r"ppt/notesSlides/notesSlide(\d+)\.xml", name)
        if m and int(m.group(1)) in NOTES:
            x = ac.notes_edit(x, NOTES[int(m.group(1))])
        elif m:
            x = x.replace("an analyst.", "a data analyst.").replace("The analyst and a team lead", "The data analyst and a team lead")
    x = panel2_deck(name, x)
    x = text_runs(x, "a:t")
    return x.encode("utf-8")


PANEL2_DECK = {
    "ppt/slides/slide2.xml": [("30% of misroutes are filed as ‘Other’.", "30% of misroutes start in ‘Other / unclear’."),
                              ("Reaching 10 h means cutting 44% of ticket hours.", "Reaching 10 h means cutting 44% of hours (at 18 h).")],
    "ppt/slides/slide3.xml": [("of 20,000 random weightings put this pair on top.", "of 20,000 random weightings rank this pair first."),
                              ("Quarter of tickets, third of hours", "25% of tickets, 31% of hours"),
                              ("Both rollout patterns", "Both patterns to reuse")],
    "ppt/slides/slide5.xml": [("Routing when ≥ 95% sure", "Routing when ≥ 95% sure, ≥ 3 key words"),
                              ("Auto-close at 72 h, one-click reopen", "Auto-close 72 h after a fix, one-click reopen"),
                              ("Meaning of unclear tickets (employee)", "Unclear tickets (service desk)")],
    "ppt/slides/slide7.xml": [("Committed: under 10 h by month 6", "Committed: under 10 h by month 6, if wave 2 follows")],
    "ppt/slides/slide8.xml": [("Floor (no routing change can beat it)", "Floor (no misroutes, no waiting)"),
                              ("Zero-touch share: VPN · Laptop", "Self-fix share: VPN · Laptop")],
    "ppt/slides/slide9.xml": [("1.6–2.8% of those wrong (today 32% of all)", "1.6–2.8% of those wrong")],
}


def panel2_deck(name: str, x: str) -> str:
    for old, new in PANEL2_DECK.get(name, []):
        x = ac.once(x, f"<a:t>{ac.esc(old)}</a:t>", f"<a:t>{ac.esc(new)}</a:t>", name)
    return x


# ----------------------------------------------------------------------------- report
def options_table(x: str) -> str:
    i = x.find("Measure (VPN · Laptop, treatment arm)")
    t0, t1 = x.rfind("<w:tbl>", 0, i), x.find("</w:tbl>", i) + len("</w:tbl>")
    tbl = x[t0:t1]
    rows = re.findall(r"<w:tr>.*?</w:tr>", tbl, re.DOTALL)
    head_tc = re.findall(r"<w:tc>.*?</w:tc>", rows[0], re.DOTALL)[0]
    first_tc, body_tc = re.findall(r"<w:tc>.*?</w:tc>", rows[1], re.DOTALL)[:2]
    head_tr = re.search(r"<w:tr><w:trPr>.*?</w:trPr>", rows[0], re.DOTALL).group(0)
    body_tr = re.search(r"<w:tr><w:trPr>.*?</w:trPr>", rows[1], re.DOTALL).group(0)
    widths = [1750, 1650, 3350, 1150, 1846]

    def cell(tpl: str, text: str, wd: int) -> str:
        c = re.sub(r'<w:tcW w:type="dxa" w:w="\d+"/>', f'<w:tcW w:type="dxa" w:w="{wd}"/>', tpl, count=1)
        c = re.sub(r"<w:gridSpan [^>]*/>", "", c)
        return re.sub(r'(<w:t xml:space="preserve">)[^<]*(</w:t>)', rf"\g<1>{ac.esc(text)}\g<2>", c, count=1)

    data = [
        ("Redesigned category form", "Low: pilot lead, days", "Fixes some confusion; employees still need to know who owns what",
         "High", "Baseline in the pilot"),
        ("Keyword rules from resolving teams", "Low: data analyst, 1–2 weeks", "Catches clear phrases; fails on shared words and typos",
         "High", "Baseline; hard overrides"),
        ("Simple calibrated text model", "Medium: engineer, weeks 1–4", "84.6% routed alone, 1.6–2.8% wrong (synthetic); 96% right on public tickets",
         "High", f"On per category if ≥ {MARGIN_PTS} pct points better"),
        ("Large language model", "High: GPU or outside service", "Not needed for short tickets with 11 known types; adds cost, opacity",
         "Low", "Not for the pilot; revisit if needed"),
    ]
    grid = "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{wd}"/>' for wd in widths) + "</w:tblGrid>"
    new = re.sub(r"<w:tblGrid>.*?</w:tblGrid>", grid, tbl[: tbl.find("<w:tr>")], flags=re.DOTALL)
    new += head_tr + "".join(cell(head_tc, h, wd) for h, wd in zip(
        ["Option considered", "Cost", "Expected effect", "Explainable", "Decision"], widths)) + "</w:tr>"
    for row in data:
        new += body_tr + cell(first_tc, row[0], widths[0]) + "".join(cell(body_tc, t, wd) for t, wd in zip(row[1:], widths[1:])) + "</w:tr>"
    return new + "</w:tbl>"


def para(runs: list[tuple[str, bool]], ppr: str) -> str:
    return "<w:p>" + ppr + "".join(
        f'<w:r>{"<w:rPr><w:b/><w:bCs/></w:rPr>" if b else ""}<w:t xml:space="preserve">{ac.esc(t)}</w:t></w:r>' for t, b in runs) + "</w:p>"


def paragraph_at(x: str, anchor: str) -> tuple[int, int, str]:
    i = x.find(anchor)
    if i < 0 or x.count(anchor) != 1:
        sys.exit(f"report: anchor {anchor[:60]!r} not unique")
    s = x.rfind("<w:p>", 0, i)
    e = x.find("</w:p>", i) + len("</w:p>")
    return s, e, re.match(r"<w:p>(<w:pPr>.*?</w:pPr>)?", x[s:e], re.DOTALL).group(1) or ""


def report(data: bytes) -> bytes:
    x = data.decode("utf-8")
    ab = AB["cv"]
    edits = [
        # section 3 and 7: the pilot's own analyst is the data analyst
        ("The analyst and a resolver-team lead label separately;", "The data analyst and a resolver-team lead label separately;"),
        ((" Routing on the text is the enabler rather than the whole gain: most hours saved come from self-fixes, complete tickets "
         "and shorter approval and queue waits, which all need the ticket to reach the right place first."), ""),
        ("Discovery, baseline, 400 labelled misroutes", "Discovery, baseline, 400 labelled misroutes; engineer starts read-only integrations"),
        ("Build; run silently on live tickets (model suggests, nobody sees)",
         "Silent trial on live tickets, read access only: model and form-plus-rules baseline suggest, nobody sees"),
        ("At least 95% routed correctly on real history",
         f"≥ 95% precision on company history and ≥ {MARGIN_PTS} points fewer wrong-team tickets than the baseline"),
        ("Auto for confident tickets, A/B 50/50 by employee",
         "Auto for confident tickets, A/B 50/50 by employee, one queue rule for both; approval and provisioning write-back on"),
        (("automation / ML engineer (routing, directory, endpoint and provisioning integrations, weekly retraining), analyst / QA "
         "(data, labelling, KPI definitions, A/B analysis). "),
         ("automation engineer (routing, integrations from week 1, weekly retraining), data analyst / QA (data, labelling, "
         "measures, A/B analysis). ")),
        ("Analyst-corrected set of 2,000 tickets; evaluate on clean labels only",
         "The data analyst corrects 2,000 tickets; evaluate on clean labels only"),
        # section 6: M3 anchored in today's data, M2 sensitivity in plain words
        ("Baselines and the reason for each target: Appendix A4.",
         (f"Repeat contacts: password reset and email already run at {CLEAR['low'] * 100:.0f}–{pct(CLEAR['high'])}, so ≤ 10% is within "
         f"what the desk achieves today. Misrouting stays within commitment unless people misroute more than about 1 in 5 of the "
         f"hard tickets the model leaves to them (Laptop, {pct(BREACH_L)}; VPN at {pct(BREACH_V)}). Baselines and target reasons: "
         "Appendix A4.")),
        # section 8: B -> C explained; keep the body inside 5 pages
        ((" Month 3 means both pilot categories at full switch-on (after the week-12 decision); during the A/B only half of "
         "employees have it."), ""),
        ("Plan C works because wave 2",
         (f"Plan B → C adds only Email yet saves about {n(round(BC['total_hours'], -2))} h a week: "
         f"{n(round(BC['own_tickets_hours'], -2))} h on Email’s own tickets ({BC['email_today_h']:.0f} → {BC['email_new_h']:.1f} h) "
         f"and {n(round(BC['hidden_tickets_hours'], -2))} h on about {round(BC['hidden_email_tickets'], -1):.0f} email tickets a "
         f"week now hidden in “Other” at {BC['other_today_h']:.0f} h (Rollout sheet). Plan C works because wave 2")),
        # appendix
        (" (852 formulas, 0 errors)", ""),
        ("Repeats follow misrouting along the eight-category line (repeat = 2.6% + 0.53 × misroute, r = 0.93);",
         (f"The target is anchored in today’s clear categories (password reset {pct(CLEAR['low'])}, email {pct(CLEAR['high'])}); "
         "as a supporting check only, repeats also follow misrouting across the eight categories (repeat = 2.6% + 0.53 × misroute, "
         "r = 0.93);")),
        ("time to the first agent action that is not a reassignment, and tickets closed with no agent touch",
         "time to the first support analyst action that is not a reassignment, and tickets closed with no support analyst touch"),
        (("one-question survey at closure, weeks 1–4. +0.5 is about five times the minimum detectable effect (0.09 with 1,800 "
         "responses per arm); there is no honest model, so no expected value."),
         ("one-question survey at closure, weeks 1–4. +0.5 is about the smallest change employees notice on a 5-point scale; it is "
         "measured against control, it is a secondary measure and not a go/no-go gate, and it is not modelled (detectable from "
         "0.09 with 1,800 responses per arm).")),
        (("Java 21 / Spring Boot routing and workflow service, Python model service, React UI, PostgreSQL, event outbox; automatic "
         "fallback to today’s routing; 416 automated tests, all passing; Docker, Helm, Jenkins and GitHub Actions. Demo at "
         "zerohop-zeta.vercel.app (simulated data; first load about 20 s)."),
         "a working prototype of the flow exists (zerohop-zeta.vercel.app, simulated data) to show the plan is buildable."),
        ("large drop expected (model; measured week 1)", "large drop expected (model; baseline measured in week 1)"),
        # page budget: detail that has a home in the appendix leaves the body
        (("Two categories cannot remove 44% of all hours, so the pilot proves the mechanism and the rollout order decides when the "
         "target is met. Company average including the 0.95 h gap (likely value and chance of &lt; 10 h):"),
         ("Two categories cannot remove 44% of all hours, so the pilot proves the mechanism and the rollout order decides when the "
         "target is met; the five rollout options are compared in Appendix A6.")),
        (("Plan C works because wave 2 reuses the two pilot patterns (approval automation for Software and Finance access, guided "
         "fixes for the rest): about 2.7 person-weeks and 4 calendar weeks per new category, 2 at a time, so the same 3 people "
         "onboard all 5 in 12 of 13 weeks at 52% of the capacity left after one person runs the live categories, plus about 14 h "
         "per resolver team lead (Rollout sheet). Like the pilot, it uses quickest-first queue order (mean wait −23% in simulation "
         "at 85% utilisation) and approve-from-notification."),
         "Plan C works because wave 2 reuses both pilot patterns with the same three people (Appendix A6)."),
        (("= auto-routed share × wrong rate + human-handled share × human misroute rate = 69.1% × 3.7% + 30.9% × 11.5% (range "
         "8–15%) = 6.1% on real tickets (3.1% on synthetic);"), ("= 6.1% on real-ticket evidence (3.1% on synthetic; formula in "
         "Appendix A2);")),
        ("real data 69.1% auto at 96.3% precision gives 6.1%;", "real data: 69.1% × 3.7% + 30.9% × 11.5% = 6.1%;"),
        (("Plan D (Other / unclear in wave 2) reaches 8.1 h three months sooner, but needs all five wave-2 request types and a "
         "triage-desk change in one wave, so plan C stays the commitment and D is upside (details: Appendix A)."),
         "Plan D (Other in wave 2) is faster but depends on more at once, so plan C stays the commitment (Appendix A)."),
        (("we expect “VPN access” to mix new access, connection faults and MFA, and “Laptop performance” to mix slowness, hardware "
         "faults and full disks, each likely owned by different teams (discovery confirms this). Routing a whole category to one "
         "team misroutes the other request types by design."),
         ("each mixes request types that likely belong to different teams (VPN: new access, faults, MFA; laptop: slowness, "
         "hardware, full disks); discovery confirms this.")),
    ]
    for old, new in edits:
        x = ac.once(x, old, new, "report")

    s, e, _ = paragraph_at(x, "How we treat the 18 h. ")  # the fact table and Appendix A2 carry the 18 h reconciliation
    x = x[:s] + x[e:]
    x = ac.once(x, "asking one question on the 15–31% of tickets the model is unsure about instead of risking 10 h misroutes; half "
                "of employees wait six weeks for causal proof; human approval kept, so we cut the waiting, not the decision.",
                "one question when unsure instead of a 10 h misroute; a six-week A/B for causal proof; human approval kept.", "report")
    # move the rollout table to a new Appendix A6 with the wave-2 staffing detail; drop the key-assumptions paragraph
    i = x.find("Rollout plan")
    t0, t1 = x.rfind("<w:tbl>", 0, i), x.find("</w:tbl>", i) + len("</w:tbl>")
    rollout_tbl = x[t0:t1]
    x = x[:t0] + x[t1:]
    s, e, _ = paragraph_at(x, "Key assumptions (all ranges")
    x = x[:s] + x[e:]
    h2 = re.search(r'<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr>', x).group(0)
    staffing = ("Wave 2 reuses the two pilot patterns (approval automation for Software and Finance access, guided fixes for the "
                "rest): about 2.7 person-weeks and 4 calendar weeks per new category, 2 at a time, so the same 3 people onboard all "
                "5 in 12 of 13 weeks at 52% of the capacity left after one person runs the live categories, plus about 14 h per "
                "resolver team lead (Rollout sheet). Like the pilot, it uses quickest-first queue order (mean wait −23% in "
                "simulation at 85% utilisation) and approve-from-notification. Company average including the 0.95 h gap, likely "
                "value and chance of < 10 h:")
    sp, ep, body_ppr = paragraph_at(x, "Prototype: </w:t>")
    a6 = (f'{h2}<w:r><w:t xml:space="preserve">A6 · Rollout options and wave-2 staffing</w:t></w:r></w:p>'
          + para([(staffing, False)], "") + rollout_tbl)
    j = x.find("Appendix B · Defending")
    x = x[:x.rfind("<w:p>", 0, j)] + a6 + x[x.rfind("<w:p>", 0, j):]
    del sp, ep, body_ppr

    # section 4: options table + staged rule, evidence and the lever split replace the long paragraph
    s, e, ppr = paragraph_at(x, "Why a simple, explainable model, not keyword rules or an LLM. ")
    after = para([("Simple first. ", True),
                  ((f"The form-plus-rules baseline runs first; per category, the model is switched on only if the silent trial "
                   f"(weeks 3–4) shows at least {MARGIN_PTS} percentage points fewer wrong-team tickets. "), False),
                  ("Evidence so far: ", True),
                  (("synthetic results show the method works on case-shaped data; 47,837 public tickets show the precision guard holds (96% right when "
                   "routed alone); week 2 on company history decides: nothing routes alone below 95% precision. "), False),
                  ("Where the hours come from: ", True),
                  ((f"of the hours saved, routing gives {pct(SHARE['routing'])}; the self-fixes ({pct(SHARE['self_fix'])}) and "
                   f"complete information ({pct(SHARE['info'])}) that reading the text makes possible save more than half; queue "
                   f"order ({pct(SHARE['queue'])}) and approval waiting ({pct(SHARE['approval'])}) the rest; those two need no model (Appendix A)."), False)], ppr)
    if "<w:spacing " in after[:400]:
        after = re.sub(r'<w:spacing ([^>]*?)w:before="\d+"', r'<w:spacing \1w:before="140"', after, count=1) \
            if 'w:before="' in after[:400] else after.replace("<w:spacing ", '<w:spacing w:before="140" ', 1)
    else:
        after = after.replace("<w:pPr>", '<w:pPr><w:spacing w:before="140"/>', 1) if "<w:pPr>" in after[:20] else \
            after.replace("<w:p>", '<w:p><w:pPr><w:spacing w:before="140"/></w:pPr>', 1)
    x = x[:s] + options_table(x) + after + x[e:]

    # appendix A2: lever split, M2 sensitivity, A/B robustness, after the A/B size bullet
    s, e, ppr = paragraph_at(x, "A/B size: </w:t>")
    sens = SENS["human_rates"]
    bullets = [
        ("Where the pilot hours come from: ",
         (f"Shapley split over all 120 lever orders, likely case: self-fix {n(HOURS['self_fix'])} h ({pct(SHARE['self_fix'])}), "
         f"complete information {n(HOURS['info'])} h ({pct(SHARE['info'])}), queue order {n(HOURS['queue'])} h "
         f"({pct(SHARE['queue'])}), routing {n(HOURS['routing'])} h ({pct(SHARE['routing'])}), approval waiting "
         f"{n(HOURS['approval'])} h ({pct(SHARE['approval'])}); total {n(LEV['pilot_saving_hours_midpoints'])} h a week. With every "
         "lever off the model returns today’s times, so the parts add up exactly.")),
        ("Misrouting if people do worse: ",
         (f"with people misrouting 8%, 15%, 25% or 35% of the ~{pct(SENS['share_not_auto'])} of tickets the model leaves to them, "
         f"pilot misrouting is {sens['8%']:.1%}, {sens['15%']:.1%}, {sens['25%']:.1%} or {sens['35%']:.1%}. Laptop’s 9% is breached "
         f"above {pct(BREACH_L)} and VPN’s 12% above {pct(BREACH_V)}; Assist and higher thresholds are the response.")),
        ("A/B robustness: ",
         (f"for a 20% change, {ab['1.0']['n_per_arm']:,} / {ab['1.5']['n_per_arm']:,} / {ab['2.0']['n_per_arm']:,} tickets per arm at "
         f"variability (CV) 1.0 / 1.5 / 2.0; allowing up to {AB['tickets_per_employee']} tickets per employee with similarity "
         f"{AB['icc_range'][0]}–{AB['icc_range'][1]} (design effect up to {AB['design_effect_range'][1]:.1f}), the worst case needs "
         f"{ab['2.0']['n_with_design_effect']:,} per arm, {ab['2.0']['weeks']['laptop_performance']:.1f} weeks for Laptop at half "
         "its volume. Both arms share one queue rule, so the A/B measures intake, routing, fixes and approvals; results can also "
         "be analysed per employee.")),
    ]
    x = x[:e] + "".join(para([(a, True), (b, False)], ppr) for a, b in bullets) + x[e:]
    for old, new in PANEL2_REPORT:
        x = ac.once(x, old, new, "report")
    # layout: let the section 7 table start on page 4 (rows still never split), drop the empty paragraph left by the moved table
    i = x.find("Discovery, baseline, 400 labelled misroutes")
    t0, t1 = x.rfind("<w:tbl>", 0, i), x.find("</w:tbl>", i)
    head_end = x.find("</w:tr>", t0) + len("</w:tr>")
    x = x[:head_end] + x[head_end:t1].replace("<w:keepNext/>", "") + x[t1:]
    _, e0, _ = paragraph_at(x, "the five rollout options are compared in Appendix A6.")
    nxt = re.match(r"\s*(<w:p>(?:(?!</w:p>).)*</w:p>)", x[e0:], re.DOTALL)
    if nxt and "<w:t" not in nxt.group(1):
        x = x[:e0] + x[e0 + nxt.end():]
    x = text_runs(x, "w:t")
    return x.encode("utf-8")


PANEL2_REPORT = [
    ("against a floor of 4.4 h that no routing change can beat.", "against a modelled floor of 4.4 h (no misroutes, no waiting)."),
    ("Feasibility is the only judgement input; we wrote it down and tested it by ±0.15.",
     ("Feasibility is the only judgement input; we wrote it down and tested it by ±0.15. It decides the result: without it, Other "
     "would rank first. ‘Hours over 10 h’ gives Email and Password reset no weight, which is why they come in wave 2.")),
    ("committed is what we promise, set so it holds in at least 9 out of 10 simulations or under every evidence case;",
     ("committed is what we promise: M1 and M5 hold in at least 9 of 10 simulations; M2 sits above every evidence case (it equals "
     "the planning model’s middle value); M4 is a stop rule and M6 a target;")),
    ("under one week per category (method: Appendix A).", "under a week per category, and under three in the worst case (Appendix A)."),
    ("Best realistic (plan D, optimistic case): 7.4 h.", "Best realistic (optimistic case): 7.4 h."),
    ("about 33,800 waiting hours", "about 33,800 hours of employee waiting (not staff time)"),
    # page budget: redundant with the fallback table, the guardrail cards and the appendix
    ('<w:t xml:space="preserve">Fallback: </w:t>', '<w:t xml:space="preserve"></w:t>'),
    (("if the model service is down, routing returns to today’s process; a working prototype exists (Appendix C). After week 12 "
     "the same three people run wave 2 (section 8)."), "After week 12 the same three people run wave 2 (section 8)."),
    (("separation of duties enforced in code (approver ≠ requester ≠ assignee; access is never set up without an approved record); "
     "each category moves from today’s routing through Silent (model suggests, nobody sees), Assist (staff confirm) and Auto, and "
     "drops back automatically if live precision falls below 95%; one kill switch returns every category to today’s routing."),
     ("approver ≠ requester ≠ assignee, enforced in code, and no access without an approved record; each category moves Silent "
     "(model suggests, nobody sees) → Assist (staff confirm) → Auto and drops back if live precision falls below 95%; one kill "
     "switch restores today’s routing.")),
    ((" Routing passes (an agent can re-route; re-routes are counted). Granting access fails (privileged), so a person "
     "decides and the system makes that decision take seconds."), (" Routing passes (it can be undone and is counted); granting "
     "access fails, so a person decides and the system makes that take seconds.")),
    (("Nothing is built until we know where the hours go. Two weeks, using only data the case says exists (historical "
     "descriptions, assignment history, final resolving team):"), "Two weeks, using only data the case says exists:"),
    (("6,200 h on Email’s own tickets (10 → 5.2 h) and 3,300 h on about 160 email tickets a week now hidden in “Other” at 26 h "
     "(Rollout sheet)."), "6,200 h on Email’s own tickets and 3,300 h on about 160 email tickets now hidden in “Other” (Rollout sheet)."),
    ("Zero-touch share (z): VPN · Laptop", "Self-fix share (z): VPN · Laptop"),
    ("committed sits beyond the Monte Carlo P90.", ("committed sits beyond the Monte Carlo P90. Self-fixed requests count as tickets "
     "resolved in 0.3–1.0 h, the same way in both A/B groups.")),
]


def main() -> None:
    ac.rewrite(ac.DECK, deck)
    ac.rewrite(ac.REPORT, lambda nme, d: report(d) if nme == "word/document.xml" else d)
    words = {k: len(v.split()) for k, v in NOTES.items()}
    print("hardening applied; rewritten notes words", words)


if __name__ == "__main__":
    main()

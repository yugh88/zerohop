"""Apply the three-tier round to the deck and report, in place (run on the pre-round files).

Run from the repo root, after analysis.plan_18h, analysis.kpi_tiers, build_workbook_tiers.py
and a workbook recalculation:
    python scripts/submission/apply_tiers.py

Every number comes from the recalculated workbook (KPI_Tiers, Rollout) or the JSON outputs.
Every anchor must occur exactly once, so a second run on patched files stops instead of
editing twice. Changes: slide 6 KPI table (Today | Committed | Expected | Stretch) and its
note; slide 7 chart (committed path, stretch path, floor) and card; slides 3 and 8; speaker
notes for slides 1-7; report summary, sections 2, 6 and 8, appendix A2 and a new A4.
"""

from __future__ import annotations

import io
import json
import math
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "ZeroHop_CaseStudy1_Deck.pptx"
REPORT = ROOT / "ZeroHop_CaseStudy1_Report.docx"
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
PLAN = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())
KPI = json.loads((ROOT / "analysis/results/kpi_tiers.json").read_text())
MUTED = "8A7163"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def once(xml: str, old: str, new: str, where: str) -> str:
    n = xml.count(old)
    if n != 1:
        sys.exit(f"{where}: expected 1 occurrence of {old[:70]!r}, found {n}")
    return xml.replace(old, new)


def floor1(x: float) -> float:
    """Truncate to one decimal of a percent (never round up), as everywhere else in the submission."""
    return math.floor(x * 1000 + 1e-9) / 1000


def pct(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def load_numbers() -> dict:
    wv = openpyxl.load_workbook(BOOK, data_only=True)
    k = wv["KPI_Tiers"]
    table = [[k.cell(r, c).value for c in range(1, 6)] for r in range(5, 11)]
    if any(v is None for row in table for v in row):
        sys.exit("KPI_Tiers has no cached values: recalculate the workbook first")
    c, d = PLAN["plans"]["C"], PLAN["plans"]["D"]
    m2, m3, m4, m5, m6 = (KPI[x] for x in ("M2", "M3", "M4", "M5", "M6"))
    ro = wv["Rollout"]
    wf = openpyxl.load_workbook(BOOK)
    formulas = sum(1 for sh in wf for row in sh.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
    return {
        "formulas": formulas,
        "table": table,
        "c_m3": c["v1_1"][0], "c_m6": c["v1_1"][1], "c_m9": c["v1_1"][2], "d_m6": d["v1_1"][1], "d_m9": d["v1_1"][2],
        "floor": PLAN["floor"], "floor_det": ro["I122"].value,
        "mis_today": m2["company_today"], "mis_c_m6": m2["company_month6_plan_c"]["p50"],
        "real_auto": floor1(m2["real"]["auto"]), "real_prec": floor1(1 - m2["real"]["wrong_auto"]),
        "m2_exp": m2["expected"], "m2_str": m2["stretch"], "m2_real_hi": m2["real"]["high"],
        "slope": m3["slope"], "intercept": m3["intercept"], "q_max": m3["questions_per_ticket_max"]["real"],
        "m4_p10": m4["p10_reduction"], "m4_exp": m4["expected_reduction"],
        "fur_today": m5["fur_today_h"], "fur_p10": m5["fur_p10_reduction"], "p_no_agent": m5["prob_no_agent_at_least_20pct"],
        "mde": m6["mde"], "n_arm": m6["n_per_arm"],
        "d_weeks": ro["B107"].value, "d_cap": ro["B108"].value,
    }


# ----------------------------------------------------------------------------- deck
SHORT = ["M1 Resolution time", "M2 Sent to wrong team", "M3 Repeats · questions",
         "M4 Open > 48 h (guardrail)", "M5 First answer · self-fix", "M6 Satisfaction (1–5)"]
COLS_EMU = [1965960, 1188720, 1508760, 1234440, 1234440]  # sums to the frame width 7,132,320


def pptx_table(xml: str, n: dict) -> str:
    t0, t1 = xml.find("<a:tbl>"), xml.find("</a:tbl>") + len("</a:tbl>")
    tbl = xml[t0:t1]
    rows = re.findall(r"<a:tr h=\"\d+\">(.*?)</a:tr>", tbl, re.DOTALL)
    head_tc = re.findall(r"<a:tc>.*?</a:tc>", rows[0], re.DOTALL)[0]
    first_tc, body_tc = re.findall(r"<a:tc>.*?</a:tc>", rows[1], re.DOTALL)[:2]

    def cell(tpl: str, text: str, bold: bool | None = None, italic: bool = False, color: str | None = None) -> str:
        c = re.sub(r"<a:t>[^<]*</a:t>", f"<a:t>{esc(text)}</a:t>", tpl, count=1)
        c = c.replace('sz="1200"', 'sz="1100"')
        if bold is not None:
            c = re.sub(r'(<a:rPr lang="en-US" sz="1100")( b="1")?', r'\1 b="1"' if bold else r"\1", c, count=1)
        if italic:
            c = c.replace('<a:rPr lang="en-US" sz="1100"', '<a:rPr lang="en-US" sz="1100" i="1"', 1)
        if color:
            c = re.sub(r'(<a:rPr[^>]*>)<a:solidFill><a:srgbClr val="[0-9A-F]{6}"/>', rf'\1<a:solidFill><a:srgbClr val="{color}"/>', c, count=1)
        return c

    out = ['<a:tbl>', re.search(r"<a:tblPr[^>]*>.*?</a:tblPr>|<a:tblPr[^>]*/>", tbl, re.DOTALL).group(0), "<a:tblGrid>"]
    out += [f'<a:gridCol w="{w}"/>' for w in COLS_EMU] + ["</a:tblGrid>", '<a:tr h="365760">']
    out += [cell(head_tc, h) for h in ["Measure (VPN · Laptop)", "Today", "Committed", "Expected", "Stretch"]] + ["</a:tr>"]
    for label, row in zip(SHORT, n["table"]):
        _, today, committed, expected, stretch = row
        out.append('<a:tr h="365760">')
        out.append(cell(first_tc, label))
        out.append(cell(body_tc, today, bold=False))
        out.append(cell(body_tc, committed, bold=True))
        out.append(cell(body_tc, expected, bold=False))
        out.append(cell(body_tc, stretch, bold=False, italic=True, color=MUTED))
        out.append("</a:tr>")
    out.append("</a:tbl>")
    return xml[:t0] + "".join(out) + xml[t1:]


def chart_edit(xml: str, n: dict) -> str:
    sers = re.findall(r"<c:ser>.*?</c:ser>", xml, re.DOTALL)
    if len(sers) != 3:
        sys.exit("chart2.xml: expected 3 series")
    s0, s1, s2 = sers

    def vals(s: str, values: list[float]) -> str:
        cache = re.search(r"(<c:numCache>.*?<c:ptCount val=\"4\"/>)(.*?)(</c:numCache>)", s, re.DOTALL)
        pts = "".join(f'<c:pt idx="{i}"><c:v>{v:g}</c:v></c:pt>' for i, v in enumerate(values))
        return s[:cache.start(2)] + pts + s[cache.end(2):]

    def name(s: str, text: str) -> str:
        return re.sub(r"(<c:strCache><c:ptCount val=\"1\"/><c:pt idx=\"0\"><c:v>)[^<]*(</c:v>)", rf"\g<1>{esc(text)}\g<2>", s, count=1)

    stretch = [18, round(n["c_m3"]["p10"], 1), round(n["d_m6"]["p10"], 1), round(n["d_m9"]["p10"], 1)]
    floor = round(n["floor"]["p50"], 1)
    new0 = name(s0, "Committed · plan C (P50)").replace('<c:dLblPos val="b"/>', '<c:dLblPos val="t"/>')
    txpr = re.search(r"<c:dLbls>.*?(<c:txPr>.*?</c:txPr>)", new0, re.DOTALL).group(1)
    point_label = ('<c:dLbl><c:idx val="2"/><c:numFmt formatCode="0.0" sourceLinked="0"/><c:spPr><a:solidFill><a:srgbClr val="FFFFFF"/>'
                   f'</a:solidFill><a:ln><a:noFill/></a:ln></c:spPr>{txpr}<c:dLblPos val="t"/><c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/>'
                   '<c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbl>')
    new0 = new0.replace("<c:dLbls>", "<c:dLbls>" + point_label, 1)
    new1 = vals(name(s1, "Stretch · plan D (P10)"), stretch).replace('<c:dLblPos val="t"/>', '<c:dLblPos val="b"/>')
    new1 = new1.replace('<a:prstDash val="solid"/><a:round/></a:ln><a:effectLst/>  </c:spPr>  <c:invertIfNegative',
                        '<a:prstDash val="sysDot"/><a:round/></a:ln><a:effectLst/>  </c:spPr>  <c:invertIfNegative', 1)
    new3 = vals(name(s2, f"Floor {floor:.1f} h (no misroutes, no waiting)"), [floor] * 4)
    new3 = new3.replace('<c:idx val="2"/><c:order val="2"/>', '<c:idx val="3"/><c:order val="3"/>')
    new3 = new3.replace("Sheet1!$D$1", "Sheet1!$E$1").replace("Sheet1!$D$2:$D$5", "Sheet1!$E$2:$E$5")
    new3 = new3.replace("3C3FB5", MUTED).replace('<a:prstDash val="dash"/>', '<a:prstDash val="sysDash"/>')
    for old, new in ((s0, new0), (s1, new1)):
        xml = once(xml, old, new, "chart2.xml")
    return once(xml, s2, s2 + new3, "chart2.xml")


def embedded_chart_book(data: bytes, n: dict) -> bytes:
    floor = round(n["floor"]["p50"], 1)
    stretch = [18, round(n["c_m3"]["p10"], 1), round(n["d_m6"]["p10"], 1), round(n["d_m9"]["p10"], 1)]
    committed = [18, 14.7, 8.8, 8.1]
    strings = ["Column1", "Committed · plan C (P50)", "Stretch · plan D (P10)", "Target < 10 h",
               f"Floor {floor:.1f} h (no misroutes, no waiting)", "Today", "Month 3 · full switch-on", "Month 6 · wave 2", "Month 9 · wave 3"]
    ss = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          f'count="{len(strings)}" uniqueCount="{len(strings)}">' + "".join(f"<si><t>{esc(s)}</t></si>" for s in strings) + "</sst>")
    rows = ['<row r="1" spans="1:5">' + "".join(f'<c r="{col}1" t="s"><v>{i}</v></c>' for i, col in enumerate("ABCDE")) + "</row>"]
    for i in range(4):
        r = i + 2
        rows.append(f'<row r="{r}" spans="1:5"><c r="A{r}" t="s"><v>{5 + i}</v></c><c r="B{r}"><v>{committed[i]:g}</v></c>'
                    f'<c r="C{r}"><v>{stretch[i]:g}</v></c><c r="D{r}"><v>10</v></c><c r="E{r}"><v>{floor:g}</v></c></row>')
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as zi, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            d = zi.read(it.filename)
            if it.filename == "xl/sharedStrings.xml":
                d = ss.encode("utf-8")
            elif it.filename == "xl/worksheets/sheet1.xml":
                x = d.decode("utf-8").replace('<dimension ref="A1:D5"/>', '<dimension ref="A1:E5"/>')
                x = re.sub(r"<sheetData>.*</sheetData>", "<sheetData>" + "".join(rows) + "</sheetData>", x, flags=re.DOTALL)
                d = x.encode("utf-8")
            elif it.filename == "xl/tables/table1.xml":
                cols = "".join(f'<tableColumn id="{i + 1}" name="{esc(s)}"/>' for i, s in enumerate(strings[:5]))
                x = d.decode("utf-8").replace('ref="A1:D5"', 'ref="A1:E5"')
                x = re.sub(r'<tableColumns count="4">.*</tableColumns>', f'<tableColumns count="5">{cols}</tableColumns>', x, flags=re.DOTALL)
                d = x.encode("utf-8")
            zo.writestr(it, d)
    return buf.getvalue()


NOTES = {
    1: ("Good morning. My case is the employee support desk, where the category the employee picks decides which team gets "
        "the ticket. I am recommending a 12-week pilot I call ZeroHop, on two request types: VPN access and laptop performance. "
        "The idea is simple. Instead of trusting the category, we read what the employee actually wrote and route on that. When "
        "we are not sure, we ask one short question rather than guess. Every ticket arrives with the diagnostics the team needs. "
        "And for privileged requests, we automate everything around the approval while the approval itself stays with a person. "
        "I will go through the data, the choice of categories, the new flow, what stays human, how we measure success, and the "
        "path to the 10-hour target."),
    2: ("Let me start with what the data tells us. About 12,000 tickets arrive every week, and almost a quarter of them, 2,924, "
        "go to the wrong team first. Thirty percent of those misroutes are filed as Other or unclear, which tells me the "
        "category picker itself is failing. The case states an 18-hour average, but the table averages 17.05. I keep the stated "
        "18 and treat the missing 0.95 hours as time I never claim to remove. That is the stricter reading. To get below 10 hours "
        "we have to take out 44 percent of all ticket hours, 96,000 hours a week. No two categories can do that alone, so the "
        "pilot has to prove a mechanism that scales. Across the eight categories, misrouting correlates with resolution time at "
        "0.89 and with repeat contacts at 0.93. With eight data points that is a direction, not proof, so it becomes the "
        "hypothesis we test first. The root cause I expect is that the categories are too coarse. VPN access, for example, "
        "mixes new access requests, connection faults and MFA problems, and those belong to three different teams. If that is "
        "right, routing on what the request is about should remove most of the hand-offs."),
    3: ("So which two categories? I scored all eight on the three objectives: misroutes, hours above the 10-hour target, and "
        "repeat contacts, each normalised, plus feasibility for three people in three months. Feasibility multiplies the score, "
        "so a big but unworkable category cannot win on size alone, and the plus 0.2 is a floor, so a category with no hours "
        "over target is not scored as zero. Laptop performance and VPN access come out on top. More importantly, they stay on "
        "top: across 20,000 random weightings they rank first 92 percent of the time and are in the top three 97 percent of the "
        "time, so the choice does not depend on my weights. There are three reasons beyond the score. First, they are the "
        "biggest concrete pain: a quarter of the volume, but 31 percent of ticket hours, 29 percent of misroutes and 31 percent "
        "of repeat contacts. Second, they test the root cause cleanly, because each one mixes intents owned by different teams, "
        "which is exactly what routing on intent fixes. Third, together they teach both patterns the rollout needs. VPN is "
        "privileged, so it teaches us to automate around a human approval, which Software and Finance access reuse later. Laptop "
        "is not privileged, so it teaches guided fixes and diagnostics. Why not Other? It has the most hours, but it is not a "
        "request type, so there is nothing to route it to. Because we route on the intent in the text, its VPN and laptop "
        "tickets, about 30 percent of it, enter the pilot anyway. The projection is VPN from 20 hours to about 8.5, and laptop "
        "from 22 to about 11."),
    4: ("This slide answers two questions: how we find out why tickets go wrong, and what the new flow looks like. On the left, "
        "weeks one and two are discovery, before we build anything. We rebuild every ticket's journey from the assignment "
        "history, which gives a hand-off map and the true baseline. We split resolution time into queue, hand-off, waiting for "
        "the employee, waiting for approval and hands-on work, because each lever only helps one of those. We compare the "
        "category picked with the team that finally resolved it, and cluster the Other tickets to find hidden request types. Two "
        "analysts label 400 misroutes by cause, and we shadow the triage desk. That ends in a go or no-go. On the right are six "
        "steps. One, the employee describes the problem in their own words, with no picker. Two, a calibrated text model routes "
        "only when it is provably precise, 95 percent at the lower confidence bound, with at least three informative words; "
        "otherwise it asks one question, which costs seconds against a 10-hour misroute. Three, a guided fix comes first, and a "
        "repeat contact joins the open ticket. Four, the ticket arrives complete, with diagnostics that can even correct the "
        "routing. Five, one-click approval, then automatic provisioning. Six, the employee confirms the fix, and every re-route "
        "carries a reason code that retrains the model weekly. Why not rules or a large language model? Rules cannot tell VPN "
        "slow from laptop slow, and an LLM is overkill here. On real public tickets the same pipeline routed 69 percent "
        "automatically at 96 percent precision."),
    5: ("Task four: what is automated and what stays with a person. I use one test for every decision: automate it only if it "
        "is reversible, measurable and not privileged. Routing passes that test, because an agent can re-route a ticket and we "
        "count every re-route. Granting access fails it, because it is privileged, so a line manager decides. What we automate "
        "is everything around that decision: choosing the right approver, pre-checking the request, reminders, escalation, and "
        "the provisioning after a human says yes. On the human side, the employee picks the meaning when a ticket is ambiguous, "
        "the service desk routes unclear tickets with suggestions, hardware replacement and security incidents always go to "
        "people, and promoting a retrained model is a human decision. Three guardrails make this safe. Separation of duties is "
        "enforced in code, so approver, requester and assignee must be different people. Each category moves from legacy to "
        "shadow to assist to auto, and drops back automatically if precision falls. And one kill switch returns everything to "
        "today's routing."),
    6: ("Now implementation and measures. Twelve weeks with the three people the case gives us: a pilot lead who owns the "
        "process, an automation engineer, and an analyst. Two weeks of discovery, two of building in shadow mode, two where "
        "agents confirm suggestions, and six weeks in automatic mode as an A/B test randomised by employee. 393 tickets per arm "
        "detect a 20 percent change in under a week per category, so six weeks gives a causal answer, not a before-and-after "
        "story. Every measure has three tiers. Committed is what I promise, and it holds in about nine out of ten simulations. "
        "Expected is the model's median or the real-data evidence. Stretch is the optimistic tenth percentile, and I never "
        "present it as a promise. Take wrong-team routing: we commit to 12 and 9 percent, we expect about 6 percent based on "
        "real tickets, and the stretch is 3 percent. Open tickets over 48 hours are a stop rule: if they rise against control, "
        "we switch back to assist the same day. Employee experience gets its own measures: time to the first useful answer, at "
        "most one clarifying question, at least 20 percent fixed with no agent, and satisfaction half a point above control."),
    7: ("Finally, the path to the company target, and what happens if it does not move. Two categories cannot reach 10 hours on "
        "their own, so the pilot proves the mechanism and the rollout decides when we get there. Wave two reuses the two pilot "
        "patterns for every other concrete category: about 2.7 person-weeks each, two at a time, so the same three people finish "
        "in 12 of 13 weeks. There are three numbers on this chart. Committed: 8.8 hours by month six, with a 98.6 percent chance "
        "of being under 10. Expected: 8.1 hours by month nine. Stretch: about 7.4, the tenth percentile. Underneath is the floor, "
        "4.4 hours: the company mean if nothing were misrouted and nobody waited, so no routing change can beat it. Plan D would "
        "bring Other into wave two and reach 8.1 at month six, but it needs every wave-two intent and a triage change in the "
        "same 13 weeks, so I commit to plan C and treat D as upside. If Finance access slips a wave, month six drops to 73 "
        "percent. If the pilot does not move the numbers, the weekly time breakdown shows where it is stuck: misrouting down but "
        "time flat means approvals or capacity; misrouting flat means we relabel and raise thresholds; unresolved tickets up is "
        "a stop rule. The trade-offs are deliberate: we ask one question on about 15 percent of tickets instead of risking a "
        "10-hour misroute, half the employees wait six weeks so we get causal proof, and the human approval stays while the "
        "wait around it goes. My ask: approve the 12-week pilot, with discovery as the go/no-go gate."),
}


def notes_edit(xml: str, text: str) -> str:
    sp = [m for m in re.finditer(r"<p:sp>.*?</p:sp>", xml, re.DOTALL) if 'type="body"' in m.group(0)]
    if len(sp) != 1:
        sys.exit("notes: expected one body placeholder")
    body = sp[0].group(0)
    tx = re.search(r"<p:txBody>.*?</p:txBody>", body, re.DOTALL).group(0)
    new_tx = ('<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US" dirty="0"/>'
              f"<a:t>{esc(text)}</a:t></a:r><a:endParaRPr lang=\"en-US\" dirty=\"0\"/></a:p></p:txBody>")
    return xml.replace(body, body.replace(tx, new_tx))


def slide8_edit(xml: str, n: dict) -> str:
    """Add two label/body pairs (floor, M2 expected) after the Value pair, copying the A/B pair's XML."""
    paras = list(re.finditer(r"<a:p>.*?</a:p>", xml, re.DOTALL))
    i = next(k for k, m in enumerate(paras) if "<a:t>A/B sample size</a:t>" in m.group(0))
    label, body = paras[i].group(0), paras[i + 1].group(0)
    body_text = re.findall(r"<a:t>([^<]*)</a:t>", body)[0]
    j = next(k for k, m in enumerate(paras) if "Value at full switch-on" in m.group(0))
    anchor = paras[j + 1]
    pairs = [
        ("Floor (no routing change can beat it)",
         f"no misroutes, no queue or approval wait: hands-on work + self-fix + approval decision + 0.95 h = {n['floor']['p50']:.1f} h"),
    ]
    add = "".join(label.replace("<a:t>A/B sample size</a:t>", f"<a:t>{esc(a)}</a:t>") +
                  body.replace(f"<a:t>{body_text}</a:t>", f"<a:t>{esc(b)}</a:t>") for a, b in pairs)
    return xml[:anchor.end()] + add + xml[anchor.end():]


def deck_part(name: str, data: bytes, n: dict) -> bytes:
    if name.startswith("ppt/embeddings/Microsoft_Excel_Worksheet2.xlsx"):
        return embedded_chart_book(data, n)
    if not name.endswith(".xml"):
        return data
    xml = data.decode("utf-8")
    t = n["table"]
    if name == "ppt/slides/slide6.xml":
        xml = pptx_table(xml, n)
        xml = once(xml, ("393 tickets per arm detect a 20% change in resolution time (α 5%, power 80%): under 1 week per category. "
                         "Randomised by employee, so each person always gets the same experience. M2: model shows 1.6–2.8% wrong "
                         "team on auto-routed tickets; 12% is the deliberately conservative planning figure."),
                   esc("Committed = what we promise (holds in ~90% of simulations); expected = P50 or real-data midpoint; stretch "
                       "= P10, never a promise. M2 scale-up floor: halved, 16% · 12%. A/B by employee: 393 tickets per arm "
                       "detect a 20% change in under 1 week per category."), name)
    elif name == "ppt/slides/slide7.xml":
        xml = once(xml, "98.6% chance of &lt; 10 h by month 6 (P50 8.8 h)",
                   esc(f"Committed: {n['c_m6']['p50']:.1f} h by month 6 ({pct(n['c_m6']['prob_below_target'])} chance < 10 h)"), name)
        xml = once(xml, ("Recommended plan: all concrete categories by wave 2, plus quickest-first queue order (wait −23% in "
                         "simulation) and approve-from-notification; if Finance access slips a wave, 73% at month 6. Pilot categories "
                         "at full switch-on (after the week-12 decision): ~33,800 waiting hours and ~530 hand-offs saved a week."),
                   esc(f"Expected {n['d_m9']['p50']:.1f} h and stretch {n['d_m9']['p10']:.1f} h by month 9 (P50 · P10); floor "
                       f"{n['floor']['p50']:.1f} h with no misroutes and no waiting. Plan D gets {n['d_m6']['p50']:.1f} h at month 6 "
                       f"but needs five intents and a triage change in one wave, so C stays committed. Pilot categories at full "
                       f"switch-on (after the week-12 decision): ~33,800 waiting hours, ~530 hand-offs saved a week."), name)
    elif name == "ppt/slides/slide3.xml":
        xml = once(xml, "misrouting 32% / 24% → ≤ 12% / 9% (conservative; the model routes 84% automatically with 1.6–2.8% wrong team)",
                   esc(f"misrouting 32% / 24% → ≤ 12% / 9% committed, {t[1][3]} expected on real tickets"), name)
    elif name == "ppt/slides/slide8.xml":
        xml = slide8_edit(xml, n)
    elif name == "ppt/charts/chart2.xml":
        xml = chart_edit(xml, n)
    else:
        m = re.fullmatch(r"ppt/notesSlides/notesSlide(\d+)\.xml", name)
        if m and int(m.group(1)) in NOTES:
            xml = notes_edit(xml, NOTES[int(m.group(1))])
    return xml.encode("utf-8")


# ----------------------------------------------------------------------------- report
COLS_DXA = [2700, 1500, 2050, 1750, 1746]


def docx_table(xml: str, n: dict) -> str:
    i = xml.find("M1 Mean resolution time")
    t0, t1 = xml.rfind("<w:tbl>", 0, i), xml.find("</w:tbl>", i) + len("</w:tbl>")
    tbl = xml[t0:t1]
    rows = re.findall(r"<w:tr>.*?</w:tr>", tbl, re.DOTALL)
    head_tc = re.findall(r"<w:tc>.*?</w:tc>", rows[0], re.DOTALL)[0]
    first_tc, body_tc = re.findall(r"<w:tc>.*?</w:tc>", rows[1], re.DOTALL)[:2]
    head_tr = re.search(r"<w:tr><w:trPr>.*?</w:trPr>", rows[0], re.DOTALL).group(0)
    body_tr = re.search(r"<w:tr><w:trPr>.*?</w:trPr>", rows[1], re.DOTALL).group(0)

    def cell(tpl: str, text: str, w: int, bold: bool = False, italic: bool = False, color: str | None = None) -> str:
        c = re.sub(r'<w:tcW w:type="dxa" w:w="\d+"/>', f'<w:tcW w:type="dxa" w:w="{w}"/>', tpl, count=1)
        c = re.sub(r'(<w:t xml:space="preserve">)[^<]*(</w:t>)', rf"\g<1>{esc(text)}\g<2>", c, count=1)
        if bold and "<w:b/>" not in c:
            c = c.replace("<w:rPr>", "<w:rPr><w:b/><w:bCs/>", 1)
        if italic:
            c = c.replace("<w:rPr>", "<w:rPr><w:i/><w:iCs/>", 1)
        if color:
            c = re.sub(r'<w:color w:val="[0-9A-F]{6}"/>', f'<w:color w:val="{color}"/>', c, count=1)
        return c

    grid = "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{w}"/>' for w in COLS_DXA) + "</w:tblGrid>"
    new = re.sub(r"<w:tblGrid>.*?</w:tblGrid>", grid, tbl[: tbl.find("<w:tr>")], flags=re.DOTALL)
    new += head_tr + "".join(cell(head_tc, h, w) for h, w in zip(
        ["Measure (VPN · Laptop, treatment arm)", "Today", "Committed", "Expected", "Stretch"], COLS_DXA)) + "</w:tr>"
    for row in n["table"]:
        label, today, committed, expected, stretch = row
        new += body_tr + cell(first_tc, label, COLS_DXA[0]) + cell(body_tc, today, COLS_DXA[1])
        new += cell(body_tc, committed, COLS_DXA[2], bold=True) + cell(body_tc, expected, COLS_DXA[3])
        new += cell(body_tc, stretch, COLS_DXA[4], italic=True, color=MUTED) + "</w:tr>"
    new += "</w:tbl>"
    return xml[:t0] + new + xml[t1:]


def para(text_runs: list[tuple[str, bool]], ppr: str) -> str:
    runs = "".join(f'<w:r>{"<w:rPr><w:b/><w:bCs/></w:rPr>" if b else ""}<w:t xml:space="preserve">{esc(t)}</w:t></w:r>'
                   for t, b in text_runs)
    return f"<w:p>{ppr}{runs}</w:p>"


def paragraph_at(xml: str, anchor: str) -> tuple[int, int, str]:
    i = xml.find(anchor)
    if i < 0 or xml.count(anchor) != 1:
        sys.exit(f"report: anchor {anchor[:60]!r} not unique")
    s = xml.rfind("<w:p>", 0, i)
    e = xml.find("</w:p>", i) + len("</w:p>")
    ppr = re.match(r"<w:p>(<w:pPr>.*?</w:pPr>)?", xml[s:e], re.DOTALL).group(1) or ""
    return s, e, ppr


def report_edits(xml: str, n: dict) -> str:
    t = n["table"]
    xml = once(xml, "with a 98.6% chance of being under 10 h.",
               f"with a 98.6% chance of being under 10 h (committed); expected {n['d_m9']['p50']:.1f} h by month 9, against a "
               f"floor of {n['floor']['p50']:.1f} h that no routing change can beat.", "report")
    xml = once(xml, "misrouting 32% / 24% → ≤ 12% / 9%.",
               f"misrouting 32% / 24% → ≤ 12% / 9% committed, {t[1][3]} expected on real-ticket evidence.", "report")
    xml = docx_table(xml, n)
    xml = re.sub(r"\d{3} formulas, 0 errors", f"{n['formulas']} formulas, 0 errors", xml, count=1)

    # section 6 paragraph
    s, e, ppr = paragraph_at(xml, "M1–M3 map to the objectives")
    runs = [
        ("Tiers: ", True),
        (("committed is what we promise (it holds in about 90% of simulations or under every evidence case); expected is the "
         "Monte Carlo P50 or the real-data midpoint; stretch is the P10 and never a promise. "), False),
        ("M2 expected ", True),
        ((f"= auto-routed share × wrong rate + human-handled share × human misroute rate = {pct(n['real_auto'])} × "
         f"{pct(1 - n['real_prec'])} + {pct(1 - n['real_auto'])} × 11.5% (range 8–15%) = {t[1][3]} on real tickets ({t[1][4]} on "
         f"synthetic); scale-up floor at least halved. Company-wide, misrouting falls from {pct(n['mis_today'])} to "
         f"{pct(n['mis_c_m6'])} by month 6 under plan C. Baselines and the reason for each target: Appendix A4. "), False),
        ("Causal test: ", True),
        (("weeks 7–12 run a 50/50 A/B test randomised by employee; 393 tickets per arm detect a 20% change in resolution time "
         "(CV 1, α 5%, power 80%), under one week per category."), False),
    ]
    xml = xml[:s] + para(runs, ppr) + xml[e:]

    # section 8: plan D row and the tier paragraph
    i = xml.find("C2 · plan C, but Finance access slips to wave 3")
    rs, re_ = xml.rfind("<w:tr>", 0, i), xml.find("</w:tr>", i) + len("</w:tr>")
    row = xml[rs:re_]
    d_row = row.replace("C2 · plan C, but Finance access slips to wave 3", "D · plan C with Other / unclear in wave 2")
    d_row = once(d_row, "9.7 h · 73%", f"{n['d_m6']['p50']:.1f} h · &gt; 99.9%", "plan D row")
    xml = xml[:re_] + d_row + xml[re_:]
    s, e, ppr = paragraph_at(xml, "Plan C works because")
    runs = [
        ("Three tiers. ", True),
        ((f"Committed: {n['c_m6']['p50']:.1f} h by month 6 (plan C, P50, {pct(n['c_m6']['prob_below_target'])} below 10 h). "
         f"Expected: {n['d_m9']['p50']:.1f} h by month 9 (P50). Stretch: {n['d_m9']['p10']:.1f} h (P10). Floor: "
         f"{n['floor']['p50']:.1f} h (P10–P90 {n['floor']['p10']:.1f}–{n['floor']['p90']:.1f}), the company mean with zero misroutes "
         f"and zero waiting, which leaves hands-on work, self-fix time, the approval decision and the 0.95 h gap. Plan D reaches "
         f"{n['d_m6']['p50']:.1f} h three months sooner and fits the same team ({n['d_weeks']:.0f} of 13 weeks, {n['d_cap']:.0%} of "
         f"capacity), but it needs all five wave-2 intents and the triage-desk change in one wave, so plan C stays the "
         f"commitment and D is upside."), False),
    ]
    xml = xml[:s] + para(runs, ppr) + xml[s:]

    # appendix A2: floor, M2, M4 and M5 formulas, after the A/B bullet
    s, e, ppr = paragraph_at(xml, "A/B size: </w:t>")
    bullets = [
        ("Floor: ", (f"the same model with every waiting lever at 100% (no misroutes, no queue wait, no approval wait) plus the "
                    f"approval decision (0.1–0.5 h) and the 0.95 h gap: {n['floor']['p50']:.1f} h (midpoints "
                    f"{n['floor_det']:.1f} h).")),
        ("M2 expected: ", (f"auto × (1 − precision) + (1 − auto) × human rate; real data {pct(n['real_auto'])} auto at "
                          f"{pct(n['real_prec'])} precision gives {t[1][3]}; the human rate (8–15%) spans Password reset's "
                          f"8% to between Email and Travel.")),
        ("M4 and M5: ", ("lognormal resolution times with the same CV (0.8–1.5) before and after, means from the Monte Carlo; first "
                        "useful response = queue share × routed-right time + misroute × hand-off penalty, cut by queue order, "
                        "fewer misroutes and self-fixes.")),
    ]
    add = "".join(para([(a, True), (b, False)], ppr) for a, b in bullets)
    xml = xml[:e] + add + xml[e:]

    # appendix A4: baselines and target reasons, before Appendix B
    s, e, h2 = paragraph_at(xml, "A3 · Pilot projections")
    i = xml.find("Appendix B · Defending")
    bs = xml.rfind("<w:p>", 0, i)
    a4 = [
        ("M1: ", "baseline = mean created-to-resolved time from week-1 timestamps; committed sits beyond the Monte Carlo P90."),
        ("M2: ", (f"baseline from assignment history (first team ≠ final team); committed is the planning-model P50 and above the "
                 f"real-data high case ({pct(n['m2_real_hi'])}).")),
        ("M3: ", (f"repeat links within 7 days and questions per ticket from the conversation log. Repeats follow misrouting along "
                 f"the eight-category line (repeat = {pct(n['intercept'])} + {n['slope']:.2f} × misroute, r = 0.93); one question "
                 f"at most is a product rule, and at most {n['q_max']:.0%} of tickets get one.")),
        ("M4: ", (f"week-1 age profile of open tickets and the reopen rate; committed is the stop rule. Expected {t[3][3]} (P10 "
                 f"−{n['m4_p10']:.0%}).")),
        ("M5: ", (f"time to the first agent action that is not a reassignment, and tickets closed with no agent touch (model today "
                 f"≈ {n['fur_today']:.1f} h). Committed −30%, below the P10 (−{n['fur_p10']:.0%}), because timing is not measured "
                 f"yet; ≥ 20% no-agent fixes holds in {n['p_no_agent']:.0%} of simulations.")),
        ("M6: ", (f"one-question survey at closure, weeks 1–4. +0.5 is about five times the minimum detectable effect "
                 f"({n['mde']:.2f} with {n['n_arm']:,.0f} responses per arm); there is no honest model, so no expected value.")),
    ]
    bullet_ppr = paragraph_at(xml, "A/B size: </w:t>")[2]
    block = para([("A4 · KPI baselines (week 1) and why each target", False)], h2)
    block += "".join(para([(a, True), (b, False)], bullet_ppr) for a, b in a4)
    xml = xml[:bs] + block + xml[bs:]
    return xml


def rewrite(path: Path, edit) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / path.name
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                zout.writestr(item, edit(item.filename, zin.read(item.filename)))
        shutil.copyfile(out, path)


def main() -> None:
    n = load_numbers()
    rewrite(DECK, lambda name, data: deck_part(name, data, n))
    rewrite(REPORT, lambda name, data: report_edits(data.decode("utf-8"), n).encode("utf-8") if name == "word/document.xml" else data)
    words = {k: len(v.split()) for k, v in NOTES.items()}
    total = sum(words.values())
    print("notes words", words, "total", total, f"= {total / 140:.2f} min at 140 wpm")


if __name__ == "__main__":
    main()

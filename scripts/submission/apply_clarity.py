"""Clarity pass on the deck and report: action titles, section kickers, plain words, less text.

Run from the repo root on the pre-pass files (it stops if an anchor is missing or repeated):
    python scripts/submission/apply_clarity.py

No new analysis: every number shown already exists in the workbook or the JSON outputs.
Deck: kicker + one-sentence title on slides 2-9, one hero number and about 60 words of body
text per main slide, plain tier names (likely / best realistic), M4 shown as "large drop
expected", glossary of technical terms on appendix slide B, notes rewritten (10:30-11:00).
Report: plain words in sections 1-8, technical terms moved to a new Appendix A5 glossary.
"""

from __future__ import annotations

import io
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
EMU = 914400
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
M3_BEST = openpyxl.load_workbook(BOOK, data_only=True)["KPI_Tiers"]["E7"].value  # synced from report.json
KICKER_GREY = "8C8079"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def once(xml: str, old: str, new: str, where: str) -> str:
    n = xml.count(old)
    if n != 1:
        sys.exit(f"{where}: expected 1 occurrence of {old[:80]!r}, found {n}")
    return xml.replace(old, new)


# ----------------------------------------------------------------------------- pptx helpers
def shapes(xml: str) -> list[re.Match]:
    return list(re.finditer(r"<p:(sp|pic)>.*?</p:\1>", xml, re.DOTALL))


def find(xml: str, where: str, name: str | None = None, text: str | None = None) -> re.Match:
    hits = [m for m in shapes(xml)
            if (name is None or f'name="{name}"' in m.group(0)) and (text is None or text in m.group(0))]
    if len(hits) != 1:
        sys.exit(f"{where}: shape name={name!r} text={text!r} matched {len(hits)}")
    return hits[0]


def replace_shape(xml: str, m: re.Match, new: str) -> str:
    return xml[:m.start()] + new + xml[m.end():]


def delete(xml: str, where: str, *names: str) -> str:
    for n in names:
        xml = replace_shape(xml, find(xml, where, name=n), "")
    return xml


def geom(sp: str, x=None, y=None, w=None, h=None) -> str:
    m = re.search(r'<a:off x="(\d+)" y="(\d+)"/>\s*<a:ext cx="(\d+)" cy="(\d+)"/>', sp)
    vals = [int(v) for v in m.groups()]
    for i, v in enumerate((x, y, w, h)):
        if v is not None:
            vals[i] = round(v * EMU)
    return sp[:m.start()] + f'<a:off x="{vals[0]}" y="{vals[1]}"/><a:ext cx="{vals[2]}" cy="{vals[3]}"/>' + sp[m.end():]


def paras(sp: str, lines: list[str], sz: int | None = None, bullet: bool = False) -> str:
    """Replace all paragraphs of a shape's text body, keeping the first paragraph's formatting."""
    body = re.search(r"(<p:txBody>.*?<a:lstStyle/>)(.*)(</p:txBody>)", sp, re.DOTALL)
    first = re.search(r"<a:p>.*?</a:p>", body.group(2), re.DOTALL).group(0)
    ppr = re.search(r"<a:pPr[^>]*/>|<a:pPr[^>]*>.*?</a:pPr>", first, re.DOTALL)
    ppr = ppr.group(0) if ppr else ""
    rpr = re.search(r"<a:rPr[^>]*?(?:/>|>.*?</a:rPr>)", first, re.DOTALL).group(0)
    if sz:
        rpr = re.sub(r'sz="\d+"', f'sz="{sz}"', rpr, count=1)
    if bullet and "buChar" not in ppr:
        ppr = ('<a:pPr marL="171450" indent="-171450"><a:spcAft><a:spcPts val="300"/></a:spcAft>'
               '<a:buFont typeface="Arial"/><a:buChar char="•"/></a:pPr>')
    new = "".join(f"<a:p>{ppr}<a:r>{rpr}<a:t>{esc(t)}</a:t></a:r></a:p>" for t in lines)
    return sp[:body.start(2)] + new + sp[body.end(2):]


def set_text(xml: str, where: str, lines: list[str] | str, name: str | None = None, text: str | None = None,
             sz: int | None = None, bullet: bool = False, **g) -> str:
    m = find(xml, where, name=name, text=text)
    sp = paras(m.group(0), [lines] if isinstance(lines, str) else lines, sz=sz, bullet=bullet)
    if g:
        sp = geom(sp, **g)
    return replace_shape(xml, m, sp)


def move(xml: str, where: str, name: str, **g) -> str:
    m = find(xml, where, name=name)
    return replace_shape(xml, m, geom(m.group(0), **g))


def add_kicker(xml: str, where: str, kicker: str, title: str) -> str:
    m = find(xml, where, name="Text 1", text="type=\"title\"")
    sp = paras(geom(m.group(0), y=0.45), [title])
    next_id = max(int(i) for i in re.findall(r'<p:cNvPr id="(\d+)"', xml)) + 1
    k = (f'<p:sp><p:nvSpPr><p:cNvPr id="{next_id}" name="Kicker"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
         f'<p:spPr><a:xfrm><a:off x="{round(0.5 * EMU)}" y="{round(0.24 * EMU)}"/><a:ext cx="{round(12.3 * EMU)}" '
         f'cy="{round(0.22 * EMU)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
         '<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="b"/><a:lstStyle/>'
         '<a:p><a:pPr indent="0" marL="0"><a:buNone/></a:pPr><a:r><a:rPr lang="en-GB" sz="1000" b="1" spc="200" dirty="0">'
         f'<a:solidFill><a:srgbClr val="{KICKER_GREY}"/></a:solidFill></a:rPr><a:t>{esc(kicker)}</a:t></a:r></a:p></p:txBody></p:sp>')
    return xml[:m.start()] + k + sp + xml[m.end():]


# ----------------------------------------------------------------------------- deck content
KICKERS = {
    2: ("PROBLEM AND KEY DATA INSIGHTS", "Categories mix teams, so a quarter of tickets bounce"),
    3: ("PRIORITISATION · TASK 1", "Pilot VPN and laptop: the biggest pain three people can fix"),
    4: ("PROPOSED APPROACH · TASKS 2 AND 3", "Find the causes first, then route by what employees write"),
    5: ("OPERATING MODEL · TASK 4", "Automate what can be undone; people decide on access"),
    6: ("IMPLEMENTATION AND SUCCESS MEASURES · TASK 5", "Three people, twelve weeks, judged by a fair A/B test"),
    7: ("RISKS AND TRADE-OFFS · TASK 6", "We commit to 8.8 hours by month six, with a plan B"),
    8: ("APPENDIX · FOR QUESTIONS", "Appendix A · How the numbers are calculated"),
    9: ("APPENDIX · FOR QUESTIONS", "Appendix B · Evidence, plain-English terms and use of AI"),
}

GLOSSARY = [
    ("Monte Carlo", "rerun the model 20,000 times, varying every assumption within its stated range."),
    ("Likely (P50) and best realistic (P10)", "the middle result, and the optimistic result beaten only 1 time in 10."),
    ("Wilson bound", "a cautious estimate of how often the model is right, allowing for small samples."),
    ("ECE and temperature scaling", "check and correct that ‘95% sure’ really means right 95% of the time."),
    ("Conformal set", "the short list of possible meanings the model offers when it is unsure."),
    ("TF-IDF", "scores which words and word pieces are typical of each request type."),
    ("Dirichlet weights", "random sets of criteria weights used to stress-test the pilot ranking."),
    ("Min-max normalised", "each criterion rescaled to 0–1 so the criteria can be added together."),
]

NOTES = {
    1: ("Good morning. My case is the employee support desk. Today the category an employee picks decides which team gets "
        "the ticket, and that single choice causes most of the hand-offs. I recommend a 12-week pilot, which I call ZeroHop, "
        "on two request types: VPN access and laptop performance. The idea is simple. We read what the employee actually "
        "wrote and route on that. When we are not sure, we ask one short question instead of guessing. Every ticket arrives "
        "with the details the team needs. And for access requests, we automate everything around the approval, while the "
        "approval itself stays with a person. I will cover the problem, the choice of categories, the new flow, who decides "
        "what, how we measure success, and the path to the 10-hour target."),
    2: ("First, the problem and what the data tells us. About 12,000 tickets arrive every week, and 2,924 of them, almost a "
        "quarter, reach the wrong team first. That is the one number to remember from this slide: 24.4%. Three things stand "
        "out. Where misrouting is high, tickets are slower and come back more often: the correlation is 0.89 with resolution "
        "time and 0.93 with repeat contacts. With only eight categories that shows a direction, not proof, so we test it "
        "first. Thirty percent of misroutes are filed as Other, so the category picker itself is failing. And reaching 10 "
        "hours means removing 44% of all ticket hours, about 96,000 hours a week, so no two categories can do it alone; the "
        "pilot has to prove a method we can scale. One word on the baseline: the case says 18 hours, but the table averages "
        "17.05. I keep the 18 and never claim to remove the missing 0.95 hours, which is the stricter reading. The root cause "
        "I expect is that each category covers several teams. VPN access, for example, mixes new access, connection faults "
        "and MFA problems, which three different teams handle."),
    3: ("So which two categories? I scored all eight on the three objectives: misroutes, hours above the 10-hour target, and "
        "repeat contacts. Then I multiplied by feasibility, meaning what three people can really deliver in three months, so "
        "a big but unworkable category cannot win on size alone. VPN access and laptop performance come out on top. The hero "
        "number here is 92%: I tried 20,000 random ways of weighting the criteria, and this pair still came first in 92% of "
        "them, and in the top three in 97%. So the choice does not depend on my weights. Beyond the score there are four "
        "reasons. First, it is the biggest concrete pain: a quarter of the tickets but almost a third of the hours, 29% of "
        "misroutes and 31% of repeat contacts. Second, it tests the root cause cleanly, because both categories mix requests "
        "owned by different teams, which is exactly what routing on the text fixes. Third, together they teach both patterns "
        "the rollout needs. VPN needs a human approval, so it teaches us to automate around that, and software and finance "
        "access reuse it later. Laptop needs no approval, so it teaches guided fixes and diagnostics. Fourth, why not Other, "
        "which has the most hours? It is not a request type, so there is nothing to route it to. And because we route on the "
        "text, the VPN and laptop tickets hidden inside Other, about 30% of it, join the pilot anyway. The likely result for "
        "the pilot is VPN from 20 hours to about 8.5, and laptop from 22 to about 11."),
    4: ("This slide answers two tasks: how we find out why tickets go wrong, and what the new flow looks like. On the left, "
        "weeks one and two are for discovery, before we build anything. We rebuild every ticket's journey from the "
        "assignment history, to see each hand-off and to measure the true baseline. We split the time into queue, hand-off, "
        "waiting for the employee, waiting for approval and actual work, because each fix only helps one of those. We compare "
        "the category picked with the team that finally solved it. Two analysts label 400 misroutes by cause and check each "
        "other's labels. Then we rank the causes by hours lost and make a go or no-go decision. On the right is the new flow "
        "in six steps. One, the employee describes the problem in their own words, with no category picker. Two, the system "
        "routes on its own only when it is at least 95% sure; otherwise it asks one question, which costs seconds against a "
        "10-hour misroute. Three, a guided fix comes first, before any agent. Four, the ticket arrives with the diagnostics "
        "the team needs. Five, a person approves access in one click, and only then is it set up automatically. Six, the "
        "employee confirms the fix, and every correction an agent makes teaches the model each week. Why a simple model? "
        "Keyword rules cannot tell VPN slow from laptop slow, and a large language model costs more and cannot show its "
        "reasons. Tested on 47,837 real public tickets, our simple model routed 69% on its own, and 96% of those went to the "
        "right place."),
    5: ("Task four: what is automated and what stays with a person. I use one test for every decision: automate it only if "
        "it can be undone, can be measured, and is not an access decision. Routing passes that test, because an agent can "
        "always re-route a ticket, and we count every re-route. Granting access fails it, so a line manager decides. What we "
        "automate is everything around that decision: preparing the request, choosing the approver, reminders and "
        "escalation, and setting up the access after a person says yes. People keep four things: granting access, choosing "
        "the meaning of an unclear ticket, hardware and security incidents, and switching on a retrained model. Three "
        "guardrails make this safe. Separation of duties is built into the code, so the approver, the requester and the "
        "agent must be different people. Each category is switched on in steps: first silently, then with agents "
        "confirming, and only then automatically, and it drops back if accuracy falls. And one switch returns everything to "
        "today's routing."),
    6: ("Now implementation and measures. We have three people for twelve weeks, as the case allows: a pilot lead who owns "
        "the process and the go or no-go, an automation engineer, and an analyst. Weeks one and two are discovery. In weeks "
        "three and four we build and run silently next to today's process. In weeks five and six agents confirm the "
        "suggestions. In weeks seven to twelve the new flow runs for half of the employees, chosen at random, so we get a "
        "fair A/B test: 393 tickets per group are enough to detect a 20% change in under a week. Every measure in the table "
        "has three levels. Committed is what I promise. Likely is the middle estimate. Best realistic is the optimistic "
        "case, and I never present it as a promise. For example, wrong-team routing: we commit to 12% and 9%, we expect "
        "about 6% based on real tickets, and the best realistic case is about 3%. Open tickets over 48 hours are a stop "
        "rule: if they rise against the control group, we go back to agents confirming the same day. And employee "
        "experience has its own measures: the first useful answer, at most one question, at least 20% fixed with no agent, "
        "and satisfaction half a point above the control group."),
    7: ("Finally, the path to the company target, the risks and plan B. Two categories cannot reach 10 hours alone, so the "
        "pilot proves the method and the rollout decides when we get there. Wave two reuses the two pilot patterns for every "
        "other concrete category: about 2.7 person-weeks and 4 weeks per category, two at a time, so the same three people "
        "finish in 12 of 13 weeks, plus about 14 h from each team lead. The hero number is 8.8 hours by month six. That is "
        "what I commit to, with a 98.6% chance of being under 10. The likely value is 8.1 hours by month nine, and the best "
        "realistic case is 7.4. The bottom line on the chart is the floor, 4.4 hours: even with no misroutes and no waiting, "
        "tickets still need hands-on work, so no routing change can beat it. Plan D would move Other into wave two and get "
        "there faster, but it needs more things to land at once, so I commit to plan C. Once both pilot categories are "
        "fully switched on, they save about 33,800 waiting hours and 530 hand-offs a week. If the numbers do not move, the "
        "weekly time breakdown tells us why: misrouting down but time flat means approvals or capacity; misrouting flat "
        "means we relabel and demand more confidence; unresolved tickets rising is a stop rule. The trade-offs are "
        "deliberate: we ask instead of guessing, we wait six weeks for a fair test, and the human approval stays. My ask: "
        "approve the 12-week pilot, with discovery as the go or no-go gate."),
}


def notes_edit(xml: str, text: str) -> str:
    sp = next(m for m in re.finditer(r"<p:sp>.*?</p:sp>", xml, re.DOTALL) if 'type="body"' in m.group(0))
    body = sp.group(0)
    tx = re.search(r"<p:txBody>.*?</p:txBody>", body, re.DOTALL).group(0)
    new = ('<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-GB" dirty="0"/>'
           f'<a:t>{esc(text)}</a:t></a:r><a:endParaRPr lang="en-GB" dirty="0"/></a:p></p:txBody>')
    return xml.replace(body, body.replace(tx, new))


def slide2(x: str) -> str:
    w = "slide2"
    x = delete(x, w, "stat card 2", "stat 2 circle", "stat 2 icon", "Text 7", "Text 8",
               "stat card 4", "stat 4 circle", "stat 4 icon", "Text 15", "Text 16")
    x = move(x, w, "stat card 1", w=6.70)
    x = set_text(x, w, "of 12,000 weekly tickets go to the wrong team first", name="Text 4", w=6.25)
    x = move(x, w, "stat card 3", w=6.70)
    x = set_text(x, w, "What the data shows", name="Text 11", sz=1600, w=5.6)
    x = set_text(x, w, ["Higher misrouting goes with slower tickets and more repeats.",
                        "30% of misroutes are filed as ‘Other’.",
                        "Reaching 10 h means cutting 44% of all hours."], name="Text 12", sz=1200, bullet=True, y=3.80, w=6.25, h=0.80)
    x = set_text(x, w, "Each category covers several teams: ‘VPN access’ mixes new access, connection faults and MFA, owned by "
                       "three teams.", name="Text 19")
    return x


def slide3(x: str) -> str:
    w = "slide3"
    x = once(x, "<a:t>Hrs &gt; 10 h</a:t>", "<a:t>Hours over 10 h</a:t>", w)
    x = once(x, "<a:t>Feasible</a:t>", "<a:t>Feasibility</a:t>", w)
    x = set_text(x, w, "Source: case table, weekly. Score method: Appendix A.", text="Weekly figures from the case table")
    x = replace_shape(x, find(x, w, text="Score = feasibility"), "")
    x = set_text(x, w, "Likely pilot result", text="Projected pilot result")
    x = set_text(x, w, "VPN 20 → 8.5 h  ·  Laptop 22 → 11 h", text="VPN 20 h → 8.5 h")
    x = set_text(x, w, "of 20,000 random weightings rank this pair first.", text="of 20,000 random weightings")
    x = set_text(x, w, "Quarter of tickets, third of hours", text="25% of volume")
    x = set_text(x, w, "Tests the root cause", text="Tests the root cause cleanly")
    x = set_text(x, w, "Each mixes several teams’ requests", text="Both mix intents owned")
    x = set_text(x, w, "Teaches both rollout patterns", text="Both patterns the rollout needs")
    x = set_text(x, w, "Approval flow and guided fixes", text="VPN: automate around")
    x = set_text(x, w, "Its VPN and laptop tickets join anyway", text="It isn’t a category")
    return x


def slide4(x: str) -> str:
    w = "slide4"
    x = set_text(x, w, "Weeks 1–2: find the causes", name="Text 2")
    for name, t in (("Text 5", "Rebuild ticket journeys"), ("Text 9", "Split the time"), ("Text 13", "Picked vs final team"),
                    ("Text 17", "Label 400 misroutes"), ("Text 21", "Rank causes, decide")):
        x = set_text(x, w, t, name=name)
    x = delete(x, w, "Text 6", "Text 10", "Text 14", "Text 18", "Text 22")
    for name, t in (("Text 26", "No category picker"), ("Text 30", "Only if 95% sure"), ("Text 34", "Before any agent"),
                    ("Text 38", "Diagnostics attached"), ("Text 42", "Human yes first"),
                    ("Text 46", "Corrections retrain weekly")):
        x = set_text(x, w, t, name=name)
    x = set_text(x, w, "Why simple, not LLM or rules", name="Text 49")
    x = set_text(x, w, "Rules confuse ‘VPN slow’ and ‘laptop slow’; an LLM hides its reasons. Our simple model routed "
                       "69% of real tickets, 96% correctly.", name="Text 50")
    return x


def slide5(x: str) -> str:
    w = "slide5"
    x = set_text(x, w, ["Routing when 95% sure", "Guided fixes, read-only checks", "Approval reminders and escalation",
                        "Access set-up after a yes"], name="Automated list", sz=1800)
    x = set_text(x, w, ["Granting access (line manager)", "Meaning of unclear tickets (employee)",
                        "Hardware and security incidents", "Switching on a retrained model"], name="A person decides list", sz=1800)
    for name in ("Automated list", "A person decides list"):  # four short bullets: larger, more air
        m = find(x, w, name=name)
        sp = re.sub(r'<a:spcAft><a:spcPts val="\d+"/></a:spcAft>', '<a:spcAft><a:spcPts val="1400"/></a:spcAft>', m.group(0))
        x = replace_shape(x, m, sp)
    x = set_text(x, w, "Approver ≠ requester ≠ assignee", name="Text 12")
    x = set_text(x, w, "Switched on in steps", name="Text 15")
    x = set_text(x, w, "Silent, then confirmed, then automatic", name="Text 16")
    x = set_text(x, w, "One switch restores today’s routing", name="Text 20")
    return x


def slide6(x: str) -> str:
    w = "slide6"
    for name, t in (("Text 3", "Find causes; go / no-go"), ("Text 6", "Build; run silently alongside"),
                    ("Text 9", "Agents confirm suggestions"), ("Text 12", "Live for half of employees"),
                    ("Text 17", "Owns process, content and go / no-go"), ("Text 20", "Automation engineer"),
                    ("Text 21", "Routing, integrations, weekly retraining"), ("Text 25", "Data, measures, A/B analysis")):
        x = set_text(x, w, t, name=name)
    x = delete(x, w, "Text 26")
    x = once(x, "<a:t>3.9% · 5.9%</a:t>", f"<a:t>{M3_BEST}</a:t>", w)
    x = once(x, "<a:t>Expected</a:t>", "<a:t>Likely</a:t>", w)
    x = once(x, "<a:t>Stretch</a:t>", "<a:t>Best realistic</a:t>", w)
    row = re.search(r'<a:tr h="\d+">(?:(?!</a:tr>).)*M4 Open &gt; 48 h \(guardrail\).*?</a:tr>', x, re.DOTALL)
    cells = re.findall(r"<a:tc>.*?</a:tc>", row.group(0), re.DOTALL)
    likely = re.sub(r"<a:t>[^<]*</a:t>", "<a:t>large drop expected (model; measured week 1)</a:t>", cells[3], count=1)
    likely = likely.replace("<a:tc>", '<a:tc gridSpan="2">', 1)
    best = cells[4].replace("<a:tc>", '<a:tc hMerge="1">', 1)
    new_row = row.group(0).replace(cells[3], likely).replace(cells[4], best)
    x = x[:row.start()] + new_row + x[row.end():]
    x = set_text(x, w, "Committed = our promise. Likely = middle estimate. Best realistic = optimistic, never a promise. "
                       "Scaling needs misrouting at least halved (16% · 12%).", name="Text 28")
    return x


CHART2_NAMES = [("Committed · plan C (P50)", "Committed path (plan C)"), ("Stretch · plan D (P10)", "Best realistic (plan D)"),
                ("Floor 4.4 h (no misroutes, no waiting)", "Floor 4.4 h: no misroutes, no waiting")]


def slide7(x: str) -> str:
    w = "slide7"
    x = set_text(x, w, "Committed: 8.8 h by month 6", name="Text 2")
    x = set_text(x, w, "Likely 8.1 h by month 9; best realistic 7.4 h. Floor 4.4 h even with no misroutes or waiting. "
                       "Plan D is faster but riskier, so we commit to plan C.", name="Text 3")
    for old, new in (("Precision-bound thresholds; ask or triage; auto-drop to Assist",
                      "Strict confidence rule; ask or hand to a person; fall back to agent-confirmed"),
                     ("Explanations on every decision; Assist phase; faster path",
                      "Every decision shows why; agents confirm first; it is faster"),
                     ("Relabel from reason codes; raise thresholds; fix team boundaries",
                      "Relabel from re-route reasons; demand more confidence; fix team boundaries"),
                     ("Switch to Assist, stop auto-close: a stop criterion",
                      "Back to agent-confirmed, stop auto-close: a stop rule")):
        x = once(x, f"<a:t>{old}</a:t>", f"<a:t>{esc(new)}</a:t>", w)
    m = find(x, w, name="trade-off list")
    sp = m.group(0)
    sp = paras(sp, ["Ask when unsure: one click, not a 10-hour misroute", "A/B test: half wait six weeks for proof",
                    "Approval stays human; we cut the waiting"])
    return replace_shape(x, m, sp)


def slide9(x: str) -> str:
    w = "slide9"
    x = once(x, "<a:t>84%</a:t>", "<a:t>84.6%</a:t>", w)
    x = once(x, "<a:t>87%</a:t>", "<a:t>87.8%</a:t>", w)
    x = set_text(x, w, ("Synthetic history: 36,000 tickets built to match the case’s misroute rates (5,400 held out), re-measured on "
                        "company history in week 2. Real-data check: on 47,837 public IT tickets with 8 broad labels (not our 11 "
                        "types) the same model scores 86.7% accuracy and 86.7% macro-F1 and routes 69.1% on its own at 96.3% "
                        "precision; lower because the labels overlap. Prototype: Java, Python and React; 416 automated tests, all "
                        "passing."), name="Text 13")
    x = set_text(x, w, "Technical terms in plain words", name="Text 16")
    x = set_text(x, w, [f"{t}: {d}" for t, d in GLOSSARY], name="prototype list", sz=1000)
    return x


def chart_names(xml: str, title_old: str, title_new: str, names: list[tuple[str, str]]) -> str:
    xml = once(xml, f"<a:t>{esc(title_old)}</a:t>", f"<a:t>{esc(title_new)}</a:t>", "chart")
    for old, new in names:
        xml = once(xml, f"<c:v>{esc(old)}</c:v>", f"<c:v>{esc(new)}</c:v>", "chart")
    return xml


def embedded(data: bytes, names: list[tuple[str, str]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as zi, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zo:
        for it in zi.infolist():
            d = zi.read(it.filename)
            if it.filename in ("xl/sharedStrings.xml", "xl/tables/table1.xml"):
                s = d.decode("utf-8")
                for old, new in names:
                    s = s.replace(esc(old), esc(new))
                d = s.encode("utf-8")
            zo.writestr(it, d)
    return buf.getvalue()


def deck_part(name: str, data: bytes) -> bytes:
    if name == "ppt/embeddings/Microsoft_Excel_Worksheet2.xlsx":
        return embedded(data, CHART2_NAMES)
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    m = re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name)
    if m:
        i = int(m.group(1))
        edit = {2: slide2, 3: slide3, 4: slide4, 5: slide5, 6: slide6, 7: slide7, 9: slide9}.get(i)
        if edit:
            x = edit(x)
        if i in KICKERS:
            x = add_kicker(x, name, *KICKERS[i])
    elif name == "ppt/charts/chart1.xml":
        x = once(x, "<a:t>Ticket-hours per week (volume × avg. resolution)</a:t>", "<a:t>Hours spent per week, by request type</a:t>", name)
    elif name == "ppt/charts/chart2.xml":
        x = chart_names(x, "Company-wide mean resolution (h), vs the stated 18 h", "Company average resolution time (hours)", CHART2_NAMES)
    else:
        n = re.fullmatch(r"ppt/notesSlides/notesSlide(\d+)\.xml", name)
        if n and int(n.group(1)) in NOTES:
            x = notes_edit(x, NOTES[int(n.group(1))])
    return x.encode("utf-8")


# ----------------------------------------------------------------------------- report
REPORT_EDITS = [
    (("Run a 12-week pilot on VPN access and Laptop performance. Both categories mix several intents owned by different resolver "
     "teams, which is the root cause the case points to; together they hold 25% of tickets but 31% of ticket-hours and 29% of "
     "misroutes. Route on what the employee writes (not on the category they pick) with a calibrated model that only auto-routes "
     "when it is provably precise, make every ticket arrive complete, and remove the waiting around the human approval without "
     "removing the approval. Projected pilot result: VPN 20 h → 8.5 h and Laptop 22 h → 11.0 h (P50). Judged by a randomised A/B "
     "test, not a before/after story."),
     ("Run a 12-week pilot on VPN access and Laptop performance. Both mix requests that belong to different teams, which is the "
     "root cause the case points to; together they hold 25% of tickets but 31% of ticket hours and 29% of misroutes. Route on "
     "what the employee writes, not on the category they pick, with a simple, explainable model that acts on its own only when "
     "it is very likely right; make every ticket arrive complete; and remove the waiting around the human approval, not the "
     "approval. Likely pilot result: VPN 20 h → 8.5 h and Laptop 22 h → 11.0 h, judged by a randomised A/B test rather than a "
     "before-and-after comparison.")),
    ("the company mean goes from the stated 18 h to about 8.8 h, with a 98.6% chance of being under 10 h (committed); expected 8.1 h",
     "the company average goes from the stated 18 h to about 8.8 h, with a 98.6% chance of being under 10 h (committed); likely 8.1 h"),
    ("44% of all ticket-hours; two categories alone cannot do this", "44% of all ticket hours; two categories alone cannot do this"),
    (("Each category is scored on the three objectives plus feasibility for 3 people in 3 months. Score = feasibility × (0.3 × "
     "misroutes + 0.3 × hours above the 10 h target + 0.2 × repeat contacts + 0.2), each min-max normalised; the + 0.2 is a floor, "
     "so a category with zero hours over target is not scored as zero impact, and multiplying by feasibility means a large but "
     "unworkable category cannot win on size. Feasibility is the only judgement input, written down and stress-tested by ±0.15."),
     ("Each category is scored on the three objectives and on how feasible it is for 3 people in 3 months: misroutes (weight 0.3), "
     "hours above the 10 h target (0.3) and repeat contacts (0.2), each rescaled to 0–1, plus a fixed 0.2 so a category with no "
     "hours over target still counts. The total is multiplied by feasibility, so a large but unworkable category cannot win on "
     "size. Feasibility is the only judgement input; we wrote it down and tested it by ±0.15. Exact formula: Appendix A.")),
    ("across 20,000 random weightings (Dirichlet), VPN + Laptop ranks first in 92% and is in the top three in 97%.",
     "across 20,000 random sets of weights, VPN + Laptop ranks first in 92% and is in the top three in 97%."),
    ("Routing a whole category to one team misroutes the other intents by construction.",
     "Routing a whole category to one team misroutes the other request types by design."),
    ("Because pilot scope is defined by the intent read from the text,", "Because the pilot is defined by the request type read from the text,"),
    ("Projection (20,000 Monte Carlo runs, every input a range): ", "Projection (every input a range, simulated 20,000 times): "),
    (("VPN 20 h → 8.5 h (P10–P90 7.3–9.7), Laptop 22 h → 11.0 h (9.7–12.4); misrouting 32% / 24% → ≤ 12% / 9% committed, 6.1% "
     "expected on real-ticket evidence."),
     ("VPN 20 h → 8.5 h likely (best realistic 7.3 h), Laptop 22 h → 11.0 h (9.7 h); misrouting 32% / 24% → ≤ 12% / 9% committed, "
     "6.1% likely on real-ticket evidence.")),
    ("Shadow the triage desk, 12 short interviews, then a Pareto of hours lost by cause.",
     "Shadow the triage desk, run 12 short interviews, then rank the causes by hours lost."),
    (("Calibrated text model routes only at ≥ 95% precision (Wilson lower bound) and ≥ 3 informative words; otherwise one "
     "clarifying question, then a person"),
     ("The model routes on its own only when it is at least 95% likely to be right (a cautious estimate) and the ticket has at "
     "least 3 informative words; otherwise one question, then a person")),
    ("A misroute costs ~10 h; a question costs seconds. Precision, not accuracy, is what employees feel",
     "A misroute costs ~10 h; a question costs seconds. Being right when we act matters more than routing everything"),
    ("provisioning runs only after a human yes", "access is set up only after a person says yes"),
    ("Why a calibrated text model, not keyword rules or an LLM. ", "Why a simple, explainable model, not keyword rules or an LLM. "),
    (("Keyword rules cannot tell “VPN slow” from “laptop slow” or survive typos, so they remain only as hard overrides (security, "
     "hardware). An LLM is unnecessary: short texts, 11 known request types, data that must stay on-premises, and every decision "
     "must be explainable to an agent. A TF-IDF ensemble with temperature scaling and per-intent thresholds meets that at ~1.3 ms "
     "per ticket on CPU. On history built to match the case it reaches 94.6% accuracy against a 96.6% ceiling (the rest is "
     "genuinely ambiguous text), auto-routes 84% of pilot tickets with 1.6–2.8% wrong team, and asks instead of guessing on the "
     "rest. These numbers are re-measured on real history in week 2 before anything routes automatically."),
     ("Keyword rules cannot tell “VPN slow” from “laptop slow” or cope with typos, so they stay only as hard overrides (security, "
     "hardware). An LLM is unnecessary: tickets are short, there are 11 known request types, data must stay on-premises, and every "
     "decision must be explainable to an agent. A simple word-pattern model meets that at ~1.3 ms per ticket on an ordinary CPU. "
     "On history built to match the case it reaches 94.6% accuracy against a 96.6% ceiling (the rest is genuinely ambiguous), "
     "routes 84.6% of pilot tickets on its own with 1.6–2.8% wrong team, and asks on the rest. On 47,837 real public tickets it "
     "routed 69.1% on its own at 96.3% precision. Week 2 re-measures all of this on company history before anything routes "
     "automatically.")),
    ("Routing when confident (≥ 95% precision, ≥ 3 informative words)", "Routing when confident (≥ 95% likely right, ≥ 3 informative words)"),
    ("Provisioning after a human approval (idempotent, audited)", "Setting up access after a person approves (safe to repeat, logged)"),
    (("provisioning refuses without an approved record); each category moves Legacy → Shadow → Assist → Auto and drops back to "
     "Assist automatically if live precision falls below 95%;"),
     ("access is never set up without an approved record); each category moves from today’s routing to a silent trial, then to "
     "agent-confirmed, then to automatic, and drops back automatically if live precision falls below 95%;")),
    ('<w:t xml:space="preserve">Expected</w:t>', '<w:t xml:space="preserve">Likely</w:t>'),
    ('<w:t xml:space="preserve">Stretch</w:t>', '<w:t xml:space="preserve">Best realistic</w:t>'),
    (("committed is what we promise (it holds in about 90% of simulations or under every evidence case); expected is the Monte "
     "Carlo P50 or the real-data midpoint; stretch is the P10 and never a promise. "),
     ("committed is what we promise (it holds in about 9 out of 10 simulations, or under every evidence case); likely is the "
     "middle estimate from the model or the real data; best realistic is the optimistic case, beaten only 1 time in 10, and "
     "never a promise. ")),
    ('<w:t xml:space="preserve">M2 expected </w:t>', '<w:t xml:space="preserve">M2 likely </w:t>'),
    (("weeks 7–12 run a 50/50 A/B test randomised by employee; 393 tickets per arm detect a 20% change in resolution time (CV 1, "
     "α 5%, power 80%), under one week per category."),
     ("weeks 7–12 run a 50/50 A/B test randomised by employee; 393 tickets per arm are enough to detect a 20% change in "
     "resolution time, under one week per category (method: Appendix A).")),
    ("Build; shadow mode on live tickets (model suggests, nobody sees)", "Build; run silently on live tickets (model suggests, nobody sees)"),
    ("Offline precision ≥ 95% on real history", "At least 95% routed correctly on real history"),
    ("Precision-bound thresholds; ask or send to triage; auto-drop to Assist below 95%",
     "Strict confidence rule; ask or send to triage; fall back to agent-confirmed below 95%"),
    ("routing on intent removes 50–75% of misroutes", "routing on the request text removes 50–75% of misroutes"),
    ("Company mean including the 0.95 h gap (Monte Carlo P50, probability of &lt; 10 h):",
     "Company average including the 0.95 h gap (likely value and chance of &lt; 10 h):"),
    (("Committed: 8.8 h by month 6 (plan C, P50, 98.6% below 10 h). Expected: 8.1 h by month 9 (P50). Stretch: 7.4 h (P10). "
     "Floor: 4.4 h (P10–P90 3.8–5.1), the company mean with zero misroutes and zero waiting, which leaves hands-on work, self-fix "
     "time, the approval decision and the 0.95 h gap. Plan D reaches 8.1 h three months sooner and fits the same team (12 of 13 "
     "weeks, 62% of capacity), but it needs all five wave-2 intents and the triage-desk change in one wave, so plan C stays the "
     "commitment and D is upside."),
     ("Committed: 8.8 h by month 6 (plan C, likely value, 98.6% chance below 10 h). Likely: 8.1 h by month 9. Best realistic: "
     "7.4 h. Floor: 4.4 h, the company average with no misroutes and no waiting; what remains is hands-on work, self-fix time, "
     "the approval decision and the 0.95 h gap. Plan D (Other / unclear in wave 2) reaches 8.1 h three months sooner, but needs "
     "all five wave-2 request types and a triage-desk change in one wave, so plan C stays the commitment and D is upside "
     "(details: Appendix A).")),
    # appendix: carry the numbers that left the body
    ("plus the approval decision (0.1–0.5 h) and the 0.95 h gap: 4.4 h (midpoints 4.4 h).",
     ("plus the approval decision (0.1–0.5 h) and the 0.95 h gap: 4.4 h likely, range 3.8–5.1 h (midpoints 4.4 h). Plan D (Other / "
     "unclear in wave 2): 8.1 h at month 6 against 8.8 h for plan C; same team, 12 of 13 weeks, 62% of capacity.")),
    ("committed is the stop rule. Expected −84% (P10 −76%).", "committed is the stop rule. Likely −84%, best realistic −91%, low end −76%."),
    ("Committed −30%, below the P10 (−43%), because", "Committed −30%, below the low end (−43%), because"),
    ("86.6% auto-routed at 99.2% team precision overall; pilot scope 84.3% auto-routed", "86.7% auto-routed at 99.2% team precision overall; pilot scope 84.6% auto-routed"),
    ("87% of pilot-type tickets hidden in “Other” caught", "87.8% of pilot-type tickets hidden in “Other” caught"),
]


def report_edits(x: str) -> str:
    x = once(x, '<w:t xml:space="preserve">3.9% · 5.9%</w:t>', f'<w:t xml:space="preserve">{M3_BEST}</w:t>', "report")
    for old, new in REPORT_EDITS:
        x = once(x, old, new, "report")
    # M4 in the section 6 table: one merged cell in plain words instead of -84% / -91%
    i = x.find('<w:t xml:space="preserve">−84%</w:t>')
    row_s, row_e = x.rfind("<w:tr>", 0, i), x.find("</w:tr>", i) + len("</w:tr>")
    row = x[row_s:row_e]
    cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.DOTALL)
    likely = cells[3].replace('<w:t xml:space="preserve">−84%</w:t>',
                              '<w:t xml:space="preserve">large drop expected (model; measured week 1)</w:t>')
    w3 = int(re.search(r'<w:tcW w:type="dxa" w:w="(\d+)"/>', cells[3]).group(1))
    w4 = int(re.search(r'<w:tcW w:type="dxa" w:w="(\d+)"/>', cells[4]).group(1))
    likely = likely.replace(f'<w:tcW w:type="dxa" w:w="{w3}"/>', f'<w:tcW w:type="dxa" w:w="{w3 + w4}"/><w:gridSpan w:val="2"/>', 1)
    if "−91%" not in cells[4]:
        sys.exit("report: M4 best-realistic cell not found")
    x = x[:row_s] + row.replace(cells[3] + cells[4], likely) + x[row_e:]

    # Appendix A5: technical terms in plain words, before Appendix B
    h2 = re.search(r"<w:p><w:pPr><w:pStyle w:val=\"Heading2\"/></w:pPr>", x).group(0)
    b = x.find("A/B size: </w:t>")
    bs = x.rfind("<w:p>", 0, b)
    bullet_ppr = re.match(r"<w:p>(<w:pPr>.*?</w:pPr>)", x[bs:], re.DOTALL).group(1)
    block = f'{h2}<w:r><w:t xml:space="preserve">A5 · Technical terms in plain words</w:t></w:r></w:p>'
    for term, d in GLOSSARY:
        block += (f'<w:p>{bullet_ppr}<w:r><w:rPr><w:b/><w:bCs/></w:rPr><w:t xml:space="preserve">{esc(term)}: </w:t></w:r>'
                  f'<w:r><w:t xml:space="preserve">{esc(d)}</w:t></w:r></w:p>')
    i = x.find("Appendix B · Defending")
    x = x[:x.rfind("<w:p>", 0, i)] + block + x[x.rfind("<w:p>", 0, i):]
    return x


def rewrite(path: Path, edit) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / path.name
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                zout.writestr(item, edit(item.filename, zin.read(item.filename)))
        shutil.copyfile(out, path)


def main() -> None:
    rewrite(DECK, deck_part)
    rewrite(REPORT, lambda n, d: report_edits(d.decode("utf-8")).encode("utf-8") if n == "word/document.xml" else d)
    words = {k: len(v.split()) for k, v in NOTES.items()}
    print("notes words", words, "total", sum(words.values()), f"= {sum(words.values()) / 140:.2f} min")


if __name__ == "__main__":
    main()

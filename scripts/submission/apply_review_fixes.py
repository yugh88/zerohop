"""Fixes from the independent panel review, applied after apply_clarity.py (clarity only, no new analysis).

Run from the repo root:
    python scripts/submission/apply_clarity.py && python scripts/submission/apply_review_fixes.py

- One meaning of "committed" everywhere: the company commitment is "under 10 h by month 6";
  8.8 h is the likely value. Chart lines are named plan C (likely) and plan D (best realistic case).
- The quickest-first queue order and approve-from-notification levers are stated to be in the pilot.
- Hypotheses are labelled as hypotheses (slide 2, report); the real-data check is labelled as a
  public set with different labels.
- KPI table cells come straight from the workbook (unambiguous labels, "both" where one value).
- One name per phase (Silent, Assist, Auto); one analyst plus a team lead as second rater;
  15-31% of tickets get a question.
- Undefined terms defined (plan C/D, 11 request types, best possible accuracy); missing formula inputs
  listed on appendix slide A; feasibility reasons, week-2 go/no-go, week-12 rule, two missing risks,
  the cheaper alternative and the 24 h escalation backstop stated in the report.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_clarity as ac

BOOK = ac.BOOK
WB = openpyxl.load_workbook(BOOK, data_only=True)
KPI = [[WB["KPI_Tiers"].cell(r, c).value for c in range(1, 6)] for r in range(5, 11)]
FEAS = [(WB["Scoring"][f"A{r}"].value, WB["Scoring"][f"H{r}"].value, WB["Scoring"][f"K{r}"].value) for r in range(5, 13)]

CHART2 = [("Committed path (plan C)", "Plan C, likely"), ("Best realistic (plan D)", "Plan D, best realistic case")]

NOTE_EDITS = {
    2: [("about 96,000 hours a week,", "about 96,000 of 216,000 hours a week at the stated 18-hour average,"),
        (("The root cause I expect is that each category covers several teams. VPN access, for example, mixes new access, "
         "connection faults and MFA problems, which three different teams handle."),
         ("My main hypothesis is that each category covers several teams. VPN access, for example, may mix new access, "
         "connection faults and MFA problems, which would sit with three teams; discovery tests that first.")),
        (("One word on the baseline: the case says 18 hours, but the table averages 17.05. I keep the 18 and never claim to "
         "remove the missing 0.95 hours, which is the stricter reading. "),
         "The case says 18 hours but the table averages 17.05; I keep 18 and never claim the missing 0.95 hours. ")],
    3: [("meaning what three people can really deliver in three months,", ("my judgement of what three people can deliver in "
         "three months, with the reason for each value in the report appendix,")),
        (("Third, together they teach both patterns the rollout needs. VPN needs a human approval, so it teaches us to automate "
         "around that, and software and finance access reuse it later. Laptop needs no approval, so it teaches guided fixes "
         "and diagnostics."),
         "Third, they teach both rollout patterns: VPN needs a human approval, and laptop needs guided fixes."),
        ("The likely result for the pilot is", ("With quickest-first queue order and approval from the notification, both part "
         "of the pilot, the likely result is"))],
    4: [("from the assignment history, to see each hand-off and to measure the true baseline.", "from the assignment history."),
        (", because each fix only helps one of those.", "."),
        ("Two analysts label 400 misroutes by cause and check each other's labels.",
         "The analyst and a team lead label 400 misroutes by cause, separately, and compare."),
        ("and every correction an agent makes teaches the model each week.",
         ("and every correction teaches the model each week. Routing is the enabler, not the whole gain: most hours come from "
         "self-fixes, complete tickets and shorter waits, and all of them need the ticket in the right place.")),
        (("a large language model costs more and cannot show its reasons. Tested on 47,837 real public tickets, our simple model "
         "routed 69% on its own, and 96% of those went to the right place."),
         ("a large language model is harder to explain and audit. On a public set of 47,837 real tickets with different labels, "
         "our simple model routed 69% on its own, and 96% of those were right."))],
    5: [("first silently, then with agents confirming, and only then automatically,", ("silent first, then Assist, where staff "
         "confirm, then Auto,"))],
    6: [(("In weeks three and four we build and run silently next to today's process. In weeks five and six agents confirm the "
         "suggestions. In weeks seven to twelve the new flow runs for half of the employees, chosen at random,"),
         ("In weeks three and four we build and run a silent trial. In weeks five and six, the Assist phase, staff confirm the "
         "suggestions. In weeks seven to twelve the Auto phase runs for half of the employees, chosen at random,")),
        ("Committed is what I promise.", ("Committed is what I promise: it holds in nine out of ten simulations or under every "
         "evidence case.")),
        ("we go back to agents confirming the same day", "we go back to Assist the same day")],
    7: [("the risks and plan B.", "the risks and the fallbacks."),
        (("The hero number is 8.8 hours by month six. That is what I commit to, with a 98.6% chance of being under 10. The "
         "likely value is 8.1 hours by month nine,"),
         ("If wave two follows the pilot, I commit to under 10 hours by month six. Under plan C, which brings every concrete category in by then, the likely "
         "value is 8.8 hours, and 98.6% of simulations land under 10 with my assumed ranges. By month nine it is 8.1 hours,")),
        (("Wave two reuses the two pilot patterns for every other concrete category: about 2.7 person-weeks and 4 weeks per "
         "category, two at a time, so the same three people finish in 12 of 13 weeks, plus about 14 h from each team lead."),
         ("Wave two reuses both pilot patterns: about 2.7 person-weeks and 4 weeks per category, two at a time, so the same "
         "three people finish in 12 of 13 weeks, plus about 14 h from each team lead.")),
        ("Once both pilot categories are fully switched on, they save about 33,800 waiting hours and 530 hand-offs a week. ",
         "Fully switched on, the pilot categories save about 33,800 waiting hours and 530 hand-offs a week. ")],
}


def table_cells_pptx(x: str) -> str:
    t0, t1 = x.find("<a:tbl>"), x.find("</a:tbl>")
    tbl = x[t0:t1]
    rows = re.findall(r'<a:tr h="\d+">.*?</a:tr>', tbl, re.DOTALL)
    new_tbl = tbl
    for ri, row in enumerate(rows[1:7]):
        cells = re.findall(r"<a:tc[^>]*>.*?</a:tc>", row, re.DOTALL)
        new_row = row
        for ci in range(1, 5):
            if ri == 3 and ci >= 3:  # M4 likely / best realistic stay in plain words (merged cell)
                continue
            cell = cells[ci]
            new_row = new_row.replace(cell, re.sub(r"<a:t>[^<]*</a:t>", f"<a:t>{ac.esc(KPI[ri][ci])}</a:t>", cell, count=1), 1)
        new_tbl = new_tbl.replace(row, new_row, 1)
    return x[:t0] + new_tbl + x[t1:]


def deck(name: str, data: bytes) -> bytes:
    if name == "ppt/embeddings/Microsoft_Excel_Worksheet2.xlsx":
        return ac.embedded(data, CHART2)
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    w = name
    if name == "ppt/slides/slide2.xml":
        x = ac.once(x, "<a:t>Categories mix teams, so a quarter of tickets bounce</a:t>",
                    "<a:t>A quarter of tickets reach the wrong team first</a:t>", w)
        x = ac.once(x, "<a:t>Reaching 10 h means cutting 44% of all hours.</a:t>",
                    "<a:t>Reaching 10 h means cutting 44% of ticket hours.</a:t>", w)
        x = ac.set_text(x, w, "Hypothesis: each category covers several teams, e.g. ‘VPN access’ may mix new access, connection "
                              "faults and MFA.", name="Text 19")
    elif name == "ppt/charts/chart1.xml":
        x = ac.once(x, "<a:t>Hours spent per week, by request type</a:t>", "<a:t>Ticket hours per week (tickets × average hours open)</a:t>", w)
    elif name == "ppt/slides/slide3.xml":
        x = ac.set_text(x, w, "Case table, weekly. Feasibility = judgement (reasons: report Appendix A).", text="Source: case table")
        x = ac.set_text(x, w, "of 20,000 random weightings put this pair on top.", text="of 20,000 random weightings")
        x = ac.set_text(x, w, "Biggest pain", text="Biggest concrete pain")
        x = ac.set_text(x, w, "Both rollout patterns", text="Teaches both rollout patterns")
    elif name == "ppt/slides/slide4.xml":
        for old, new in (("Split the time", "Time by stage"), ("Before any agent", "Self-help first"),
                         ("Human yes first", "Human approval first"), ("Only if 95% sure", "Only if ≥ 95% sure")):
            x = ac.once(x, f"<a:t>{old}</a:t>", f"<a:t>{ac.esc(new)}</a:t>", w)
        x = ac.set_text(x, w, "Rules confuse ‘VPN slow’ and ‘laptop slow’; an LLM is hard to audit. On 47,837 public tickets "
                              "(other labels): 69% routed, 96% correctly.", name="Text 50")
    elif name == "ppt/slides/slide5.xml":
        x = ac.set_text(x, w, ["Routing when ≥ 95% sure", "Guided fixes, read-only checks", "Approval reminders and escalation",
                               "Access set-up after a yes", "Auto-close at 72 h, one-click reopen"], name="Automated list", sz=1800)
        x = ac.once(x, "<a:t>Hardware and security incidents</a:t>", "<a:t>Hardware swaps, security incidents</a:t>", w)
        x = ac.once(x, "<a:t>Separation of duties in code</a:t>", "<a:t>Separation of duties</a:t>", w)
        x = ac.once(x, "<a:t>Silent, then confirmed, then automatic</a:t>", "<a:t>Silent → Assist → Auto</a:t>", w)
    elif name == "ppt/slides/slide6.xml":
        for old, new in (("Build; run silently alongside", "Build; Silent trial"), ("Agents confirm suggestions", "Assist: staff confirm"),
                         ("Live for half of employees", "Auto for half of employees")):
            x = ac.once(x, f"<a:t>{old}</a:t>", f"<a:t>{new}</a:t>", w)
        x = table_cells_pptx(x)
        for old, new in (("Owns process, content and go / no-go", "Owns process and go / no-go"),
                         ("Routing, integrations, weekly retraining", "Routing, integrations, retraining"),
                         ("Data, measures, A/B analysis", "Measures, A/B analysis")):
            x = ac.once(x, f"<a:t>{old}</a:t>", f"<a:t>{new}</a:t>", w)
        x = ac.set_text(x, w, "Committed holds in 9 of 10 simulations or every evidence case (M4 stop rule, M6 target). Scale if "
                              "M1–M2 hit it; stop if misrouting has not halved (16% · 12%).", name="Text 28")
    elif name == "ppt/slides/slide7.xml":
        x = ac.once(x, "<a:t>RISKS AND TRADE-OFFS · TASK 6</a:t>", "<a:t>PATH TO TARGET, RISKS AND TRADE-OFFS · TASK 6</a:t>", w)
        x = ac.once(x, "<a:t>We commit to 8.8 hours by month six, with a plan B</a:t>",
                    "<a:t>Under 10 h by month 6 if wave 2 follows (plan C)</a:t>", w)
        x = ac.set_text(x, w, "Committed: under 10 h by month 6", name="Text 2")
        x = ac.set_text(x, w, ("Plan C brings all concrete categories in by month 6 (wave 2 = months 4\u20136): likely 8.8 h, then "
                               "8.1 h at month 9. Plan D also adds Other: best realistic 7.4 h. Floor: 4.4 h.").replace(" h", "\u00a0h"),
                        name="Text 3")
        for old, new in (("fall back to agent-confirmed", "fall back to Assist"), ("agents confirm first", "Assist first"),
                         ("Back to agent-confirmed, stop auto-close", "Back to Assist, stop auto-close")):
            x = re.sub(re.escape(old), new, x, count=1) if x.count(old) == 1 else sys.exit(f"{w}: {old!r}")
    elif name == "ppt/charts/chart2.xml":
        for old, new in CHART2:
            x = ac.once(x, f"<c:v>{ac.esc(old)}</c:v>", f"<c:v>{ac.esc(new)}</c:v>", w)
    elif name == "ppt/slides/slide8.xml":
        x = ac.once(x, "<a:t>Offline eval wk 2; shadow wk 3–4</a:t>", "<a:t>Offline check wk 2; Silent trial wk 3–4</a:t>", w)
        x = ac.once(x, "<a:t>Approval wait share · cut (v1 / v1.1)</a:t>", "<a:t>Approval wait: share · cut (core / + notification)</a:t>", w)
        x = ac.set_text(x, w, [("v1 = core flow · v1.1 = core flow + quickest-first queue order + approve-from-notification (both in "
                               "the pilot) · 20,000 simulation runs"),
                               ("Also used: privileged share p (VPN 50–70%); self-fix time 0.3–1.0 h (0.65 midpoint); at least 0.5 h "
                               "per handled ticket; Other holds pilot-type tickets in proportion to volume (~30%); 10–20 min per "
                               "re-triage.")], text="v1 = core design")
    elif name == "ppt/slides/slide9.xml":
        x = ac.once(x, "<a:t>intent accuracy · ceiling of this data 96.6%</a:t>",
                    "<a:t>request-type accuracy · best possible on this data 96.6%</a:t>", w)
        x = ac.set_text(x, w, ["of pilot tickets routed automatically", "1.6–2.8% of those wrong (today 32% of all)"],
                        text="of pilot tickets auto-routed")
        x = ac.once(x, "(not our 11 types)", "(not our 11 request types, the 8 case categories split by what the ticket is about)", w)
    else:
        m = re.fullmatch(r"ppt/notesSlides/notesSlide(\d+)\.xml", name)
        if m and int(m.group(1)) in NOTE_EDITS:
            for old, new in NOTE_EDITS[int(m.group(1))]:
                x = ac.once(x, ac.esc(old).replace("'", "&apos;") if ac.esc(old).replace("'", "&apos;") in x else ac.esc(old),
                            ac.esc(new), name)
    return x.encode("utf-8")


REPORT_EDITS = [
    ("which is the root cause the case points to;", "which is our main hypothesis;"),
    (("the company average goes from the stated 18 h to about 8.8 h, with a 98.6% chance of being under 10 h (committed); likely "
     "8.1 h by month 9,"),
     ("the company average falls from the stated 18 h to below 10 h by month 6 (committed; likely 8.8 h, below 10 h in 98.6% of "
     "simulations under our assumed ranges) and to a likely 8.1 h by month 9,")),
    ("96,000 of 216,000 a week", "96,000 of 216,000 (12,000 × 18 h) a week"),
    ("Exact formula: Appendix A.", "Exact formula and the reason for each feasibility value: Appendix A."),
    (("“VPN access” mixes new access (Identity &amp; Access), connection faults (Network Ops) and MFA; “Laptop performance” mixes "
     "slowness, hardware faults and full disks."),
     ("we expect “VPN access” to mix new access, connection faults and MFA, and “Laptop performance” to mix slowness, hardware "
     "faults and full disks, each likely owned by different teams (discovery confirms this).")),
    ("6.1% likely on real-ticket evidence.", ("6.1% likely on real-ticket evidence. The pilot includes quickest-first queue order "
     "and approval from the notification.")),
    ("Two analysts, agreement score reported.", "The analyst and a resolver-team lead label separately; agreement is reported."),
    ("Six steps; each one exists because it removes a measured cause of misrouting or delay.",
     ("Six steps; each one exists because it removes a measured cause of misrouting or delay. Routing on the text is the enabler "
     "rather than the whole gain: most hours saved come from self-fixes, complete tickets and shorter approval and queue waits, "
     "which all need the ticket to reach the right place first.")),
    ("escalation at 24 h; access is set up", "escalation at 24 h as a backstop for slow approvals; access is set up"),
    ("there are 11 known request types, data must stay on-premises,",
     ("there are 11 known request types (the 8 case categories split by what the ticket is about), company data should stay "
     "on-premises (assumed policy),")),
    ("before anything routes automatically.", ("before anything routes automatically. The cheaper alternative, a redesigned "
     "category form, is compared in discovery; it still asks employees to know which team owns what, which is what fails today "
     "(30% of misroutes are filed as “Other”).")),
    ("each category moves from today’s routing to a silent trial, then to agent-confirmed, then to automatic,",
     "each category moves from today’s routing through Silent (model suggests, nobody sees), Assist (staff confirm) and Auto,"),
    ("committed is what we promise (it holds in about 9 out of 10 simulations, or under every evidence case);",
     "committed is what we promise, set so it holds in at least 9 out of 10 simulations or under every evidence case;"),
    ("scale-up floor at least halved.", ("we scale when M1–M2 meet the committed level and M4 is no worse, and stop if "
     "misrouting has not at least halved (16% · 12%).")),
    ("Go / no-go; effort split agreed with team leads", ("Go if more than half of the 400 labelled misroutes trace to coarse "
     "categories; effort split agreed with team leads")),
    ("Assist: agents confirm or correct suggestions", "Assist: staff confirm or correct suggestions"),
    ("Week-12 decision: scale, adjust or stop", ("Scale if M1–M2 meet committed and M4 is no worse; stop if misrouting has not "
     "halved; otherwise adjust within wave-2 time")),
    ("fall back to agent-confirmed below 95%", "fall back to Assist below 95%"),
    ("Committed: 8.8 h by month 6 (plan C, likely value, 98.6% chance below 10 h). Likely: 8.1 h by month 9.",
     ("Committed, if wave 2 follows the pilot: below 10 h by month 6 (plan C; likely 8.8 h, below 10 h in 98.6% of simulations "
     "under our assumed ranges). Likely by month 9: 8.1 h.")),
    ("Best realistic: 7.4 h.", "Best realistic (plan D, optimistic case): 7.4 h."),
    ("Offline evaluation week 2; shadow weeks 3–4", "Offline check week 2; Silent trial weeks 3–4"),
    ("build and shadow 1, Assist 2", "build and Silent trial 1, Assist 2"),
    ("2 at a time: all 5 in 12 of 13 weeks at 52% of capacity,",
     "2 at a time: all 5 in 12 of 13 weeks at 52% of the capacity left after one person runs the live categories,"),
    ("Approval wait share (w) · cut (c), v1 / v1.1", "Approval wait share (w) · cut (c), core / + notification"),
    (("all 5 in 12 of 13 weeks at 52% of capacity, plus about 14 h per resolver team lead (Rollout sheet). It also adds "
     "quickest-first queue order"),
     ("all 5 in 12 of 13 weeks at 52% of the capacity left after one person runs the live categories, plus about 14 h per "
     "resolver team lead (Rollout sheet). Like the pilot, it uses quickest-first queue order")),
    ("asking one question on ~15% of tickets instead of risking 10 h misroutes;",
     ("asking one question on the 15–31% of tickets the model is unsure about (synthetic vs real data) instead of risking 10 h "
     "misroutes;")),
    ("8.1 h at month 6 against 8.8 h for plan C; same team, 12 of 13 weeks, 62% of capacity.",
     ("8.1 h at month 6 against 8.8 h for plan C; same team, 12 of 13 weeks, 62% of capacity. Also used: privileged share p "
     "(VPN 50–70%); self-fix time 0.3–1.0 h (0.65 midpoint); at least 0.5 h per handled ticket; Other holds pilot-type tickets "
     "in proportion to volume (~30%); 10–20 min per re-triage. Other scores 0.2 for the pilot "
     "because it has no single owner or fix to build; by wave 2 every concrete type is live, so its tickets are routed by what "
     "they say and only the rest goes to triage.")),
    ("committed is the planning-model P50 and above the real-data high case (7.1%).",
     "committed sits above every evidence case (real-data high case 7.1%) and equals the cautious planning model's middle value."),
    ("(ml-service/results/real_eval.json)", "(Evidence sheet of the workbook)"),
    # "plan B" was ambiguous next to rollout option B: the risk responses are called fallbacks
    ("8. Task 6 · Risks, assumptions and plan B", "8. Task 6 · Risks, assumptions and fallbacks"),
    ('<w:t xml:space="preserve">Plan B</w:t>', '<w:t xml:space="preserve">Fallback</w:t>'),
    # keep the body within 5 pages: detail that already lives in the appendix leaves the body
    ("Stack: </w:t>", "Fallback: </w:t>"),
    (("Java 21 / Spring Boot workflow service, Python model service with automatic fallback to today’s routing, PostgreSQL with "
     "an event outbox; the prototype already runs end to end."),
     "if the model service is down, routing returns to today’s process; a working prototype exists (Appendix C)."),
    (" (2.4–4.7 agent FTE at 10–20 minutes per hand-off)", ""),
    (" Company-wide, misrouting falls from 24.4% to 9.7% by month 6 under plan C.", ""),
    ("spans Password reset's 8% to between Email and Travel.", ("spans Password reset's 8% to between Email and Travel. "
     "Company-wide, misrouting falls from 24.4% to 9.7% by month 6 under plan C.")),
    ("A simple word-pattern model meets that at ~1.3 ms per ticket on an ordinary CPU. ", ""),
    ("against a 96.6% ceiling (the rest is genuinely ambiguous), routes", "against a 96.6% ceiling, routes"),
    ("; what remains is hands-on work, self-fix time, the approval decision and the 0.95 h gap", ""),
    (" (synthetic vs real data)", ""),
    (("a misroute adds 6–14 h; routing on the request text removes 50–75% of misroutes; complete fields plus diagnostics cut "
     "handling 10–25%; approval waiting is 35–55% of VPN time; 12–25% of VPN and 20–40% of laptop tickets are fixable without "
     "an agent."), "a misroute adds 6–14 h and routing on the text removes 50–75% of misroutes; the other ranges are in Appendix A."),
]


def report(data: bytes) -> bytes:
    x = data.decode("utf-8")
    for old, new in REPORT_EDITS:
        x = ac.once(x, old, new, "report")
    # KPI table cells from the workbook
    i = x.find("Measure (VPN · Laptop, treatment arm)")
    t0, t1 = x.rfind("<w:tbl>", 0, i), x.find("</w:tbl>", i)
    tbl = x[t0:t1]
    rows = re.findall(r"<w:tr>.*?</w:tr>", tbl, re.DOTALL)
    new_tbl = tbl
    for ri, row in enumerate(rows[1:7]):
        cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.DOTALL)
        new_row = row
        for ci in range(1, len(cells)):
            if ri == 3 and ci >= 3:
                continue
            new_row = new_row.replace(cells[ci], re.sub(r'(<w:t xml:space="preserve">)[^<]*(</w:t>)',
                                                        rf"\g<1>{ac.esc(KPI[ri][ci])}\g<2>", cells[ci], count=1), 1)
        new_tbl = new_tbl.replace(row, new_row, 1)
    x = x[:t0] + new_tbl + x[t1:]
    # two missing risks, cloned from the last risk row
    i = x.find("Agents or employees do not")
    rs, re_ = x.rfind("<w:tr>", 0, i), x.find("</w:tr>", i) + len("</w:tr>")
    row = x[rs:re_]
    texts = re.findall(r'<w:t xml:space="preserve">([^<]*)</w:t>', row)
    add = ""
    for risk, mitigation in (("Ticket text holds personal data",
                              "Emails and phone numbers masked before the model; data stays on company servers; access logged"),
                             ("Triage desk overloaded or staff worried",
                              "Size the triage queue in discovery; Assist first; involve team leads and staff representatives from week 1")):
        r = row
        for t, new in zip(texts[:2], (risk, mitigation)):
            r = r.replace(f">{t}<", f">{ac.esc(new)}<", 1)
        add += r
    x = x[:re_] + add + x[re_:]
    # feasibility reasons in appendix A2, after the selection-score bullet
    _s, e, ppr = ac_paragraph(x, "Selection score: </w:t>")
    body = "; ".join(f"{n} {v:.1f} ({reason[0].lower() + reason[1:]})" for n, v, reason in FEAS) + "."
    x = x[:e] + (f'<w:p>{ppr}<w:r><w:rPr><w:b/><w:bCs/></w:rPr><w:t xml:space="preserve">Feasibility (our judgement): </w:t></w:r>'
                 f'<w:r><w:t xml:space="preserve">{ac.esc(body)}</w:t></w:r></w:p>') + x[e:]
    return x.encode("utf-8")


def ac_paragraph(x: str, anchor: str) -> tuple[int, int, str]:
    i = x.find(anchor)
    if i < 0 or x.count(anchor) != 1:
        sys.exit(f"report: anchor {anchor!r} not unique")
    s = x.rfind("<w:p>", 0, i)
    e = x.find("</w:p>", i) + len("</w:p>")
    ppr = re.match(r"<w:p>(<w:pPr>.*?</w:pPr>)?", x[s:e], re.DOTALL).group(1) or ""
    return s, e, ppr


def main() -> None:
    ac.rewrite(ac.DECK, deck)
    ac.rewrite(ac.REPORT, lambda n, d: report(d) if n == "word/document.xml" else d)
    print("review fixes applied")


if __name__ == "__main__":
    main()

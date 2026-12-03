"""v1.5: one self-contained deck (cover + 6 main + 2 appendix slides), built from the v1.4.3 deck.

The brief allows a PowerPoint or a Word document, so the deck is the whole submission. This script:
- removes every pointer to files that are not submitted (report, workbook, README) from slide text and notes,
  replacing each with the content itself or with Appendix A / B;
- brings in what only the report held: feasibility reasons (slide 3 notes), the options for Task 3 (slide 4 notes),
  the major risks with mitigations (slide 7), the key formulas and the full assumption table (slide 8);
- raises the slide 4 chart text from 9 pt to 10 pt (nothing under 10 pt on main slides; no font is made smaller);
- keeps the main-slide notes (slides 1-7) at or under 1,550 words by cutting words, not content.
Every number comes from the v1.4.3 deck, the case table or analysis/results/*.json; none is new.

    python scripts/submission/build_deck_v15.py  ->  submission/deck_v1.5/ZeroHop_CaseStudy1_Deck_v1.5.pptx
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from apply_clarity import EMU, delete, esc, find, once, replace_shape, rewrite
from apply_evidence import edit_table, notes_whole

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "submission/final/ZeroHop_CaseStudy1_Deck.pptx"
OUT = ROOT / "submission/deck_v1.5/ZeroHop_CaseStudy1_Deck_v1.5.pptx"
LEV = json.loads((ROOT / "analysis/results/levers.json").read_text())
PLAN = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())
NOTES_MAX = 1550

# case table (Case_Data), weekly
VOL = {"vpn": 1600, "laptop": 1400}
HOURS_TODAY = {"vpn": 20, "laptop": 22}


# ============================================================================= helpers
def frame(x: str, name: str) -> re.Match:
    m = re.search(rf'<p:graphicFrame>(?:(?!</p:graphicFrame>).)*name="{name}".*?</p:graphicFrame>', x, re.DOTALL)
    if not m:
        sys.exit(f"no graphicFrame {name}")
    return m


def set_xfrm(fr: str, x=None, y=None, w=None, h=None) -> str:
    g = re.search(r'<a:off x="(\d+)" y="(\d+)"/>\s*<a:ext cx="(\d+)" cy="(\d+)"/>', fr)
    vals = [int(v) for v in g.groups()]
    for i, v in enumerate((x, y, w, h)):
        if v is not None:
            vals[i] = round(v * EMU)
    return fr[:g.start()] + f'<a:off x="{vals[0]}" y="{vals[1]}"/><a:ext cx="{vals[2]}" cy="{vals[3]}"/>' + fr[g.end():]


def table_rows(fr: str) -> list[re.Match]:
    return list(re.finditer(r"<a:tr .*?</a:tr>", fr, re.DOTALL))


def set_grid(fr: str, widths: list[float]) -> str:
    grid = "".join(f'<a:gridCol w="{round(w * EMU)}"/>' for w in widths)
    return re.sub(r"<a:tblGrid>.*?</a:tblGrid>", f"<a:tblGrid>{grid}</a:tblGrid>", fr, count=1, flags=re.DOTALL)


def row_heights(fr: str, h: float) -> str:
    return re.sub(r'<a:tr h="\d+"', f'<a:tr h="{round(h * EMU)}"', fr)


def next_id(x: str) -> int:
    return max(int(i) for i in re.findall(r'<p:cNvPr id="(\d+)"', x)) + 1


def para(label: str, body: str, sz: int = 1200) -> str:
    def rpr(bold: bool, col: str) -> str:
        b = ' b="1"' if bold else ""
        return f'<a:rPr lang="en-US" sz="{sz}"{b} dirty="0"><a:solidFill><a:srgbClr val="{col}"/></a:solidFill></a:rPr>'

    return (f'<a:p><a:pPr indent="0" marL="0"><a:spcAft><a:spcPts val="400"/></a:spcAft><a:buNone/></a:pPr>'
            f'<a:r>{rpr(True, "B4532A")}<a:t>{esc(label)} </a:t></a:r><a:r>{rpr(False, "2A1E18")}<a:t>{esc(body)}</a:t></a:r>'
            f'<a:endParaRPr lang="en-US" sz="{sz}" dirty="0"/></a:p>')


# ============================================================================= numbers (all from the v1.4.3 sources)
SH = LEV["shapley_hours"]
SAVE_MID = LEV["pilot_saving_hours_midpoints"]
VPN_P50, LAP_P50 = 8.8, 13.0  # slide 3 / slide 8 table, plan_18h pilot P50 (v1.1), shown rounded on every slide
VALUE_ROUNDED = VOL["vpn"] * (HOURS_TODAY["vpn"] - VPN_P50) + VOL["laptop"] * (HOURS_TODAY["laptop"] - LAP_P50)
ZERO_PILOT = (12000 * 18 - 62800) / 12000
assert round(ZERO_PILOT, 1) == 12.8 and round(SAVE_MID) == 30384

FORMULAS = [
    ("Misrouted:", "2,924 / 12,000 = 24.4% a week; in Other 874 / 2,924 = 30%"),
    ("Pilot share:", "3,000 / 12,000 = 25% of tickets; 62,800 / 204,600 = 31% of hours"),
    ("To reach 10 h:", "(18 − 10) / 18 = 44% of all ticket hours"),
    ("Pilot alone:", f"(216,000 − 62,800) / 12,000 = {ZERO_PILOT:.1f} h, still above 10 h"),
    ("18 h baseline:", "table mean 17.05 h + 0.95 h unexplained, never reduced"),
    ("Score =", "feasibility × (0.3 misroutes + 0.3 hours over 10 h + 0.2 repeats + 0.2), each rescaled 0–1"),
    ("M2 =", "69.1% routed alone × 3.7% wrong + 30.9% left to people × 11.5% = 6.1%"),
    ("A/B:", "n = 2 (1.96 + 0.84)² CV² / effect² = 393 per arm (CV 1, effect 20%)"),
    ("Value:", (f"1,600 × (20 − 8.8) + 1,400 × (22 − 13.0) = {VALUE_ROUNDED:,.0f} h a week; at assumption midpoints "
               f"{SAVE_MID:,.0f} h = complete info {SH['info']:,.0f} + self-fix {SH['self_fix']:,.0f} + routing "
               f"{SH['routing']:,.0f} + queue {SH['queue']:,.0f} + approval {SH['approval']:,.0f}")),
    ("Hand-offs:", "848 misroutes × 62.5% = 530 avoided × 10–20 min = 2.4–4.7 support analyst FTE"),
    ("Floor:", f"hands-on work + self-fix + approval decision + 0.95 h = {PLAN['floor']['p50']:.1f} h"),
]

RISKS = [
    ("Noisy labels", "Analyst corrects 2,000 tickets; test on clean labels"),
    ("Confident errors", "Strict 95% rule: ask or triage; else back to Assist"),
    ("Approver delays", "One-click approval, 4 h reminder, backup, 24 h escalation"),
    ("Staff adoption", "Evidence on every decision; Assist first; staff in from week 1"),
    ("Integration delay", "Starts week 1; read-only until Auto in week 7"),
]


# ============================================================================= slides
def slide3(x: str) -> str:
    return once(x, "Feasibility = judgement (reasons: report Appendix A).",
                "Feasibility = judgement; reasons in notes.", "s3 caption")


def slide4_chart(x: str) -> str:
    return x.replace('sz="900"', 'sz="1000"')


def slide7(x: str) -> str:
    # shorter chart, then a five-row risk table under it (cloned from the fallback table's style)
    ch = frame(x, "path to target chart")
    x = x[:ch.start()] + set_xfrm(ch.group(0), h=2.3) + x[ch.end():]
    pb = frame(x, "plan b table").group(0)
    rows = table_rows(pb)
    head, body = rows[0].group(0), rows[2].group(0)
    risk = pb[:rows[0].start()] + head + body * len(RISKS) + pb[rows[-1].end():]
    risk = risk.replace('name="plan b table"', 'name="risk mitigations"', 1)
    risk = re.sub(r'<p:cNvPr id="\d+"', f'<p:cNvPr id="{next_id(x)}"', risk, count=1)
    risk = re.sub(r'<p14:modId [^>]*/>', "", risk)
    risk = set_grid(risk, [1.75, 4.55])
    risk = row_heights(risk, 0.27)
    risk = set_xfrm(risk, x=0.5, y=3.68, w=6.3, h=0.27 * (len(RISKS) + 1))
    x = x.replace(pb, pb + risk, 1)
    edits = {(0, 0): "Major risk", (0, 1): "Mitigation"}
    for i, (r, m) in enumerate(RISKS, start=1):
        edits[(i, 0)], edits[(i, 1)] = r, m
    x = edit_table(x, "risk mitigations", edits)
    # the "Other risks: report §8" row is now the table on the left
    rt = frame(x, "risk table").group(0)
    rows = table_rows(rt)
    assert "Other risks" in rows[-1].group(0)
    new = rt[:rows[-1].start()] + rt[rows[-1].end():]
    g = re.search(r'<a:ext cx="(\d+)" cy="(\d+)"/>', new)
    new = new[:g.start()] + f'<a:ext cx="{g.group(1)}" cy="{int(g.group(2)) - 274320}"/>' + new[g.end():]
    x = x.replace(rt, new, 1)
    pb = frame(x, "plan b table")
    return x[:pb.start()] + set_xfrm(pb.group(0), y=3.1) + x[pb.end():]


def slide8(x: str) -> str:
    # 1. the formulas a reader needs to recompute by hand replace the lever bars (their hours are in the Value line)
    x = delete(x, "s8", *[f"Waterfall {i}" for i in range(27, 46)])
    m = find(x, "s8", name="formula list")
    sp = m.group(0)
    body = re.search(r"(<p:txBody>.*?<a:lstStyle/>)(.*)(</p:txBody>)", sp, re.DOTALL)
    sp = sp[:body.start(2)] + "".join(para(a, b) for a, b in FORMULAS) + sp[body.end(2):]
    x = replace_shape(x, m, sp)
    # 2. the full assumption table: two rows the slide did not show
    at = frame(x, "assumption table").group(0)
    rows = table_rows(at)
    new = at[:rows[-1].end()] + rows[-1].group(0) * 2 + at[rows[-1].end():]
    new = set_grid(new, [2.3, 1.4, 2.0, 1.4])
    new = row_heights(new, 0.3)
    x = x.replace(at, new, 1)
    n = len(table_rows(new))
    x = edit_table(x, "assumption table", {
        (n - 2, 0): "Feasibility per category (3 people, 3 months)", (n - 2, 1): "0.2–1.0",
        (n - 2, 2): "Judgement (slide 3 notes); ±0.15 tested", (n - 2, 3): "Stress test only",
        (n - 1, 0): "Human misroute on tickets left to people", (n - 1, 1): "8–15%",
        (n - 1, 2): "Case table: Password 8% to Email–Travel midpoint", (n - 1, 3): "Assignment history",
    })
    mc = frame(x, "monte carlo table")
    x = x[:mc.start()] + set_xfrm(row_heights(mc.group(0), 0.3), y=4.9) + x[mc.end():]
    foot = find(x, "s8", name="Text 1", text="v1 = core flow")
    return replace_shape(x, foot, re.sub(r'<a:off x="(\d+)" y="\d+"/>', lambda g: f'<a:off x="{g.group(1)}" y="{round(5.85 * EMU)}"/>',
                                         foot.group(0), count=1))


def slide9(x: str) -> str:
    return once(x, "against the source table and the workbook.", "against the case table.", "s9 AI note")


# ============================================================================= notes
NOTES = {
    1: ("Good morning. My case is the employee support desk. Today the category an employee picks decides which team gets "
        "the ticket, and that single choice causes most of the hand-offs. I recommend a 12-week pilot, which I call "
        "ZeroHop, on two request types: VPN access and laptop performance. We read what the employee actually wrote and "
        "route on that. When we are not sure, we ask one short question instead of guessing. Every ticket arrives with the "
        "details the team needs. And for access requests, we automate everything around the approval, while the approval "
        "itself stays with a person. I'll cover the problem, the choice, the flow, who decides, the measures and the path "
        "to the 10-hour target."),
    3: ("So which two categories? I scored all eight on misroutes, hours above the 10-hour target and repeat contacts, then "
        "multiplied by feasibility, my judgement of what three people can deliver in three months, so a big but "
        "unworkable category cannot win on size alone. Feasibility: laptop 1.0, reversible fixes; VPN 0.8, the approval "
        "stays human; software 0.8, admin rights stay human; password and email 1.0, well-defined but little pain left; "
        "travel 0.7, Finance owns the policy; finance access 0.5, regulated and audit-heavy; Other 0.2, not a category. "
        "VPN and laptop come out on top. The hero number is 92%: across 20,000 random weightings of the criteria this pair "
        "still came first in 92%, so the choice does not depend on my weights. Beyond the score there are four reasons. "
        "It is the biggest concrete pain: a quarter of the tickets but almost a third of the hours, 29% of misroutes and "
        "31% of repeat contacts. It tests the root cause, because both categories mix requests owned by different teams. "
        "It teaches both rollout patterns: VPN needs a human approval, laptop needs guided fixes. And Other, with the most "
        "hours, is not a request type, so there is nothing to route it to; the VPN and laptop tickets hidden in it, about "
        "30%, join the pilot anyway. With quickest-first queue order and approval from the notification, the likely result "
        "is VPN from 20 hours to about 8.8, and laptop from 22 to about 13."),
    4: ("Two tasks here: how we find out why tickets go wrong, and what the new flow looks like. Weeks one and two are "
        "discovery, before we change anything: rebuild every ticket's journey from the assignment history, split the time "
        "by stage, compare the category picked with the team that finally solved it, label 400 misroutes by cause, then "
        "rank the causes by hours lost and decide go or no-go. The new flow: the employee describes the problem; the system "
        "routes alone only when it is at least 95% sure, otherwise it asks one question; a guided fix comes first; the "
        "ticket arrives with diagnostics; a person approves access before it is set up; every correction teaches the model. "
        "For routing I weighed four options. A clearer form is cheap, but employees still need to know who owns what. "
        "Keyword rules from the teams that solved past tickets are cheap and explainable, but miss shared words and typos. "
        "A simple calibrated model takes weeks one to four and stays explainable. A large language model adds cost and "
        "opacity and is not needed for short tickets of known types. So simple first: form and keyword rules start, and "
        "the model replaces them in a category only if, in the silent trial, it sends at least 5 percentage points fewer "
        "tickets to the wrong team. Routing gives about 17% of the hours saved; reading the text also picks the guided fix "
        "and the right fields, about half. On real tickets the model beat keyword rules by about 20 points for one company "
        "and under 1 for another, so the gate matters; bigger models tested the same way did not earn a place."),
    6: ("Now implementation and measures. Three people for twelve weeks: a pilot lead who owns the process and the go or "
        "no-go, an automation engineer, and a data analyst. The engineer starts the integrations in week one, and the "
        "silent trial in weeks three and four only needs read access; write-back is needed only when we go automatic in "
        "week seven. Weeks seven to twelve are a fair A/B test, randomised by employee, with one queue rule for both "
        "groups. 393 tickets per group detect a 20% change, with room to spare if times vary twice as much as I assume. "
        "Every measure has three levels. Committed is what I promise: it holds in nine out of ten simulations or under "
        "every evidence case. Likely is the middle estimate, and best realistic is the optimistic case, never a promise. "
        "One honest point: laptop’s headline depends on self-fixes, and a self-fix only counts if the employee confirms it "
        "or doesn’t reopen within 72 hours. Even without self-fixes, laptop tickets handled by people fall from 22 to about "
        "15.6 hours and VPN from 20 to about 10.5, so we also commit to 12 and 17 hours for those. Wrong-team routing: we "
        "commit to 12% and 9%, and expect about 6% on real-ticket evidence, while people misroute fewer than about one in "
        "five of the hard tickets the model leaves to them. Satisfaction, half a point above control, is a target, not a "
        "forecast, and not a go or no-go gate."),
    8: ("Appendix A, for questions. Every assumption is a range, not a point; the basis column says why (real data or a "
        "published benchmark where I found one, my judgement where I did not) and how pilot weeks 1–2 validate it. The "
        "formulas on the right are everything needed to recompute the headline numbers by hand; the projections draw "
        "every assumption from its range 20,000 times. The biggest swing factors at month six are complete fields, Other "
        "tickets caught and the queue share, so those are measured first. "
        "Where each headline number comes from. Slide 2: 24.4% = 2,924 / 12,000; 30% of misroutes in Other = 874 / 2,924; "
        "44% = (18 − 10) / 18; the bars are weekly volume × average hours from the case table; the 0.89 and 0.93 "
        "correlations are across its eight categories. Slide 3: the score formula; 92% = share of 20,000 random weightings "
        "(feasibility ±0.15) with VPN and laptop first; 25% of tickets = 3,000 / 12,000; 31% of hours = 62,800 / 204,600; "
        "29% of misroutes = 848 / 2,924; 31% of repeats = 582 / 1,867; VPN 8.8 h and laptop 13.0 h are the v1.1 P50 in "
        "the table here. Slide 4: lever shares = lever hours / 30,384 (complete info 27%, self-fix 25%, routing 17%, queue "
        "15%, approval 15%); 19.7 and 0.8 points are the real-ticket tests in Appendix B. Slide 5: 95%, three key words "
        "and 72 hours are policy thresholds, not estimates. Slide 6: Committed = the value beaten in about 9 of 10 "
        "simulations or by every evidence case; Likely = P50; Best realistic = P10; M2 6.1% by the formula; the 16% · 12% "
        "scale-up bar is half of today's 32% · 24%; M4 8.7% and M5 10.5 h today are model estimates until week 1 measures "
        "them. Slide 7: the line is the company mean (P50, band P10–P90) of 20,000 runs; 92.3% and 67.5% are the shares "
        "of runs under 10 h; 12.8 h, the 5.4 h floor, 30,400 h and 530 hand-offs come from the formulas; 12 of 13 weeks = "
        "5 new categories, 2 at a time, 4 calendar weeks each (2.7 person-weeks each, plus 14 h per team lead)."),
}


def deck_part(name: str, data: bytes) -> bytes:
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    if name == "ppt/slides/slide3.xml":
        x = slide3(x)
    elif name == "ppt/slides/slide7.xml":
        x = slide7(x)
    elif name == "ppt/slides/slide8.xml":
        x = slide8(x)
    elif name == "ppt/slides/slide9.xml":
        x = slide9(x)
    elif name == "ppt/charts/chart3.xml":
        x = slide4_chart(x)
    elif m := re.fullmatch(r"ppt/notesSlides/notesSlide(\d+)\.xml", name):
        i = int(m.group(1))
        if i in NOTES:
            x = notes_whole(x, NOTES[i], f"notes {i}")
    return x.encode("utf-8")


def notes_words(path: Path) -> dict[int, int]:
    import zipfile
    z = zipfile.ZipFile(path)
    out = {}
    for i in range(1, 10):
        t = " ".join(re.findall(r"<a:t>([^<]*)</a:t>", z.read(f"ppt/notesSlides/notesSlide{i}.xml").decode()))
        out[i] = len(t.split()) - 1  # minus the slide number
    return out


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, OUT)
    rewrite(OUT, deck_part)
    w = notes_words(OUT)
    main_total = sum(w[i] for i in range(1, 8))
    print("notes words", w, "main 1–7:", main_total)
    if main_total > NOTES_MAX:
        sys.exit(f"main notes {main_total} > {NOTES_MAX}")


if __name__ == "__main__":
    main()

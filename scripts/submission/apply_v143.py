"""v1.4.3: final fixes on top of v1.4.2.

Run from the repo root on the v1.4.2 working copies (each anchor must occur exactly once, so a second run stops):
    python scripts/submission/apply_v143.py
then recalculate the workbook (LibreOffice) and run check_submission.py.

1. One story for the Other test everywhere: week 2 offline on past Other tickets, weeks 3-4 confirmed in the silent
   trial, week 6 the plan is set (plan D at >= 50%, else plan C).
2. Date: December 2026.
3. The 5,000 labelled tickets come from Ericsson's existing history (descriptions and final resolving teams; VPN +
   laptop about 3,000 a week), so the model trains on them in week 2; no wording that reads like waiting for traffic.
4. Bake-off verdicts: where a model scores higher on a new company but the paired 95% CI includes 0, say so.
Every number is read from analysis/results/plan_18h.json, experiments/bakeoff/results/*.json or the case table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_bakeoff as B
from apply_clarity import esc, once, rewrite, set_text
from apply_evidence import edit_table, rep, report_table_cell

ROOT = Path(__file__).resolve().parents[2]
DECK, REPORT, BOOK, README = B.DECK, B.REPORT, B.BOOK, B.README

PLAN = json.loads((ROOT / "analysis/results/plan_18h.json").read_text())
C6, C9 = PLAN["plans"]["C"]["v1_1"][1], PLAN["plans"]["C"]["v1_1"][2]
D6 = PLAN["plans"]["D"]["v1_1"][1]
pc = lambda x: f"{x * 100:.1f}%"
PD, PC = pc(D6["prob_below_target"]), pc(C9["prob_below_target"])

# ---------------------------------------------------------------- 1. the Other test, one story
STORY = (f"Week 2: measured offline on past Other tickets; weeks 3–4: confirmed in the silent trial; week 6: if ≥ 50% routed "
         f"right, plan D (under 10 h by month 6, {PD}), else plan C (month 9, {PC}).")
story = "w" + STORY[1:]  # mid-sentence form
OLD_RULE = (f"under 10 h by month 6 if the silent trial shows ≥ 50% of past Other tickets routed right (plan D, {PD}); "
            f"otherwise by month 9 (plan C, {PC}).")
STAFF = "same 3 people, 12 of 13 weeks"
C6_TXT = f"likely {C6['p50']:.1f} h ({pc(C6['prob_below_target'])})"

# ---------------------------------------------------------------- 3. the 5,000 tickets
_cd = openpyxl.load_workbook(BOOK, data_only=True)["Case_Data"]
WEEK = _cd["B6"].value + _cd["B7"].value  # VPN + laptop tickets a week, case table
assert WEEK == B.PILOT_WEEK
NEED = f"{B.NEED:,}"
HISTORY = (f"Ericsson’s existing history (descriptions and final resolving teams; VPN + laptop ≈ {WEEK:,} a week), so the "
           "model trains on them in week 2")

# ---------------------------------------------------------------- 4. verdicts
KZ = B.V["cross_company"]["kaggle_to_zenodo"]


def gain_verdict(model: str, slower: bool) -> str:
    d = KZ["paired_accuracy_diff_vs_current"][model]
    assert d["ci95"][0] <= 0 <= d["ci95"][1] and d["diff"] > 0, (model, d)  # higher, but within the noise
    shown = round(KZ[model]["accuracy"]["mean"] * 100, 1) - round(KZ["current"]["accuracy"]["mean"] * 100, 1)
    return f"No: +{shown:.1f} pts on a new company, within the noise" + (f"; {B.SPEED:.0f}× slower" if slower else "")


VERDICTS = {
    "No: not better on a new company": gain_verdict("deberta", slower=True),
    f"No: +{(B.IND['ensemble']['accuracy']['mean'] - B.IND['current']['accuracy']['mean']) * 100:.1f} pts same company only":
        gain_verdict("ensemble", slower=False),
}
EVID_OLD = ("No, by a rule set before testing: DeBERTa, an average and a cascade were not better on a new company; a local "
            "LLM was (90.8% vs 79.8%) but takes 0.8 s a ticket and routes none alone at 95%")
EVID_NEW = ("No, by a rule set before testing: DeBERTa and an average scored about 2 points higher on a new company, within "
            "the noise; a cascade scored lower; a local LLM was clearly better (90.8% vs 79.8%) but takes 0.8 s a ticket and "
            "routes none alone at 95%")


# ============================================================================= deck
def slide1(x: str) -> str:
    return once(x, "November 2026", "December 2026", "s1 date")


def slide7(x: str) -> str:
    x = set_text(x, "s7", [f"{STORY} Plan D: {STAFF}. Floor {PLAN['floor']['p50']:.1f} h."], name="Text 3")
    x = set_text(x, "s7", "Committed: month 6 or 9", name="Text 2")
    x = once(x, "A/B test: half wait six weeks for proof", "A/B: half wait six weeks for proof", "s7 trade-off")
    x = edit_table(x, "risk table", {(2, 1): "Measured offline on past Other tickets: ≥ 50% routed right; else Other "
                                             "stays with people"})
    x = edit_table(x, "plan b table", {(1, 1): f"Plan D: under 10 h by month 6 ({PD}, likely {D6['p50']:.1f} h); else "
                                               f"plan C: month 9 ({PC}), month 6 {C6_TXT}"})
    return x


def slide9(x: str) -> str:
    x = set_text(x, "s9", (f"{NEED} labelled VPN + laptop tickets from Ericsson’s existing history (≈ {WEEK:,} a week) "
                           f"train the model in week 2; on public data that many came within 2 points of a model trained "
                           f"there: {B.p(B.AT_NEED['accuracy']['mean'])} right, "
                           f"{B.p(B.AT_NEED['routed_alone_precision']['mean'])} when routed alone. Second company: "
                           f"{B.p(B.ZEN_MAX['current']['accuracy']['mean'])} with all {B.ZEN_POOL} it had "
                           f"(bar {B.p(B.ZEN_BAR)})."), name="learning curve")
    x = once(x, esc("At least 5,000 labelled pilot-type tickets: the learning curve’s bar (under 2 weeks of volume)"),
             esc(f"At least {NEED} labelled VPN + laptop tickets from history, for training in week 2"),
             "s9 need")
    edits = {}
    for r, row in enumerate(B.tested_rows(), start=1):
        if row[6] in VERDICTS:
            edits[(r, 6)] = VERDICTS[row[6]]
    assert len(edits) == 2
    return edit_table(x, "tested table", edits)


N7_OLD = ("The chart shows plan C: the line is the likely path and the shaded band shows where 8 of 10 simulations land.",
          (f"The commitment: if the silent trial routes at least half of past Other tickets right, under 10 hours by month six, "
          f"plan D, {PD}; otherwise by month nine, plan C, {PC}."),
          "Each gets a week-two number that says carry on or change plan; weeks six and twelve are the next tripwires.")
N7_NEW = ("The chart shows plan C; the band is where 8 of 10 simulations land.",
          (f"The commitment follows one measure: week two, offline on past Other tickets; weeks three and four, confirmed in the "
          f"silent trial; week six, if at least half route right, plan D, under 10 hours by month six, {PD}; else plan C, "
          f"month nine, {PC}."),
          "Each gets a week-two check; weeks six and twelve are the next tripwires.")
N9_OLD = ("None did. Mistral",
          ("with 5,000 of a company's own tickets, under two weeks of VPN and laptop volume, the simple model came within 2 "
          "points of one trained there."))
N9_NEW = ("None did. DeBERTa and the average scored about 2 points higher on a new company, but within the noise. Mistral",
          ("with 5,000 of a company's own tickets the simple model came within 2 points of one trained there, and Ericsson's "
          "existing history already holds them, so the model trains on them in week 2."))


def deck_part(name: str, data: bytes) -> bytes:
    if not name.endswith(".xml"):
        return data
    x = data.decode("utf-8")
    if name == "ppt/slides/slide1.xml":
        x = slide1(x)
    elif name == "ppt/slides/slide7.xml":
        x = slide7(x)
    elif name == "ppt/slides/slide9.xml":
        x = slide9(x)
    elif name == "ppt/notesSlides/notesSlide7.xml":
        for o, n in zip(N7_OLD, N7_NEW):
            x = once(x, esc(o), esc(n), "notes 7")
    elif name == "ppt/notesSlides/notesSlide9.xml":
        for o, n in zip(N9_OLD, N9_NEW):
            x = once(x, esc(o), esc(n), "notes 9")
    return x.encode("utf-8")


# ============================================================================= report
S8_OLD = (f"Committed: under 10 h by month 6 if the silent trial shows ≥ 50% of past Other tickets routed right (plan D, {PD} "
          f"of simulations; {STAFF}); otherwise by month 9 (plan C, {PC}; month 6 likely {C6['p50']:.1f} h, "
          f"{pc(C6['prob_below_target'])}). Other has no single owner, so the measure decides, not us.")
S8_NEW = f"Committed, by one measure: {story} Plan D: {STAFF}; plan C’s month 6 is {C6_TXT}."


def report(x: str) -> str:
    x = rep(x, "November 2026", "December 2026", "title date")
    x = rep(x, f"Committed: {OLD_RULE}", f"Committed, by one measure: {story}", "exec summary")
    x = rep(x, S8_OLD, S8_NEW, "section 8")
    x = rep(x, f"{NEED} is under 2 weeks of VPN + laptop volume; points above 1,000",
            f"Ericsson’s existing history (text and final teams; ≈ {WEEK:,} VPN + laptop a week) holds {NEED}, so the model "
            "trains on them in week 2; points above 1,000", "learning curve")
    # page 11 room (cut words, not type): the generative-AI note must stay on page 11
    x = rep(x, "v1.3 trained on all of one company’s labels and tested on the other’s, so the model could predict labels the "
               "other company never uses.", "v1.3 let the model predict labels the other company never uses.", "cut 1")
    x = rep(x, "(zerohop-zeta.vercel.app, simulated data) to show the plan is buildable.",
            "(zerohop-zeta.vercel.app, simulated data).", "cut 2")
    x = rep(x, ": the first result was under-training, but it still does not beat the current model.",
            ": the first result was under-training.", "cut 3")
    x = rep(x, f"at least {NEED} labelled pilot-type tickets (the learning curve’s bar).",
            f"at least {NEED} of them labelled, for training in week 2.", "what we need")
    x = rep(x, "The conclusion stands: a model must learn from the company’s own tickets.",
            "The conclusion stands: train on the company’s own tickets.", "cut 4")
    for o, n in VERDICTS.items():
        x = report_table_cell(x, o, n, f"verdict {o}")
    x = report_table_cell(x, EVID_OLD, EVID_NEW, "evidence row")
    return x


def report_part(name: str, data: bytes) -> bytes:
    return report(data.decode("utf-8")).encode("utf-8") if name == "word/document.xml" else data


# ============================================================================= workbook
def workbook() -> None:
    wb = openpyxl.load_workbook(BOOK)
    mb = wb["Model_Bakeoff"]
    hits = 0
    for row in mb.iter_rows():
        for c in row:
            if c.value in VERDICTS:
                c.value = VERDICTS[c.value]
                hits += 1
    assert hits == 2, hits
    ev = wb["Evidence_Table"]
    assert ev["B10"].value == EVID_OLD, ev["B10"].value
    ev["B10"] = EVID_NEW
    r = wb["Rollout"]
    i = r["A105"].value.index("Decision rule (v1.4.2):")
    r["A105"] = r["A105"].value[:i] + f"Decision rule: {STORY} (Decision_Table row 6)."
    d = wb["Decision_Table"]
    d["D6"] = once(d["D6"].value, "≥ 50%: plan D, under 10 h by month 6", f"≥ 50% routed right: plan D, under 10 h by month 6 ({PD})",
                   "DT D6")
    d["F6"] = once(d["F6"].value, "plan D off: under 10 h by month 9 (plan C)", f"plan D off: plan C, under 10 h by month 9 ({PC})",
                   "DT F6")
    d["G6"] = ("Week 2: measured offline on past Other tickets; weeks 3–4: confirmed in the silent trial; week 6: plan set")
    wb.save(BOOK)


def readme_txt() -> None:
    import textwrap
    t = README.read_text()
    t = once(t, "November 2026", "December 2026", "readme date")
    t = once(t, "  ZeroHop_CaseStudy1_Calculations.xlsx   Data file: the case table and every calculation as live formulas, "
                "recalculated with 0 errors (incl. Tornado and Decision_Table sheets)\n",
             "  ZeroHop_CaseStudy1_Calculations.xlsx   Data file: the case table and every calculation as live formulas, "
             "recalculated with 0 errors (incl. Tornado and Decision_Table sheets)\n"
             "  ZeroHop_CaseStudy1_Deck.pdf            PDF copies of the same files, for viewing without Office\n"
             "  ZeroHop_CaseStudy1_Report.pdf          PDF copies of the same files, for viewing without Office\n", "readme files")
    i = t.index("Commitment (v1.4.2):")
    j = t.index("rollout reaches the target.", i) + len("rollout reaches the target.")
    new = (f"Commitment, by one measure. {STORY} Plan D uses the {STAFF}. Even if VPN and laptop fell to zero hours, the "
           "company average would be 12.8 h (workbook Baseline!B28), so the pilot proves the method and the rollout reaches "
           "the target.")
    t = t[:i] + "\n".join(textwrap.wrap(new, 120)) + t[j:]
    old = f"With {NEED} of its own tickets the model came within 2 points of one trained on that company."
    i = t.index(old.split()[0] + " " + old.split()[1], t.index("Evidence (v1.4)"))
    flat = " ".join(t[i:].split())
    assert flat.startswith(old), flat[:120]
    k = t.index("company.", i) + len("company.")
    t = t[:i] + (old[:-1] + f"; the {NEED} labelled tickets come from " + HISTORY.replace("’", "'") + ".") + t[k:]
    # re-wrap the Evidence paragraph
    i = t.index("Evidence (v1.4)")
    j = t.index("stress testing.", i) + len("stress testing.")
    t = t[:i] + "\n".join(textwrap.wrap(" ".join(t[i:j].split()), 120)) + t[j:]
    README.write_text(t)


def main() -> None:
    rewrite(DECK, deck_part)
    rewrite(REPORT, report_part)
    workbook()
    readme_txt()
    print("v1.4.3 applied:", "; ".join(VERDICTS.values()))


if __name__ == "__main__":
    main()

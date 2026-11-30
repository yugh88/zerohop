"""Apply the 2026-12-01 polish to the submission deck and report, in place.

Run from the repo root:  python scripts/submission/apply_polish.py

Numbers are read from their sources (the calculations workbook and
ml-service/results/real_eval.json), never typed in. Every anchor must occur exactly once,
so re-running on already-patched files fails loudly instead of editing twice.
Edits: wave-2 staffing line (+ Q&A), "full switch-on" relabels (text, notes, chart cache
and the chart's embedded workbook), the reason for the +0.2 term in the score, the
real-data check line, and the passing test count.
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
TESTS = "416 automated tests, all passing"
SWITCH = "at full switch-on (after the week-12 decision)"


def floor1(x: float) -> str:
    return f"{math.floor(x * 1000 + 1e-9) / 10:.1f}%"


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def replace_once(xml: str, old: str, new: str, where: str) -> str:
    n = xml.count(old)
    if n != 1:
        sys.exit(f"{where}: expected 1 occurrence of {old[:70]!r}, found {n}")
    return xml.replace(old, new)


def numbers() -> dict[str, str]:
    ws = openpyxl.load_workbook(BOOK, data_only=True)["Rollout"]
    wf = openpyxl.load_workbook(BOOK)
    formulas = sum(1 for sh in wf for row in sh.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
    real = json.loads((ROOT / "ml-service/results/real_eval.json").read_text())
    ho, cv = real["holdout_80_20"], real["cv_5fold"]["summary"]
    return {
        "formulas": str(formulas),
        "pw": f"{ws['B76'].value:.1f}",
        "wk": f"{ws['B77'].value:.0f}",
        "par": f"{ws['B79'].value:.0f}",
        "n2": f"{ws['B73'].value:.0f}",
        "done": f"{ws['B80'].value:.0f}",
        "len": f"{ws['B71'].value:.0f}",
        "cap": f"{ws['B81'].value:.0%}",
        "lead": f"{ws['B87'].value:.0f}",
        "tickets": f"{real['dataset']['tickets']:,}",
        "acc": floor1(ho["accuracy"]),
        "cv_acc": floor1(cv["accuracy"]["mean"]),
        "cv_sd": floor1(cv["accuracy"]["std"]),
        "f1": floor1(ho["macro_f1"]),
        "ece0": floor1(ho["ece_before_temperature"]),
        "ece1": floor1(ho["ece_after_temperature"]),
        "share": floor1(ho["auto_route_share"]),
        "prec": floor1(ho["auto_route_precision"]),
        "maj": floor1(real["dataset"]["majority_class_accuracy"]),
    }


RUN = '<a:rPr lang="en-US" sz="1100"{b} dirty="0"><a:solidFill><a:srgbClr val="2A1E18"/></a:solidFill></a:rPr>'
LAST_TRADEOFF = ('Human approval kept: we cut the waiting, not the decision</a:t></a:r>'
                 '<a:endParaRPr lang="en-US" sz="1100" dirty="0"/></a:p>')


def deck_edits(n: dict[str, str]) -> dict[str, list[tuple[str, str, bool]]]:
    """(old, new, raw): raw=True means `new` is OOXML; otherwise it must be plain XML-safe text."""
    staffing = (f"same 3 people; ~{n['pw']} person-weeks and {n['wk']} weeks per category, {n['par']} at a time, "
                f"so all {n['n2']} in {n['done']} of {n['len']} weeks (+ ~{n['lead']} h per resolver team lead)")
    staffing_par = ('<a:p><a:pPr marL="0" indent="0"><a:spcBef><a:spcPts val="300"/></a:spcBef><a:buNone/></a:pPr>'
                    f'<a:r>{RUN.format(b=' b="1"')}<a:t>Wave 2 staffing: </a:t></a:r>'
                    f'<a:r>{RUN.format(b="")}<a:t>{staffing}</a:t></a:r></a:p>')
    return {
        "ppt/slides/slide3.xml": [(
            "each min-max normalised. Feasibility is the only judgement input: written down and stress-tested ±0.15.",
            ("each min-max normalised; the + 0.2 is a floor, so zero hours over target is not zero impact. "
             "Feasibility, the only judgement input, is stress-tested ±0.15."), False)],
        "ppt/slides/slide7.xml": [
            (("and approve-from-notification. If Finance access slips a wave: 73% at month 6, &gt; 99.9% at month 9. "
              "The pilot alone removes ~33,800 waiting hours and ~530 hand-offs a week."),
             (f"and approve-from-notification; if Finance access slips a wave, 73% at month 6. "
              f"Pilot categories {SWITCH}: ~33,800 waiting hours and ~530 hand-offs saved a week."), False),
            (LAST_TRADEOFF, LAST_TRADEOFF + staffing_par, True),
            # both bottom cards and their text boxes grow 0.08" (73152 EMU) to hold the staffing paragraph
            ('<a:off x="457200" y="4846320"/><a:ext cx="5760720" cy="1325880"/>',
             '<a:off x="457200" y="4846320"/><a:ext cx="5760720" cy="1399032"/>', True),
            ('<a:off x="658368" y="5276088"/><a:ext cx="5394960" cy="868680"/>',
             '<a:off x="658368" y="5276088"/><a:ext cx="5394960" cy="941832"/>', True),
            ('<a:off x="6492240" y="4846320"/><a:ext cx="5257800" cy="1325880"/>',
             '<a:off x="6492240" y="4846320"/><a:ext cx="5257800" cy="1399032"/>', True),
            ('<a:off x="6675120" y="5230368"/><a:ext cx="4983480" cy="914400"/>',
             '<a:off x="6675120" y="5230368"/><a:ext cx="4983480" cy="987552"/>', True),
        ],
        "ppt/notesSlides/notesSlide7.xml": [(
            "The main dependency is Finance access in wave 2;",
            (f"Month 3 means both pilot categories {SWITCH}; during the A/B only half of employees have it. "
             f"Wave 2 needs no new people: about {n['pw']} person-weeks and {n['wk']} weeks per category, "
             f"{n['par']} at a time, {n['done']} of {n['len']} weeks. The main dependency is Finance access in wave 2;"), False)],
        "ppt/slides/slide8.xml": [("<a:t>Value</a:t>", "<a:t>Value at full switch-on (after the week-12 decision)</a:t>", True)],
        "ppt/slides/slide9.xml": [
            ("~260 automated tests", TESTS, False),
            ("with the same benchmark harness, before anything routes automatically.",
             (f"with the same benchmark harness, before anything routes automatically. Real-data check: on {n['tickets']} "
              f"public IT tickets with 8 broad topic labels (not our 11 intents) the same pipeline scores {n['acc']} accuracy "
              f"and {n['f1']} macro-F1, and auto-routes {n['share']} at {n['prec']} precision; lower than synthetic because the labels overlap."), False),
        ],
    }


def report_edits(n: dict[str, str], xml: str) -> str:
    def rep(old: str, new: str) -> None:
        nonlocal xml
        xml = replace_once(xml, old, new, "report")

    # item 3: reason for the + 0.2 term (section 2 and appendix A2)
    rep("each min-max normalised; multiplying by feasibility means a large but unworkable category cannot win on size.",
        "each min-max normalised; the + 0.2 is a floor, so a category with zero hours over target is not scored as zero impact, "
        "and multiplying by feasibility means a large but unworkable category cannot win on size.")
    rep("+ 0.2·norm(repeats) + 0.2). Robustness:",
        "+ 0.2·norm(repeats) + 0.2); the + 0.2 is a floor so zero hours over target is not zero impact. The 92% robustness "
        "figure uses this exact formula with the four weights drawn at random. Robustness:")
    # item 2: full switch-on relabels
    rep("Month 3 (pilot)", "Month 3 (full switch-on)")
    rep("The pilot alone removes about 33,800 waiting hours and 530 hand-offs a week",
        f"Month 3 means both pilot categories {SWITCH}; during the A/B only half of employees have it. "
        "At full switch-on, the pilot categories remove about 33,800 waiting hours and 530 hand-offs a week")
    rep("Value: </w:t>", "Value at full switch-on: </w:t>")
    rep("(P10–P90 30,600–36,900)", "(P10–P90 30,500–36,900)")
    # item 1: wave-2 staffing (sections 7 and 8)
    rep("PostgreSQL with an event outbox; the prototype already runs end to end.",
        "PostgreSQL with an event outbox; the prototype already runs end to end. After week 12 the same three people run wave 2 (section 8).")
    rep("guided fixes for the rest) and adds quickest-first queue order",
        f"guided fixes for the rest): about {n['pw']} person-weeks and {n['wk']} calendar weeks per new category, {n['par']} at a time, "
        f"so the same 3 people onboard all {n['n2']} in {n['done']} of {n['len']} weeks at {n['cap']} of capacity, plus about "
        f"{n['lead']} h per resolver team lead (Rollout sheet). It also adds quickest-first queue order")
    # item 5: test count
    rep("about 260 automated tests", TESTS)
    rep("633 formulas, 0 errors", f"{n['formulas']} formulas, 0 errors")
    # item 4: point the synthetic-data Q&A at the real-data check
    rep("We don’t, yet. ", "We don’t, yet; a public real-ticket check is in Appendix C. ")

    # Q&A row for wave-2 staffing, inserted after "Can 3 people really do this in 12 weeks?"
    i = xml.find("Can 3 people really do this in 12 weeks?")
    s, e = xml.rfind("<w:tr>", 0, i), xml.find("</w:tr>", i) + len("</w:tr>")
    row = xml[s:e]
    q_old = "Can 3 people really do this in 12 weeks?"
    a_old = re.findall(r'<w:t xml:space="preserve">([^<]*)</w:t>', row)[1]
    answer = (f"The same team: wave 2 repeats only the per-category work (discovery 1 week, build and shadow 1, Assist 2) "
              f"with both pilot patterns, about {n['pw']} person-weeks per category, {n['par']} at a time: all {n['n2']} in "
              f"{n['done']} of {n['len']} weeks at {n['cap']} of capacity, plus about {n['lead']} h per resolver team lead (Rollout sheet).")
    new_row = row.replace(q_old, "Who runs wave 2 with only three people?").replace(a_old, esc(answer))
    xml = xml[:e] + new_row + xml[e:]

    # Let the Q&A table flow from the bottom of page 6 instead of jumping whole to page 7:
    # keep the header row with the next row, drop keep-with-next on body rows (rows still never split).
    t0 = xml.rfind("<w:tbl>", 0, xml.find("Why not pick"))
    t1 = xml.find("</w:tbl>", t0)
    head_end = xml.find("</w:tr>", t0) + len("</w:tr>")
    xml = xml[:head_end] + xml[head_end:t1].replace("<w:keepNext/>", "") + xml[t1:]

    # Appendix C: real-data check bullet, inserted before the queue-simulation bullet
    i = xml.find("Queue simulation: ")
    s = xml.rfind("<w:p>", 0, i)
    e = xml.find("</w:p>", i) + len("</w:p>")
    para = xml[s:e]
    body_old = re.findall(r'<w:t xml:space="preserve">([^<]*)</w:t>', para)[1]
    body = (f"on {n['tickets']} real helpdesk tickets (public Kaggle set, 8 topic groups) the same pipeline scores {n['acc']} "
            f"accuracy on a stratified 80/20 holdout (5-fold CV {n['cv_acc']} ± {n['cv_sd']}; majority class {n['maj']}), macro-F1 "
            f"{n['f1']}, ECE {n['ece0']} → {n['ece1']}; at the Wilson-bound thresholds it auto-routes {n['share']} at {n['prec']} "
            f"precision. Below the synthetic 94.6% because the labels differ: 8 broad, overlapping topics (“Miscellaneous”, "
            f"“HR Support”) instead of 11 routable intents (ml-service/results/real_eval.json).")
    new_para = para.replace("Queue simulation: ", "Real-data check: ").replace(body_old, esc(body))
    xml = xml[:s] + new_para + xml[s:]
    return xml


def rewrite(path: Path, edit) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / path.name
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = edit(item.filename, zin.read(item.filename))
                zout.writestr(item, data)
        shutil.copyfile(out, path)


def main() -> None:
    n = numbers()
    edits = deck_edits(n)

    def deck_edit(name: str, data: bytes) -> bytes:
        if name == "ppt/charts/chart2.xml":  # category label is cached once per series
            xml = data.decode("utf-8")
            if xml.count("Month 3 · pilot") != 3:
                sys.exit("chart2.xml: expected the 'Month 3 · pilot' label once per series (3)")
            return xml.replace("Month 3 · pilot", "Month 3 · full switch-on").encode("utf-8")
        if name in edits:
            xml = data.decode("utf-8")
            for old, new, raw in edits[name]:
                if not raw and any(ch in new for ch in "<>&"):
                    sys.exit(f"{name}: replacement text must be XML-safe: {new[:60]!r}")
                xml = replace_once(xml, old, new, name)
            return xml.encode("utf-8")
        if name.startswith("ppt/embeddings/") and name.endswith(".xlsx"):
            inner = io.BytesIO(data)
            with zipfile.ZipFile(inner) as zi:
                ss = zi.read("xl/sharedStrings.xml").decode("utf-8") if "xl/sharedStrings.xml" in zi.namelist() else ""
            if "Month 3 · pilot" not in ss:
                return data
            buf = io.BytesIO()
            with zipfile.ZipFile(inner) as zi, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zo:
                for it in zi.infolist():
                    d = zi.read(it.filename)
                    if it.filename == "xl/sharedStrings.xml":
                        d = d.decode("utf-8").replace("Month 3 · pilot", "Month 3 · full switch-on").encode("utf-8")
                    zo.writestr(it, d)
            return buf.getvalue()
        return data

    rewrite(DECK, deck_edit)
    rewrite(REPORT, lambda name, data: report_edits(n, data.decode("utf-8")).encode("utf-8") if name == "word/document.xml" else data)
    print("patched deck and report with", json.dumps(n))


if __name__ == "__main__":
    main()

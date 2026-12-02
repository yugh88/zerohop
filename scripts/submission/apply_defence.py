"""Defence edits (v1.2), applied after apply_final.py.

Run from the repo root on the working copies (then recalculate the workbook and copy to submission/final):
    python scripts/submission/apply_defence.py

The panel said it will ask "how did you arrive at this, what assumption did you take". So:
- Workbook Assumptions sheet and report Appendix A1: a "Basis (why this range)" column, one honest line per
  assumption. Most ranges are our judgement and say so; two come from our own simulations or model results,
  and the human misroute rate comes from the case table. A1 also lists the feasibility scores and the 8-15%
  human misroute rate, which are inputs but were not in the table.
- Deck slide 8: the same basis as a short column.
- Cover: lead with the problem; ZeroHop is the name, not the headline.
No number changes.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apply_clarity as ac
import apply_final as af

BASIS_HEAD = "Basis (why this range)"

# report A1 row (first-cell text) -> (basis, slide-8 row first-cell text, short basis for the slide)
BASIS = {
    "Extra hours per misroute (m)": (
        "Judgement, far below the table’s slope (about 57 h, inflated by harder types); moves the result least (0.4 h)",
        "Extra hours per misroute", "Judgement"),
    "Relative misroute cut (k)": (
        "Judgement, below the model’s cut on synthetic tickets (about 90%)",
        "Relative misroute cut", "Judgement; model ~90%"),
    "Handling cut from complete fields + diagnostics (e)": (
        "Judgement; moves the result most (2.1 h), so measured first",
        "Handling cut: complete fields + diagnostics", "Judgement"),
    "Approval wait share (w) · cut (c), core / + notification": (
        "Judgement",
        "Approval wait: share · cut (core / + notification)", "Judgement"),
    "Self-fix share (z): VPN · Laptop": (
        "Judgement; the people-handled check (A2) shows the result without self-fixes",
        "Self-fix share: VPN · Laptop", "Judgement"),
    "Queue wait share · cut from queue order": (
        "Share: judgement. Cut: our queue simulation (wait −8% to −31% by load)",
        "Queue wait share · cut from queue order", "Share judgement; cut simulated"),
    "Hidden “Other” tickets of a treated type caught": (
        "Judgement, below what the model caught on synthetic tickets (87.8%)",
        "“Other” tickets of pilot type caught", "Judgement; model 87.8%"),
}
NEW_ROWS = [  # report A1 only: (assumption, range, basis, validated by)
    ("Feasibility per category (3 people, 3 months)", "0.2–1.0",
     "Judgement (reasons in A2); tested ±0.15 with random weights: VPN + Laptop first in 92%",
     "Stress test only"),
    ("Human misroute rate on tickets left to people", "8–15%",
     "Case table: Password reset’s 8% (lowest) to midway between Email 12% and Travel 18%",
     "Assignment history"),
]
A1_OLD, A1_NEW = "A1 · Assumptions (uniform ranges)", "A1 · Assumptions: range, basis and check"

# workbook Assumptions row -> basis (rows 5-26), plus two rows for inputs that live on other sheets
WB_BASIS = {
    5: BASIS["Extra hours per misroute (m)"][0] + " (Baseline!B27)",
    6: BASIS["Relative misroute cut (k)"][0],
    7: BASIS["Handling cut from complete fields + diagnostics (e)"][0],
    8: "Judgement",
    9: "Judgement",
    10: "Judgement; higher than v1 because it adds approve-from-notification, a 4 h reminder and a backup approver",
    11: "Judgement",
    12: BASIS["Hidden “Other” tickets of a treated type caught"][0] + " (Evidence!B14)",
    13: "Judgement",
    14: "Our queue simulation: wait −8% to −31% depending on load (Evidence!F33:F37)",
    15: "Judgement",
    16: "Judgement; the people-handled check (Projection rows 23–29) shows the result without self-fixes",
    17: "Judgement; the people-handled check (Projection rows 23–29) shows the result without self-fixes",
    18: "Judgement",
    19: "Judgement",
    20: "Judgement (low: regulated access)",
    21: "Judgement",
    22: "Judgement",
    23: "Judgement; the synthetic intent mix has 62% new-access requests",
    24: "Judgement",
    25: "Judgement: every finance access request is an access grant",
    26: "Judgement",
}
WB_EXTRA = [  # (row, name, low formula, high formula, meaning, basis)
    (28, "feasibility (per category)", "=MIN(Scoring!H5:H12)", "=MAX(Scoring!H5:H12)",
     "Feasibility for 3 people in 3 months; values and reasons on Scoring!H5:K12 · not measurable, stress-tested ±0.15",
     "Judgement (reasons on Scoring!K5:K12); tested ±0.15 with random weights: VPN + Laptop first in 92%"),
    (29, "human_misroute_rate", "=KPI_Tiers!B14", "=KPI_Tiers!B15",
     "Misroute rate on tickets the model leaves to people (M2) · assignment history", NEW_ROWS[1][2]),
]

COVER_TITLE = ("Route every request right the first time", "A quarter of employee tickets reach the wrong team first")
COVER_SUB = (("ZeroHop: a 3-month pilot for the employee support desk on VPN access and Laptop performance. Fewer hand-offs, "
              "faster resolution, human approval kept where it matters."),
             ("A 12-week pilot to fix that for VPN access and laptop performance, called ZeroHop. Fewer hand-offs, "
              "faster resolution, human approval kept where it matters."))
NOTES8 = ("Appendix A, for questions. Every assumption is a range, not a point, and each says how pilot weeks 1-2 validate it.",
          ("Appendix A, for questions. Every assumption is a range, not a point. The basis column says why: most are my "
           "judgement, set below what the model showed, and each says how pilot weeks 1-2 validate it."))


# ----------------------------------------------------------------------------- workbook
def workbook() -> None:
    wb = openpyxl.load_workbook(ac.BOOK)
    ws = wb["Assumptions"]
    if ws["F4"].value == BASIS_HEAD:
        sys.exit("workbook already has the basis column")
    hdr, body = ws["E4"], ws["E5"]
    ws["F4"] = BASIS_HEAD
    ws["F4"]._style = hdr._style
    ws.column_dimensions["F"].width = 62
    for r, text in WB_BASIS.items():
        ws[f"F{r}"] = text
        ws[f"F{r}"]._style = body._style
        ws[f"F{r}"].alignment = Alignment(wrap_text=True, vertical="top")
    ws["A27"] = "Other inputs that are judgement or come from the case table (live links; not drawn in the simulation)"
    ws["A27"].font = Font(name="Arial", size=10, bold=True)
    for r, name, lo, hi, meaning, basis in WB_EXTRA:
        ws[f"A{r}"], ws[f"B{r}"], ws[f"C{r}"], ws[f"E{r}"], ws[f"F{r}"] = name, lo, hi, meaning, basis
        for col in "AEF":
            ws[f"{col}{r}"]._style = ws[f"{col}26"]._style
        for col in "BC":
            ws[f"{col}{r}"]._style = ws[f"{col}26"]._style
            ws[f"{col}{r}"].font = Font(name="Arial", size=10, color="008000")  # green = link to another sheet
            ws[f"{col}{r}"].number_format = "0.00" if r == 28 else "0%"
        ws[f"F{r}"].alignment = Alignment(wrap_text=True, vertical="top")
    ws["A2"] = ("Each is a range (uniform in the Monte Carlo); midpoints drive the deterministic sheets. Column F says why "
                "each range was chosen; ‘judgement’ means ours. All are measured in pilot weeks 1–2.")
    readme = wb["README"]
    readme["B15"] = ("Every projection assumption with its range, midpoint, why the range was chosen (basis) and how it is "
                     "validated in pilot weeks 1–2.")
    wb.save(ac.BOOK)


# ----------------------------------------------------------------------------- report
def _cell_text(tc: str, new: str) -> str:
    tc = re.sub(r'(<w:t xml:space="preserve">)[^<]*(</w:t>)', lambda m: m.group(1) + ac.esc(new) + m.group(2), tc, count=1)
    return tc


def _width(tc: str, w: int) -> str:
    return re.sub(r'<w:tcW w:type="dxa" w:w="\d+"/>', f'<w:tcW w:type="dxa" w:w="{w}"/>', tc, count=1)


def report(x: str) -> str:
    x = ac.once(x, f">{A1_OLD}</w:t>", f">{A1_NEW}</w:t>", "report A1 heading")
    i = x.find(A1_NEW)
    j = x.find("<w:tbl>", i)
    k = x.find("</w:tbl>", j)
    t = x[j:k]
    widths = [2700, 1500, 3646, 1900]
    t = ac.once(t, '<w:gridCol w:w="3800"/><w:gridCol w:w="2400"/><w:gridCol w:w="3546"/>',
                "".join(f'<w:gridCol w:w="{w}"/>' for w in widths), "report A1 grid")
    rows = re.findall(r"<w:tr>.*?</w:tr>", t, re.DOTALL)
    out = []
    for n, row in enumerate(rows):
        cells = re.findall(r"<w:tc>.*?</w:tc>", row, re.DOTALL)
        label = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", cells[0]))
        if n == 0:
            basis = BASIS_HEAD
        elif label in BASIS:
            basis = BASIS[label][0]
        else:
            sys.exit(f"report A1: no basis for {label!r}")
        new_cell = _cell_text(cells[2], basis)
        cells = [cells[0], cells[1], new_cell, cells[2]]
        cells = [_width(c, w) for c, w in zip(cells, widths)]
        head = row[: row.find("<w:tc>")]
        out.append(head + "".join(cells) + "</w:tr>")
    template = out[1]
    tcells = re.findall(r"<w:tc>.*?</w:tc>", template, re.DOTALL)
    thead = template[: template.find("<w:tc>")]
    for name, rng, basis, check in NEW_ROWS:
        out.append(thead + "".join(_cell_text(c, v) for c, v in zip(tcells, (name, rng, basis, check))) + "</w:tr>")
    # slightly tighter cell padding in this table only, so the appendix still ends on page 9
    out = [r.replace('<w:top w:type="dxa" w:w="50"/>', '<w:top w:type="dxa" w:w="25"/>')
           .replace('<w:bottom w:type="dxa" w:w="50"/>', '<w:bottom w:type="dxa" w:w="25"/>') for r in out]
    first = t.find("<w:tr>")
    t = t[:first] + "".join(out)
    return x[:j] + t + x[k:]


# ----------------------------------------------------------------------------- deck
def slide1(x: str) -> str:
    x = ac.once(x, f"<a:t>{COVER_TITLE[0]}</a:t>", f"<a:t>{COVER_TITLE[1]}</a:t>", "slide1 title")
    return ac.once(x, f"<a:t>{ac.esc(COVER_SUB[0])}</a:t>", f"<a:t>{ac.esc(COVER_SUB[1])}</a:t>", "slide1 subtitle")


def slide8(x: str) -> str:
    frame = re.search(r'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="\d+" name="assumption table"/>.*?</p:graphicFrame>',
                      x, re.DOTALL)
    if not frame:
        sys.exit("slide8: assumption table not found")
    f = frame.group(0)
    widths = [2286000, 1463040, 1188720, 1554480]  # same total width (6,492,240 EMU)
    f = ac.once(f, '<a:gridCol w="2834640"/><a:gridCol w="1691640"/><a:gridCol w="1965960"/>',
                "".join(f'<a:gridCol w="{w}"/>' for w in widths), "slide8 grid")
    short = {v[1]: v[2] for v in BASIS.values()}

    def row(m: re.Match) -> str:
        r = m.group(0)
        cells = re.findall(r"<a:tc>.*?</a:tc>", r, re.DOTALL)
        label = "".join(re.findall(r"<a:t>([^<]*)</a:t>", cells[0])).replace("&amp;", "&")
        basis = "Basis" if label == "Assumption (uniform range)" else short.get(label)
        if basis is None:
            sys.exit(f"slide8: no basis for {label!r}")
        new = re.sub(r"(<a:t>)[^<]*(</a:t>)", lambda mm: mm.group(1) + ac.esc(basis) + mm.group(2), cells[2], count=1)
        start = r.find("<a:tc>")
        return r[:start] + cells[0] + cells[1] + new + cells[2] + "</a:tr>"

    f = re.sub(r"<a:tr .*?</a:tr>", row, f, flags=re.DOTALL)
    return x[: frame.start()] + f + x[frame.end():]


def notes8(x: str) -> str:
    return ac.once(x, NOTES8[0], NOTES8[1], "notes 8")


def deck_part(name: str, data: bytes) -> bytes:
    edit = {"ppt/slides/slide1.xml": slide1, "ppt/slides/slide8.xml": slide8,
            "ppt/notesSlides/notesSlide8.xml": notes8}.get(name)
    return edit(data.decode("utf-8")).encode("utf-8") if edit else data


def main() -> None:
    workbook()
    af.rewrite(ac.DECK, deck_part)
    af.rewrite(ac.REPORT, lambda n, d: report(d.decode("utf-8")).encode("utf-8") if n == "word/document.xml" else d)
    print("defence edits applied")


if __name__ == "__main__":
    main()

"""List every number in the deck, report and workbook text that does not trace to a source.

Run from the repo root:  python scripts/submission/trace_numbers.py

Source pool: every numeric value in analysis/results/*.json, ml-service/results/*.json, the synthetic report.json,
the evidence config, the recalculated workbook (values and formula constants), and the cited figures listed in
CITED. Each source value is expanded into the ways the documents format it (whole, 1-2 decimals, percent, thousands,
rounded to 100, never-rounded-up percent). A document number that matches none of them is printed with its context,
so a person can say whether it is a design parameter (week numbers, team size, thresholds), a case-brief figure, or
something that needs a source.
"""

from __future__ import annotations

import json
import math
import re
import zipfile
from collections import defaultdict
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
FILES = {"deck": ROOT / "ZeroHop_CaseStudy1_Deck.pptx", "report": ROOT / "ZeroHop_CaseStudy1_Report.docx"}
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
CITED = {  # figures quoted from cited sources (Evidence_Table rows), not computed by us
    "HDI / MetricNet 2018": [8.9, 48, 0],
    "Gartner 2024": [14, 5700, 2024],
    "Chen et al. ICSE-SEIP 2019": [4.11, 91.58, 20, 2019],
    "HappySignals 2026": [13.3, 860, 2026],
    "Kaggle CC0": [47837],
    "case brief": [12000, 18, 10, 3, 12],
}


def numbers_in(obj, out: list[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            numbers_in(v, out)
    elif isinstance(obj, list):
        for v in obj:
            numbers_in(v, out)
    elif isinstance(obj, str):
        out.extend(float(m.replace(",", "")) for m in re.findall(r"\d[\d,]*\.?\d*", obj) if m.replace(",", "").replace(".", "").isdigit())


def variants(v: float) -> set[str]:
    out = set()
    for x in (v, abs(v)):
        out |= {f"{x:.0f}", f"{x:.1f}", f"{x:.2f}", f"{x:,.0f}", f"{round(x, -2):,.0f}", f"{round(x, -1):,.0f}"}
        if abs(x) <= 1.5:
            p = x * 100
            out |= {f"{p:.0f}%", f"{p:.1f}%", f"{math.floor(p * 10 + 1e-9) / 10:.1f}%", f"{p:.2f}%"}
            out |= {f"{p:.0f}", f"{p:.1f}"}
    return out


def doc_texts() -> dict[str, str]:
    out = {}
    with zipfile.ZipFile(FILES["deck"]) as z:
        out["deck"] = " ".join(" ".join(re.findall(r"<a:t>([^<]*)</a:t>", z.read(n).decode()))
                               for n in z.namelist() if re.fullmatch(r"ppt/(slides|notesSlides)/\w+\d+\.xml", n))
    with zipfile.ZipFile(FILES["report"]) as z:
        out["report"] = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", z.read("word/document.xml").decode()))
    wb = openpyxl.load_workbook(BOOK)
    out["workbook"] = " ".join(c.value for ws in wb for r in ws.iter_rows() for c in r
                               if isinstance(c.value, str) and not c.value.startswith("="))
    return {k: v.replace(" ", " ").replace("&amp;", "&") for k, v in out.items()}


def main() -> None:
    pool: list[float] = []
    for p in [*(ROOT / "analysis/results").glob("*.json"), *(ROOT / "ml-service/results").glob("*.json"),
              ROOT / "ml-service/zerohop_ml/ml/artifacts/report.json", ROOT / "ml-service/zerohop_ml/ml/evidence_config.json",
              ROOT / "contracts/taxonomy.json"]:
        if p.exists():
            numbers_in(json.loads(p.read_text()), pool)
    for ws in openpyxl.load_workbook(BOOK, data_only=True):
        for r in ws.iter_rows():
            for c in r:
                numbers_in(c.value, pool)
    for ws in openpyxl.load_workbook(BOOK):
        for r in ws.iter_rows():
            for c in r:
                if isinstance(c.value, str) and c.value.startswith("="):
                    numbers_in(re.sub(r"[A-Z]+\$?\d+", "", c.value), pool)
    for vals in CITED.values():
        pool.extend(vals)
    known = set()
    for v in pool:
        known |= variants(v)
    unknown: dict[str, dict[str, str]] = defaultdict(dict)
    for name, text in doc_texts().items():
        for m in re.finditer(r"(?<![\w.])\d[\d,]*(?:\.\d+)?%?", text):
            tok = m.group(0).rstrip(",")
            bare = tok.rstrip("%")
            if tok in known or bare in known or tok.replace(",", "") in known:
                continue
            unknown[tok][name] = text[max(0, m.start() - 60): m.end() + 40].replace("\n", " ")
    print(f"{len(unknown)} distinct numbers with no matching source value:\n")
    for tok in sorted(unknown, key=lambda t: float(t.rstrip('%').replace(',', '') or 0)):
        for name, ctx in unknown[tok].items():
            print(f"{tok:>10}  [{name}]  …{ctx}…")


if __name__ == "__main__":
    main()

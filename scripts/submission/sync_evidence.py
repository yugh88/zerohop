"""Copy the classifier metrics from ml-service's report.json into the workbook's Evidence sheet.

Run from the repo root:  python scripts/submission/sync_evidence.py   (then recalculate)

report.json is written by `python -m zerohop_ml.ml.train` (deterministic, seed 7), so it is the
single source for every synthetic-history metric quoted in the deck, report and README.
"""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
BOOK = ROOT / "ZeroHop_CaseStudy1_Calculations.xlsx"
REPORT = ROOT / "ml-service/zerohop_ml/ml/artifacts/report.json"


def main() -> None:
    r = json.loads(REPORT.read_text())
    ps = r["pilot_scope"]
    wb = openpyxl.load_workbook(BOOK)
    ws = wb["Evidence"]
    cells = {
        "B5": r["accuracy"],
        "B7": r["team_routing_accuracy_all"],
        "B8": f"{r['ece_before_calibration']:.1%} → {r['ece_after_calibration']:.1%}",
        "B9": r["auto_route_coverage"],
        "B10": r["auto_route_team_precision"],
        "B11": ps["legacy_misroute_rate"],
        "B12": ps["auto_coverage"],
        "B13": 1 - ps["auto_team_precision"],
        "B14": ps["other_unclear_capture_rate"],
    }
    expected_labels = {"B5": "Intent accuracy", "B12": "Pilot scope: share auto-routed", "B14": "Pilot tickets hidden"}
    for ref, start in expected_labels.items():
        label = ws[f"A{ref[1:]}"].value or ""
        if not label.startswith(start):
            raise SystemExit(f"Evidence!A{ref[1:]} is {label!r}, expected it to start with {start!r}")
    for ref, v in cells.items():
        ws[ref].value = round(v, 6) if isinstance(v, float) else v
    wb.save(BOOK)
    print({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in cells.items()})


if __name__ == "__main__":
    main()

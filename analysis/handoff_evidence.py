"""Real hand-off and delay evidence from a public ServiceNow incident log (Task 6 assumptions).

Run:  python -m analysis.handoff_evidence      (writes analysis/results/handoff_evidence.json)

Dataset: "Incident management process enriched event log", Amaral, Fantinato and Peres, UCI Machine Learning
Repository, CC BY 4.0, https://doi.org/10.24432/C57S4H . Real, anonymised audit log of a ServiceNow instance used by
an IT company: 141,712 events for 24,918 incidents (2016-2017). Downloaded and verified by SHA-256; not committed.

What it is used for (and what it is not):
- extra resolution time that goes with each reassignment (hand-off) -> checks the 6-14 h "extra hours per misroute";
- share of incidents reassigned at least once -> context for the human misroute rate (a reassignment is not always a
  misroute: planned escalations count too, so this is an upper bound, not the misroute rate);
- share of open hours by state (New = not yet picked up, Awaiting User Info, Awaiting Vendor, Active) -> checks the
  queue-wait share and the "info requested" loops behind the complete-fields lever.
All of these are correlations in one company's log. A ticket that is hard is both reassigned more and slower, so the
per-hand-off figures are upper-end associations, not causal effects; the same caveat as the case table's slope.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

from analysis.pilot_selection import RESULTS

ROOT = Path(__file__).resolve().parents[1]
URL = "https://archive.ics.uci.edu/static/public/498/incident+management+process+enriched+event+log.zip"
CACHE = ROOT / "ml-service" / ".cache" / "uci_incident_event_log.csv"
SHA256 = "fd184bbfd62329cfe093e99da2ea7071905f2ead91900b448eb2635870821bef"
MIN_STRATUM = 10  # tickets per group (0 and 1 reassignment) for a stratum to count


def load() -> list[dict]:
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL) as r:
            CACHE.write_bytes(zipfile.ZipFile(io.BytesIO(r.read())).read("incident_event_log.csv"))
    if hashlib.sha256(CACHE.read_bytes()).hexdigest() != SHA256:
        raise SystemExit("UCI incident log: hash mismatch")
    with CACHE.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _t(s: str) -> datetime | None:
    try:
        return datetime.strptime(s, "%d/%m/%Y %H:%M")
    except ValueError:
        return None


def _hours(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 3600


def analyse(rows: list[dict]) -> dict:
    by_inc: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_inc[r["number"]].append(r)

    incidents = []
    entered_awaiting_user = 0
    state_hours: dict[str, float] = defaultdict(float)
    for events in by_inc.values():
        events.sort(key=lambda r: (int(r["sys_mod_count"]), _t(r["sys_updated_at"]) or datetime.min))
        last = events[-1]
        opened, resolved = _t(last["opened_at"]), _t(last["resolved_at"])
        if not opened or not resolved or resolved < opened:
            continue
        entered_awaiting_user += any(e["incident_state"] == "Awaiting User Info" for e in events)
        incidents.append({
            "res_h": _hours(opened, resolved),
            "reassign": int(last["reassignment_count"]),
            "reopen": int(last["reopen_count"]),
            "stratum": (last["category"], last["priority"], last["contact_type"]),
        })
        # time by state: each event's state lasts until the next event (or resolution)
        for e, nxt in zip(events, events[1:] + [None]):
            start = _t(e["sys_updated_at"])
            end = _t(nxt["sys_updated_at"]) if nxt else resolved
            if start is None or end is None:
                continue
            end = min(end, resolved)
            if end > start and e["incident_state"] not in ("Resolved", "Closed", "-100"):
                state_hours[e["incident_state"]] += _hours(start, end)

    res = np.array([i["res_h"] for i in incidents])
    rc = np.array([i["reassign"] for i in incidents])
    p99 = float(np.percentile(res, 99))

    by_count = {}
    for k, label in ((0, "0"), (1, "1"), (2, "2"), (3, "3+")):
        m = rc >= 3 if label == "3+" else rc == k
        by_count[label] = {"incidents": int(m.sum()), "mean_h": round(float(res[m].mean()), 1), "median_h": round(float(np.median(res[m])), 1)}

    # Within-stratum comparison (same category, priority and contact channel): 1 reassignment vs none.
    strata: dict[tuple, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    for i in incidents:
        if i["reassign"] in (0, 1):
            strata[i["stratum"]][i["reassign"]].append(min(i["res_h"], p99))
    w_mean_diff, w_med_diff, w_rel, weight = 0.0, 0.0, 0.0, 0
    used = 0
    for s in strata.values():
        a, b = s.get(0, []), s.get(1, [])
        if len(a) >= MIN_STRATUM and len(b) >= MIN_STRATUM:
            n = len(a) + len(b)
            w_mean_diff += n * (np.mean(b) - np.mean(a))
            w_med_diff += n * (np.median(b) - np.median(a))
            w_rel += n * (np.mean(b) - np.mean(a)) / max(np.mean(a), 1e-9)
            weight += n
            used += 1

    # Slope per extra reassignment with stratum fixed effects (demeaned OLS), resolution capped at P99.
    y = np.minimum(res, p99)
    keys = [i["stratum"] for i in incidents]
    groups: dict[tuple, list[int]] = defaultdict(list)
    for j, k in enumerate(keys):
        groups[k].append(j)
    yd, xd = y.copy(), rc.astype(float).copy()
    for idx in groups.values():
        yd[idx] -= y[idx].mean()
        xd[idx] -= rc[idx].mean()
    slope = float((xd * yd).sum() / (xd * xd).sum())

    total = sum(state_hours.values())
    shares = {k: round(v / total, 4) for k, v in sorted(state_hours.items(), key=lambda kv: -kv[1])}
    not_waiting_on_others = state_hours.get("New", 0) + state_hours.get("Active", 0)
    return {
        "dataset": {
            "name": "Incident management process enriched event log (Amaral, Fantinato, Peres; UCI ML Repository)",
            "url": "https://doi.org/10.24432/C57S4H",
            "licence": "CC BY 4.0",
            "events": len(rows),
            "incidents": len(by_inc),
            "incidents_with_resolution_time": len(incidents),
            "sha256": SHA256,
        },
        "resolution_h": {"mean": round(float(res.mean()), 1), "median": round(float(np.median(res)), 1), "p99_cap": round(p99, 1)},
        "reassigned_at_least_once": round(float((rc >= 1).mean()), 4),
        "reassigned_two_or_more": round(float((rc >= 2).mean()), 4),
        "reopened_at_least_once": round(float(np.mean([i["reopen"] >= 1 for i in incidents])), 4),
        "resolution_by_reassignments": by_count,
        "one_vs_no_reassignment_within_strata": {
            "strata_used": used,
            "incidents_used": weight,
            "mean_extra_h": round(w_mean_diff / weight, 1),
            "median_extra_h": round(w_med_diff / weight, 1),
            "relative_to_no_reassignment_mean": round(w_rel / weight, 3),
        },
        "extra_h_per_reassignment_fixed_effects": round(slope, 1),
        "open_hours_share_by_state": shares,
        "share_entering_awaiting_user_info": round(entered_awaiting_user / len(incidents), 4),
        "new_share_of_new_plus_active": round(state_hours.get("New", 0) / not_waiting_on_others, 4),
        "caveat": "Associations in one company's log, not causal effects: harder tickets are both reassigned more and slower. "
        "A reassignment includes planned escalations, so it is not the same as a misroute.",
    }


def main() -> None:
    out = analyse(load())
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "handoff_evidence.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

"""Second real check of the time-side assumptions: a software company's helpdesk log (v1.4).

Run:  python -m analysis.handoff_evidence_2      (writes analysis/results/handoff_evidence_2.json)

Dataset: "Help Desk Tickets", Mohammad Abdellatif, Mendeley Data v3, CC BY 4.0, https://doi.org/10.17632/btm76zndnt.3 .
Real tickets of an international software company's helpdesk (2016-2023), identifiers masked by the author. issues.csv
gives each ticket's type, priority, project, creation and resolution time; issues_change_history.csv gives every
status and assignee change with its timestamp. Downloaded and verified by SHA-256; not committed.

Same method as analysis/handoff_evidence.py (UCI ServiceNow log), so the two companies can be compared:
- extra resolution hours that go with one hand-off (assignee change after the first assignment), within the same
  ticket type, priority and project; and the fixed-effects slope per extra hand-off;
- share of open hours by status: "open" / "to_do" = not yet picked up (queue), "waiting" / "pending_customer_approval" =
  waiting on the customer, the rest = being worked on or in review.
Helpdesk tickets only (types Ticket, Service, HD Service; resolution Done); development work items are left out.
Associations, not causes: hard tickets are both handed off more and slower. This is a customer-facing helpdesk, not an
internal IT desk, so it checks the shape of the assumptions, not their values for Ericsson.
"""
from __future__ import annotations

import csv
import hashlib
import json
import urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

from analysis.pilot_selection import RESULTS

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://data.mendeley.com/public-files/datasets/btm76zndnt/files/"
FILES = {
    "issues.csv": ("2018b884-181a-482b-8a06-a86bbf41f4e7", "eab3b8857bc19bd917e0767fb9c30b7714d5468b25c5a1c1cd71a760e9602f02"),
    "issues_change_history.csv": ("2149d418-c031-428f-a318-9b6e9382043d", "93f6d99893bac6eb755c075dc4a3c3f655cab7c6b4e2d54a3dca0b26e4b6a3c6"),
}
CACHE = ROOT / "ml-service" / ".cache" / "abdellatif_helpdesk"
TYPES = {"Ticket", "Service", "HD Service"}
QUEUE = {"open", "to_do"}
WAIT_CUSTOMER = {"waiting", "pending_customer_approval"}
END = {"resolved", "done", "closed", "resolved_under_monitoring", "cancelled", "rejected"}
MIN_STRATUM = 10


def _fetch(name: str) -> Path:
    fid, sha = FILES[name]
    path = CACHE / name
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(BASE + fid + "/file_downloaded", path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != sha:
        raise SystemExit(f"{name}: hash mismatch {digest}")
    return path


def _t(s: str) -> datetime | None:
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def analyse() -> dict:
    with _fetch("issues.csv").open(encoding="utf-8", newline="") as f:
        issues = {}
        for r in csv.DictReader(f):
            if r["issue_type"] in TYPES and r["issue_resolution"] == "Done":
                a, b = _t(r["issue_created"]), _t(r["issue_resolution_date"])
                if a and b and b > a:
                    issues[str(int(float(r["id"])))] = {"created": a, "resolved": b,
                                                        "stratum": (r["issue_type"], r["issue_priority"], r["issue_proj"])}
    changes: dict[str, list] = defaultdict(list)
    with _fetch("issues_change_history.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            k = str(int(float(r["issueid"])))
            if k in issues and (t := _t(r["created"])):
                changes[k].append((t, r["field"], r["value"]))
    inc, state_h = [], defaultdict(float)
    hist_start = min(t for ev in changes.values() for t, _, _ in ev)
    dropped = {"no_status_history": 0, "created_before_history": 0, "never_reached_end_status": 0}
    for k, i in issues.items():
        ev = sorted(changes.get(k, []))
        # Many old tickets were closed in bulk without any recorded workflow; their resolution dates measure the clean-up,
        # not the work. Keep tickets created after the history starts that reach an end status in the history, and take
        # resolution as the first end status there.
        if i["created"] < hist_start:
            dropped["created_before_history"] += 1
            continue
        if not any(fld == "status" for _, fld, _ in ev):
            dropped["no_status_history"] += 1
            continue
        end_t = next((t for t, fld, val in ev if fld == "status" and val in END), None)
        if end_t is None or end_t <= i["created"]:
            dropped["never_reached_end_status"] += 1
            continue
        i = {**i, "resolved": end_t}
        ev = [e for e in ev if e[0] <= end_t]
        n_assign = sum(1 for _, fld, _ in ev if fld == "assignee")
        res_h = (i["resolved"] - i["created"]).total_seconds() / 3600
        inc.append({"res_h": res_h, "handoffs": max(0, n_assign - 1), "stratum": i["stratum"]})
        status, t0 = "open", i["created"]
        for t, fld, val in ev + [(i["resolved"], "status", "resolved")]:
            if fld != "status":
                continue
            t = min(t, i["resolved"])
            if t > t0 and status not in END:
                state_h[status] += (t - t0).total_seconds() / 3600
            status, t0 = val, max(t0, t)
    res = np.array([x["res_h"] for x in inc])
    hc = np.array([x["handoffs"] for x in inc])
    p99 = float(np.percentile(res, 99))
    strata: dict[tuple, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    for x in inc:
        if x["handoffs"] in (0, 1):
            strata[x["stratum"]][x["handoffs"]].append(min(x["res_h"], p99))
    w_mean, w_med, w_rel, weight, used = 0.0, 0.0, 0.0, 0, 0
    for s in strata.values():
        a, b = s.get(0, []), s.get(1, [])
        if len(a) >= MIN_STRATUM and len(b) >= MIN_STRATUM:
            n = len(a) + len(b)
            w_mean += n * (np.mean(b) - np.mean(a))
            w_med += n * (np.median(b) - np.median(a))
            w_rel += n * (np.mean(b) - np.mean(a)) / max(np.mean(a), 1e-9)
            weight += n
            used += 1
    y = np.minimum(res, p99)
    groups: dict[tuple, list[int]] = defaultdict(list)
    for j, x in enumerate(inc):
        groups[x["stratum"]].append(j)
    yd, xd = y.copy(), hc.astype(float).copy()
    for idx in groups.values():
        yd[idx] -= y[idx].mean()
        xd[idx] -= hc[idx].mean()
    slope = float((xd * yd).sum() / (xd * xd).sum())
    total = sum(state_h.values())
    by_count = {}
    for k, label in ((0, "0"), (1, "1"), (2, "2+")):
        m = hc >= 2 if label == "2+" else hc == k
        by_count[label] = {"tickets": int(m.sum()), "mean_h": round(float(res[m].mean()), 1),
                           "median_h": round(float(np.median(res[m])), 1)}
    return {
        "dataset": {"name": "Help Desk Tickets (M. Abdellatif, Mendeley Data v3)", "url": "https://doi.org/10.17632/btm76zndnt.3",
                    "licence": "CC BY 4.0", "helpdesk_tickets_used": len(inc),
                    "helpdesk_tickets_dropped": dropped, "history_starts": hist_start.isoformat(),
                    "sha256": {n: hashlib.sha256((CACHE / n).read_bytes()).hexdigest() for n in FILES}},
        "resolution_h": {"mean": round(float(res.mean()), 1), "median": round(float(np.median(res)), 1), "p99_cap": round(p99, 1)},
        "handed_off_at_least_once": round(float((hc >= 1).mean()), 4),
        "resolution_by_handoffs": by_count,
        "one_vs_no_handoff_within_strata": {"strata_used": used, "tickets_used": weight,
                                            "mean_extra_h": round(w_mean / weight, 1) if weight else None,
                                            "median_extra_h": round(w_med / weight, 1) if weight else None,
                                            "relative_to_no_handoff_mean": round(w_rel / weight, 3) if weight else None},
        "extra_h_per_handoff_fixed_effects": round(slope, 1),
        "open_hours_share": {"queue_not_picked_up": round(sum(state_h[s] for s in QUEUE) / total, 4),
                             "waiting_on_customer": round(sum(state_h[s] for s in WAIT_CUSTOMER) / total, 4),
                             "by_status": {k: round(v / total, 4) for k, v in sorted(state_h.items(), key=lambda kv: -kv[1])}},
        "caveat": "Associations in one company's customer helpdesk, not causal effects; checks shape, not Ericsson's values.",
    }


def main() -> None:
    out = analyse()
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "handoff_evidence_2.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

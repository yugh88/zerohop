"""Evaluate the production IntentClassifier pipeline on a public, real IT-ticket dataset.

Run:  python -m zerohop_ml.ml.real_eval [--csv PATH] [--folds 5]
Writes ml-service/results/real_eval.json.

Dataset: "IT Service Ticket Classification" (Kaggle, adisongoh), 47,837 real helpdesk
tickets, anonymised and pre-cleaned by the publisher (lower-cased, stop words removed),
labelled with 8 topic groups (Hardware, HR Support, Access, Miscellaneous, Storage,
Purchase, Internal Project, Administrative rights). Fetched from a public GitHub mirror
and verified by SHA-256; it is not committed to this repo.

Its label set is NOT ZeroHop's 11 intents, so this tests the *method* (features, two
calibrated linear heads, Wilson-bound auto-route thresholds, minimum-evidence rule) on
real text, not the pilot taxonomy. Each topic group is treated as one resolver queue.

Protocol (no tuning on test data; model hyper-parameters exactly as in production):
- holdout: stratified 80/20; the 80% is split again 85/15 into fit / calibration
  (temperature, conformal, thresholds are fitted on calibration only);
- 5-fold stratified cross-validation with the same inner fit / calibration split.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, train_test_split

from zerohop_ml.ml.model import MIN_EVIDENCE, IntentClassifier, _softmax, evidence_tokens
from zerohop_ml.ml.train import _ece

DATA_URL = (
    "https://raw.githubusercontent.com/cibhibaskar/IT-service-ticket-classification/"
    "HEAD/all_tickets_processed_improved_v3.csv"
)
DATA_SHA256 = "044fdace33fa564e1e60453f2941dafc95539c99878b0d32746950394b9dd4d4"
CACHE = Path(__file__).resolve().parents[2] / ".cache" / "it_tickets.csv"
RESULTS = Path(__file__).resolve().parents[2] / "results" / "real_eval.json"
SEED = 7


def load(path: Path | None) -> tuple[list[str], list[str]]:
    src = path or CACHE
    if not src.exists():
        src.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(DATA_URL, src)
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    if digest != DATA_SHA256:
        raise SystemExit(f"dataset hash mismatch: {digest}")
    with src.open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["Document"].strip()]
    return [r["Document"] for r in rows], [r["Topic_group"] for r in rows]


def evaluate(texts: list[str], labels: list[str], tr_idx: np.ndarray, te_idx: np.ndarray) -> dict:
    """Fit on tr_idx (with an inner 85/15 fit / calibration split), score on te_idx."""
    y_all = np.asarray(labels)
    fit_idx, cal_idx = train_test_split(tr_idx, test_size=0.15, stratify=y_all[tr_idx], random_state=SEED)
    t0 = time.time()
    model = IntentClassifier().fit(
        [texts[i] for i in fit_idx], [labels[i] for i in fit_idx],
        [texts[i] for i in cal_idx], [labels[i] for i in cal_idx],
    )
    fit_s = time.time() - t0
    te_texts = [texts[i] for i in te_idx]
    y = np.array([model.classes_.index(labels[i]) for i in te_idx])
    X = model.features.transform(te_texts)
    probs = model._proba_from_X(X)
    # before temperature scaling: both heads at T = 1, averaged (same ensemble, uncalibrated)
    raw = (_softmax(model.clf.decision_function(X)) + _softmax(model.svm.decision_function(X))) / 2
    pred, conf = probs.argmax(1), probs.max(1)
    thr = np.array([model.thresholds[model.classes_[k]] for k in pred])
    auto = (conf >= thr) & (np.array([evidence_tokens(t) for t in te_texts]) >= MIN_EVIDENCE)
    return {
        "train": len(fit_idx),
        "calibration": len(cal_idx),
        "test": len(te_idx),
        "fit_seconds": round(fit_s, 1),
        "accuracy": float(accuracy_score(y, pred)),
        "macro_f1": float(f1_score(y, pred, average="macro")),
        "ece_before_temperature": _ece(raw, y),
        "ece_after_temperature": _ece(probs, y),
        "auto_route_share": float(auto.mean()),
        "auto_route_precision": float((pred[auto] == y[auto]).mean()) if auto.any() else None,
        "not_auto_routed_accuracy": float((pred[~auto] == y[~auto]).mean()) if (~auto).any() else None,
        "thresholds": {k: round(v, 4) for k, v in model.thresholds.items()},
        "per_class_f1": dict(zip(model.classes_, f1_score(y, pred, average=None).round(4).tolist())),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=None)
    ap.add_argument("--folds", type=int, default=5)
    args = ap.parse_args()

    texts, labels = load(args.csv)
    y = np.asarray(labels)
    idx = np.arange(len(texts))
    classes, counts = np.unique(y, return_counts=True)

    tr, te = train_test_split(idx, test_size=0.20, stratify=y, random_state=SEED)
    holdout = evaluate(texts, labels, tr, te)
    print("holdout", json.dumps({k: v for k, v in holdout.items() if not isinstance(v, dict)}))

    folds = []
    for k, (a, b) in enumerate(StratifiedKFold(args.folds, shuffle=True, random_state=SEED).split(idx, y)):
        r = evaluate(texts, labels, a, b)
        folds.append(r)
        print(f"fold {k + 1}", json.dumps({m: v for m, v in r.items() if not isinstance(v, dict)}))

    metrics = ["accuracy", "macro_f1", "ece_before_temperature", "ece_after_temperature", "auto_route_share", "auto_route_precision"]
    cv = {m: {"mean": float(np.mean([f[m] for f in folds])), "std": float(np.std([f[m] for f in folds], ddof=1))} for m in metrics}

    out = {
        "dataset": {
            "name": "IT Service Ticket Classification (Kaggle: adisongoh), public GitHub mirror",
            "url": DATA_URL,
            "sha256": DATA_SHA256,
            "tickets": len(texts),
            "labels": dict(zip(classes.tolist(), counts.tolist())),
            "majority_class_accuracy": float(counts.max() / counts.sum()),
            "note": "Real tickets, 8 topic groups; not ZeroHop's 11-intent taxonomy. Text pre-cleaned by the publisher.",
        },
        "pipeline": "zerohop_ml.ml.model.IntentClassifier, production hyper-parameters, target precision 0.95 (Wilson lower bound), min evidence 3 words",
        "protocol": "stratified 80/20 holdout and 5-fold stratified CV; inner 85/15 fit/calibration split; seed 7",
        "holdout_80_20": holdout,
        "cv_5fold": {"folds": folds, "summary": cv},
        "synthetic_reference": {"accuracy": 0.946, "auto_route_share": 0.866, "auto_route_team_precision": 0.992, "ece_after": 0.014},
    }
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(out, indent=2))
    print("cv", json.dumps(cv, indent=1))


if __name__ == "__main__":
    main()

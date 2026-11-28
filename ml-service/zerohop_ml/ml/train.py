"""Train, evaluate and persist the intent classifier.

    python -m zerohop_ml.ml.train            # writes artifacts/intent_model.joblib + artifacts/report.json

The report is what a model-governance review looks at before the model is
allowed to route anything automatically (see docs/04-automation-boundary.md).
"""

from __future__ import annotations

import itertools
import json
import random
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from zerohop_ml.ml.model import IntentClassifier, _softmax
from zerohop_ml.ml.synth import generate, legacy_misroute_rate
from zerohop_ml.taxonomy import INTENT_KEYS, INTENTS, LEGACY_ROUTING, PILOT_CATEGORIES

ART = Path(__file__).parent / "artifacts"
MODEL_PATH = ART / "intent_model.joblib"
REPORT_PATH = ART / "report.json"


def _ece(probs: np.ndarray, y: np.ndarray, bins: int = 15) -> float:
    conf, pred = probs.max(1), probs.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for lo, hi in itertools.pairwise(edges):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs((pred[m] == y[m]).mean() - conf[m].mean())
    return float(e)


def train(n: int = 36000, seed: int = 7, label_noise: float = 0.03) -> tuple[IntentClassifier, dict]:
    t0 = time.time()
    data = generate(n, seed=seed)
    rng = random.Random(seed + 1)
    rng.shuffle(data)
    n_tr, n_cal = int(0.70 * n), int(0.15 * n)
    tr, cal, te = data[:n_tr], data[n_tr : n_tr + n_cal], data[n_tr + n_cal :]

    # historical labels are noisy (resolved by whoever picked it up) - train on noisy, test on clean
    def noisy(lbl: str) -> str:
        return rng.choice(INTENT_KEYS) if rng.random() < label_noise else lbl

    model = IntentClassifier()
    model.fit([t.text for t in tr], [noisy(t.intent) for t in tr], [t.text for t in cal], [t.intent for t in cal])
    model.version = f"tfidf-lr+svm-{time.strftime('%Y%m%d')}-s{seed}"

    texts = [t.text for t in te]
    y_true = np.array([model.classes_.index(t.intent) for t in te])
    probs = model.predict_proba(texts)
    raw_probs = _softmax(model._logits(texts))  # LR head before temperature scaling
    pred = probs.argmax(1)
    conf = probs.max(1)
    names = model.classes_
    thr = np.array([model.thresholds[names[k]] for k in pred])
    from zerohop_ml.ml.model import MIN_EVIDENCE, evidence_tokens
    auto = (conf >= thr) & (np.array([evidence_tokens(t) for t in texts]) >= MIN_EVIDENCE)

    true_team = np.array([INTENTS[t.intent].team for t in te])
    pred_team = np.array([INTENTS[names[k]].team for k in pred])
    legacy_team = np.array([LEGACY_ROUTING[t.selected_category] for t in te])

    # conformal coverage
    sets = probs >= (1 - model.conformal_q)
    sets[np.arange(len(pred)), pred] = True  # top-1 always in the set
    covered = sets[np.arange(len(y_true)), y_true]
    set_size = sets.sum(1)

    is_pilot = np.array([INTENTS[t.intent].category in PILOT_CATEGORIES for t in te])
    is_other = np.array([t.selected_category == "other_unclear" for t in te])
    legacy_excl_other = ~is_other

    report = {
        "model_version": model.version,
        "train_size": len(tr),
        "calibration_size": len(cal),
        "test_size": len(te),
        "label_noise_in_training": label_noise,
        "train_seconds": round(time.time() - t0, 2),
        "temperature": model.temperature,
        "accuracy": float(accuracy_score(y_true, pred)),
        "macro_f1": float(f1_score(y_true, pred, average="macro")),
        "team_routing_accuracy_all": float((pred_team == true_team).mean()),
        "ece_before_calibration": _ece(raw_probs, y_true),
        "ece_after_calibration": _ece(probs, y_true),
        "auto_route_coverage": float(auto.mean()),
        "auto_route_team_precision": float((pred_team[auto] == true_team[auto]).mean()),
        "auto_route_intent_precision": float((pred[auto] == y_true[auto]).mean()),
        "conformal_alpha": model.alpha,
        "conformal_empirical_coverage": float(covered.mean()),
        "conformal_mean_set_size": float(set_size.mean()),
        "share_singleton_sets": float((set_size == 1).mean()),
        "legacy_misroute_rate_test_excl_other": float((legacy_team[legacy_excl_other] != true_team[legacy_excl_other]).mean()),
        "pilot_scope": {
            "tickets": int(is_pilot.sum()),
            "legacy_misroute_rate": float((legacy_team[is_pilot & ~is_other] != true_team[is_pilot & ~is_other]).mean()),
            "auto_coverage": float(auto[is_pilot].mean()),
            "auto_team_precision": float((pred_team[is_pilot & auto] == true_team[is_pilot & auto]).mean()),
            "other_unclear_capture_rate": float(auto[is_pilot & is_other].mean()) if (is_pilot & is_other).any() else None,
        },
        "thresholds": model.thresholds,
        "per_intent": classification_report(y_true, pred, target_names=names, output_dict=True, zero_division=0),
        "confusion_matrix": {"labels": names, "matrix": confusion_matrix(y_true, pred).tolist()},
        "legacy_misroute_by_category": legacy_misroute_rate(te),
        "risk_coverage_curve": _risk_coverage(conf, pred == y_true),
    }
    model.metrics = {k: report[k] for k in ("accuracy", "macro_f1", "auto_route_coverage", "auto_route_team_precision", "ece_after_calibration", "conformal_empirical_coverage")}
    return model, report


def _risk_coverage(conf: np.ndarray, correct: np.ndarray, points: int = 21) -> list[dict]:
    order = np.argsort(-conf)
    c = correct[order]
    out = []
    for cov in np.linspace(0.5, 1.0, points):
        k = max(1, int(cov * len(c)))
        out.append({"coverage": float(cov), "accuracy": float(c[:k].mean()), "threshold": float(conf[order][k - 1])})
    return out


def save(model: IntentClassifier, report: dict) -> None:
    ART.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_PATH, compress=3)
    REPORT_PATH.write_text(json.dumps(report, indent=2))


def load_or_train() -> IntentClassifier:
    if MODEL_PATH.exists():
        return joblib.load(MODEL_PATH)
    model, report = train()
    save(model, report)
    return model


if __name__ == "__main__":
    m, r = train()
    save(m, r)
    keys = ["model_version", "train_seconds", "accuracy", "macro_f1", "team_routing_accuracy_all", "temperature", "ece_before_calibration",
            "ece_after_calibration", "auto_route_coverage", "auto_route_team_precision", "conformal_empirical_coverage",
            "conformal_mean_set_size", "share_singleton_sets", "legacy_misroute_rate_test_excl_other", "pilot_scope", "legacy_misroute_by_category", "thresholds"]
    print(json.dumps({k: r[k] for k in keys}, indent=2))

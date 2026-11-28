"""Model bake-off on identical splits. Run:  python -m zerohop_ml.ml.benchmark

Reports for each candidate:
  accuracy / macro-F1      raw model quality
  ECE                      calibration (after temperature scaling where applicable)
  cov@95                   share of tickets auto-routed while team precision >= 95% (Wilson LB)
  system_acc               end-to-end routing accuracy of the full decision policy:
                           auto-route above threshold; otherwise ask the employee to pick from
                           the conformal set (correct if the true intent is offered); otherwise
                           human triage (assumed correct, but costs a triage touch)
Also estimates the Bayes ceiling: on texts that occur with several labels, no model
can beat always predicting the majority label.
"""

from __future__ import annotations

import json
import random
import time
from collections import Counter, defaultdict

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion
from sklearn.svm import LinearSVC

from zerohop_ml.ml.model import _softmax, _wilson_lower, normalise
from zerohop_ml.ml.synth import generate
from zerohop_ml.ml.train import _ece
from zerohop_ml.taxonomy import INTENT_KEYS, INTENTS


def feats():
    return FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, preprocessor=normalise)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True, preprocessor=normalise)),
    ])


def temp_scale(logits_cal, y_cal):
    def nll(t):
        p = _softmax(logits_cal / t)
        return -np.log(p[np.arange(len(y_cal)), y_cal] + 1e-12).mean()
    return minimize_scalar(nll, bounds=(0.05, 20), method="bounded").x


def coverage_at_precision(probs_cal, y_cal, probs_te, y_te, team_of, target=0.95):
    pred_c, conf_c = probs_cal.argmax(1), probs_cal.max(1)
    thr = {}
    for k in range(probs_cal.shape[1]):
        m = pred_c == k
        if m.sum() < 20:
            thr[k] = 0.99
            continue
        o = np.argsort(-conf_c[m])
        c, ok = conf_c[m][o], (y_cal[m] == k)[o]
        lb = _wilson_lower(np.cumsum(ok), np.arange(1, len(c) + 1))
        idx = np.where(lb >= target)[0]
        thr[k] = max(c[idx[-1]], 0.5) if len(idx) else 0.99
    pred, conf = probs_te.argmax(1), probs_te.max(1)
    auto = conf >= np.array([thr[k] for k in pred])
    team_ok = team_of[pred] == team_of[y_te]
    # conformal for the rest
    scores = 1 - probs_cal[np.arange(len(y_cal)), y_cal]
    q = np.quantile(scores, min(1, np.ceil((len(scores) + 1) * 0.95) / len(scores)), method="higher")
    sets = probs_te >= 1 - q
    sets[np.arange(len(pred)), pred] = True
    size = sets.sum(1)
    ask = ~auto & (size >= 2) & (size <= 3)
    triage = ~auto & ~ask
    ask_ok = sets[np.arange(len(y_te)), y_te]
    sys_correct = np.where(auto, team_ok, np.where(ask, ask_ok, True))
    return {
        "cov@95": float(auto.mean()),
        "auto_team_precision": float(team_ok[auto].mean()) if auto.any() else None,
        "ask_rate": float(ask.mean()),
        "triage_rate": float(triage.mean()),
        "system_acc": float(sys_correct.mean()),
    }


def bayes_ceiling(train_texts, train_y, test_texts, test_y):
    by = defaultdict(Counter)
    for t, y in zip(train_texts, train_y):
        by[normalise(t)][y] += 1
    amb = [i for i, t in enumerate(test_texts) if len(by.get(normalise(t), {})) > 1]
    if not amb:
        return 1.0, 0.0
    lost = sum(1 for i in amb if by[normalise(test_texts[i])].most_common(1)[0][0] != test_y[i])
    return 1 - lost / len(test_texts), len(amb) / len(test_texts)


def main(n: int = 36000, seed: int = 7) -> None:
    data = generate(n, seed=seed)
    rng = random.Random(seed + 1)
    rng.shuffle(data)
    n_tr, n_cal = int(0.7 * n), int(0.15 * n)
    tr, cal, te = data[:n_tr], data[n_tr:n_tr + n_cal], data[n_tr + n_cal:]
    labels = sorted(INTENT_KEYS)
    idx = {k: i for i, k in enumerate(labels)}
    team_of = np.array([INTENTS[k].team for k in labels])
    Xtr_t, Xcal_t, Xte_t = [t.text for t in tr], [t.text for t in cal], [t.text for t in te]
    noisy = [rng.choice(INTENT_KEYS) if rng.random() < 0.03 else t.intent for t in tr]
    ytr = np.array([idx[k] for k in noisy])
    ycal = np.array([idx[t.intent] for t in cal])
    yte = np.array([idx[t.intent] for t in te])

    f = feats()
    Xtr = f.fit_transform(Xtr_t)
    Xcal, Xte = f.transform(Xcal_t), f.transform(Xte_t)

    def lr(C):
        return LogisticRegression(C=C, max_iter=3000, class_weight="balanced")

    candidates = {
        **{f"logreg C={C}": ("logit", lr(C)) for C in (2, 8, 32)},
        "linear SVM + temp": ("logit", LinearSVC(C=0.5, class_weight="balanced")),
        "SGD modified-huber": ("proba", SGDClassifier(loss="modified_huber", alpha=2e-5, class_weight="balanced", max_iter=50, random_state=0)),
        "complement NB": ("proba", ComplementNB(alpha=0.3)),
        "SVM isotonic-calibrated": ("proba", CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced"), method="isotonic", cv=3)),
    }
    rows = []
    store = {}
    for name, (kind, clf) in candidates.items():
        t0 = time.time()
        clf.fit(Xtr, ytr)
        if kind == "logit":
            lc, lt = clf.decision_function(Xcal), clf.decision_function(Xte)
            T = temp_scale(lc, ycal)
            pc, pt = _softmax(lc / T), _softmax(lt / T)
        else:
            pc, pt = clf.predict_proba(Xcal), clf.predict_proba(Xte)
        store[name] = (pc, pt)
        rows.append(_row(name, pt, pc, ycal, yte, team_of, time.time() - t0))
    # soft-vote ensemble of the best linear models
    pc = (store["logreg C=8"][0] + store["linear SVM + temp"][0] + store["SVM isotonic-calibrated"][0]) / 3
    pt = (store["logreg C=8"][1] + store["linear SVM + temp"][1] + store["SVM isotonic-calibrated"][1]) / 3
    rows.append(_row("ensemble (LR+SVM+SVM-iso)", pt, pc, ycal, yte, team_of, 0))
    ceil, amb_share = bayes_ceiling(Xtr_t, [t.intent for t in tr], Xte_t, [t.intent for t in te])
    out = {"rows": rows, "bayes_ceiling_accuracy": ceil, "share_test_texts_seen_with_multiple_labels": amb_share}
    print(f"{'model':30s} {'acc':>6s} {'mF1':>6s} {'ECE':>6s} {'cov@95':>7s} {'autoP':>6s} {'ask':>6s} {'triage':>7s} {'sysAcc':>7s} {'sec':>5s}")
    for r in rows:
        print(f"{r['model']:30s} {r['accuracy']:.4f} {r['macro_f1']:.4f} {r['ece']:.4f} {r['cov@95']:.4f}  {r['auto_team_precision']:.4f} "
              f"{r['ask_rate']:.4f} {r['triage_rate']:.4f}  {r['system_acc']:.4f} {r['fit_s']:5.1f}")
    print(f"Bayes ceiling (irreducible ambiguity) ~ {ceil:.4f}; ambiguous share of test {amb_share:.3f}")
    from pathlib import Path
    (Path(__file__).parent / "artifacts" / "benchmark.json").write_text(json.dumps(out, indent=2))


def _row(name, pt, pc, ycal, yte, team_of, secs):
    pred = pt.argmax(1)
    return {"model": name, "accuracy": float(accuracy_score(yte, pred)), "macro_f1": float(f1_score(yte, pred, average="macro")),
            "ece": _ece(pt, yte), **coverage_at_precision(pc, ycal, pt, yte, team_of), "fit_s": round(secs, 1)}


if __name__ == "__main__":
    main()

"""Real-data evidence for the routing approach (Task 3): pilot-type tickets, a second real dataset,
the simple keyword-rules baseline, and a cross-dataset (out-of-domain) test.

Run:  python -m zerohop_ml.ml.real_evidence          (about 6 minutes on a laptop CPU)
Writes ml-service/results/real_evidence.json and ml-service/results/pilot_filter_sample.md.

Datasets (both real, both openly licensed, neither committed to this repo; downloaded and verified by SHA-256):
- A: "IT Service Ticket Classification Dataset", Adison Goh, Kaggle, CC0: Public Domain,
  https://www.kaggle.com/datasets/adisongoh/it-service-ticket-classification-dataset . 47,837 tickets, 8 topic
  groups, text pre-cleaned by the publisher. The publisher does not say where the tickets come from. The file is
  byte-identical (same SHA-256) to the GitHub mirror used by real_eval.py.
- B: "Classification of IT Support Tickets", L. S. B. Pereira, Federal Institute of Santa Catarina, Zenodo, CC BY 4.0,
  https://doi.org/10.5281/zenodo.7648117 . 2,229 real tickets from an IT support company in Brazil, 7 categories,
  labelled by three support professionals, personal data removed by the publisher.

Every model run uses the production IntentClassifier with production hyper-parameters (the same as real_eval.py).
Keywords for the pilot filter, the keyword-rules settings and the cross-dataset label mapping are written down in
evidence_config.json before any result was computed.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.model_selection import StratifiedKFold, train_test_split

from zerohop_ml.ml.model import _GENERIC, MIN_EVIDENCE, IntentClassifier, evidence_tokens, normalise
from zerohop_ml.ml.real_eval import load as load_kaggle
from zerohop_ml.ml.train import _ece

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / ".cache"
RESULTS = ROOT / "results"
CONFIG = json.loads((HERE / "evidence_config.json").read_text())
SEED = 7
FOLDS = 5
BOOT = 1000

ZENODO = "https://zenodo.org/records/7648117/files/{}?download=1"
ZENODO_SHA = {
    "X_train.csv": "789712f97fb472544eeb82d8f5a142ed46e0bf254c6c34ac53a9f1575a9d460e",
    "y_train.csv": "cb851ff4d5e792886504b3040bcc85a5dbf94514d31293eddd6d69fcb7278d53",
    "X_test.csv": "4b808bc32c57f063960a3a4e7a4a30769c96be8143649aadc86835f4cb9763e5",
    "y_test.csv": "2b10db5e2f071e649efb3d40dd007ec62bc661f35b4afaf44117a00865760f94",
}


# ------------------------------------------------------------------ data
def _fetch(name: str) -> Path:
    path = CACHE / "zenodo_7648117" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(ZENODO.format(name), path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != ZENODO_SHA[name]:
        raise SystemExit(f"{name}: hash mismatch {digest}")
    return path


def load_zenodo() -> dict[str, tuple[list[str], list[str]]]:
    out = {}
    for split in ("train", "test"):
        with _fetch(f"X_{split}.csv").open(encoding="utf-8", newline="") as f:
            text = {r["id"]: r["text"] for r in csv.DictReader(f)}
        with _fetch(f"y_{split}.csv").open(encoding="utf-8", newline="") as f:
            label = {r["id"]: r["category_truth"] for r in csv.DictReader(f)}
        ids = [i for i in text if i in label and text[i].strip()]
        out[split] = ([text[i] for i in ids], [label[i] for i in ids])
    return out


_PLACEHOLDER = re.compile(r"\[[A-Z ]+\]")


def kaggle_style(text: str) -> str:
    """Clean text the way the Kaggle publisher did (lower-case, no stop words), so cross-dataset tests compare words, not formatting."""
    t = _PLACEHOLDER.sub(" ", text).lower()
    return " ".join(w for w in re.findall(r"[a-z]+", t) if w not in ENGLISH_STOP_WORDS and len(w) > 1)


# ------------------------------------------------------------------ pilot filter
def _has(text: str, words: list[str]) -> bool:
    return any(re.search(r"\b" + re.escape(w) + r"\b", text) for w in words)


def pilot_group(text: str, strict: bool = False) -> str | None:
    t = text.lower()
    f = CONFIG["pilot_filter_strict" if strict else "pilot_filter"]
    if _has(t, f["vpn_remote_access"]["any_phrase"]):
        return "vpn_remote_access"
    if _has(t, f["laptop_performance"]["device_word"]) and _has(t, f["laptop_performance"]["symptom_word"]):
        return "laptop_performance"
    return None


# ------------------------------------------------------------------ keyword-rules baseline
def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", normalise(text)) if w not in _GENERIC and len(w) > 1}


class KeywordRules:
    """Words typical of each resolving team in past tickets; the team with the strongest matched words wins."""

    def __init__(self, min_df: int, min_precision: float, max_words: int) -> None:
        self.min_df, self.min_precision, self.max_words = min_df, min_precision, max_words
        self.rules: dict[str, list[tuple[str, float]]] = {}
        self.majority = ""

    def fit(self, texts: list[str], labels: list[str]) -> KeywordRules:
        df: dict[str, Counter] = defaultdict(Counter)
        for t, y in zip(texts, labels):
            for w in _words(t):
                df[w][y] += 1
        cand: dict[str, list[tuple[float, int, str]]] = defaultdict(list)
        for w, c in df.items():
            team, n = c.most_common(1)[0]
            total = sum(c.values())
            if n >= self.min_df and n / total >= self.min_precision:
                cand[team].append((n / total, n, w))
        self.rules = {team: [(w, round(p, 4)) for p, _, w in sorted(v, reverse=True)[: self.max_words]] for team, v in cand.items()}
        self.majority = Counter(labels).most_common(1)[0][0]
        return self

    def predict(self, text: str) -> str | None:
        return self.predict_scored(text)[0]

    def predict_scored(self, text: str) -> tuple[str | None, float]:
        """Team and margin (winning score minus runner-up): a larger margin means a clearer keyword match."""
        words = _words(text)
        score = {team: sum(p for w, p in r if w in words) for team, r in self.rules.items()}
        ranked = sorted(score.items(), key=lambda kv: -kv[1])
        if not ranked or ranked[0][1] == 0 or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
            return None, 0.0
        return ranked[0][0], ranked[0][1] - (ranked[1][1] if len(ranked) > 1 else 0.0)


# ------------------------------------------------------------------ evaluation core
def _fit(texts: list[str], labels: list[str]) -> IntentClassifier:
    idx = np.arange(len(texts))
    fit_idx, cal_idx = train_test_split(idx, test_size=0.15, stratify=np.asarray(labels), random_state=SEED)
    return IntentClassifier().fit(
        [texts[i] for i in fit_idx], [labels[i] for i in fit_idx], [texts[i] for i in cal_idx], [labels[i] for i in cal_idx]
    )


def _score(model: IntentClassifier, texts: list[str]) -> tuple[np.ndarray, np.ndarray]:
    probs = model._proba_from_X(model.features.transform(texts))
    pred = probs.argmax(1)
    thr = np.array([model.thresholds[model.classes_[k]] for k in pred])
    auto = (probs.max(1) >= thr) & (np.array([evidence_tokens(t) for t in texts]) >= MIN_EVIDENCE)
    return probs, auto


def out_of_fold(texts: list[str], labels: list[str], folds: int = FOLDS) -> dict:
    """Every ticket is scored by a model and by keyword rules that never saw it (stratified k-fold)."""
    y = np.asarray(labels)
    classes = sorted(set(labels))
    n = len(texts)
    probs = np.zeros((n, len(classes)))
    auto = np.zeros(n, bool)
    rule_pred: list[str | None] = [None] * n
    rule_margin = np.zeros(n)
    rule_forced: list[str] = [""] * n
    rule_sets = []
    for a, b in StratifiedKFold(folds, shuffle=True, random_state=SEED).split(np.arange(n), y):
        tr_t, tr_y = [texts[i] for i in a], [labels[i] for i in a]
        model = _fit(tr_t, tr_y)
        assert model.classes_ == classes
        p, au = _score(model, [texts[i] for i in b])
        probs[b], auto[b] = p, au
        rules = KeywordRules(**{k: CONFIG["keyword_rules"][k] for k in ("min_df", "min_precision", "max_words")}).fit(tr_t, tr_y)
        rule_sets.append(rules.rules)
        for i in b:
            r, rule_margin[i] = rules.predict_scored(texts[i])
            rule_pred[i] = r
            rule_forced[i] = r or rules.majority
    return {"classes": classes, "y": y, "probs": probs, "auto": auto, "rule_pred": rule_pred, "rule_margin": rule_margin,
            "rule_forced": rule_forced, "rule_sets": rule_sets}


def _wilson(k: float, n: int) -> list[float]:
    if n == 0:
        return [float("nan"), float("nan")]
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(float(c - h), 4), round(float(c + h), 4)]


def summarise(o: dict, mask: np.ndarray) -> dict:
    """Model vs keyword rules on the tickets in `mask`. 'Wrong team' counts a ticket routed alone to the wrong team,
    plus tickets left to people at the human misroute rate (low / mid / high)."""
    classes, y = o["classes"], o["y"][mask]
    probs, auto = o["probs"][mask], o["auto"][mask]
    n = int(mask.sum())
    yi = np.array([classes.index(v) for v in y])
    pred = probs.argmax(1)
    right = pred == yi
    rp = [r for r, m in zip(o["rule_pred"], mask) if m]
    rf = np.array([r for r, m in zip(o["rule_forced"], mask) if m])
    fires = np.array([r is not None for r in rp])
    rule_right = np.array([r == t for r, t in zip(rp, y)])
    out = {
        "tickets": n,
        "labels": dict(Counter(y.tolist()).most_common()),
        "model": {
            "accuracy": round(float(right.mean()), 4),
            "accuracy_95ci": _wilson(right.sum(), n),
            "auto_route_share": round(float(auto.mean()), 4),
            "auto_route_precision": round(float(right[auto].mean()), 4) if auto.any() else None,
            "auto_route_precision_95ci": _wilson(right[auto].sum(), int(auto.sum())),
            "ece": round(_ece(probs, yi), 4),
            "per_class_recall": {c: round(float(right[yi == k].mean()), 4) for k, c in enumerate(classes) if (yi == k).any()},
        },
        "keyword_rules": {
            "accuracy_forced": round(float((rf == y).mean()), 4),
            "fires_share": round(float(fires.mean()), 4),
            "precision_when_fires": round(float(rule_right[fires].mean()), 4) if fires.any() else None,
        },
        "wrong_team": {},
    }
    # Fairer baseline: the rules also hand over their least clear tickets, routing alone only their clearest matches
    # (largest margin) at the same share of tickets as the model routes alone.
    margin = o["rule_margin"][mask]
    k_auto = int(auto.sum())
    order = np.argsort(-margin, kind="stable")
    rules_auto = np.zeros(n, bool)
    rules_auto[order[:k_auto]] = True
    rules_auto &= fires
    out["keyword_rules"]["at_model_coverage"] = {
        "routed_alone_share": round(float(rules_auto.mean()), 4),
        "precision_routed_alone": round(float(rule_right[rules_auto].mean()), 4) if rules_auto.any() else None,
    }
    rng = np.random.default_rng(SEED)
    for h in CONFIG["human_misroute"]:
        model_wrong = (auto & ~right) + (~auto) * h
        rules_wrong = (fires & ~rule_right) + (~fires) * h
        diff = rules_wrong - model_wrong
        boot = [diff[rng.integers(0, n, n)].mean() for _ in range(BOOT)]
        rules_cov_wrong = (rules_auto & ~rule_right) + (~rules_auto) * h
        diff_cov = rules_cov_wrong - model_wrong
        boot_cov = [diff_cov[rng.integers(0, n, n)].mean() for _ in range(BOOT)]
        out["wrong_team"][f"human_{h}"] = {
            "keyword_rules_at_model_coverage": round(float(rules_cov_wrong.mean()), 4),
            "model_better_than_coverage_matched_rules_pp": round(float(diff_cov.mean()) * 100, 2),
            "model_better_than_coverage_matched_rules_pp_95ci": [
                round(float(np.percentile(boot_cov, 2.5)) * 100, 2), round(float(np.percentile(boot_cov, 97.5)) * 100, 2)],
            "model": round(float(model_wrong.mean()), 4),
            "keyword_rules": round(float(rules_wrong.mean()), 4),
            "model_better_by_pp": round(float(diff.mean()) * 100, 2),
            "model_better_by_pp_95ci": [round(float(np.percentile(boot, 2.5)) * 100, 2), round(float(np.percentile(boot, 97.5)) * 100, 2)],
        }
    out["accuracy_gap_forced_pp"] = round((out["model"]["accuracy"] - out["keyword_rules"]["accuracy_forced"]) * 100, 2)
    return out


# ------------------------------------------------------------------ out-of-domain
def cross_dataset(train_t: list[str], train_y: list[str], test_t: list[str], test_y: list[str], to_train_label: dict[str, str]) -> dict:
    """Train on one dataset, test on another, on the label pairs that mean the same thing in both."""
    model = _fit(train_t, train_y)
    keep = [i for i, v in enumerate(test_y) if v in to_train_label]
    texts = [test_t[i] for i in keep]
    truth = np.array([model.classes_.index(to_train_label[test_y[i]]) for i in keep])
    probs, auto = _score(model, texts)
    right = probs.argmax(1) == truth
    cols = sorted({model.classes_.index(v) for v in to_train_label.values()})
    restricted = np.array(cols)[probs[:, cols].argmax(1)] == truth
    return {
        "tickets": len(keep),
        "accuracy_all_labels": round(float(right.mean()), 4),
        "accuracy_all_labels_95ci": _wilson(right.sum(), len(keep)),
        "accuracy_shared_labels_only": round(float(restricted.mean()), 4),
        "auto_route_share": round(float(auto.mean()), 4),
        "auto_route_precision": round(float(right[auto].mean()), 4) if auto.any() else None,
        "auto_routed_tickets": int(auto.sum()),
    }


def in_domain_shared(o: dict, shared: list[str]) -> dict:
    """In-domain reference for the cross-dataset test: out-of-fold results on the same shared labels."""
    classes, y = o["classes"], o["y"]
    mask = np.isin(y, shared)
    yi = np.array([classes.index(v) for v in y[mask]])
    probs = o["probs"][mask]
    cols = sorted(classes.index(s) for s in shared)
    return {
        "tickets": int(mask.sum()),
        "accuracy_all_labels": round(float((probs.argmax(1) == yi).mean()), 4),
        "accuracy_shared_labels_only": round(float((np.array(cols)[probs[:, cols].argmax(1)] == yi).mean()), 4),
        "auto_route_share": round(float(o["auto"][mask].mean()), 4),
    }


# ------------------------------------------------------------------ main
def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    k_text, k_lab = load_kaggle(None)
    z = load_zenodo()
    z_text, z_lab = z["train"][0] + z["test"][0], z["train"][1] + z["test"][1]
    print(f"Kaggle {len(k_text)}  Zenodo {len(z_text)}")

    # A1 · pilot-type tickets in the Kaggle set (out-of-fold, so every matched ticket is a test ticket)
    groups = np.array([pilot_group(t) or "" for t in k_text])
    ok = out_of_fold(k_text, k_lab)
    pilot_mask = groups != ""
    res_k = {
        "all_tickets": summarise(ok, np.ones(len(k_text), bool)),
        "pilot_type_tickets": summarise(ok, pilot_mask),
        "vpn_remote_access": summarise(ok, groups == "vpn_remote_access"),
        "laptop_performance": summarise(ok, groups == "laptop_performance"),
    }
    strict = np.array([pilot_group(t, strict=True) or "" for t in k_text])
    res_k["pilot_type_tickets_strict_filter"] = summarise(ok, strict != "")
    print("kaggle pilot", json.dumps(res_k["pilot_type_tickets"]["model"]), json.dumps(res_k["pilot_type_tickets"]["wrong_team"]))

    rnd = random.Random(SEED)
    sample = rnd.sample(list(np.flatnonzero(pilot_mask)), 20)
    pred = ok["probs"].argmax(1)
    lines = [
        "# 20 random tickets matched by the pilot filter (Kaggle CC0 dataset, seed 7)",
        "",
        "Filter keywords: `ml-service/zerohop_ml/ml/evidence_config.json`. Text is as published (pre-cleaned by the publisher).",
        (
            f"Matched {int(pilot_mask.sum())} of {len(k_text)} tickets: {int((groups == 'vpn_remote_access').sum())} remote access, "
            f"{int((groups == 'laptop_performance').sum())} laptop performance."
        ),
        "",
        "| # | Filter group | Dataset label | Model (out-of-fold) | Routed alone | Ticket text (first 220 characters) |",
        "|---|---|---|---|---|---|",
    ]
    for j, i in enumerate(sorted(sample), 1):
        txt = k_text[i][:220].replace("|", "/")
        lines.append(f"| {j} | {groups[i]} | {k_lab[i]} | {ok['classes'][pred[i]]} | {'yes' if ok['auto'][i] else 'no'} | {txt} |")
    s_sample = rnd.sample(list(np.flatnonzero(strict != "")), 20)
    lines += ["", f"## Strict filter (added after reading the sample above): {int((strict != '').sum())} matched; 20 random", "",
              "| # | Filter group | Dataset label | Model (out-of-fold) | Routed alone | Ticket text (first 220 characters) |",
              "|---|---|---|---|---|---|"]
    for j, i in enumerate(sorted(s_sample), 1):
        txt = k_text[i][:220].replace("|", "/")
        lines.append(f"| {j} | {strict[i]} | {k_lab[i]} | {ok['classes'][pred[i]]} | {'yes' if ok['auto'][i] else 'no'} | {txt} |")
    (RESULTS / "pilot_filter_sample.md").write_text("\n".join(lines) + "\n")

    # A2 · second real dataset: publisher's split and 5-fold out-of-fold
    zm = _fit(*z["train"])
    zp, za = _score(zm, z["test"][0])
    zy = np.array([zm.classes_.index(v) for v in z["test"][1]])
    zright = zp.argmax(1) == zy
    oz = out_of_fold(z_text, z_lab)
    res_z = {
        "publisher_split": {
            "train": len(z["train"][0]),
            "test": len(z["test"][0]),
            "accuracy": round(float(zright.mean()), 4),
            "accuracy_95ci": _wilson(zright.sum(), len(zy)),
            "auto_route_share": round(float(za.mean()), 4),
            "auto_route_precision": round(float(zright[za].mean()), 4) if za.any() else None,
            "ece": round(_ece(zp, zy), 4),
            "publisher_reported_accuracy": 0.79,
        },
        "out_of_fold_5": summarise(oz, np.ones(len(z_text), bool)),
    }
    print("zenodo", json.dumps(res_z["publisher_split"]))

    # A3 · out-of-domain: train on one real dataset, test on the other (shared labels only, Kaggle-style cleaning for both)
    pairs = CONFIG["out_of_domain_mapping"]["pairs"]
    zk = {p["zenodo"]: p["kaggle"] for p in pairs}
    kz = {p["kaggle"]: p["zenodo"] for p in pairs}
    z_clean = [kaggle_style(t) for t in z_text]
    ood = {
        "kaggle_to_zenodo": cross_dataset(k_text, k_lab, z_clean, z_lab, zk),
        "zenodo_to_kaggle": cross_dataset(z_clean, z_lab, k_text, k_lab, kz),
        "in_domain_kaggle_shared_labels": in_domain_shared(ok, list(kz)),
        "in_domain_zenodo_shared_labels": in_domain_shared(out_of_fold(z_clean, z_lab), list(zk)),
        "mapping": pairs,
    }
    print("ood", json.dumps({k: v for k, v in ood.items() if k != "mapping"}))

    out = {
        "datasets": {
            "kaggle": {
                "name": "IT Service Ticket Classification Dataset (Adison Goh, Kaggle)",
                "url": "https://www.kaggle.com/datasets/adisongoh/it-service-ticket-classification-dataset",
                "licence": "CC0: Public Domain",
                "tickets": len(k_text),
                "labels": 8,
                "provenance": "not stated by the publisher; text reads as real anonymised tickets (judgement)",
                "sha256": "044fdace33fa564e1e60453f2941dafc95539c99878b0d32746950394b9dd4d4",
            },
            "zenodo": {
                "name": "Classification of IT Support Tickets (L. S. B. Pereira, IFSC; Zenodo)",
                "url": "https://doi.org/10.5281/zenodo.7648117",
                "licence": "CC BY 4.0",
                "tickets": len(z_text),
                "labels": 7,
                "provenance": "real tickets from an IT support company in Brazil; labelled by three support professionals",
            },
        },
        "protocol": (
            f"{FOLDS}-fold stratified out-of-fold (seed {SEED}); inside each fold an 85/15 fit/calibration split; "
            "production hyper-parameters; keyword rules learned on the same training folds"
        ),
        "pilot_filter": {
            "matched": int(pilot_mask.sum()),
            "vpn_remote_access": int((groups == "vpn_remote_access").sum()),
            "laptop_performance": int((groups == "laptop_performance").sum()),
            "share_of_dataset": round(float(pilot_mask.mean()), 4),
            "sample_file": "ml-service/results/pilot_filter_sample.md",
            "strict_filter_matched": int((strict != "").sum()),
        },
        "kaggle": res_k,
        "zenodo": res_z,
        "out_of_domain": ood,
        "keyword_rules_example_fold1": ok["rule_sets"][0],
    }
    (RESULTS / "real_evidence.json").write_text(json.dumps(out, indent=2))
    print("written", RESULTS / "real_evidence.json")


if __name__ == "__main__":
    main()

"""Intent classifier with calibrated confidence and principled abstention.

Why this model and not a large language model:
* Ticket text is short and the label set is small and closed (11 intents).
  Word + character n-gram TF-IDF with linear models is a strong baseline
  for this (char n-grams absorb typos like "vnp", "outlok").
* Inference is ~1 ms on CPU, with no GPU, no external API, no data leaving the network.
* Every prediction can be explained by its top weighted terms; agents and
  auditors can see *why* a ticket went where it did.
* Retraining weekly from agent re-route feedback takes seconds.
An LLM can be added later behind the same interface for the long tail; the
pilot does not need it (case: "a sophisticated AI/ML solution is not
automatically better").

Confidence handling:
1. Temperature scaling (one parameter, fit on a held-out split) so that a
   reported 0.95 means "right ~95% of the time".
2. Per-intent auto-route thresholds chosen on validation data to meet a target
   precision (default 95%) while maximising coverage.
3. Minimum-evidence rule: fewer than 3 informative words never auto-routes,
   however confident the model looks ("vpn issue" says nothing about which VPN problem).
4. Split-conformal prediction sets at level 1-alpha: if the set holds 2-3 intents
   that map to different teams we ask the employee ONE disambiguation question
   instead of guessing; if it is larger we send the ticket to human triage.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion
from sklearn.svm import LinearSVC

_PII = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), " <email> "),
    (re.compile(r"\+?\d[\d\s-]{7,}\d"), " <phone> "),
    (re.compile(r"\b[a-z]{1,3}\d{5,}\b", re.IGNORECASE), " <id> "),
]


def normalise(text: str) -> str:
    """Lowercase, redact PII-like tokens, squeeze whitespace. Used at train AND inference."""
    t = text.lower()
    for rx, rep in _PII:
        t = rx.sub(rep, t)
    return re.sub(r"\s+", " ", t).strip()


_GENERIC = {
    "a", "an", "the", "to", "of", "and", "or", "is", "it", "my", "i", "me", "in", "on", "for", "with", "at", "be",
    "can't", "cant", "cannot", "not", "no", "do", "does", "this", "that", "from", "was", "are", "have", "has", "please",
    "pls", "help", "issue", "issues", "problem", "problems", "working", "work", "doesn't", "dont", "won't", "wont",
    "broken", "need", "needs", "needed", "asap", "urgent", "hi", "hello", "hey", "thanks", "thx", "regards", "team",
    "support", "again", "still", "also", "sometimes"
}
MIN_EVIDENCE = 3


def evidence_tokens(text: str) -> int:
    """Count informative tokens. Fewer than MIN_EVIDENCE => never auto-route ('vpn issue', 'laptop problem')."""
    return sum(1 for t in re.findall(r"[a-z0-9']+", normalise(text)) if t not in _GENERIC and len(t) > 1)


def _wilson_lower(successes: np.ndarray, n: np.ndarray, z: float = 1.96) -> np.ndarray:
    p = successes / n
    denom = 1 + z**2 / n
    centre = p + z**2 / (2 * n)
    margin = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    return (centre - margin) / denom


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


@dataclass
class Prediction:
    intent: str
    confidence: float
    top: list[tuple[str, float]]
    conformal_set: list[str]
    auto_threshold: float
    evidence: int = MIN_EVIDENCE
    explanation: list[tuple[str, float]] = field(default_factory=list)

    @property
    def above_threshold(self) -> bool:
        return self.confidence >= self.auto_threshold and self.evidence >= MIN_EVIDENCE


class IntentClassifier:
    def __init__(self, C: float = 2.0, svm_C: float = 0.5, target_precision: float = 0.95, alpha: float = 0.05) -> None:
        self.C = C
        self.target_precision = target_precision
        self.alpha = alpha
        self.features = FeatureUnion(
            [
                ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, preprocessor=normalise)),
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True, preprocessor=normalise)),
            ]
        )
        # Two linear heads on the same features, each temperature-scaled, probabilities averaged.
        # Chosen by benchmark.py: best end-to-end routing accuracy and calibration of 9 candidates.
        self.clf = LogisticRegression(C=C, max_iter=3000, class_weight="balanced")
        self.svm = LinearSVC(C=svm_C, class_weight="balanced")
        self.temperature = 1.0
        self.svm_temperature = 1.0
        self.thresholds: dict[str, float] = {}
        self.conformal_q = 1.0
        self.classes_: list[str] = []
        self.metrics: dict = {}
        self.version = "untrained"

    # ------------------------------------------------------------------ fit
    def fit(self, texts: list[str], labels: list[str], cal_texts: list[str], cal_labels: list[str]) -> IntentClassifier:
        X = self.features.fit_transform(texts)
        self.clf.fit(X, labels)
        self.svm.fit(X, labels)
        self.classes_ = list(self.clf.classes_)
        assert list(self.svm.classes_) == self.classes_
        Xc = self.features.transform(cal_texts)
        y = np.array([self.classes_.index(lbl) for lbl in cal_labels])
        self.temperature = self._fit_temperature(self.clf.decision_function(Xc), y)
        self.svm_temperature = self._fit_temperature(self.svm.decision_function(Xc), y)
        probs = self._proba_from_X(Xc)
        self.conformal_q = self._fit_conformal(probs, y)
        self.thresholds = self._fit_thresholds(probs, y)
        return self

    def _logits(self, texts: list[str]) -> np.ndarray:
        return self.clf.decision_function(self.features.transform(texts))

    @staticmethod
    def _fit_temperature(logits: np.ndarray, y: np.ndarray) -> float:
        def nll(t: float) -> float:
            p = _softmax(logits / t)
            return float(-np.log(p[np.arange(len(y)), y] + 1e-12).mean())

        return float(minimize_scalar(nll, bounds=(0.05, 20.0), method="bounded").x)

    def _fit_conformal(self, probs: np.ndarray, y: np.ndarray) -> float:
        scores = 1 - probs[np.arange(len(y)), y]
        n = len(scores)
        level = min(1.0, np.ceil((n + 1) * (1 - self.alpha)) / n)
        return float(np.quantile(scores, level, method="higher"))

    def _fit_thresholds(self, probs: np.ndarray, y: np.ndarray) -> dict[str, float]:
        """Lowest threshold per intent whose precision on calibration data is >= target
        *with 95% confidence* (Wilson lower bound), so small classes get stricter thresholds."""
        pred = probs.argmax(1)
        conf = probs.max(1)
        out: dict[str, float] = {}
        for k, name in enumerate(self.classes_):
            mask = pred == k
            if mask.sum() < 20:
                out[name] = 0.99
                continue
            c, correct = conf[mask], (y[mask] == k)
            order = np.argsort(-c)
            c, correct = c[order], correct[order]
            n = np.arange(1, len(c) + 1)
            lb = _wilson_lower(np.cumsum(correct), n)
            ok = np.where(lb >= self.target_precision)[0]
            out[name] = float(max(c[ok[-1]], 0.5)) if len(ok) else 0.99
        return out

    # -------------------------------------------------------------- predict
    def _proba_from_X(self, X) -> np.ndarray:
        p_lr = _softmax(self.clf.decision_function(X) / self.temperature)
        p_svm = _softmax(self.svm.decision_function(X) / self.svm_temperature)
        return (p_lr + p_svm) / 2

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return self._proba_from_X(self.features.transform(texts))

    def predict(self, text: str, explain: bool = True) -> Prediction:
        # One feature transform per request: both heads and the explanation reuse X.
        X = self.features.transform([text])
        p = self._proba_from_X(X)[0]
        order = np.argsort(-p)
        top = [(self.classes_[i], float(p[i])) for i in order[:3]]
        intent, conf = top[0]
        cset = [self.classes_[i] for i in order if p[i] >= 1 - self.conformal_q][:5]
        if not cset:
            cset = [intent]
        pred = Prediction(intent, conf, top, cset, self.thresholds.get(intent, 0.99), evidence_tokens(text))
        if explain:
            pred.explanation = self._explain_from_X(X, intent)
        return pred

    def _vocab(self) -> np.ndarray:
        """Word vocabulary, built once (get_feature_names_out() costs ~2 ms per call)."""
        v = getattr(self, "_vocab_cache", None)
        if v is None:
            v = self.features.transformer_list[0][1].get_feature_names_out()
            self._vocab_cache = v
        return v

    def _explain_from_X(self, X, intent: str, k: int = 5) -> list[tuple[str, float]]:
        vocab = self._vocab()
        n_word = len(vocab)
        row = X[:, :n_word].tocoo()  # FeatureUnion stacks the word block first
        coef = self.clf.coef_[self.classes_.index(intent)]
        pairs = [(vocab[j], float(v * coef[j])) for j, v in zip(row.col, row.data) if v * coef[j] > 0]
        pairs.sort(key=lambda t: -t[1])
        return pairs[:k]

    def explain(self, text: str, intent: str, k: int = 5) -> list[tuple[str, float]]:
        """Top word-level n-grams pushing the ticket towards `intent` (char features omitted for readability)."""
        return self._explain_from_X(self.features.transform([text]), intent, k)

    def __getstate__(self) -> dict:
        state = self.__dict__.copy()
        state.pop("_vocab_cache", None)  # rebuilt lazily; keeps the artifact small
        return state

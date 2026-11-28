"""Knowledge retrieval (Okapi BM25) with an intent prior, and duplicate detection.

BM25 instead of embeddings: the article set is small (tens to low hundreds),
vocabulary is concrete ("vpn", "battery", "disk"), BM25 needs no model, no GPU,
and its ranking is explainable. The intent prior means a confident classifier
decision pulls that intent's articles up even when wording differs.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from sklearn.metrics.pairwise import cosine_similarity

from zerohop_ml.ml.model import IntentClassifier, normalise

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {
    "a", "an", "the", "to", "of", "and", "or", "is", "it", "my", "i", "me", "in", "on", "for", "with", "at", "be",
    "can't", "cannot", "not", "no", "do", "does", "this", "that", "from", "was", "are", "have", "has"
}


def tokens(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(normalise(text)) if t not in _STOP and len(t) > 1]


@dataclass
class Article:
    id: str
    intent: str
    title: str
    steps: list[str]
    selfService: dict | None


class KnowledgeBase:
    def __init__(self, articles: list[Article], k1: float = 1.4, b: float = 0.75) -> None:
        self.articles = articles
        self.k1, self.b = k1, b
        self.docs = [tokens(a.title + " " + a.title + " " + " ".join(a.steps)) for a in articles]
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df: Counter[str] = Counter()
        for d in self.docs:
            df.update(set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.tf = [Counter(d) for d in self.docs]

    @classmethod
    def load(cls, path: Path | None = None) -> KnowledgeBase:
        path = path or Path(__file__).parent / "data" / "kb.json"
        return cls([Article(**a) for a in json.loads(path.read_text())])

    def bm25(self, query: list[str], i: int) -> float:
        tf, dl = self.tf[i], len(self.docs[i])
        s = 0.0
        for t in query:
            if t in tf:
                f = tf[t]
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s

    def search(self, text: str, intent_probs: dict[str, float] | None = None, k: int = 3, min_score: float = 0.15) -> list[dict]:
        q = tokens(text)
        raw = [self.bm25(q, i) for i in range(len(self.articles))]
        top = max(raw) if raw and max(raw) > 0 else 1.0
        scored = []
        for i, a in enumerate(self.articles):
            lexical = raw[i] / top
            prior = (intent_probs or {}).get(a.intent, 0.0)
            score = 0.5 * lexical + 0.5 * prior
            if score >= min_score:
                scored.append((score, a))
        scored.sort(key=lambda t: -t[0])
        return [{"id": a.id, "intent": a.intent, "title": a.title, "steps": a.steps, "selfService": a.selfService, "score": round(s, 4)} for s, a in scored[:k]]


def similar(model: IntentClassifier, text: str, candidates: list[tuple[str, str]]) -> list[tuple[str, float]]:
    """Cosine similarity on the classifier's word TF-IDF space - used for repeat-contact detection."""
    if not candidates:
        return []
    vec = model.features.transformer_list[0][1]
    m = vec.transform([text] + [c[1] for c in candidates])
    sims = cosine_similarity(m[0], m[1:])[0]
    return sorted(((cid, float(s)) for (cid, _), s in zip(candidates, sims)), key=lambda t: -t[1])

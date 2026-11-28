"""ml-service HTTP API. Stateless: every replica loads the same versioned model artifact.

Contract (consumed by triage-service, see docs/07-architecture.md section 6):
  POST /v1/classify   {text}                      -> intent, calibrated confidence, top-3, conformal set, threshold, explanation
  POST /v1/similar    {text, candidates:[{id,text}]} -> similarity scores (repeat-contact detection)
  POST /v1/kb/search  {text, intentProbs?}        -> guided-fix articles
  GET  /v1/model                                  -> version, thresholds, evaluation summary, class priors (for drift)
  GET  /health, GET /metrics (Prometheus)
"""

from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from zerohop_ml.knowledge import KnowledgeBase, similar
from zerohop_ml.ml.train import REPORT_PATH, load_or_train
from zerohop_ml.taxonomy import INTENTS

REQS = Counter("zerohop_ml_requests_total", "Requests", ["endpoint"])
LAT = Histogram("zerohop_ml_latency_seconds", "Latency", ["endpoint"], buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25))
PRED = Counter("zerohop_ml_predictions_total", "Predictions by intent and threshold outcome", ["intent", "above_threshold"])

STATE: dict = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    STATE["model"] = load_or_train()
    STATE["kb"] = KnowledgeBase.load()
    STATE["report"] = json.loads(REPORT_PATH.read_text()) if REPORT_PATH.exists() else {}
    yield


app = FastAPI(title="ZeroHop ml-service", version="1.0.0", lifespan=lifespan)


class ClassifyIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class Scored(BaseModel):
    intent: str
    p: float


class Term(BaseModel):
    term: str
    weight: float


class ClassifyOut(BaseModel):
    intent: str
    confidence: float
    threshold: float
    aboveThreshold: bool
    top: list[Scored]
    conformalSet: list[str]
    evidenceTokens: int
    explanation: list[Term]
    modelVersion: str
    latencyMs: float


class Candidate(BaseModel):
    id: str
    text: str


class SimilarIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    candidates: list[Candidate] = Field(default_factory=list, max_length=200)


class SimilarOut(BaseModel):
    id: str
    score: float


class KbIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    intentProbs: dict[str, float] = Field(default_factory=dict)
    k: int = Field(default=3, ge=1, le=10)


@app.get("/health")
def health() -> dict:
    return {"status": "UP", "modelVersion": STATE["model"].version}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/classify", response_model=ClassifyOut)
def classify(body: ClassifyIn) -> ClassifyOut:
    t0 = time.perf_counter()
    m = STATE["model"]
    p = m.predict(body.text)
    out = ClassifyOut(
        intent=p.intent,
        confidence=round(p.confidence, 4),
        threshold=round(p.auto_threshold, 4),
        aboveThreshold=p.above_threshold,
        top=[Scored(intent=i, p=round(v, 4)) for i, v in p.top],
        conformalSet=p.conformal_set,
        evidenceTokens=p.evidence,
        explanation=[Term(term=t, weight=round(w, 4)) for t, w in p.explanation],
        modelVersion=m.version,
        latencyMs=round((time.perf_counter() - t0) * 1000, 2),
    )
    REQS.labels("classify").inc()
    LAT.labels("classify").observe(time.perf_counter() - t0)
    PRED.labels(p.intent, str(p.above_threshold).lower()).inc()
    return out


@app.post("/v1/similar", response_model=list[SimilarOut])
def similar_tickets(body: SimilarIn) -> list[SimilarOut]:
    t0 = time.perf_counter()
    res = similar(STATE["model"], body.text, [(c.id, c.text) for c in body.candidates])
    REQS.labels("similar").inc()
    LAT.labels("similar").observe(time.perf_counter() - t0)
    return [SimilarOut(id=i, score=round(s, 4)) for i, s in res]


@app.post("/v1/kb/search")
def kb_search(body: KbIn) -> list[dict]:
    t0 = time.perf_counter()
    res = STATE["kb"].search(body.text, body.intentProbs or None, k=body.k)
    REQS.labels("kb").inc()
    LAT.labels("kb").observe(time.perf_counter() - t0)
    return res


@app.get("/v1/model")
def model_info() -> dict:
    m = STATE["model"]
    r = STATE["report"]
    cm = r.get("confusion_matrix", {})
    priors = {}
    if cm:
        totals = [sum(row) for row in cm["matrix"]]
        s = sum(totals) or 1
        priors = {lbl: t / s for lbl, t in zip(cm["labels"], totals)}
    return {
        "modelVersion": m.version,
        "intents": [i for i in m.classes_ if i in INTENTS],
        "thresholds": m.thresholds,
        "temperature": m.temperature,
        "conformalAlpha": m.alpha,
        "targetPrecision": m.target_precision,
        "classPriors": priors,
        "evaluation": {k: r.get(k) for k in ("accuracy", "macro_f1", "team_routing_accuracy_all", "auto_route_coverage",
                                              "auto_route_team_precision", "ece_before_calibration", "ece_after_calibration",
                                              "conformal_empirical_coverage", "pilot_scope", "legacy_misroute_rate_test_excl_other")},
    }

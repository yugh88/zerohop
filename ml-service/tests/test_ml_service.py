from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from zerohop_ml.api import app
from zerohop_ml.knowledge import KnowledgeBase
from zerohop_ml.ml.model import _wilson_lower, normalise
from zerohop_ml.ml.synth import generate, legacy_misroute_rate
from zerohop_ml.taxonomy import INTENTS, LEGACY_ROUTING


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_taxonomy_is_consistent():
    teams = {i.team for i in INTENTS.values()}
    assert "iam_access" in teams and "network_ops" in teams
    for cat, team in LEGACY_ROUTING.items():
        assert team, cat
    assert sum(i.pilot for i in INTENTS.values()) == 6


def test_synthetic_history_reproduces_case_misroute_rates():
    rates = legacy_misroute_rate(generate(30000, seed=11))
    case = {"password_reset": 0.08, "vpn_access": 0.32, "laptop_performance": 0.24, "software_installation": 0.28,
            "travel_expense": 0.18, "finance_system_access": 0.35, "email_issue": 0.12}
    for cat, want in case.items():
        assert abs(rates[cat] - want) < 0.04, (cat, rates[cat], want)


def test_pii_is_redacted_before_features():
    t = normalise("Mail me at jane.doe@example.com or +46 70 123 4567, id ab123456")
    assert "@" not in t and "4567" not in t and "<email>" in t and "<phone>" in t and "<id>" in t


def test_wilson_lower_bound_is_conservative():
    lb = _wilson_lower(np.array([19, 190]), np.array([20, 200]))
    assert lb[0] < lb[1] < 0.95


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "UP"


@pytest.mark.parametrize(
    "text,intent",
    [
        ("please grant me access to the corporate VPN, my manager approved", "vpn_new_access"),
        ("AnyConnect stuck on connecting since this morning", "vpn_connectivity"),
        ("laptop battery not charging and swollen", "laptop_hardware"),
        ("C drive is out of space", "laptop_disk"),
        ("my laptop freezes several times a day", "laptop_slow"),
        ("question about my travel expense claim", "travel_expense"),
    ],
)
def test_classify_clear_cases(client, text, intent):
    r = client.post("/v1/classify", json={"text": text}).json()
    assert r["intent"] == intent
    assert r["aboveThreshold"] is True
    assert r["explanation"], "a confident decision must be explainable"
    assert r["latencyMs"] < 100


def test_classify_ambiguous_text_is_not_auto_routed(client):
    r = client.post("/v1/classify", json={"text": "vpn problem"}).json()
    assert r["aboveThreshold"] is False or len(r["conformalSet"]) > 1
    assert r["top"][0]["p"] < 0.9


def test_classify_validates_input(client):
    assert client.post("/v1/classify", json={"text": ""}).status_code == 422


def test_similar_detects_repeat_contact(client):
    r = client.post("/v1/similar", json={"text": "vpn keeps disconnecting again", "candidates": [
        {"id": "1", "text": "VPN keeps disconnecting every few minutes"},
        {"id": "2", "text": "need SAP posting rights"}]}).json()
    assert r[0]["id"] == "1" and r[0]["score"] > r[1]["score"]


def test_kb_search_uses_intent_prior(client):
    r = client.post("/v1/kb/search", json={"text": "my computer is sluggish", "intentProbs": {"laptop_slow": 0.9}}).json()
    assert r and r[0]["intent"] == "laptop_slow"


def test_kb_bm25_lexical_only():
    kb = KnowledgeBase.load()
    res = kb.search("disk space full")
    assert res[0]["id"] == "KB-211"


def test_model_info_exposes_governance_fields(client):
    r = client.get("/v1/model").json()
    assert set(r["thresholds"]) == set(INTENTS)
    assert r["evaluation"]["auto_route_team_precision"] >= 0.95
    assert abs(sum(r["classPriors"].values()) - 1) < 1e-6


def test_metrics_endpoint(client):
    client.post("/v1/classify", json={"text": "vpn"})
    assert "zerohop_ml_requests_total" in client.get("/metrics").text


def test_analyze_returns_everything_in_one_call(client):
    r = client.post("/v1/analyze", json={"text": "my laptop is very slow and freezes", "candidates": [
        {"id": "7", "text": "laptop freezes several times a day"}, {"id": "8", "text": "need SAP posting rights"}]}).json()
    assert r["classification"]["intent"] == "laptop_slow"
    assert r["guidedFixes"] and r["guidedFixes"][0]["intent"] == "laptop_slow"
    assert r["similar"][0]["id"] == "7"


def test_analyze_matches_classify(client):
    t = "AnyConnect stuck on connecting"
    a = client.post("/v1/analyze", json={"text": t}).json()["classification"]
    c = client.post("/v1/classify", json={"text": t}).json()
    for k in ("intent", "confidence", "threshold", "aboveThreshold", "conformalSet", "evidenceTokens", "explanation"):
        assert a[k] == c[k], k


def test_repeat_classification_is_cached(client):
    import zerohop_ml.api as api
    before = api.CACHE_HITS._value.get()
    for _ in range(3):
        client.post("/v1/classify", json={"text": "cache me: vpn drops every hour"})
    assert api.CACHE_HITS._value.get() - before == 2


def test_pilot_priors_cover_only_pilot_intents(client):
    r = client.get("/v1/model").json()
    assert set(r["pilotPriors"]) == {k for k, i in INTENTS.items() if i.pilot}
    assert abs(sum(r["pilotPriors"].values()) - 1) < 1e-6

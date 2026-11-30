# ml-service

Stateless Python service: intent classification with calibrated confidence and abstention,
guided-fix retrieval (BM25 + intent prior) and repeat-contact similarity. Status: **built and tested**.

```bash
pip install -e ".[dev]"            # from ml-service/
python -m zerohop_ml.ml.train      # ~15 s; writes zerohop_ml/ml/artifacts/{intent_model.joblib,report.json}
python -m zerohop_ml.ml.benchmark  # 9-model bake-off on identical splits -> artifacts/benchmark.json
uvicorn zerohop_ml.api:app --port 8000
pytest -q
```

Model: word(1-2) + char(3-5) TF-IDF -> logistic regression + linear SVM, each temperature-scaled, probabilities
averaged. Per-intent auto-route thresholds meet 95% precision at the Wilson lower bound; split-conformal sets
(alpha = 0.05) and a minimum-evidence rule (< 3 informative words never auto-routes) drive "ask the employee" vs "human triage". See `docs/03-solution-design.md` section 4.

Results on synthetic history (5,400 held-out tickets; see `zerohop_ml/ml/artifacts/report.json`):

| metric | value |
|---|---|
| intent accuracy / Bayes ceiling of this data | 94.6% / 96.6% |
| team-routing accuracy | 95.5% |
| calibration error (ECE) before -> after temperature scaling | 6.7% -> 1.4% |
| auto-routed share / team precision of auto-routed | 86.6% / 99.2% |
| pilot scope: legacy misroute -> wrong-team rate of auto-routed (coverage) | 32.3% -> 1.6% (84.3% auto-routed) |
| pilot tickets hidden in "Other / unclear" caught automatically | 87.3% |
| inference latency | ~1-3 ms CPU |

Benchmark (`artifacts/benchmark.json`): all 9 linear candidates land within ~2 points of each other and of the
96.6% Bayes ceiling (9% of tickets are genuinely ambiguous). The remaining errors are irreducible from text alone,
which is why the system asks the employee instead of guessing. The model choice is re-run on real data in pilot week 2.

Real-data check (`python -m zerohop_ml.ml.real_eval`, results in `results/real_eval.json`): the same pipeline and thresholds on 47,837 real, public IT helpdesk tickets (Kaggle "IT Service Ticket Classification", 8 topic groups, not our 11 intents). Stratified 80/20 holdout: accuracy 86.7%, macro-F1 86.7%, ECE 17.7% -> 1.5% after temperature scaling, 69.1% auto-routed at 96.3% precision; 5-fold CV accuracy 86.4% ± 0.3% (majority class 28.4%). Lower than the synthetic result because the labels are broad, overlapping topic groups; the Wilson-bound thresholds still keep auto-route precision above 95% by routing fewer tickets. The dataset is downloaded and SHA-256-checked on first run, not committed.

The data is synthetic (calibrated to the case table). Real numbers come from retraining on historical
ticket text + final resolving team in pilot weeks 1-2.

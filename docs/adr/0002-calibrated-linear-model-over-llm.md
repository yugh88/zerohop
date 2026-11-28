# ADR-0002 · Calibrated linear model with abstention instead of an LLM
**Status:** accepted

**Context.** Short ticket texts, 11 closed intents, labelled history available, data must stay on-prem, decisions must be explainable to agents and auditors.

**Decision.** Word + char TF-IDF → logistic regression + linear SVM (temperature-scaled, averaged), per-intent thresholds at 95% precision (Wilson LB), split-conformal sets, minimum-evidence rule; ask the employee or send to triage when unsure.

**Evidence.** 9-candidate benchmark (`ml-service/zerohop_ml/ml/benchmark.py`): all within ~2 pts of each other and of the 96.6% Bayes ceiling. Remaining errors are ambiguity that a question resolves better than a bigger model.

**Consequences.** ~1–3 ms CPU inference, explanations per decision, retraining in seconds. An on-prem LLM is a wave-2 option behind the same `classify` contract, adopted only if it wins on the same benchmark using real data.

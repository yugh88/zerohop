# Decision rule: does DeBERTa help ZeroHop routing?

Written and committed **before** the final run, which is the only stage that reads any test set
(`run.py final` refuses to start unless this file is committed). Hyper-parameters (learning rate, logistic-regression C,
temperature, the 95% thresholds, early stopping) use validation data only.

## Candidates
- **Current model**: TF-IDF + two calibrated linear heads (production `IntentClassifier`), retrained on the same fit /
  validation split as the others, so all models are compared on the same test tickets.
- **DeBERTa-v3-small, fully fine-tuned**: max length 128, batch 32, up to 4 epochs, early stopping on validation loss,
  learning rate from {3e-5, 6e-5} by validation loss, 3 seeds (0, 1, 2).
- **DeBERTa-v3-small frozen embeddings (mean-pooled) + logistic regression**: C from {0.1, 1, 10} by validation log-loss.
- **Cascade**: the current model routes when its gate passes; otherwise the fine-tuned DeBERTa decides, with its own gate.

Every model is temperature-calibrated on validation, then gated exactly as in production: per-class threshold = the lowest
confidence whose 95% Wilson lower bound on validation precision is ≥ 95%, and at least 3 informative words.

## DeBERTa "helps" only if ALL of these hold (for the fine-tuned model, the frozen model or the cascade)
1. **Better across companies:** on cross-company accuracy (Kaggle → Zenodo, or Zenodo → Kaggle) **or** on out-of-domain
   routed-alone precision (Kaggle → Zenodo), its 95% bootstrap CI lies entirely above the current model's 95% CI
   (CIs do not overlap). Seeds are pooled in the bootstrap.
2. **No loss in domain:** on the Kaggle 8-topic test set, its routed-alone precision is not lower than the current
   model's beyond noise: the upper end of its 95% CI is at or above the current model's point estimate.
3. **Fast enough:** median single-ticket CPU latency ≤ 100 ms, either for the model on its own or for the second stage
   of the cascade (the share of tickets reaching stage 2 is reported).

If it is better only in domain (same company), that is reported but does **not** count.
If v3-small clearly helps and the 1.3 GB of free disk allows, DeBERTa-v3-base is tried next under the same rule.

## What happens next
- **Helps:** use the cascade if that is enough; re-run M2 and the plan C projection with the new real numbers; update
  deck, report, workbook Evidence_Table and README as v1.4; v1.3 stays intact.
- **Does not help:** no submission number changes. One Evidence-table row and one mock-panel answer record the result.

Also reported (not part of the rule): macro-F1, pilot-type accuracy (all and strict filter), ECE after calibration,
wrong-team tickets against keyword rules at the same coverage, latency on CPU and MPS, model size, training time.

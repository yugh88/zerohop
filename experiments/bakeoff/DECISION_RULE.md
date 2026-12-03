# Bake-off decision rule (v1.4), written before any test set is read

Same rule as `experiments/deberta/DECISION_RULE.md` (commit 83f1da1), with one change forced by the label-mapping check:
cross-company tests now use **shared-label models**. Only three label pairs mean the same thing in both datasets
(Kaggle Access / Hardware / Storage = Zenodo Active Directory / Computer-Services / Fileservice). The earlier
cross-company scores let a model trained on one company predict labels the other company's tickets can never have, so a
Zenodo-trained model predicting "Support general" on a Kaggle hardware ticket counted as wrong. Every cross-company model
is now trained and tested on the three shared topics only.

Test sets (each read once, by the stage that scores it):
- Kaggle → Zenodo: Zenodo publisher test split, mapped tickets (228); also all 923 mapped tickets for continuity with v1.3.
- Zenodo → Kaggle: Kaggle test split (seed 7), mapped tickets (4,704).
- In domain: Kaggle 8-topic test split (9,568) and 5-fold cross-validation over all 47,837 Kaggle tickets (same folds for
  every model), reported on the 742 VPN / laptop-type tickets and the 256 strict-filter tickets.

## A candidate is adopted only if ALL hold
1. **Better across companies:** its 95% bootstrap CI (seeds pooled) on shared-label cross-company accuracy (either
   direction) or on Kaggle → Zenodo routed-alone precision lies entirely above the current model's CI.
2. **No loss in domain:** on the Kaggle 8-topic test set, the upper end of its routed-alone precision CI is at or above
   the current model's point estimate. (Zero-shot LLMs have no in-domain training; they are judged as a cascade second
   stage, where this is checked on the tickets they would decide.)
3. **Fast enough:** median single-ticket CPU latency ≤ 100 ms, alone or as the second stage of a cascade.

Candidates: DeBERTa-v3-small fine-tuned (shared-label), probability average of the current model and DeBERTa (weight
on validation log-loss, grid 0.0–1.0 by 0.1), a local open LLM zero-shot (Mistral 7B via Ollama, if it runs in
reasonable time). DeBERTa on Zenodo with small-data settings (step 5a) only tests whether 58% was under-training.

## Other pre-set definitions
- **Within the noise:** a paired-bootstrap 95% CI of the difference that includes 0.
- **Learning curve:** for each held-out company, train on the other company plus n own tickets (n = 0, 50, 100, 200,
  500, 1,000; capped at what the train split holds), 5 seeds (3 for DeBERTa and SetFit). "Tickets needed" = smallest n
  where, averaged over seeds, precision when routed alone ≥ 95% **and** accuracy ≥ same-company accuracy − 2 points.
  Reported per company, plus the average and the worst case.
- **Noise ceiling:** cleanlab `find_label_issues` on 5-fold out-of-fold probabilities of the current model; a random 100
  of the flagged tickets are checked by reading them; estimated mislabelled share = flagged share × confirmed share;
  ceiling ≈ 1 − that share (rough upper bound on achievable accuracy).

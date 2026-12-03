# DeBERTa routing test: verdict

Rule committed 83f1da19d9ddb053d7b42499cb8e61b2810c1814 2026-12-03T00:27:34+05:30 before any test set was read (`DECISION_RULE.md`).
Model microsoft/deberta-v3-small, seeds [0, 1, 2], split seed 7. 95% bootstrap CIs, seeds pooled.

**DeBERTa helps: NO**

## Accuracy

| Test | Current (TF-IDF) | fine-tuned | frozen + LR | cascade |
|---|---|---|---|---|
| Kaggle 8 topics | 86.7% [86.1%–87.4%] | 87.3% [86.8%–87.9%] (seeds 87.2%–87.5%) | 65.2% [64.2%–66.1%] | 87.6% [87.0%–88.2%] (seeds 87.5%–87.7%) |
| Kaggle VPN/laptop-type | 89.7% [84.8%–94.5%] | 87.6% [83.0%–92.4%] (seeds 85.5%–89.7%) | 60.7% [53.1%–68.3%] | 88.0% [83.2%–92.7%] (seeds 86.2%–89.7%) |
|   strict filter | 85.2% [75.4%–93.4%] | 90.2% [82.5%–96.2%] (seeds 88.5%–93.4%) | 54.1% [41.0%–67.2%] | 90.2% [82.5%–96.2%] (seeds 88.5%–93.4%) |
| Zenodo, same company | 81.7% [78.8%–84.6%] | 58.0% [54.4%–61.4%] (seeds 56.8%–59.2%) | 71.1% [67.3%–74.6%] | 71.3% [67.7%–74.6%] (seeds 70.0%–72.6%) |
| Kaggle → Zenodo | 75.5% [72.7%–78.3%] | 70.1% [67.1%–72.9%] (seeds 69.0%–72.2%) | 23.2% [20.6%–25.9%] | 71.2% [68.2%–74.0%] (seeds 69.8%–73.0%) |
| Zenodo → Kaggle | 21.2% [20.8%–21.8%] | 3.7% [3.5%–3.9%] (seeds 2.5%–4.8%) | 10.5% [10.1%–10.8%] | 4.3% [4.1%–4.5%] (seeds 3.2%–5.5%) |

## Macro-F1

| Test | Current (TF-IDF) | fine-tuned | frozen + LR | cascade |
|---|---|---|---|---|
| Kaggle 8 topics | 86.7% | 87.0% (seeds 86.7%–87.5%) | 63.7% | 87.2% (seeds 86.9%–87.6%) |
| Kaggle VPN/laptop-type | 82.0% | 75.3% (seeds 71.8%–78.3%) | 43.3% | 75.8% (seeds 73.3%–78.3%) |
|   strict filter | 61.2% | 79.2% (seeds 67.6%–86.7%) | 39.5% | 79.2% (seeds 67.6%–86.7%) |
| Zenodo, same company | 79.7% | 34.3% (seeds 33.2%–35.0%) | 66.9% | 60.5% (seeds 59.3%–61.6%) |
| Kaggle → Zenodo | 64.0% | 58.6% (seeds 58.0%–59.0%) | 24.2% | 60.1% (seeds 59.2%–61.2%) |
| Zenodo → Kaggle | 34.4% | 12.9% (seeds 9.5%–15.5%) | 13.9% | 14.6% (seeds 11.7%–17.6%) |

## Routed alone (share)

| Test | Current (TF-IDF) | fine-tuned | frozen + LR | cascade |
|---|---|---|---|---|
| Kaggle 8 topics | 69.2% [68.3%–70.1%] | 70.1% [69.3%–70.9%] (seeds 68.0%–71.9%) | 8.6% [8.1%–9.2%] | 78.8% [78.0%–79.5%] (seeds 77.5%–79.6%) |
| Kaggle VPN/laptop-type | 75.9% [69.0%–82.8%] | 55.6% [49.0%–63.7%] (seeds 52.4%–59.3%) | 1.4% [0.0%–3.5%] | 79.8% [74.0%–85.8%] (seeds 79.3%–80.7%) |
|   strict filter | 77.0% [65.6%–86.9%] | 65.6% [54.6%–76.5%] (seeds 63.9%–67.2%) | 1.6% [0.0%–4.9%] | 81.4% [71.6%–90.7%] (seeds 80.3%–82.0%) |
| Zenodo, same company | 39.7% [35.6%–43.4%] | 17.5% [14.6%–20.3%] (seeds 17.1%–17.8%) | 25.1% [21.8%–28.3%] | 39.9% [35.8%–43.5%] (seeds 39.7%–40.0%) |
| Kaggle → Zenodo | 76.3% [73.6%–79.0%] | 71.6% [69.1%–74.3%] (seeds 67.6%–74.7%) | 3.4% [2.3%–4.7%] | 79.9% [77.5%–82.4%] (seeds 79.3%–80.3%) |
| Zenodo → Kaggle | 5.8% [5.5%–6.1%] | 0.8% [0.7%–0.9%] (seeds 0.4%–1.3%) | 0.2% [0.2%–0.3%] | 6.1% [5.8%–6.4%] (seeds 5.9%–6.3%) |

## Right when routed alone

| Test | Current (TF-IDF) | fine-tuned | frozen + LR | cascade |
|---|---|---|---|---|
| Kaggle 8 topics | 96.4% [95.9%–96.8%] | 96.4% [96.0%–96.8%] (seeds 96.1%–96.7%) | 98.9% [98.1%–99.5%] | 95.0% [94.5%–95.4%] (seeds 94.8%–95.2%) |
| Kaggle VPN/laptop-type | 95.5% [91.4%–99.1%] | 98.4% [96.2%–100.0%] (seeds 97.7%–98.8%) | 100.0% [100.0%–100.0%] | 95.4% [91.5%–98.8%] (seeds 94.9%–95.7%) |
|   strict filter | 93.6% [85.7%–100.0%] | 99.2% [97.1%–100.0%] (seeds 97.6%–100.0%) | 100.0% [100.0%–100.0%] | 94.0% [86.4%–100.0%] (seeds 93.9%–94.0%) |
| Zenodo, same company | 99.2% [98.0%–100.0%] | 100.0% [100.0%–100.0%] | 98.8% [96.8%–100.0%] | 99.2% [98.0%–100.0%] (seeds 99.2%–99.2%) |
| Kaggle → Zenodo | 84.5% [81.7%–87.1%] | 84.1% [81.5%–86.6%] (seeds 82.2%–86.6%) | 61.3% [43.3%–78.8%] | 81.6% [78.7%–84.2%] (seeds 80.9%–82.4%) |
| Zenodo → Kaggle | 31.3% [28.9%–33.9%] | 82.9% [79.7%–87.3%] (seeds 79.9%–85.1%) | 15.4% [6.1%–25.9%] | 32.6% [30.4%–35.2%] (seeds 31.6%–34.0%) |

## ECE after temperature

| Test | Current (TF-IDF) | fine-tuned | frozen + LR | cascade |
|---|---|---|---|---|
| Kaggle 8 topics | 1.6% | 1.7% (seeds 1.6%–1.8%) | 2.1% | 2.9% (seeds 2.7%–3.1%) |
| Kaggle VPN/laptop-type | 6.3% | 5.9% (seeds 5.2%–7.1%) | 11.8% | 5.8% (seeds 4.2%–8.0%) |
|   strict filter | 11.5% | 7.6% (seeds 5.2%–10.7%) | 14.1% | 8.5% (seeds 6.7%–10.8%) |
| Zenodo, same company | 4.7% | 8.6% (seeds 5.4%–11.0%) | 4.8% | 4.9% (seeds 2.0%–6.5%) |
| Kaggle → Zenodo | 14.4% | 17.6% (seeds 16.2%–20.0%) | 50.9% | 20.3% (seeds 19.0%–21.6%) |
| Zenodo → Kaggle | 29.9% | 41.9% (seeds 35.2%–46.3%) | 51.6% | 41.9% (seeds 35.7%–45.9%) |

## Against keyword rules at the same coverage (points fewer wrong-team tickets)

| Test | Current (TF-IDF) | fine-tuned | frozen + LR | cascade |
|---|---|---|---|---|
| Kaggle 8 topics | +13.4 [+12.7, +14.1] | +13.5 [+12.8, +14.1] | +0.2 [+0.0, +0.3] | +13.1 [+12.4, +13.8] |
| Kaggle VPN/laptop-type | +17.9 [+12.0, +24.3] | +11.5 [+7.2, +16.8] | +0.0 [-0.2, +0.2] | +19.7 [+13.4, +26.3] |
|   strict filter | +11.5 [+3.5, +20.2] | +12.6 [+5.7, +20.7] | +0.0 [+0.0, +0.0] | +13.1 [+4.4, +22.7] |
| Zenodo, same company | +3.0 [+1.9, +4.4] | +0.8 [-0.0, +1.6] | +0.6 [-0.1, +1.6] | +3.2 [+1.9, +4.5] |

## Rule check

| Candidate | 1. CI above current across companies | 2. No in-domain precision loss | 3. CPU median ≤ 100 ms | Helps |
|---|---|---|---|---|
| fine-tuned | K→Z accuracy: no; Z→K accuracy: no; K→Z routed-alone precision: no | yes | 44.7 ms (yes) | **no** |
| frozen + LR | K→Z accuracy: no; Z→K accuracy: no; K→Z routed-alone precision: no | yes | 44.7 ms (yes) | **no** |
| cascade | K→Z accuracy: no; Z→K accuracy: no; K→Z routed-alone precision: no | no | 44.7 ms (yes) | **no** |

## Cost

- DeBERTa-v3-small: 141,901,064 parameters, 567.6 MB (fp32).
- Single ticket, median (p95): CPU 44.7 ms (63.8), MPS 19.8 ms (42.0); current model CPU 1.07 ms (1.97).
- Training on 32,528 Kaggle tickets (M3 Pro, MPS): 34.8–67.7 min per seed; current model 0.69 min on CPU.
- Cascade: share of tickets reaching DeBERTa (stage 2): kaggle 30.8%, kaggle_to_zenodo 23.7%.

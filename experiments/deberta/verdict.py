"""Apply the pre-registered rule (DECISION_RULE.md) to results/final.json and results/latency.json.

Writes results/verdict.json and results/VERDICT.md. Every number printed here is read from those two files.
"""
from __future__ import annotations

import json
from pathlib import Path

R = Path(__file__).resolve().parent / "results"
F = json.loads((R / "final.json").read_text())
LAT = json.loads((R / "latency.json").read_text())
CUR = F["current_model"]
CANDS = {"fine-tuned": "deberta_v3_small_finetuned", "frozen + LR": "frozen_embeddings_lr",
         "cascade": "cascade_current_then_deberta"}
CROSS = [("cross_company_kaggle_to_zenodo", "accuracy", "K→Z accuracy"),
         ("cross_company_zenodo_to_kaggle", "accuracy", "Z→K accuracy"),
         ("cross_company_kaggle_to_zenodo", "routed_alone_precision", "K→Z routed-alone precision")]


def m(model: str, test: str, metric: str) -> dict:
    return F[model][test][metric]


def above(c: dict, b: dict) -> bool:
    """Candidate CI entirely above the current model's CI."""
    return c["ci95"][0] > b["ci95"][1]


def judge(model: str) -> dict:
    c1 = {label: above(m(model, t, k), m("current_model", t, k)) for t, k, label in CROSS}
    cand, base = m(model, "kaggle_8_topics", "routed_alone_precision"), m("current_model", "kaggle_8_topics", "routed_alone_precision")
    c2 = cand["ci95"][1] >= base["mean"]
    # Frozen and fine-tuned share the encoder; the cascade's second stage is the fine-tuned encoder.
    c3 = LAT["cpu_batch1_ms"]["median"] <= 100
    return {"1_better_across_companies": c1, "1_pass": any(c1.values()), "2_no_in_domain_loss": c2,
            "3_cpu_median_ms": LAT["cpu_batch1_ms"]["median"], "3_pass": c3,
            "helps": any(c1.values()) and c2 and c3}


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def cell(model: str, test: str, metric: str) -> str:
    v = F[model][test][metric]
    s = pct(v["mean"])
    if "ci95" in v:
        s += f" [{pct(v['ci95'][0])}–{pct(v['ci95'][1])}]"
    if v["spread"][0] != v["spread"][1]:
        s += f" (seeds {pct(v['spread'][0])}–{pct(v['spread'][1])})"
    return s


def main() -> None:
    verdict = {name: judge(key) for name, key in CANDS.items()}
    helps = any(v["helps"] for v in verdict.values())
    out = {"rule_commit": F["decision_rule"]["committed"], "per_candidate": verdict, "deberta_helps": helps,
           "latency": LAT}
    (R / "verdict.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))

    models = [("Current (TF-IDF)", "current_model")] + [(n, k) for n, k in CANDS.items()]
    rows = [("Kaggle 8 topics", "kaggle_8_topics"), ("Kaggle VPN/laptop-type", "kaggle_pilot_type"),
            ("  strict filter", "kaggle_pilot_type_strict"), ("Zenodo, same company", "zenodo_in_domain"),
            ("Kaggle → Zenodo", "cross_company_kaggle_to_zenodo"), ("Zenodo → Kaggle", "cross_company_zenodo_to_kaggle")]
    L = ["# DeBERTa routing test: verdict", "",
         f"Rule committed {F['decision_rule']['committed']} before any test set was read (`DECISION_RULE.md`).",
         (f"Model {F['protocol']['model']}, seeds {F['protocol']['seeds']}, split seed {F['protocol']['split_seed']}. "
         "95% bootstrap CIs, seeds pooled."), "",
         f"**DeBERTa helps: {'YES' if helps else 'NO'}**", ""]
    for metric, title in [("accuracy", "Accuracy"), ("macro_f1", "Macro-F1"), ("routed_alone", "Routed alone (share)"),
                          ("routed_alone_precision", "Right when routed alone"), ("ece", "ECE after temperature")]:
        L += [f"## {title}", "", "| Test | " + " | ".join(n for n, _ in models) + " |",
              "|---|" + "---|" * len(models)]
        for rn, rk in rows:
            L.append(f"| {rn} | " + " | ".join(cell(k, rk, metric) for _, k in models) + " |")
        L.append("")
    L += ["## Against keyword rules at the same coverage (points fewer wrong-team tickets)", "",
          "| Test | " + " | ".join(n for n, _ in models) + " |", "|---|" + "---|" * len(models)]
    for rn, rk in rows[:4]:
        vals = []
        for _, k in models:
            v = F[k][rk]["vs_keyword_rules_same_coverage_pts"]
            vals.append(f"{v['mean']:+.1f} [{v['ci95'][0]:+.1f}, {v['ci95'][1]:+.1f}]")
        L.append(f"| {rn} | " + " | ".join(vals) + " |")
    L += ["", "## Rule check", "", ("| Candidate | 1. CI above current across companies | 2. No in-domain precision loss | "
          "3. CPU median ≤ 100 ms | Helps |"), "|---|---|---|---|---|"]
    for name, v in verdict.items():
        c1 = "; ".join(f"{k}: {'yes' if ok else 'no'}" for k, ok in v["1_better_across_companies"].items())
        L.append(f"| {name} | {c1} | {'yes' if v['2_no_in_domain_loss'] else 'no'} | "
                 f"{v['3_cpu_median_ms']} ms ({'yes' if v['3_pass'] else 'no'}) | **{'yes' if v['helps'] else 'no'}** |")
    tr = F["deberta_v3_small_finetuned"]["training"]
    kag_min = [t["kaggle"]["train_minutes"] for t in tr]
    L += ["", "## Cost", "",
          f"- DeBERTa-v3-small: {LAT['parameters']:,} parameters, {LAT['size_mb_fp32']} MB (fp32).",
          (f"- Single ticket, median (p95): CPU {LAT['cpu_batch1_ms']['median']} ms ({LAT['cpu_batch1_ms']['p95']}), "
          f"MPS {LAT['mps_batch1_ms']['median']} ms ({LAT['mps_batch1_ms']['p95']}); current model CPU "
          f"{LAT['current_model_cpu_batch1_ms']['median']} ms ({LAT['current_model_cpu_batch1_ms']['p95']})."),
          (f"- Training on 32,528 Kaggle tickets (M3 Pro, MPS): {min(kag_min)}–{max(kag_min)} min per seed; "
          f"current model {CUR['train_minutes_kaggle']} min on CPU."),
          "- Cascade: share of tickets reaching DeBERTa (stage 2): " + ", ".join(
              f"{k} {pct(v)}" for k, v in F["cascade_current_then_deberta"]["share_reaching_stage_2"].items()) + ".", ""]
    (R / "VERDICT.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()

"""Analysis stages for the v1.4 bake-off (python stages.py <stage>). CPU-only unless noted; heavy training is in jobs.py."""
from __future__ import annotations

import json
import sys
from collections import Counter

import common as C
import numpy as np

R = C.R
DEB = C.HERE.parent / "deberta" / "results" / "preds"


# ============================================================================ step 1: label mapping
def stage_mapping() -> None:
    log = C.log_to("mapping.log")
    D = C.data()
    cfg = R.CONFIG["out_of_domain_mapping"]
    k_cls, z_cls = sorted(set(D["k_lab"])), sorted(set(D["z_train_y"]))
    zk = {p["zenodo"]: p["kaggle"] for p in C.PAIRS}
    kz = {v: k for k, v in zk.items()}
    # the v1.3 / DeBERTa-experiment cross-company sets, rebuilt exactly
    zk_idx = [i for i, v in enumerate(D["z_all_lab"]) if v in zk]
    zk_t, zk_y = C.take(D["z_clean"], zk_idx), [zk[D["z_all_lab"][i]] for i in zk_idx]
    kz_idx = [i for i, v in enumerate(D["k_lab"]) if v in kz]
    kz_t, kz_y = C.take(D["k_text"], kz_idx), [kz[D["k_lab"][i]] for i in kz_idx]

    log("current model: Kaggle 8-topic (fit / validation as in the DeBERTa experiment)")
    mk = R.baseline(C.take(D["k_text"], D["k_fit"]), C.take(D["k_lab"], D["k_fit"]), C.take(D["k_text"], D["k_val"]),
                    C.take(D["k_lab"], D["k_val"]))
    log("current model: Zenodo 7-label, cleaned text, all tickets (85/15)")
    mz = R.baseline(C.take(D["z_clean"], D["zc_fit"]), C.take(D["z_all_lab"], D["zc_fit"]), C.take(D["z_clean"], D["zc_val"]),
                    C.take(D["z_all_lab"], D["zc_val"]))
    cur_kz = R.baseline_score(mk, zk_t)[0]
    cur_zk = R.baseline_score(mz, kz_t)[0]
    deb_kz = [np.load(DEB / f"final_kaggle_s{s}_lr6e-05.npz")["test_zk"] for s in (0, 1, 2)]
    deb_zk = [np.load(DEB / f"final_zclean_s{s}_lr6e-05.npz")["test_kz"] for s in (0, 1, 2)]

    def confusion(pred_cols: list[np.ndarray], y: list[str], test_cls: list[str], model_cls: list[str]) -> dict:
        rows = sorted(set(y))
        cm = {r: Counter() for r in rows}
        for p in pred_cols:
            for yy, k in zip(y, p.argmax(1)):
                cm[yy][model_cls[k]] += 1 / len(pred_cols)
        shared_cols = [model_cls.index(r) for r in rows]
        acc_all = float(np.mean([(np.array(model_cls)[p.argmax(1)] == np.array(y)).mean() for p in pred_cols]))
        acc_sh = float(np.mean([(np.array(model_cls)[np.array(shared_cols)[p[:, shared_cols].argmax(1)]] == np.array(y)).mean()
                                for p in pred_cols]))
        outside = float(np.mean([np.isin(p.argmax(1), shared_cols, invert=True).mean() for p in pred_cols]))
        maj = Counter(y).most_common(1)[0][1] / len(y)
        return {"matrix": {r: {c: round(v, 1) for c, v in cm[r].most_common()} for r in rows},
                "accuracy_all_labels": round(acc_all, 4), "accuracy_shared_labels_only": round(acc_sh, 4),
                "predicted_outside_shared_labels": round(outside, 4), "tickets": len(y),
                "chance_uniform_shared": round(1 / len(rows), 4), "chance_majority": round(maj, 4)}

    res = {
        "pairs": C.PAIRS, "left_out": cfg["left_out"], "kaggle_labels": k_cls, "zenodo_labels": z_cls,
        "kaggle_to_zenodo": {"current": confusion([cur_kz], zk_y, None, k_cls), "deberta": confusion(deb_kz, zk_y, None, k_cls)},
        "zenodo_to_kaggle": {"current": confusion([cur_zk], kz_y, None, z_cls), "deberta": confusion(deb_zk, kz_y, None, z_cls)},
    }
    C.save("label_mapping.json", res)

    rng = np.random.default_rng(C.SEED)
    L = ["# Step 1 · label mapping between Kaggle and Zenodo", "",
         "## Mapping (only pairs that mean the same thing; set in v1.3 by reading samples)", "",
         "| Kaggle | Zenodo | why |", "|---|---|---|"]
    L += [f"| {p['kaggle']} | {p['zenodo']} | {p['why']} |" for p in C.PAIRS]
    L += ["", "Left out:", ""] + [f"- {side}: {', '.join(v) if isinstance(v, list) else v}" for side, v in cfg["left_out"].items()]
    for name, key in (("Kaggle → Zenodo (model trained on Kaggle's 8 topics)", "kaggle_to_zenodo"),
                      ("Zenodo → Kaggle (model trained on Zenodo's 7 labels)", "zenodo_to_kaggle")):
        L += ["", f"## {name}", ""]
        for m in ("current", "deberta"):
            r = res[key][m]
            L += [(f"**{m}** ({r['tickets']} tickets): accuracy over all labels {r['accuracy_all_labels']:.1%}; "
                  f"argmax over the shared labels only {r['accuracy_shared_labels_only']:.1%}; "
                  f"predicted a label the test company cannot have {r['predicted_outside_shared_labels']:.1%}; "
                  f"chance {r['chance_uniform_shared']:.1%} uniform / {r['chance_majority']:.1%} majority."), "",
                  "| true label | predicted (counts, seeds averaged) |", "|---|---|"]
            L += [f"| {t} | " + ", ".join(f"{c} {v:g}" for c, v in row.items()) + " |" for t, row in r["matrix"].items()]
            L.append("")
    L += ["## 20 examples per mapped label", ""]
    zraw = D["z_train_t"] + D["z_test_t"]
    zlab = D["z_train_y"] + D["z_test_y"]
    for p in C.PAIRS:
        ki = [i for i, v in enumerate(D["k_lab"]) if v == p["kaggle"]]
        zi = [i for i, v in enumerate(zlab) if v == p["zenodo"]]
        L += [f"### {p['kaggle']} (Kaggle) = {p['zenodo']} (Zenodo)", "", "Kaggle:", ""]
        L += [f"- {D['k_text'][i][:140]}" for i in rng.choice(ki, 20, replace=False)]
        L += ["", "Zenodo (raw text, PII tags from the publisher):", ""]
        L += [f"- {' '.join(zraw[i].split())[:140]}" for i in rng.choice(zi, min(20, len(zi)), replace=False)]
        L.append("")
    (C.OUT / "label_mapping.md").write_text("\n".join(L))
    log("mapping done")


# ============================================================================ step 2 + 3: 5-fold CV, current model
def stage_cv_current() -> None:
    """Current model on each fold, 5 seeds (the seed sets the fit / validation split inside the training folds), plus keyword
    rules per fold. Out-of-fold probabilities for all 47,837 Kaggle tickets."""
    log = C.log_to("cv_current.log")
    D = C.data()
    classes = sorted(set(D["k_lab"]))
    n = len(D["k_text"])
    P = np.zeros((5, n, len(classes)), np.float32)
    A = np.zeros((5, n), bool)
    kw_f, kw_m, kw_r = np.zeros(n, bool), np.zeros(n), np.zeros(n, bool)
    for f in range(C.FOLDS):
        for s in range(5):
            fit, val, te = C.fold_split(f, seed=C.SEED + s)
            m = R.baseline(C.take(D["k_text"], fit), C.take(D["k_lab"], fit), C.take(D["k_text"], val), C.take(D["k_lab"], val))
            assert list(m.classes_) == classes
            p, a = R.baseline_score(m, C.take(D["k_text"], te))
            P[s, te], A[s, te] = p, a
            log(f"fold {f} seed {s}: accuracy {np.mean(np.array(classes)[p.argmax(1)] == np.array(C.take(D['k_lab'], te))):.4f}")
        fit, val, te = C.fold_split(f)
        tr = np.concatenate([fit, val])
        kr = R.keyword_rules(C.take(D["k_text"], tr), C.take(D["k_lab"], tr), C.take(D["k_text"], te), C.take(D["k_lab"], te))
        kw_f[te], kw_m[te], kw_r[te] = kr["fires"], kr["margin"], kr["right"]
    C.PREDS.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(C.PREDS / "cv_current.npz", probs=P, auto=A, kw_fires=kw_f, kw_margin=kw_m, kw_right=kw_r)
    log("cv_current done")


# ============================================================================ step 3: noise ceiling
def stage_cleanlab() -> None:
    """Confident learning on out-of-fold probabilities (current model, 5 seeds averaged). Writes the flagged share and a
    random 100 flagged tickets for reading (results/cleanlab_sample.md); the reading is recorded in cleanlab_check.json."""
    from cleanlab.filter import find_label_issues
    D = C.data()
    classes = sorted(set(D["k_lab"]))
    y = np.array([classes.index(v) for v in D["k_lab"]])
    P = np.load(C.PREDS / "cv_current.npz")["probs"].mean(0)
    P = P / P.sum(1, keepdims=True)
    flagged = find_label_issues(y, P, filter_by="prune_by_noise_rate")
    idx = np.flatnonzero(flagged)
    rng = np.random.default_rng(C.SEED)
    sample = sorted(rng.choice(idx, 100, replace=False).tolist())
    per_class = {c: {"tickets": int((y == k).sum()), "flagged": int(flagged[y == k].sum())} for k, c in enumerate(classes)}
    C.save("cleanlab.json", {"tickets": len(y), "flagged": int(flagged.sum()), "flagged_share": round(float(flagged.mean()), 4),
                             "per_class": per_class, "sample_ids": sample, "oof_accuracy": round(float((P.argmax(1) == y).mean()), 4)})
    L = ["# cleanlab: 100 random flagged Kaggle tickets", "", "| # | id | given label | model's label | p(given) | text |", "|---|---|---|---|---|---|"]
    for j, i in enumerate(sample):
        L.append(f"| {j + 1} | {i} | {classes[y[i]]} | {classes[P[i].argmax()]} | {P[i, y[i]]:.2f} | {D['k_text'][i][:220]} |")
    (C.OUT / "cleanlab_sample.md").write_text("\n".join(L))
    print(f"flagged {flagged.sum()} of {len(y)}")


# ============================================================================ shared-label cross-company (step 1 rerun, 5b)
def _yi(ys) -> np.ndarray:
    return np.array([C.SHARED.index(v) for v in ys])


def _ens_weight(pc_val: np.ndarray, pd_val: np.ndarray, y: np.ndarray) -> float:
    """Weight on the current model chosen on validation log-loss (grid 0.0-1.0 by 0.1)."""
    best = min((float(-np.log((w * pc_val + (1 - w) * pd_val)[np.arange(len(y)), y] + 1e-12).mean()), w)
               for w in np.round(np.arange(0, 1.01, 0.1), 1))
    return float(best[1])


def _ens(pc_val, pd_val, y_val, val_t, pc_te, pd_te, te_t, classes, w=None):
    w = _ens_weight(pc_val, pd_val, y_val) if w is None else w
    pv, pt = w * pc_val + (1 - w) * pd_val, w * pc_te + (1 - w) * pd_te
    thr = R.thresholds(pv, y_val, classes)
    return (pt, R.gate(pt, te_t, thr, classes)), w


def stage_shared() -> None:
    import jobs
    log = C.log_to("shared_eval.log")
    SK, SZ = jobs.shared_sets("kaggle"), jobs.shared_sets("zenodo")
    za_t, za_y = jobs.zenodo_all()
    tests = {"kaggle_in_domain": SK["test"], "kaggle_to_zenodo": SZ["test"], "kaggle_to_zenodo_all923": (za_t, za_y),
             "zenodo_in_domain": SZ["test"], "zenodo_to_kaggle": SK["test"]}
    src_of = {"kaggle_in_domain": "kaggle", "kaggle_to_zenodo": "kaggle", "kaggle_to_zenodo_all923": "kaggle",
              "zenodo_in_domain": "zenodo", "zenodo_to_kaggle": "zenodo"}
    S = {"kaggle": SK, "zenodo": SZ}
    cur, cur_val = {}, {}
    for src in ("kaggle", "zenodo"):
        m = R.baseline(*S[src]["fit"], *S[src]["val"])
        assert list(m.classes_) == C.SHARED
        cur_val[src] = R.baseline_score(m, S[src]["val"][0])[0]
        for t, s in src_of.items():
            if s == src:
                cur[t] = R.baseline_score(m, tests[t][0])
    deb, ens, weights = {t: [] for t in tests}, {t: [] for t in tests}, {"kaggle": [], "zenodo": []}
    key = {"kaggle_in_domain": "test_logits", "kaggle_to_zenodo": "other_test_logits", "kaggle_to_zenodo_all923": "zenodo_all_logits",
           "zenodo_in_domain": "test_logits", "zenodo_to_kaggle": "other_test_logits"}
    for src, seeds in (("kaggle", (0, 1, 2)), ("zenodo", (0, 1, 2, 3, 4))):
        vy = _yi(S[src]["val"][1])
        for sd in seeds:
            a = np.load(C.PREDS / f"shared_{src}_s{sd}.npz")
            cal = C.calibrate(a["val_logits"], vy, C.SHARED)
            pd_val = R._softmax(a["val_logits"] / cal["T"])
            w = _ens_weight(cur_val[src], pd_val, vy)
            weights[src].append(w)
            for t, s in src_of.items():
                if s != src:
                    continue
                pd = C.apply(cal, a[key[t]], tests[t][0], C.SHARED)
                deb[t].append(pd)
                ens[t].append(_ens(cur_val[src], pd_val, vy, S[src]["val"][0], cur[t][0], pd[0], tests[t][0], C.SHARED, w)[0])
    out = {"weights_on_current_model": weights}
    for t in tests:
        y = _yi(tests[t][1])
        out[t] = {"tickets": len(y), "majority_share": round(float(np.bincount(y).max() / len(y)), 4),
                  "current": R.evaluate([cur[t]], y), "deberta": R.evaluate(deb[t], y), "ensemble": R.evaluate(ens[t], y)}
        log(f"{t}: current {out[t]['current']['accuracy']['mean']:.3f} deberta {out[t]['deberta']['accuracy']['mean']:.3f} "
            f"ensemble {out[t]['ensemble']['accuracy']['mean']:.3f}")
    C.save("shared.json", out)


# ============================================================================ in-domain Kaggle 8 topics: ensemble (5b)
def stage_indomain() -> None:
    log = C.log_to("indomain.log")
    D = C.data()
    classes = sorted(set(D["k_lab"]))
    fit_t, fit_y = C.take(D["k_text"], D["k_fit"]), C.take(D["k_lab"], D["k_fit"])
    val_t, val_y = C.take(D["k_text"], D["k_val"]), C.take(D["k_lab"], D["k_val"])
    te_t, te_y = C.take(D["k_text"], D["k_test"]), C.take(D["k_lab"], D["k_test"])
    m = R.baseline(fit_t, fit_y, val_t, val_y)
    vy, ty = np.array([classes.index(v) for v in val_y]), np.array([classes.index(v) for v in te_y])
    pc_val, cur = R.baseline_score(m, val_t)[0], R.baseline_score(m, te_t)
    deb, ens, ws = [], [], []
    for sd in (0, 1, 2):
        a = np.load(DEB / f"final_kaggle_s{sd}_lr6e-05.npz")
        cal = C.calibrate(a["val_logits"], vy, classes)
        pd_val = R._softmax(a["val_logits"] / cal["T"])
        pd = C.apply(cal, a["test_k"], te_t, classes)
        deb.append(pd)
        e, w = _ens(pc_val, pd_val, vy, val_t, cur[0], pd[0], te_t, classes)
        ens.append(e)
        ws.append(w)
    rules = R.keyword_rules(fit_t + val_t, fit_y + val_y, te_t, te_y)
    out = {"weights_on_current_model": ws, "current": R.evaluate([cur], ty, rules), "deberta": R.evaluate(deb, ty, rules),
           "ensemble": R.evaluate(ens, ty, rules), "keyword_rules": {
               "fires_share": round(float(rules["fires"].mean()), 4),
               "right_when_fires": round(float(rules["right"][rules["fires"]].mean()), 4)}}
    C.save("indomain.json", out)
    log(f"in-domain: current {out['current']['accuracy']['mean']} deberta {out['deberta']['accuracy']['mean']} "
        f"ensemble {out['ensemble']['accuracy']['mean']} (w {ws})")


# ============================================================================ step 2: CV report (pilot-type tickets)
def stage_cv_report() -> None:
    """Out-of-fold results over all Kaggle tickets; subsets = 742 VPN / laptop-type and 256 strict-filter tickets.
    Current model: 5 seeds. DeBERTa: 1 seed per fold. Ensemble: current seed 0 + DeBERTa, weight on each fold's validation."""
    log = C.log_to("cv_report.log")
    D = C.data()
    classes = sorted(set(D["k_lab"]))
    y = np.array([classes.index(v) for v in D["k_lab"]])
    n = len(y)
    cc = np.load(C.PREDS / "cv_current.npz")
    cur = [(cc["probs"][s], cc["auto"][s]) for s in range(5)]
    dP, dA = np.zeros((n, len(classes)), np.float32), np.zeros(n, bool)
    eP, eA = np.zeros((n, len(classes)), np.float32), np.zeros(n, bool)
    ws = []
    for f in range(C.FOLDS):
        fit, val, te = C.fold_split(f)
        a = np.load(C.PREDS / f"cv_deberta_f{f}.npz")
        vy = y[val]
        cal = C.calibrate(a["val_logits"], vy, classes)
        pd_val = R._softmax(a["val_logits"] / cal["T"])
        te_t = C.take(D["k_text"], te)
        dP[te], dA[te] = C.apply(cal, a["test_logits"], te_t, classes)
        m = R.baseline(C.take(D["k_text"], fit), C.take(D["k_lab"], fit), C.take(D["k_text"], val), C.take(D["k_lab"], val))
        pc_val = R.baseline_score(m, C.take(D["k_text"], val))[0]
        (eP[te], eA[te]), w = _ens(pc_val, pd_val, vy, C.take(D["k_text"], val), cc["probs"][0][te], dP[te], te_t, classes)
        ws.append(w)
        log(f"fold {f}: weight on current {w}")
    rules = {"fires": cc["kw_fires"], "margin": cc["kw_margin"], "right": cc["kw_right"]}
    pil = np.array([R.pilot_group(t) is not None for t in D["k_text"]])
    st = np.array([R.pilot_group(t, strict=True) is not None for t in D["k_text"]])
    out = {"ensemble_weights": ws}
    for name, mask in (("all_47837", np.ones(n, bool)), ("pilot_type_742", pil), ("strict_256", st)):
        sub = lambda runs, mask=mask: [(p[mask], a[mask]) for p, a in runs]
        rs = {k: v[mask] for k, v in rules.items()}
        r = {"tickets": int(mask.sum()),
             "current": R.evaluate(sub(cur), y[mask], rs),
             "deberta": R.evaluate(sub([(dP, dA)]), y[mask], rs),
             "ensemble": R.evaluate(sub([(eP, eA)]), y[mask], rs),
             "keyword_rules": {"fires_share": round(float(rs["fires"].mean()), 4),
                               "right_when_fires": round(float(rs["right"][rs["fires"]].mean()), 4)}}
        right_c = [(p.argmax(1) == y)[mask] for p, _ in cur]
        alone_c = [a[mask] for _, a in cur]
        wrong_alone_c = [(a & (p.argmax(1) != y))[mask] for p, a in cur]
        for k, (P, A) in (("deberta", (dP, dA)), ("ensemble", (eP, eA))):
            r[f"{k}_minus_current"] = {
                "accuracy": C.paired_diff([(P.argmax(1) == y)[mask]], right_c),
                "routed_alone": C.paired_diff([A[mask]], alone_c),
                "routed_alone_and_wrong": C.paired_diff([(A & (P.argmax(1) != y))[mask]], wrong_alone_c)}
        out[name] = r
        log(f"{name}: current {r['current']['accuracy']['mean']} deberta {r['deberta']['accuracy']['mean']} "
            f"ensemble {r['ensemble']['accuracy']['mean']}")
    C.save("cv_report.json", out)


# ============================================================================ step 4: learning curve
N_LIST = (0, 50, 100, 200, 500, 1000)
N_EXT = (2000, 3000, 5000, 10000)  # extension, current model only


def stage_lc() -> None:
    """Train on the other company + n own tickets; test on the held-out company's test split (shared topics).
    current model: 5 seeds; current + DeBERTa average and SetFit: 3 seeds. Same-company reference: the current model trained
    on the held-out company's own train split."""
    import jobs
    log = C.log_to("lc_eval.log")
    sh = C.load("shared.json")
    out = {}
    for target in ("zenodo", "kaggle"):
        src = "zenodo" if target == "kaggle" else "kaggle"
        S_src, S_tg = jobs.shared_sets(src), jobs.shared_sets(target)
        te_t, te_y = S_tg["test"]
        y = _yi(te_y)
        m_same = R.baseline(*S_tg["fit"], *S_tg["val"])
        same = R.evaluate([R.baseline_score(m_same, te_t)], y)
        w = float(np.mean(sh["weights_on_current_model"][src]))
        pool = len(S_tg["fit"][0]) + len(S_tg["val"][0])
        res = {"same_company_current": same, "own_ticket_pool": pool, "ensemble_weight_on_current": w, "points": {}}
        for n in N_LIST:
            runs = {"current": [], "current_plus_deberta": [], "setfit": []}
            for sd in range(5):
                if n == 0:
                    tr_t, tr_y, va_t, va_y = *S_src["fit"], *S_src["val"]
                else:
                    tr_t, tr_y, va_t, va_y = jobs.lc_val(target, n, sd)
                m = R.baseline(tr_t, tr_y, va_t, va_y)
                pc_val, pc = R.baseline_score(m, va_t)[0], R.baseline_score(m, te_t)
                runs["current"].append(pc)
                if sd > 2:
                    continue
                if n == 0:
                    a = np.load(C.PREDS / f"shared_{src}_s{sd}.npz")
                    dv, dt, dvy = a["val_logits"], a["other_test_logits"], _yi(va_y)
                else:
                    a = np.load(C.PREDS / f"lc_deberta_{target}_n{n}_s{sd}.npz")
                    dv, dt, dvy = a["val_logits"], a["test_logits"], a["val_y"]
                    assert (dvy == _yi(va_y)).all()
                cal = C.calibrate(dv, dvy, C.SHARED)
                pd_val, pd = R._softmax(dv / cal["T"]), R._softmax(dt / cal["T"])
                runs["current_plus_deberta"].append(_ens(pc_val, pd_val, dvy, va_t, pc[0], pd, te_t, C.SHARED, w)[0])
                b = np.load(C.PREDS / f"lc_setfit_{target}_n{n}_s{sd}.npz")
                if len(b["val_y"]) and len(set(b["val_y"].tolist())) > 1:
                    cal_s = C.calibrate(b["val_logits"], b["val_y"], C.SHARED)
                    runs["setfit"].append(C.apply(cal_s, b["test_logits"], te_t, C.SHARED))
                else:  # n = 0: SetFit's validation is the source sample of lc_val(target, 0) (same as current n=0 val)
                    cal_s = C.calibrate(b["val_logits"], b["val_y"], C.SHARED)
                    runs["setfit"].append(C.apply(cal_s, b["test_logits"], te_t, C.SHARED))
            n_used = min(n, pool)
            res["points"][str(n)] = {"own_tickets_used": n_used, **{k: R.evaluate(v, y) for k, v in runs.items()}}
            right = {k: [r[0].argmax(1) == y for r in v[:3]] for k, v in runs.items()}
            res["points"][str(n)]["paired_accuracy_diff_vs_current"] = {
                k: C.paired_diff(right[k], right["current"]) for k in ("current_plus_deberta", "setfit")}
            log(f"{target} n {n} ({n_used}): " + ", ".join(f"{k} acc {res['points'][str(n)][k]['accuracy']['mean']:.3f} "
                                                            f"prec {res['points'][str(n)][k]['routed_alone_precision']['mean']:.3f}"
                                                            for k in runs))
        need = {}
        for k in ("current", "current_plus_deberta", "setfit"):
            ok = [n for n in N_LIST if res["points"][str(n)][k]["routed_alone_precision"]["mean"] >= 0.95
                  and res["points"][str(n)][k]["accuracy"]["mean"] >= same["accuracy"]["mean"] - 0.02]
            need[k] = min(res["points"][str(n)]["own_tickets_used"] for n in ok) if ok else None
        res["tickets_needed"] = need
        # Extension beyond the pre-set grid (added after the grid was read, labelled as such): the current model only
        # (CPU, seconds per fit), where its own-ticket pool allows more than 1,000, to locate n for the same rule.
        if pool > max(N_LIST):
            ext = {}
            for n in N_EXT:
                if n > pool:
                    continue
                runs_c = []
                for sd in range(5):
                    m = R.baseline(*jobs.lc_val(target, n, sd))
                    runs_c.append(R.baseline_score(m, te_t))
                ext[str(n)] = {"own_tickets_used": n, "current": R.evaluate(runs_c, y)}
                log(f"{target} extension n {n}: current acc {ext[str(n)]['current']['accuracy']['mean']:.3f} "
                    f"prec {ext[str(n)]['current']['routed_alone_precision']['mean']:.3f}")
            res["extension_current_only"] = ext
            ok = [int(n) for n, e in ext.items() if e["current"]["routed_alone_precision"]["mean"] >= 0.95
                  and e["current"]["accuracy"]["mean"] >= same["accuracy"]["mean"] - 0.02]
            res["tickets_needed_current_with_extension"] = need["current"] or (min(ok) if ok else None)
        out[target] = res
    C.save("learning_curve.json", out)


# ============================================================================ step 5c: local LLM, zero-shot
def stage_llm_eval() -> None:
    """Mistral 7B zero-shot: probabilities = renormalised first-token A/B/C probabilities; temperature and 95% thresholds
    fitted on the OTHER company's validation sample (no target labels used)."""
    import jobs
    out = {}
    for test, calib in (("zenodo_test", "kaggle_val"), ("kaggle_test", "zenodo_val")):
        a, b = np.load(C.PREDS / f"llm_{test}.npz"), np.load(C.PREDS / f"llm_{calib}.npz")
        T_t = jobs.shared_sets(test.split("_")[0])["test"][0]
        T_c = jobs.shared_sets(calib.split("_")[0])["val"][0]
        texts = [T_t[i] for i in a["idx"]]
        cal = C.calibrate(b["logits"], b["y"], C.SHARED)
        info = json.loads((C.PREDS / f"llm_{test}.json").read_text())
        out[test] = {"tickets": len(a["y"]), "calibrated_on": f"{calib} ({len(T_c)} available, {len(b['y'])} used)",
                     "llm": R.evaluate([C.apply(cal, a["logits"], texts, C.SHARED)], a["y"]),
                     "gpu_ms_median": info["ms_median"], "gpu_ms_p95": info["ms_p95"]}
        # the shared-label current model and DeBERTa on exactly the same tickets, for a like-for-like comparison
        sh_src = "kaggle" if test == "zenodo_test" else "zenodo"
        S = jobs.shared_sets(sh_src)
        m = R.baseline(*S["fit"], *S["val"])
        cur = tuple(x[a["idx"]] for x in R.baseline_score(m, T_t))
        out[test]["current_same_tickets"] = R.evaluate([cur], a["y"])
        llm_p = C.apply(cal, a["logits"], texts, C.SHARED)[0]
        out[test]["paired_accuracy_diff_llm_minus_current"] = C.paired_diff([llm_p.argmax(1) == a["y"]],
                                                                           [cur[0].argmax(1) == a["y"]])
    C.save("llm.json", out)


# ============================================================================ latency (CPU, single ticket)
def enc_files():
    from pathlib import Path
    snap = Path.home() / ".cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots"
    return [p.resolve() for p in snap.rglob("model.safetensors")][:1]


def stage_latency() -> None:
    """SetFit's encoder (all-MiniLM-L6-v2) + head on CPU, batch 1; DeBERTa and the current model come from the DeBERTa
    experiment's latency.json; the ensemble runs both."""
    import time

    from sentence_transformers import SentenceTransformer
    D = C.data()
    enc = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
    texts = C.take(D["k_text"], D["k_test"][:300])
    for t in texts[:10]:
        enc.encode([t])
    ms = []
    for t in texts[10:]:
        t0 = time.perf_counter()
        enc.encode([t])
        ms.append((time.perf_counter() - t0) * 1000)
    old = json.loads((C.HERE.parent / "deberta" / "results" / "latency.json").read_text())
    C.save("latency.json", {"setfit_minilm_cpu_ms": {"median": round(float(np.median(ms)), 2), "p95": round(float(np.percentile(ms, 95)), 2)},
                            "setfit_size_mb": round(sum(p.stat().st_size for p in enc_files()) / 1e6, 1), "deberta": old,
                            "ensemble_cpu_ms_median": round(old["cpu_batch1_ms"]["median"] + old["current_model_cpu_batch1_ms"]["median"], 1)})


# ============================================================================ step 5a: DeBERTa on Zenodo, small-data settings
def stage_zsmall() -> None:
    D = C.data()
    zt, zl = D["z_train"]
    classes = sorted(set(zl))
    vy = np.array([classes.index(v) for v in C.take(zl, D["z_val"])])
    ty = np.array([classes.index(v) for v in D["z_test_y"]])
    search = {}
    for lr in ("1e-05", "2e-05", "3e-05"):
        search[lr] = json.loads((C.PREDS / f"zsmall_search_lr{lr}_s0.json").read_text())
    runs, info = [], []
    for sd in range(5):
        a = np.load(C.PREDS / f"zsmall_final_lr2e-05_s{sd}.npz")
        cal = C.calibrate(a["val_logits"], vy, classes)
        runs.append(C.apply(cal, a["test_logits"], D["z_test_t"], classes))
        info.append(json.loads((C.PREDS / f"zsmall_final_lr2e-05_s{sd}.json").read_text()))
    m = R.baseline(C.take(zt, D["z_fit"]), C.take(zl, D["z_fit"]), C.take(zt, D["z_val"]), C.take(zl, D["z_val"]))
    old = json.loads((C.HERE.parent / "deberta" / "results" / "final.json").read_text())
    C.save("zsmall.json", {
        "search_val_loss": {k: round(v["best_val_loss"], 4) for k, v in search.items()}, "chosen_lr": "2e-05",
        "epochs_run": [i["epochs_run"] for i in info], "train_minutes": [i["train_minutes"] for i in info],
        "deberta_small_data": R.evaluate(runs, ty), "current": R.evaluate([R.baseline_score(m, D["z_test_t"])], ty),
        "deberta_first_test": old["deberta_v3_small_finetuned"]["zenodo_in_domain"]})


# ============================================================================ verdict: the pre-registered rule, applied
def _cross_company_runs() -> dict:
    """Per-seed (probs, auto) on the two cross-company test sets for current, DeBERTa, ensemble and the cascade
    (current routes alone when its gate passes, otherwise DeBERTa decides), all shared-label models."""
    import jobs
    S = {"kaggle": jobs.shared_sets("kaggle"), "zenodo": jobs.shared_sets("zenodo")}
    sh = C.load("shared.json")["weights_on_current_model"]
    out = {}
    for test, src, seeds in (("kaggle_to_zenodo", "kaggle", (0, 1, 2)), ("zenodo_to_kaggle", "zenodo", (0, 1, 2, 3, 4))):
        tgt = "zenodo" if src == "kaggle" else "kaggle"
        te_t, te_y = S[tgt]["test"]
        m = R.baseline(*S[src]["fit"], *S[src]["val"])
        cur_val, cur = R.baseline_score(m, S[src]["val"][0])[0], R.baseline_score(m, te_t)
        vy = _yi(S[src]["val"][1])
        r = {"y": _yi(te_y), "current": [cur], "deberta": [], "ensemble": [], "cascade": []}
        for i, sd in enumerate(seeds):
            a = np.load(C.PREDS / f"shared_{src}_s{sd}.npz")
            cal = C.calibrate(a["val_logits"], vy, C.SHARED)
            pd_val = R._softmax(a["val_logits"] / cal["T"])
            pd = C.apply(cal, a["other_test_logits"], te_t, C.SHARED)
            r["deberta"].append(pd)
            r["ensemble"].append(_ens(cur_val, pd_val, vy, S[src]["val"][0], cur[0], pd[0], te_t, C.SHARED, sh[src][i])[0])
            r["cascade"].append((np.where(cur[1][:, None], cur[0], pd[0]), cur[1] | pd[1]))
        out[test] = r
    return out


def stage_verdict() -> None:
    sh, ind, llm, lat = C.load("shared.json"), C.load("indomain.json"), C.load("llm.json"), C.load("latency.json")
    runs = _cross_company_runs()
    cross = {}
    for test, r in runs.items():
        y = r["y"]
        cross[test] = {k: R.evaluate(r[k], y) for k in ("current", "deberta", "ensemble", "cascade")}
        right = {k: [p[0].argmax(1) == y for p in r[k]] for k in ("current", "deberta", "ensemble", "cascade")}
        cross[test]["paired_accuracy_diff_vs_current"] = {k: C.paired_diff(right[k], right["current"])
                                                          for k in ("deberta", "ensemble", "cascade")}
    for k in ("current", "deberta", "ensemble"):  # same numbers as shared.json (sanity check)
        assert abs(cross["kaggle_to_zenodo"][k]["accuracy"]["mean"] - sh["kaggle_to_zenodo"][k]["accuracy"]["mean"]) < 1e-3

    def above(cand: dict, cur: dict, metric: str) -> bool:
        c = cand[metric].get("ci95") or [float("nan")] * 2
        return bool(c[0] > cur[metric]["ci95"][1])

    cpu = {"deberta": lat["deberta"]["cpu_batch1_ms"]["median"], "ensemble": lat["ensemble_cpu_ms_median"],
           "cascade": lat["deberta"]["cpu_batch1_ms"]["median"],
           "mistral_7b_zero_shot": json.loads((C.OUT / "llm_cpu_latency.json").read_text())["median_ms_after_load"]}
    cur_in = ind["current"]["routed_alone_precision"]["mean"]
    verdict = {}
    for k in ("deberta", "ensemble", "cascade"):
        kz, zk = cross["kaggle_to_zenodo"], cross["zenodo_to_kaggle"]
        c1 = {"K→Z accuracy": above(kz[k], kz["current"], "accuracy"), "Z→K accuracy": above(zk[k], zk["current"], "accuracy"),
              "K→Z routed-alone precision": above(kz[k], kz["current"], "routed_alone_precision")}
        if k == "cascade":
            c2 = None  # in-domain cascade from the DeBERTa experiment: precision CI [0.9451, 0.9543] < current 0.9637
            c2_pass = False
        else:
            c2 = ind[k]["routed_alone_precision"]["ci95"][1]
            c2_pass = c2 >= cur_in
        verdict[k] = {"1_better_across_companies": c1, "1_pass": any(c1.values()), "2_upper_ci_in_domain_precision": c2,
                      "2_pass": c2_pass, "3_cpu_median_ms": cpu[k], "3_pass": cpu[k] <= 100}
    lz, lk = llm["zenodo_test"], llm["kaggle_test"]
    c1 = {"K→Z accuracy": above(lz["llm"], lz["current_same_tickets"], "accuracy"),
          "Z→K accuracy": above(lk["llm"], lk["current_same_tickets"], "accuracy"),
          "K→Z routed-alone precision": False}  # routes no ticket alone at the 95% gate: undefined, cannot pass
    verdict["mistral_7b_zero_shot"] = {"1_better_across_companies": c1, "1_pass": any(c1.values()),
                                       "2_upper_ci_in_domain_precision": None, "2_pass": None,
                                       "2_note": "zero-shot, not run on the 8-topic set; moot because criterion 3 fails",
                                       "3_cpu_median_ms": cpu["mistral_7b_zero_shot"],
                                       "3_gpu_median_ms": round(lz["gpu_ms_median"], 1),
                                       "3_pass": cpu["mistral_7b_zero_shot"] <= 100}
    for v in verdict.values():
        v["adopted"] = bool(v["1_pass"] and v["2_pass"] and v["3_pass"])
    import io
    import subprocess

    import joblib
    D = C.data()
    m8 = R.baseline(C.take(D["k_text"], D["k_fit"]), C.take(D["k_lab"], D["k_fit"]),
                    C.take(D["k_text"], D["k_val"]), C.take(D["k_lab"], D["k_val"]))
    buf = io.BytesIO()
    joblib.dump(m8, buf, compress=3)
    ol = subprocess.run(["ollama", "list"], capture_output=True, text=True, check=False).stdout
    sizes = {"current_model_mb_joblib": round(buf.tell() / 1e6, 1), "deberta_mb_fp32": lat["deberta"]["size_mb_fp32"],
             "setfit_minilm_mb": lat["setfit_size_mb"],
             "mistral_ollama_list": next((ln.split()[2] + " " + ln.split()[3] for ln in ol.splitlines() if ln.startswith("mistral")), None)}
    C.save("verdict.json", {"rule": "DECISION_RULE.md (commit aec737f)", "sizes": sizes, "cross_company": {
        t: {k: v for k, v in d.items()} for t, d in cross.items()}, "candidates": verdict})
    for k, v in verdict.items():
        print(k, {x: v[x] for x in ("1_pass", "2_pass", "3_pass", "adopted")}, v["1_better_across_companies"])


if __name__ == "__main__":
    globals()[f"stage_{sys.argv[1]}"]()

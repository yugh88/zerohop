"""DeBERTa training jobs, one per process (python jobs.py <kind> <args>). Outputs go to results/preds/*.npz + .json.

  cv <fold>                      8-topic Kaggle model for one cross-validation fold (step 2, also cleanlab / ensemble input)
  shared <src> <seed>            3-topic shared-label model trained on one company (src = kaggle | zenodo), checkpoint kept
  lc <target> <n> <seed>         continue the other company's shared model on n of the target company's tickets (step 4)
  zsmall <lr> <seed> <mode>      Zenodo 7-label model with small-data settings (step 5a); mode search | final
"""
from __future__ import annotations

import json
import sys

import numpy as np

import common as C

LR = 6e-5  # chosen on validation in the DeBERTa experiment (results/search.json)


def _save(name: str, info: dict, **arrays) -> None:
    C.PREDS.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(C.PREDS / f"{name}.npz", **arrays)
    (C.PREDS / f"{name}.json").write_text(json.dumps(info, default=float))


def cv(fold: int) -> None:
    log = C.log_to("cv_deberta.log")
    D = C.data()
    fit, val, te = C.fold_split(fold)
    classes = sorted(set(D["k_lab"]))
    log(f"fold {fold}: fit {len(fit)} val {len(val)} test {len(te)}")
    model, info = C.finetune(C.take(D["k_text"], fit), C.take(D["k_lab"], fit), C.take(D["k_text"], val),
                             C.take(D["k_lab"], val), classes, seed=0, lr=LR, log=log, max_epochs=3)
    _save(f"cv_deberta_f{fold}", info, val_logits=C.logits(model, C.take(D["k_text"], val)),
          test_logits=C.logits(model, C.take(D["k_text"], te)))
    log(f"fold {fold} done ({info['train_minutes']} min)")


def shared_sets(src: str) -> dict:
    """Shared-label (3-topic) sets for one company. Zenodo text is cleaned to Kaggle style (as in v1.3) so the two
    companies differ in content, not formatting. Kaggle: its own fit / validation / test split (seed 7).
    Zenodo: publisher train split (85/15 fit / validation, seed 7) and publisher test split."""
    from sklearn.model_selection import train_test_split
    D = C.data()
    if src == "kaggle":
        def sub(idx):
            idx = [i for i in idx if D["k_lab"][i] in C.K2S]
            return C.take(D["k_text"], idx), [C.K2S[D["k_lab"][i]] for i in idx]
        return {"fit": sub(D["k_fit"]), "val": sub(D["k_val"]), "test": sub(D["k_test"])}
    tr = [(R_clean(t), C.Z2S[y]) for t, y in zip(D["z_train_t"], D["z_train_y"]) if y in C.Z2S]
    te = [(R_clean(t), C.Z2S[y]) for t, y in zip(D["z_test_t"], D["z_test_y"]) if y in C.Z2S]
    i_fit, i_val = train_test_split(np.arange(len(tr)), test_size=0.15, stratify=[y for _, y in tr], random_state=C.SEED)
    unz = lambda rows: ([t for t, _ in rows], [y for _, y in rows])  # noqa: E731
    return {"fit": unz([tr[i] for i in i_fit]), "val": unz([tr[i] for i in i_val]), "test": unz(te)}


def zenodo_all() -> tuple[list, list]:
    """All 923 mapped Zenodo tickets (train + test), cleaned: the v1.3 out-of-domain test set."""
    D = C.data()
    rows = [(R_clean(t), C.Z2S[y]) for t, y in zip(D["z_train_t"] + D["z_test_t"], D["z_train_y"] + D["z_test_y"]) if y in C.Z2S]
    return [t for t, _ in rows], [y for _, y in rows]


def R_clean(t: str) -> str:
    return C.R.kaggle_style(t)


def shared(src: str, seed: int) -> None:
    log = C.log_to("shared_deberta.log")
    S, O = shared_sets(src), shared_sets("zenodo" if src == "kaggle" else "kaggle")
    small = src == "zenodo"
    model, info = C.finetune(*S["fit"], *S["val"], C.SHARED, seed=seed, lr=3e-5 if small else LR, log=log,
                             max_epochs=15 if small else 3, patience=3 if small else 1)
    _save(f"shared_{src}_s{seed}", info, val_logits=C.logits(model, S["val"][0]), test_logits=C.logits(model, S["test"][0]),
          other_test_logits=C.logits(model, O["test"][0]),
          **({"zenodo_all_logits": C.logits(model, zenodo_all()[0])} if src == "kaggle" else {}))
    if seed == 0:
        C.CKPT.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(C.CKPT / f"shared_{src}")
        C.R.tokenizer().save_pretrained(C.CKPT / f"shared_{src}")
    log(f"shared {src} seed {seed} done ({info['train_minutes']} min)")


def lc_sample(target: str, n: int, seed: int) -> tuple[list, list, list, list]:
    """n of the target company's own tickets from its train split (stratified draw, seed-dependent); 20% of them (at least
    one per topic present) are held back to calibrate. Returns (own fit texts, labels, own val texts, labels)."""
    F, V = shared_sets(target)["fit"], shared_sets(target)["val"]
    T = (F[0] + V[0], F[1] + V[1])  # the whole train split is the pool ("for 1,000, use what exists")
    rng = np.random.default_rng(1000 + seed)
    idx = rng.permutation(len(T[0]))[: min(n, len(T[0]))]
    t, y = C.take(T[0], idx), C.take(T[1], idx)
    k = max(1, round(0.2 * len(t))) if len(t) >= 5 else 0
    return t[k:], y[k:], t[:k], y[:k]


def lc(target: str, n: int, seed: int) -> None:
    """Continue the source company's DeBERTa (seed-0 checkpoint) on n own tickets, mixed with an equal-size replay sample of
    the source company so it does not forget; 6 epochs max, patience 2, lr 2e-5."""
    log = C.log_to("lc_deberta.log")
    src = "zenodo" if target == "kaggle" else "kaggle"
    S = shared_sets(src)
    ft, fy, vt, vy = lc_sample(target, n, seed)
    rng = np.random.default_rng(2000 + seed)
    rep = rng.permutation(len(S["fit"][0]))[: len(ft)]
    vrep = rng.permutation(len(S["val"][0]))[: max(200, len(vt))]
    model, info = C.finetune(ft + C.take(S["fit"][0], rep), fy + C.take(S["fit"][1], rep),
                             vt + C.take(S["val"][0], vrep), vy + C.take(S["val"][1], vrep), C.SHARED, seed=seed,
                             lr=2e-5, log=log, max_epochs=6, patience=2, init=C.CKPT / f"shared_{src}")
    TT = shared_sets(target)["test"]
    _save(f"lc_deberta_{target}_n{n}_s{seed}", info, test_logits=C.logits(model, TT[0]))
    log(f"lc {target} n {n} seed {seed} done ({info['train_minutes']} min)")


def zsmall(lr: float, seed: int, mode: str) -> None:
    """Step 5a: Zenodo 7-label task (publisher split, raw text) with small-data settings: up to 20 epochs, patience 3,
    warm-up 10%. 'search' reads validation only."""
    log = C.log_to("zsmall.log")
    D = C.data()
    zt, zl = D["z_train"]
    classes = sorted(set(zl))
    model, info = C.finetune(C.take(zt, D["z_fit"]), C.take(zl, D["z_fit"]), C.take(zt, D["z_val"]), C.take(zl, D["z_val"]),
                             classes, seed=seed, lr=lr, log=log, max_epochs=20, patience=3, warmup=0.1)
    arrays = {"val_logits": C.logits(model, C.take(zt, D["z_val"]))}
    if mode == "final":
        arrays["test_logits"] = C.logits(model, D["z_test_t"])
    _save(f"zsmall_{mode}_lr{lr}_s{seed}", info, **arrays)
    log(f"zsmall {mode} lr {lr} seed {seed} done ({info['train_minutes']} min, {info['epochs_run']} epochs)")


if __name__ == "__main__":
    kind, *a = sys.argv[1:]
    {"cv": lambda: cv(int(a[0])), "shared": lambda: shared(a[0], int(a[1])), "lc": lambda: lc(a[0], int(a[1]), int(a[2])),
     "zsmall": lambda: zsmall(float(a[0]), int(a[1]), a[2])}[kind]()

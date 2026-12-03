"""Shared helpers for the v1.4 model bake-off (re-uses the DeBERTa experiment's code and gate).

Data: Kaggle IT tickets (CC0) and Zenodo 7648117 (CC BY 4.0) only; no new routing dataset passed the licence / real-data
checks (see results/datasets.md). Everything runs locally; no ticket text leaves the Mac.
"""
from __future__ import annotations

import json
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
os.environ.setdefault("USE_TF", "0")  # a TensorFlow install in the venv must not be picked up by transformers
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
sys.path.insert(0, str(HERE.parent / "deberta"))
import run as R

OUT = HERE / "results"
PREDS = OUT / "preds"
CKPT = OUT / "ckpt"
SEED = R.SEED
FOLDS = 5
BOOT = 1000

# shared topics: the three label pairs judged equivalent in v1.3 (evidence_config.json), re-checked in stage `mapping`
PAIRS = R.CONFIG["out_of_domain_mapping"]["pairs"]
SHARED = ["access", "hardware", "storage"]
K2S = {"Access": "access", "Hardware": "hardware", "Storage": "storage"}
Z2S = {"Active Directory": "access", "Computer-Services": "hardware", "Fileservice": "storage"}
assert {p["kaggle"]: p["zenodo"] for p in PAIRS} == {k: next(z for z, s in Z2S.items() if s == v) for k, v in K2S.items()}


def log_to(name: str):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name

    def log(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        with path.open("a") as f:
            f.write(line + "\n")
    return log


def save(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=float))


def load(name: str):
    return json.loads((OUT / name).read_text())


# ---------------------------------------------------------------------------- data
_DATA: dict = {}


def data() -> dict:
    """Kaggle (raw publisher text) and Zenodo (raw, plus Kaggle-style cleaned text for cross-company tests)."""
    if not _DATA:
        S = R.splits()
        z = R.load_zenodo()
        _DATA.update(S)
        _DATA["z_test_t"], _DATA["z_test_y"] = z["test"]
        _DATA["z_train_t"], _DATA["z_train_y"] = z["train"]
    return _DATA


def folds() -> list[np.ndarray]:
    """5 stratified folds over all Kaggle tickets; strata = label x pilot-type group, so the 742 VPN / laptop-type tickets
    are spread evenly. Same folds for every model."""
    path = OUT / "folds.json"
    if path.exists():
        return [np.array(f) for f in json.loads(path.read_text())]
    from sklearn.model_selection import StratifiedKFold
    D = data()
    strata = [f"{y}|{R.pilot_group(t) or '-'}" for t, y in zip(D["k_text"], D["k_lab"])]
    skf = StratifiedKFold(n_splits=FOLDS, shuffle=True, random_state=SEED)
    out = [te for _, te in skf.split(np.zeros(len(strata)), strata)]
    save("folds.json", [f.tolist() for f in out])
    return out


def fold_split(f: int, seed: int = SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(fit, validation, test) indices for fold f: test = the fold, validation = 15% of the rest (stratified)."""
    from sklearn.model_selection import train_test_split
    F = folds()
    te = F[f]
    rest = np.concatenate([F[i] for i in range(FOLDS) if i != f])
    y = np.asarray(data()["k_lab"])
    fit, val = train_test_split(rest, test_size=0.15, stratify=y[rest], random_state=seed)
    return fit, val, te


def take(xs, idx):
    return [xs[i] for i in idx]


# ---------------------------------------------------------------------------- DeBERTa (generalised fine-tune)
def finetune(fit_t, fit_y, val_t, val_y, classes, seed: int, lr: float, log, max_epochs: int = 3, patience: int = 1,
             init: Path | None = None, warmup: float = 0.06):
    """Same loop as the DeBERTa experiment (micro-batches, fixed pad buckets, early stopping on validation loss), with the
    epoch budget, patience and an optional starting checkpoint as parameters."""
    torch, _, AMSC, _, sched_fn = R.torch_mods()
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = random.Random(seed)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    model = AMSC.from_pretrained(str(init) if init else R.MODEL, num_labels=len(classes)).to(dev)
    fi, vi = R.encode(fit_t), R.encode(val_t)
    fy = torch.tensor([classes.index(v) for v in fit_y])
    vy = np.array([classes.index(v) for v in val_y])
    steps = max(1, math.ceil(len(fi) / R.BATCH) * max_epochs)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    sched = sched_fn(opt, int(warmup * steps), steps)
    best, best_loss, bad, hist = None, float("inf"), 0, []
    t0 = time.time()
    for ep in range(max_epochs):
        model.train()
        for step, b in enumerate(R.batches(fi, R.BATCH, shuffle=True, rng=rng)):
            for half in (b[: len(b) // 2], b[len(b) // 2:]):
                if not half:
                    continue
                x, m = R.collate(fi, half, dev)
                loss = torch.nn.functional.cross_entropy(model(input_ids=x, attention_mask=m).logits, fy[half].to(dev),
                                                         reduction="sum") / len(b)
                loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            if step % 50 == 0 and dev.type == "mps":
                torch.mps.empty_cache()
        p = R._softmax(R.logits_of(model, vi, dev))
        vloss = float(-np.log(p[np.arange(len(vy)), vy] + 1e-12).mean())
        vacc = float((p.argmax(1) == vy).mean())
        hist.append({"epoch": ep + 1, "val_loss": round(vloss, 4), "val_acc": round(vacc, 4),
                     "minutes": round((time.time() - t0) / 60, 1)})
        log(f"  seed {seed} lr {lr} epoch {ep + 1}: val loss {vloss:.4f} acc {vacc:.4f} ({(time.time() - t0) / 60:.1f} min)")
        if vloss < best_loss - 1e-4:
            best_loss, bad = vloss, 0
            best = {k: v.detach().to("cpu").clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= patience:
                break
    model.load_state_dict(best)
    return model, {"history": hist, "train_minutes": round((time.time() - t0) / 60, 1), "best_val_loss": best_loss,
                   "epochs_run": len(hist)}


def logits(model, texts: list[str]) -> np.ndarray:
    dev = next(model.parameters()).device
    return R.logits_of(model, R.encode(texts), dev)


def subprocess_job(module: str, *args) -> None:
    """Run one training job in its own process so its GPU memory is released when it exits."""
    subprocess.run([sys.executable, str(HERE / module), *map(str, args)], check=True)


# ---------------------------------------------------------------------------- calibration, gate, metrics
def calibrate(val_logits: np.ndarray, val_y: np.ndarray, classes: list[str]) -> dict:
    T = R.temperature(val_logits, val_y)
    vp = R._softmax(val_logits / T)
    return {"T": T, "thr": R.thresholds(vp, val_y, classes)}


def apply(cal: dict, logits_: np.ndarray, texts: list[str], classes: list[str]) -> tuple[np.ndarray, np.ndarray]:
    p = R._softmax(logits_ / cal["T"])
    return p, R.gate(p, texts, cal["thr"], classes)


def gate_probs(val_p: np.ndarray, val_y: np.ndarray, val_t, test_p: np.ndarray, test_t, classes) -> tuple[np.ndarray, np.ndarray]:
    """Gate already-calibrated probabilities (ensembles): thresholds fitted on validation."""
    thr = R.thresholds(val_p, val_y, classes)
    return test_p, R.gate(test_p, test_t, thr, classes)


def metrics(runs: list[tuple[np.ndarray, np.ndarray]], y: np.ndarray, rng_seed: int = SEED) -> dict:
    """Seeds pooled, tickets bootstrapped (95% CI). runs: (probs, auto) per seed on the same tickets."""
    return R.evaluate(runs, y)


def paired_diff(a: list[np.ndarray], b: list[np.ndarray], n_boot: int = BOOT) -> dict:
    """Paired bootstrap of a per-ticket quantity (seeds averaged): mean(a) - mean(b) with a 95% CI."""
    a_, b_ = np.mean(a, 0), np.mean(b, 0)
    n = len(a_)
    rng = np.random.default_rng(SEED)
    d = [(a_[i] - b_[i]).mean() for i in (rng.integers(0, n, n) for _ in range(n_boot))]
    return {"diff": round(float((a_ - b_).mean()), 4),
            "ci95": [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)]}

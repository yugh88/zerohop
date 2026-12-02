"""Does a DeBERTa encoder help ZeroHop routing? Real data only, decided by a rule written down before the test run.

Stages (run in this order; each writes experiments/deberta/results/):
    python experiments/deberta/run.py reproduce   # current model: re-check the v1.3 headline numbers
    python experiments/deberta/run.py search      # learning rate on VALIDATION only (no test set is read)
    python experiments/deberta/run.py frozen      # frozen DeBERTa embeddings + logistic regression (validation-tuned)
    # commit DECISION_RULE.md before the next stage: it is the only one that reads the test sets
    python experiments/deberta/run.py final       # fine-tuned DeBERTa, 3 seeds; frozen model; cascade; baseline; one test pass
    python experiments/deberta/run.py latency     # CPU and MPS latency, size

Needs torch, transformers 4.x, sentencepiece, protobuf (see requirements.txt; .venv-dl). Runs on this Mac (MPS);
no ticket text leaves the machine (only the public model weights are downloaded from Hugging Face).

Splits are the v1.3 ones (seed 7): Kaggle stratified 80/20, the 80% split 85/15 into fit / validation; Zenodo publisher
train/test with the same 85/15 inside train; cross-company in both directions on the three label pairs of
evidence_config.json, with Kaggle-style cleaning of the Zenodo text. The current model is retrained on exactly the same
fit / validation data, so every comparison is on the same test tickets.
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

ROOT = Path(__file__).resolve().parents[2]
# Keep the Mac responsive: at most 4 CPU threads for numpy / torch / sklearn, one heavy stage at a time.
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "4")
# Cap the MPS allocator (fails fast instead of pushing the Mac into swap) and keep tensor shapes few: MPS caches work per
# shape, so free-form dynamic padding made memory grow without bound in the first attempt.
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.55")
os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.4")
PAD_BUCKETS = (32, 64, 96, 128)
sys.path.insert(0, str(ROOT / "ml-service"))
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from zerohop_ml.ml.model import (
    MIN_EVIDENCE,
    IntentClassifier,
    _softmax,
    evidence_tokens,
)
from zerohop_ml.ml.real_eval import load as load_kaggle
from zerohop_ml.ml.real_evidence import (
    CONFIG,
    KeywordRules,
    kaggle_style,
    load_zenodo,
    pilot_group,
)
from zerohop_ml.ml.train import _ece

OUT = Path(__file__).resolve().parent / "results"
PREDS = OUT / "preds"
MODEL = "microsoft/deberta-v3-small"
SEED = 7
FINAL_SEEDS = (0, 1, 2)
MAX_LEN = 128  # covers 93% of Kaggle tickets untruncated (token-length check, not tuned on test)
BATCH = 32
MAX_EPOCHS = 4
LR_GRID = (3e-5, 6e-5)
HUMAN = 0.115
BOOT = 1000


# ============================================================================ data
def splits() -> dict:
    k_text, k_lab = load_kaggle(None)
    y = np.asarray(k_lab)
    idx = np.arange(len(k_text))
    tr, te = train_test_split(idx, test_size=0.20, stratify=y, random_state=SEED)
    fit, val = train_test_split(tr, test_size=0.15, stratify=y[tr], random_state=SEED)
    z = load_zenodo()
    zt, zl = z["train"]
    zfit, zval = train_test_split(np.arange(len(zt)), test_size=0.15, stratify=np.asarray(zl), random_state=SEED)
    z_all_t, z_all_l = z["train"][0] + z["test"][0], z["train"][1] + z["test"][1]
    z_clean = [kaggle_style(t) for t in z_all_t]
    pairs = CONFIG["out_of_domain_mapping"]["pairs"]
    zk = {p["zenodo"]: p["kaggle"] for p in pairs}
    kz = {p["kaggle"]: p["zenodo"] for p in pairs}
    zc_fit, zc_val = train_test_split(np.arange(len(z_clean)), test_size=0.15, stratify=np.asarray(z_all_l), random_state=SEED)
    return {
        "k_text": k_text, "k_lab": k_lab, "k_fit": fit, "k_val": val, "k_test": te,
        "z_train": (zt, zl), "z_fit": zfit, "z_val": zval, "z_test": z["test"],
        "z_clean": z_clean, "z_all_lab": z_all_l, "zc_fit": zc_fit, "zc_val": zc_val, "zk": zk, "kz": kz,
    }


def take(xs: list, idx) -> list:
    return [xs[i] for i in idx]


# ============================================================================ gate (same as production)
def thresholds(probs: np.ndarray, y: np.ndarray, classes: list[str]) -> dict[str, float]:
    shim = IntentClassifier()
    shim.classes_ = classes
    return shim._fit_thresholds(probs, y)


def gate(probs: np.ndarray, texts: list[str], thr: dict[str, float], classes: list[str]) -> np.ndarray:
    pred = probs.argmax(1)
    t = np.array([thr[classes[k]] for k in pred])
    return (probs.max(1) >= t) & (np.array([evidence_tokens(x) for x in texts]) >= MIN_EVIDENCE)


def temperature(logits: np.ndarray, y: np.ndarray) -> float:
    return IntentClassifier._fit_temperature(logits, y)


# ============================================================================ current model
def baseline(fit_t, fit_y, val_t, val_y):
    return IntentClassifier().fit(fit_t, fit_y, val_t, val_y)


def baseline_score(m: IntentClassifier, texts: list[str]) -> tuple[np.ndarray, np.ndarray]:
    probs = m._proba_from_X(m.features.transform(texts))
    return probs, gate(probs, texts, m.thresholds, m.classes_)


# ============================================================================ DeBERTa
def torch_mods():
    import torch
    from transformers import (
        AutoModel,
        AutoModelForSequenceClassification,
        AutoTokenizer,
        get_linear_schedule_with_warmup,
    )
    return torch, AutoModel, AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup


_TOK = None


def tokenizer():
    global _TOK
    if _TOK is None:
        _TOK = torch_mods()[3].from_pretrained(MODEL)
    return _TOK


def encode(texts: list[str]) -> list[list[int]]:
    return tokenizer()(texts, truncation=True, max_length=MAX_LEN)["input_ids"]


def batches(ids: list[list[int]], bs: int, shuffle: bool, rng: random.Random | None = None) -> list[list[int]]:
    """Length-bucketed batches (dynamic padding): sort within chunks of 50 batches, then shuffle the batches."""
    order = list(range(len(ids)))
    if shuffle:
        rng.shuffle(order)
    chunk = bs * 50
    out = []
    for s in range(0, len(order), chunk):
        part = sorted(order[s:s + chunk], key=lambda i: len(ids[i]))
        out += [part[j:j + bs] for j in range(0, len(part), bs)]
    if shuffle:
        rng.shuffle(out)
    return out


def collate(ids: list[list[int]], b: list[int], dev):
    torch = torch_mods()[0]
    L = next(x for x in PAD_BUCKETS if x >= max(len(ids[i]) for i in b))
    x = torch.zeros((len(b), L), dtype=torch.long)
    m = torch.zeros((len(b), L), dtype=torch.long)
    for r, i in enumerate(b):
        x[r, : len(ids[i])] = torch.tensor(ids[i])
        m[r, : len(ids[i])] = 1
    return x.to(dev), m.to(dev)


def logits_of(model, ids: list[list[int]], dev, bs: int = 64) -> np.ndarray:
    torch = torch_mods()[0]
    model.eval()
    out = np.zeros((len(ids), model.config.num_labels), dtype=np.float32)
    with torch.no_grad():
        for b in batches(ids, bs, shuffle=False):
            x, m = collate(ids, b, dev)
            out[b] = model(input_ids=x, attention_mask=m).logits.float().cpu().numpy()
    return out


def free_memory() -> None:
    import gc
    gc.collect()
    torch = torch_mods()[0]
    if torch.backends.mps.is_available():
        torch.mps.empty_cache()


def finetune(fit_t, fit_y, val_t, val_y, classes, seed: int, lr: float, log) -> tuple[object, dict]:
    torch, _, AMSC, _, sched_fn = torch_mods()
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = random.Random(seed)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    model = AMSC.from_pretrained(MODEL, num_labels=len(classes)).to(dev)
    fi, vi = encode(fit_t), encode(val_t)
    fy = torch.tensor([classes.index(v) for v in fit_y])
    vy = np.array([classes.index(v) for v in val_y])
    steps = math.ceil(len(fi) / BATCH) * MAX_EPOCHS
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    sched = sched_fn(opt, int(0.06 * steps), steps)
    best, best_loss, bad, hist = None, float("inf"), 0, []
    t0 = time.time()
    for ep in range(MAX_EPOCHS):
        model.train()
        for step, b in enumerate(batches(fi, BATCH, shuffle=True, rng=rng)):
            # effective batch 32 as two micro-batches of 16 (gradient accumulation): same update, lower peak memory
            for half in (b[: len(b) // 2], b[len(b) // 2:]):
                if not half:
                    continue
                x, m = collate(fi, half, dev)
                loss = torch.nn.functional.cross_entropy(model(input_ids=x, attention_mask=m).logits, fy[half].to(dev),
                                                         reduction="sum") / len(b)
                loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            if step % 50 == 0 and dev.type == "mps":
                torch.mps.empty_cache()
        lg = logits_of(model, vi, dev)
        p = _softmax(lg)
        vloss = float(-np.log(p[np.arange(len(vy)), vy] + 1e-12).mean())
        vacc = float((p.argmax(1) == vy).mean())
        hist.append({"epoch": ep + 1, "val_loss": round(vloss, 4), "val_acc": round(vacc, 4), "minutes": round((time.time() - t0) / 60, 1)})
        log(f"  seed {seed} lr {lr} epoch {ep + 1}: val loss {vloss:.4f} acc {vacc:.4f} ({(time.time() - t0) / 60:.1f} min)")
        if vloss < best_loss - 1e-4:
            best_loss, bad = vloss, 0
            best = {k: v.detach().to("cpu").clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= 1:  # early stopping, patience 1
                break
    model.load_state_dict(best)
    return model, {"history": hist, "train_minutes": round((time.time() - t0) / 60, 1), "best_val_loss": best_loss}


def calibrated(model, val_t, val_y, test_sets: dict[str, list[str]], classes) -> dict:
    """Temperature and 95% thresholds on validation; probabilities and the gate on each test set."""
    dev = next(model.parameters()).device
    vy = np.array([classes.index(v) for v in val_y])
    vl = logits_of(model, encode(val_t), dev)
    T = temperature(vl, vy)
    vp = _softmax(vl / T)
    thr = thresholds(vp, vy, classes)
    out = {"temperature": T, "thresholds": thr, "val_ece": _ece(vp, vy)}
    for name, texts in test_sets.items():
        p = _softmax(logits_of(model, encode(texts), dev) / T)
        out[name] = (p, gate(p, texts, thr, classes))
    return out


# ============================================================================ frozen embeddings + LR
def embed(texts: list[str]) -> np.ndarray:
    torch, AM, *_ = torch_mods()
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    enc = AM.from_pretrained(MODEL).to(dev).eval()
    ids = encode(texts)
    out = np.zeros((len(ids), enc.config.hidden_size), dtype=np.float32)
    with torch.no_grad():
        for b in batches(ids, 128, shuffle=False):
            x, m = collate(ids, b, dev)
            h = enc(input_ids=x, attention_mask=m).last_hidden_state
            mm = m.unsqueeze(-1).float()
            out[b] = ((h * mm).sum(1) / mm.sum(1)).cpu().numpy()
    return out


def frozen_fit(Xf, yf, Xv, yv, classes) -> dict:
    """C chosen on validation log-loss; then temperature and thresholds on validation."""
    best = None
    for C in (0.1, 1.0, 10.0):
        lr = LogisticRegression(C=C, max_iter=3000, class_weight="balanced").fit(Xf, yf)
        p = lr.predict_proba(Xv)
        yi = np.array([list(lr.classes_).index(v) for v in yv])
        ll = float(-np.log(p[np.arange(len(yi)), yi] + 1e-12).mean())
        if best is None or ll < best[0]:
            best = (ll, C, lr)
    _, C, lr = best
    assert list(lr.classes_) == classes
    yi = np.array([classes.index(v) for v in yv])
    T = temperature(lr.decision_function(Xv), yi)
    vp = _softmax(lr.decision_function(Xv) / T)
    return {"model": lr, "C": C, "T": T, "thr": thresholds(vp, yi, classes)}


def frozen_score(f: dict, X: np.ndarray, texts: list[str], classes) -> tuple[np.ndarray, np.ndarray]:
    p = _softmax(f["model"].decision_function(X) / f["T"])
    return p, gate(p, texts, f["thr"], classes)


# ============================================================================ metrics
def wilson(k: float, n: int) -> list[float]:
    if n == 0:
        return [float("nan")] * 2
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def evaluate(runs: list[tuple[np.ndarray, np.ndarray]], y: np.ndarray, rules: dict | None = None, mapped: list[int] | None = None) -> dict:
    """runs: one (probs, auto) per seed on the same tickets. Seed spread = min-max of per-seed values; 95% CIs bootstrap the
    tickets with the seeds pooled (each resample keeps every seed's prediction for the drawn tickets).
    mapped: for cross-company tests, the class columns that exist in the test data (accuracy on shared labels only is also given)."""
    n = len(y)
    preds = [p.argmax(1) for p, _ in runs]
    autos = [a for _, a in runs]
    right = np.array([pr == y for pr in preds])          # seeds x tickets
    auto = np.array(autos)
    per_seed = {
        "accuracy": [float(r.mean()) for r in right],
        "macro_f1": [float(f1_score(y, pr, average="macro", labels=sorted(set(y.tolist())))) for pr in preds],
        "routed_alone": [float(a.mean()) for a in auto],
        "routed_alone_precision": [float(r[a].mean()) if a.any() else float("nan") for r, a in zip(right, auto)],
        "ece": [_ece(p, y) for p, _ in runs],
    }
    if mapped is not None:
        per_seed["accuracy_shared_labels_only"] = [float((np.array(mapped)[p[:, mapped].argmax(1)] == y).mean()) for p, _ in runs]
    wrong = auto & ~right
    model_wrong = (wrong + (~auto) * HUMAN).mean(0)      # per ticket, averaged over seeds
    rng = np.random.default_rng(SEED)
    boot = {"accuracy": [], "routed_alone_precision": [], "routed_alone": []}
    for _ in range(BOOT):
        i = rng.integers(0, n, n)
        r, a = right[:, i], auto[:, i]
        boot["accuracy"].append(r.mean())
        boot["routed_alone"].append(a.mean())
        boot["routed_alone_precision"].append(r[a].mean() if a.any() else np.nan)
    out = {k: {"mean": round(float(np.nanmean(v)), 4), "spread": [round(float(np.nanmin(v)), 4), round(float(np.nanmax(v)), 4)]}
           for k, v in per_seed.items()}
    for k, v in boot.items():
        out[k]["ci95"] = [round(float(np.nanpercentile(v, 2.5)), 4), round(float(np.nanpercentile(v, 97.5)), 4)]
    out["tickets"] = n
    out["wrong_team_with_people_at_11.5pct"] = round(float(model_wrong.mean()), 4)
    if rules is not None:
        # keyword rules routing alone only their clearest matches, as many as the model routes alone (mean over seeds)
        k_auto = round(float(auto.mean()) * n)
        order = np.argsort(-rules["margin"], kind="stable")
        ra = np.zeros(n, bool)
        ra[order[:k_auto]] = True
        ra &= rules["fires"]
        rules_wrong = (ra & ~rules["right"]) + (~ra) * HUMAN
        diff = rules_wrong - model_wrong
        bd = [diff[rng.integers(0, n, n)].mean() for _ in range(BOOT)]
        out["vs_keyword_rules_same_coverage_pts"] = {"mean": round(float(diff.mean()) * 100, 2),
                                                     "ci95": [round(float(np.percentile(bd, 2.5)) * 100, 2), round(float(np.percentile(bd, 97.5)) * 100, 2)]}
    return out


def keyword_rules(train_t, train_y, test_t, test_y) -> dict:
    kr = KeywordRules(**{k: CONFIG["keyword_rules"][k] for k in ("min_df", "min_precision", "max_words")}).fit(train_t, train_y)
    sc = [kr.predict_scored(t) for t in test_t]
    return {"fires": np.array([p is not None for p, _ in sc]), "margin": np.array([m for _, m in sc]),
            "right": np.array([p == y for (p, _), y in zip(sc, test_y)])}


# ============================================================================ stages
def save(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, indent=2, default=float))


def log_to(name: str):
    OUT.mkdir(parents=True, exist_ok=True)
    f = (OUT / name).open("a")

    def log(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        f.write(line + "\n")
        f.flush()
    return log


def task_data(S: dict, task: str) -> tuple:
    """(fit texts, fit labels, val texts, val labels, classes, test sets) for one training task."""
    k_cls, z_cls = sorted(set(S["k_lab"])), sorted(set(S["z_train"][1]))
    if task == "kaggle":
        zk_t = [S["z_clean"][i] for i, v in enumerate(S["z_all_lab"]) if v in S["zk"]]
        return (take(S["k_text"], S["k_fit"]), take(S["k_lab"], S["k_fit"]), take(S["k_text"], S["k_val"]),
                take(S["k_lab"], S["k_val"]), k_cls, {"k": take(S["k_text"], S["k_test"]), "zk": zk_t})
    if task == "zenodo":
        zt, zl = S["z_train"]
        return take(zt, S["z_fit"]), take(zl, S["z_fit"]), take(zt, S["z_val"]), take(zl, S["z_val"]), z_cls, {"z": S["z_test"][0]}
    if task == "zclean":
        kz_t = [S["k_text"][i] for i, v in enumerate(S["k_lab"]) if v in S["kz"]]
        return (take(S["z_clean"], S["zc_fit"]), take(S["z_all_lab"], S["zc_fit"]), take(S["z_clean"], S["zc_val"]),
                take(S["z_all_lab"], S["zc_val"]), z_cls, {"kz": kz_t})
    raise ValueError(task)


def stage_job(task: str, seed: str, lr: str, mode: str) -> None:
    """One fine-tuning run in its own process (its GPU memory is released when the process exits).
    mode 'search' reads validation only; 'final' also scores the test sets."""
    log = log_to(f"{'search' if mode == 'search' else 'final'}.log")
    S = splits()
    fit_t, fit_y, val_t, val_y, classes, tests = task_data(S, task)
    model, info = finetune(fit_t, fit_y, val_t, val_y, classes, int(seed), float(lr), log)
    dev = next(model.parameters()).device
    arrays = {"val_logits": logits_of(model, encode(val_t), dev), "val_y": np.array([classes.index(v) for v in val_y])}
    if mode == "final":
        for name, texts in tests.items():
            arrays[f"test_{name}"] = logits_of(model, encode(texts), dev)
    PREDS.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(PREDS / f"{mode}_{task}_s{seed}_lr{lr}.npz", **arrays)
    (PREDS / f"{mode}_{task}_s{seed}_lr{lr}.json").write_text(json.dumps(info))


def run_job(task: str, seed: int, lr: float, mode: str) -> tuple[dict, dict]:
    subprocess.run([sys.executable, str(Path(__file__).resolve()), "job", task, str(seed), str(lr), mode], check=True)
    base = PREDS / f"{mode}_{task}_s{seed}_lr{lr}"
    return dict(np.load(f"{base}.npz")), json.loads(Path(f"{base}.json").read_text())


def from_logits(arr: dict, tests: dict[str, list[str]], classes: list[str]) -> dict:
    """Temperature and 95% thresholds on validation logits; probabilities and the gate on each test set."""
    vy = arr["val_y"]
    T = temperature(arr["val_logits"], vy)
    vp = _softmax(arr["val_logits"] / T)
    thr = thresholds(vp, vy, classes)
    out = {"temperature": T, "val_ece": _ece(vp, vy)}
    for name, texts in tests.items():
        p = _softmax(arr[f"test_{name}"] / T)
        out[name] = (p, gate(p, texts, thr, classes))
    return out


def stage_reproduce() -> None:
    """Re-run the v1.3 evaluations unchanged and compare with the headline numbers."""
    log = log_to("reproduce.log")
    for mod in ("zerohop_ml.ml.real_eval", "zerohop_ml.ml.real_evidence"):
        log(f"running {mod}")
        subprocess.run([str(ROOT / "ml-service/.venv/bin/python"), "-m", mod], cwd=ROOT / "ml-service", check=True,
                       stdout=subprocess.DEVNULL)
    ev = json.loads((ROOT / "ml-service/results/real_eval.json").read_text())["holdout_80_20"]
    re_ = json.loads((ROOT / "ml-service/results/real_evidence.json").read_text())
    got = {
        "pilot_type_accuracy": re_["kaggle"]["pilot_type_tickets"]["model"]["accuracy"],
        "holdout_routed_alone": ev["auto_route_share"],
        "holdout_routed_alone_precision": ev["auto_route_precision"],
        "cross_company_accuracy": re_["out_of_domain"]["kaggle_to_zenodo"]["accuracy_all_labels"],
        "cross_company_routed_alone_precision": re_["out_of_domain"]["kaggle_to_zenodo"]["auto_route_precision"],
    }
    want = {"pilot_type_accuracy": 0.889, "holdout_routed_alone": 0.691, "holdout_routed_alone_precision": 0.963,
            "cross_company_accuracy": 0.751, "cross_company_routed_alone_precision": 0.841}
    floor = {k: math.floor(v * 1000 + 1e-9) / 1000 for k, v in got.items()}
    ok = all(floor[k] == want[k] for k in want)
    save("reproduce.json", {"expected_v1_3": want, "reproduced": got, "reproduced_floor_1dp": floor, "all_match": ok})
    log(f"reproduced: {floor} -> {'MATCH' if ok else 'MISMATCH'}")
    if not ok:
        sys.exit("baseline numbers do not reproduce; stop")


def stage_search() -> None:
    """Learning rate chosen on validation loss only (seed 0, up to 4 epochs with early stopping). No test data read."""
    log = log_to("search.log")
    res = {}
    for name in ("zenodo", "kaggle"):
        res[name] = {}
        for lr in LR_GRID:
            log(f"search {name} lr {lr}")
            _, info = run_job(name, 0, lr, "search")
            res[name][str(lr)] = info
        res[name]["chosen_lr"] = float(min(LR_GRID, key=lambda lr: res[name][str(lr)]["best_val_loss"]))
        log(f"{name}: chosen lr {res[name]['chosen_lr']}")
        save("search.json", res)


def stage_frozen() -> None:
    """Embed every text once with the frozen encoder (no labels used)."""
    log = log_to("frozen.log")
    S = splits()
    PREDS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    np.save(PREDS / "emb_kaggle.npy", embed(S["k_text"]))
    np.save(PREDS / "emb_zenodo_clean.npy", embed(S["z_clean"]))
    np.save(PREDS / "emb_zenodo_train.npy", embed(S["z_train"][0]))
    np.save(PREDS / "emb_zenodo_test.npy", embed(S["z_test"][0]))
    log(f"embeddings done in {(time.time() - t0) / 60:.1f} min")


def stage_final() -> None:
    rule = (Path(__file__).resolve().parent / "DECISION_RULE.md").read_text()
    commit = subprocess.run(["git", "log", "-1", "--format=%H %cI", "--", "experiments/deberta/DECISION_RULE.md"], cwd=ROOT,
                            capture_output=True, text=True, check=False).stdout.strip()
    if not commit:
        sys.exit("commit DECISION_RULE.md before the test run")
    log = log_to("final.log")
    log(f"decision rule committed at {commit}; test sets are read now, once")
    S = splits()
    lr_k = json.loads((OUT / "search.json").read_text())["kaggle"]["chosen_lr"]
    lr_z = json.loads((OUT / "search.json").read_text())["zenodo"]["chosen_lr"]
    classes_k = sorted(set(S["k_lab"]))
    classes_z = sorted(set(S["z_train"][1]))
    kf_t, kf_y = take(S["k_text"], S["k_fit"]), take(S["k_lab"], S["k_fit"])
    kv_t, kv_y = take(S["k_text"], S["k_val"]), take(S["k_lab"], S["k_val"])
    kt_t, kt_y = take(S["k_text"], S["k_test"]), take(S["k_lab"], S["k_test"])
    ky = np.array([classes_k.index(v) for v in kt_y])
    pilot = np.array([pilot_group(t) is not None for t in kt_t])
    strict = np.array([pilot_group(t, strict=True) is not None for t in kt_t])
    # cross-company test sets
    zk_idx = [i for i, v in enumerate(S["z_all_lab"]) if v in S["zk"]]
    zk_t = [S["z_clean"][i] for i in zk_idx]
    zk_y = np.array([classes_k.index(S["zk"][S["z_all_lab"][i]]) for i in zk_idx])
    zk_cols = sorted(classes_k.index(v) for v in S["zk"].values())
    kz_idx = [i for i, v in enumerate(S["k_lab"]) if v in S["kz"]]
    kz_t = [S["k_text"][i] for i in kz_idx]
    kz_y = np.array([classes_z.index(S["kz"][S["k_lab"][i]]) for i in kz_idx])
    kz_cols = sorted(classes_z.index(v) for v in S["kz"].values())
    zc_fit_t, zc_fit_y = take(S["z_clean"], S["zc_fit"]), take(S["z_all_lab"], S["zc_fit"])
    zc_val_t, zc_val_y = take(S["z_clean"], S["zc_val"]), take(S["z_all_lab"], S["zc_val"])
    zf_t, zf_y = take(S["z_train"][0], S["z_fit"]), take(S["z_train"][1], S["z_fit"])
    zv_t, zv_y = take(S["z_train"][0], S["z_val"]), take(S["z_train"][1], S["z_val"])
    zt_t, zt_y = S["z_test"]
    zy = np.array([classes_z.index(v) for v in zt_y])

    rules_k = keyword_rules(kf_t + kv_t, kf_y + kv_y, kt_t, kt_y)
    rules_z = keyword_rules(zf_t + zv_t, zf_y + zv_y, zt_t, zt_y)

    def sub(r: dict, m: np.ndarray) -> dict:
        return {k: v[m] for k, v in r.items()}

    res: dict = {"decision_rule": {"committed": commit, "text": rule}, "protocol": {"model": MODEL, "max_len": MAX_LEN, "batch": BATCH, "max_epochs": MAX_EPOCHS, "early_stopping": "val loss, patience 1",
                              "lr_kaggle": lr_k, "lr_zenodo": lr_z, "seeds": list(FINAL_SEEDS), "split_seed": SEED,
                              "kaggle": {"fit": len(kf_t), "validation": len(kv_t), "test": len(kt_t), "test_pilot_type": int(pilot.sum()),
                                         "test_pilot_type_strict": int(strict.sum())},
                              "zenodo": {"fit": len(zf_t), "validation": len(zv_t), "test": len(zt_t)},
                              "cross_company": {"kaggle_to_zenodo": len(zk_t), "zenodo_to_kaggle": len(kz_t)}}}

    # ---- current model, same fit / validation data
    t0 = time.time()
    bk = baseline(kf_t, kf_y, kv_t, kv_y)
    base_fit_min = (time.time() - t0) / 60
    b_k = baseline_score(bk, kt_t)
    b_zk = baseline_score(bk, zk_t)
    bz = baseline(zf_t, zf_y, zv_t, zv_y)
    b_z = baseline_score(bz, zt_t)
    bzc = baseline(zc_fit_t, zc_fit_y, zc_val_t, zc_val_y)
    b_kz = baseline_score(bzc, kz_t)
    log(f"baseline done ({base_fit_min:.1f} min for Kaggle)")

    def block(runs_k, runs_zk, runs_z, runs_kz) -> dict:
        return {
            "kaggle_8_topics": evaluate(runs_k, ky, rules_k),
            "kaggle_pilot_type": evaluate([(p[pilot], a[pilot]) for p, a in runs_k], ky[pilot], sub(rules_k, pilot)),
            "kaggle_pilot_type_strict": evaluate([(p[strict], a[strict]) for p, a in runs_k], ky[strict], sub(rules_k, strict)),
            "zenodo_in_domain": evaluate(runs_z, zy, rules_z),
            "cross_company_kaggle_to_zenodo": evaluate(runs_zk, zk_y, mapped=zk_cols),
            "cross_company_zenodo_to_kaggle": evaluate(runs_kz, kz_y, mapped=kz_cols),
        }

    res["current_model"] = block([b_k], [b_zk], [b_z], [b_kz])
    res["current_model"]["train_minutes_kaggle"] = round(base_fit_min, 2)
    save("final.json", res)

    # ---- frozen embeddings + LR
    ek = np.load(PREDS / "emb_kaggle.npy")
    ezc = np.load(PREDS / "emb_zenodo_clean.npy")
    ezt, eztt = np.load(PREDS / "emb_zenodo_train.npy"), np.load(PREDS / "emb_zenodo_test.npy")
    fk = frozen_fit(ek[S["k_fit"]], kf_y, ek[S["k_val"]], kv_y, classes_k)
    f_k = frozen_score(fk, ek[S["k_test"]], kt_t, classes_k)
    f_zk = frozen_score(fk, ezc[zk_idx], zk_t, classes_k)
    fz = frozen_fit(ezt[S["z_fit"]], zf_y, ezt[S["z_val"]], zv_y, classes_z)
    f_z = frozen_score(fz, eztt, zt_t, classes_z)
    fzc = frozen_fit(ezc[S["zc_fit"]], zc_fit_y, ezc[S["zc_val"]], zc_val_y, classes_z)
    f_kz = frozen_score(fzc, ek[kz_idx], kz_t, classes_z)
    res["frozen_embeddings_lr"] = block([f_k], [f_zk], [f_z], [f_kz])
    res["frozen_embeddings_lr"]["C"] = {"kaggle": fk["C"], "zenodo": fz["C"], "zenodo_clean": fzc["C"]}
    save("final.json", res)
    log("frozen done")

    # ---- fine-tuned DeBERTa, 3 seeds, one process per training run
    runs = {"k": [], "zk": [], "z": [], "kz": []}
    info = []
    for seed in FINAL_SEEDS:
        ak, ik = run_job("kaggle", seed, lr_k, "final")
        ck = from_logits(ak, {"k": kt_t, "zk": zk_t}, classes_k)
        runs["k"].append(ck["k"])
        runs["zk"].append(ck["zk"])
        az, iz = run_job("zenodo", seed, lr_z, "final")
        runs["z"].append(from_logits(az, {"z": zt_t}, classes_z)["z"])
        azc, izc = run_job("zclean", seed, lr_z, "final")
        runs["kz"].append(from_logits(azc, {"kz": kz_t}, classes_z)["kz"])
        info.append({"seed": seed, "kaggle": {**ik, "temperature": ck["temperature"], "val_ece": ck["val_ece"]},
                     "zenodo": iz, "zenodo_clean": izc})
        log(f"seed {seed} done")
    res["deberta_v3_small_finetuned"] = block(runs["k"], runs["zk"], runs["z"], runs["kz"])
    res["deberta_v3_small_finetuned"]["training"] = info

    # ---- cascade: current model first; DeBERTa only where the current model does not route alone
    def cascade(b, d_runs):
        out = []
        for p_d, a_d in d_runs:
            p_b, a_b = b
            p = np.where(a_b[:, None], p_b, p_d)
            out.append((p, a_b | a_d))
        return out
    res["cascade_current_then_deberta"] = block(cascade(b_k, runs["k"]), cascade(b_zk, runs["zk"]), cascade(b_z, runs["z"]),
                                                cascade(b_kz, runs["kz"]))
    res["cascade_current_then_deberta"]["share_reaching_stage_2"] = {
        "kaggle": round(float((~b_k[1]).mean()), 4), "kaggle_to_zenodo": round(float((~b_zk[1]).mean()), 4)}
    save("final.json", res)
    log("final done")


def stage_latency() -> None:
    torch, _, AMSC, *_ = torch_mods()
    S = splits()
    texts = take(S["k_text"], S["k_val"][:300])
    m = AMSC.from_pretrained(MODEL, num_labels=8).eval()
    tok = tokenizer()
    res = {"parameters": int(sum(p.numel() for p in m.parameters())),
           "size_mb_fp32": round(sum(p.numel() for p in m.parameters()) * 4 / 1e6, 1)}
    for dev in ("cpu", "mps"):
        if dev == "mps" and not torch.backends.mps.is_available():
            continue
        mm = m.to(dev)
        ts = []
        with torch.no_grad():
            for i, t in enumerate(texts):
                b = tok(t, truncation=True, max_length=MAX_LEN, return_tensors="pt").to(dev)
                s = time.time()
                mm(**b)
                if dev == "mps":
                    torch.mps.synchronize()
                if i >= 20:
                    ts.append((time.time() - s) * 1000)
        res[f"{dev}_batch1_ms"] = {"median": round(float(np.median(ts)), 1), "p95": round(float(np.percentile(ts, 95)), 1)}
    bk = IntentClassifier().fit(take(S["k_text"], S["k_fit"][:5000]), take(S["k_lab"], S["k_fit"][:5000]),
                                take(S["k_text"], S["k_val"][:1500]), take(S["k_lab"], S["k_val"][:1500]))
    ts = []
    for t in texts:
        s = time.time()
        bk._proba_from_X(bk.features.transform([t]))
        ts.append((time.time() - s) * 1000)
    res["current_model_cpu_batch1_ms"] = {"median": round(float(np.median(ts)), 2), "p95": round(float(np.percentile(ts, 95)), 2)}
    res["threads"] = torch.get_num_threads()
    save("latency.json", res)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "job":
        stage_job(*sys.argv[2:6])
        sys.exit(0)
    {"reproduce": stage_reproduce, "search": stage_search, "frozen": stage_frozen, "final": stage_final,
     "latency": stage_latency}[sys.argv[1]]()

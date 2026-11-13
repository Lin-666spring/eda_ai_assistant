# -*- coding: utf-8 -*-
"""Baseline 3: TF-IDF (char 1-3gram) + LinearSVC.

Char n-grams are the colloquialism/typo-robust representative of the same
lightweight family (no segmentation needed, robust to rewording).
Protocol: train on nlu_train_train.json (1391); C selected on val (156);
single final run on the 112-sentence OOD eval set. random_state=42.
Confidence = softmax over LinearSVC decision values (not calibrated).
Read-only w.r.t. src/ and data/.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (BASE_DIR, INTENT_ORDER, Timer, eval_all, load_split,
                    save_result)

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

RANDOM_STATE = 42


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def main() -> int:
    timer = Timer()
    train = load_split("nlu_train_train.json")
    val = load_split("nlu_train_val.json")
    ev = load_split("nlu_eval.json")
    print(f"[data] train={len(train)} val={len(val)} eval={len(ev)}")

    Xtr = [d["text"] for d in train]
    Xva = [d["text"] for d in val]
    Xev = [d["text"] for d in ev]
    ytr = [d["intent"] for d in train]
    yva = [d["intent"] for d in val]
    yev = [d["intent"] for d in ev]

    results_grid = []
    for C in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
        vec = TfidfVectorizer(analyzer="char", ngram_range=(1, 3),
                              sublinear_tf=True, lowercase=True)
        Xtrv = vec.fit_transform(Xtr)
        clf = LinearSVC(C=C, random_state=RANDOM_STATE, dual="auto",
                        max_iter=5000)
        clf.fit(Xtrv, ytr)
        va_acc = float(clf.score(vec.transform(Xva), yva))
        tr_acc = float(clf.score(Xtrv, ytr))
        results_grid.append({"C": C, "val_acc": round(va_acc, 4),
                             "train_acc": round(tr_acc, 4)})
        print(f"[grid] C={C} train_acc={tr_acc:.4f} val_acc={va_acc:.4f}")

    best = max(results_grid, key=lambda r: (r["val_acc"], -r["C"]))
    print(f"[select] best C={best['C']} (val_acc={best['val_acc']})")

    t_fit0 = time.perf_counter()
    vec = TfidfVectorizer(analyzer="char", ngram_range=(1, 3),
                          sublinear_tf=True, lowercase=True)
    Xtrv = vec.fit_transform(Xtr)
    clf = LinearSVC(C=best["C"], random_state=RANDOM_STATE, dual="auto",
                    max_iter=5000)
    clf.fit(Xtrv, ytr)
    fit_s = time.perf_counter() - t_fit0
    n_feat = len(vec.vocabulary_)
    nnz_w = int(np.count_nonzero(clf.coef_))
    print(f"[model] features={n_feat} nnz_weights={nnz_w} fit_s={fit_s:.2f}")

    preds = clf.predict(vec.transform(Xva)).tolist()
    va_acc = float(np.mean(np.array(preds) == np.array(yva)))
    print(f"[final] val acc = {va_acc:.4f}")

    Xevv = vec.transform(Xev)
    t0 = time.perf_counter()
    dec = clf.decision_function(Xevv)
    dt_dec = (time.perf_counter() - t0) / len(Xev)
    t1 = time.perf_counter()
    preds = clf.predict(Xevv).tolist()
    dt_pred = (time.perf_counter() - t1) / len(Xev)
    confs = softmax(dec).max(axis=1).tolist()
    metrics = eval_all(Xev, yev, preds, confs)
    print(f"[final] eval acc={metrics['accuracy']} macro_f1={metrics['macro_f1']} "
          f"errors={len(metrics['errors'])} "
          f"latency_ms(dec/pred)={dt_dec*1000:.2f}/{dt_pred*1000:.2f}")
    for cls in INTENT_ORDER:
        pc = metrics["per_class"][cls]
        print(f"  {cls:18s} P={pc['precision']:.3f} R={pc['recall']:.3f} "
              f"F1={pc['f1']:.3f} n={pc['support']}")
    for e in metrics["errors"]:
        print(f"    [eval-miss] {e['text']}  true={e['expected']} "
              f"pred={e['predicted']} margin_softmax={e['score']}")

    payload = {
        "baseline": "tfidf_char13_linearsvc",
        "random_state": RANDOM_STATE,
        "config": {"vectorizer": "TfidfVectorizer char 1-3gram, sublinear_tf, lowercase",
                   "clf": "LinearSVC(dual=auto, max_iter=5000)",
                   "C_grid": [r["C"] for r in results_grid],
                   "selection": "val accuracy", "seed": RANDOM_STATE,
                   "confidence": "softmax(decision_function), not calibrated"},
        "grid": results_grid,
        "best_C": best["C"],
        "n_features": n_feat,
        "nnz_weights": nnz_w,
        "val_accuracy": round(va_acc, 4),
        "eval": metrics,
        "fit_seconds": round(fit_s, 3),
        "latency_ms_per_sentence": round(dt_pred * 1000, 4),
        "elapsed_s": timer.seconds(),
    }
    out = save_result("tfidf_char13_linearsvc", payload)
    print(f"[done] wrote {out} ({timer.seconds()}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""Baseline 2: TF-IDF (word 1-2gram, jieba) + LogisticRegression.

Protocol: train on nlu_train_train.json (1391); C selected on val (156) by
accuracy — same role val plays for TextCNN/BERT best-epoch selection; single
final run on the 112-sentence OOD eval set. random_state=42.
Read-only w.r.t. src/ and data/.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (BASE_DIR, INTENT_ORDER, Timer, eval_all, load_split,
                    save_result)

import jieba
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

RANDOM_STATE = 42

_jieba_ready = False


def jieba_tok(text: str) -> list[str]:
    global _jieba_ready
    if not _jieba_ready:
        jieba.setLogLevel(60)
        _jieba_ready = True
    return [t.strip() for t in jieba.lcut(text) if t.strip()]


def main() -> int:
    timer = Timer()
    train = load_split("nlu_train_train.json")
    val = load_split("nlu_train_val.json")
    ev = load_split("nlu_eval.json")
    print(f"[data] train={len(train)} val={len(val)} eval={len(ev)}")

    Xtr = [" ".join(jieba_tok(d["text"])) for d in train]
    Xva = [" ".join(jieba_tok(d["text"])) for d in val]
    Xev_raw = [d["text"] for d in ev]
    Xev = [" ".join(jieba_tok(t)) for t in Xev_raw]
    ytr = [d["intent"] for d in train]
    yva = [d["intent"] for d in val]
    yev = [d["intent"] for d in ev]

    # C grid selected on val
    results_grid = []
    for C in (0.5, 1.0, 2.0, 4.0, 8.0, 16.0):
        vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None,
                              ngram_range=(1, 2), sublinear_tf=True)
        Xtrv = vec.fit_transform(Xtr)
        clf = LogisticRegression(C=C, max_iter=2000, random_state=RANDOM_STATE)
        clf.fit(Xtrv, ytr)
        va_acc = float(clf.score(vec.transform(Xva), yva))
        tr_acc = float(clf.score(Xtrv, ytr))
        results_grid.append({"C": C, "val_acc": round(va_acc, 4),
                             "train_acc": round(tr_acc, 4)})
        print(f"[grid] C={C} train_acc={tr_acc:.4f} val_acc={va_acc:.4f}")

    best = max(results_grid, key=lambda r: (r["val_acc"], -r["C"]))
    print(f"[select] best C={best['C']} (val_acc={best['val_acc']})")

    t_fit0 = time.perf_counter()
    vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None,
                          ngram_range=(1, 2), sublinear_tf=True)
    Xtrv = vec.fit_transform(Xtr)
    clf = LogisticRegression(C=best["C"], max_iter=2000,
                             random_state=RANDOM_STATE)
    clf.fit(Xtrv, ytr)
    fit_s = time.perf_counter() - t_fit0
    n_feat = len(vec.vocabulary_)
    nnz_w = int(np.count_nonzero(clf.coef_))
    print(f"[model] features={n_feat} nnz_weights={nnz_w} fit_s={fit_s:.2f}")

    preds = clf.predict(vec.transform(Xva)).tolist()
    va_acc = float(np.mean(np.array(preds) == np.array(yva)))
    print(f"[final] val acc = {va_acc:.4f}")

    t0 = time.perf_counter()
    proba = clf.predict_proba(vec.transform(Xev))
    dt_single = (time.perf_counter() - t0) / len(Xev)
    preds = clf.classes_[np.argmax(proba, axis=1)].tolist()
    confs = proba.max(axis=1).tolist()
    metrics = eval_all(Xev_raw, yev, preds, confs)
    print(f"[final] eval acc={metrics['accuracy']} macro_f1={metrics['macro_f1']} "
          f"errors={len(metrics['errors'])} latency_ms={dt_single*1000:.2f}")
    for cls in INTENT_ORDER:
        pc = metrics["per_class"][cls]
        print(f"  {cls:18s} P={pc['precision']:.3f} R={pc['recall']:.3f} "
              f"F1={pc['f1']:.3f} n={pc['support']}")
    for e in metrics["errors"]:
        print(f"    [eval-miss] {e['text']}  true={e['expected']} "
              f"pred={e['predicted']} prob={e['score']}")

    payload = {
        "baseline": "tfidf_word12_logreg",
        "random_state": RANDOM_STATE,
        "config": {"vectorizer": "TfidfVectorizer word 1-2gram (jieba tokens), sublinear_tf",
                   "clf": "LogisticRegression(max_iter=2000, multinomial)",
                   "C_grid": [r["C"] for r in results_grid],
                   "selection": "val accuracy", "seed": RANDOM_STATE},
        "grid": results_grid,
        "best_C": best["C"],
        "n_features": n_feat,
        "nnz_weights": nnz_w,
        "val_accuracy": round(va_acc, 4),
        "eval": metrics,
        "fit_seconds": round(fit_s, 3),
        "latency_ms_per_sentence": round(dt_single * 1000, 4),
        "elapsed_s": timer.seconds(),
    }
    out = save_result("tfidf_word12_logreg", payload)
    print(f"[done] wrote {out} ({timer.seconds()}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

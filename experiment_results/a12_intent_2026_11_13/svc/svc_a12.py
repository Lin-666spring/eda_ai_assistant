# -*- coding: utf-8 -*-
"""a12 批 TextCNN 去留判定：char-TF-IDF(1-3gram)+LinearSVC 同数据重训对照。

只读复用 a11 baselines/baseline_tfidf_svc.py 的方法与超参（C 网格 0.25-8.0、
char 1-3gram sublinear_tf、random_state=42、val 选 C、confidence=softmax(dec)），
在 a12 重生成的新训练数据（nlu_train_train/val.json）上重训，并在
- 固定评估集 data/nlu_eval.json（112 句，与本轮 TextCNN 同口径）
- a11 stress 四组（126 句，与本轮 TextCNN 同口径）
上评测。产物落 a12/svc/svc_results.json。src/ 与 data/ 零写入。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJ = Path(".").resolve()
A11_BASE = PROJ / "experiment_results" / "a11_intent_2026_11_13" / "baselines"
A11_STRESS = PROJ / "experiment_results" / "a11_intent_2026_11_13" / "stress"
A12 = PROJ / "experiment_results" / "a12_intent_2026_11_13"
sys.path.insert(0, str(A11_BASE))
from common import INTENT_ORDER, eval_all  # a11 baselines 公共实现，只读复用

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

RANDOM_STATE = 42


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    t0 = time.perf_counter()
    train = load(PROJ / "data" / "nlu_train_train.json")
    val = load(PROJ / "data" / "nlu_train_val.json")
    print(f"[data] train={len(train)} val={len(val)}")
    Xtr = [d["text"] for d in train]
    Xva = [d["text"] for d in val]
    ytr = [d["intent"] for d in train]
    yva = [d["intent"] for d in val]

    results_grid = []
    for C in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
        vec = TfidfVectorizer(analyzer="char", ngram_range=(1, 3),
                              sublinear_tf=True, lowercase=True)
        Xtrv = vec.fit_transform(Xtr)
        clf = LinearSVC(C=C, random_state=RANDOM_STATE, dual="auto", max_iter=5000)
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
    clf = LinearSVC(C=best["C"], random_state=RANDOM_STATE, dual="auto", max_iter=5000)
    clf.fit(Xtrv, ytr)
    fit_s = time.perf_counter() - t_fit0
    print(f"[model] features={len(vec.vocabulary_)} fit_s={fit_s:.2f}")

    eval_sets = {"reference_eval112": load(PROJ / "data" / "nlu_eval.json")}
    for g in ("group1_compound", "group2_colloquial", "group3_unseen",
              "group4_boundary"):
        eval_sets[g] = load(A11_STRESS / f"{g}.json")

    out = {"baseline": "tfidf_char13_linearsvc_a12",
           "random_state": RANDOM_STATE,
           "config": {"vectorizer": "TfidfVectorizer char 1-3gram, sublinear_tf, lowercase",
                      "clf": "LinearSVC(dual=auto, max_iter=5000)",
                      "C_grid": [r["C"] for r in results_grid],
                      "selection": "val accuracy", "seed": RANDOM_STATE,
                      "confidence": "softmax(decision_function), not calibrated"},
           "grid": results_grid, "best_C": best["C"],
           "n_features": len(vec.vocabulary_),
           "val_accuracy": best["val_acc"],
           "train_size": len(train), "val_size": len(val),
           "sets": {}, "fit_seconds": round(fit_s, 3),
           "elapsed_s": round(time.perf_counter() - t0, 3)}

    for name, rows in eval_sets.items():
        X = [d["text"] for d in rows]
        y = [d["intent"] for d in rows]
        Xv = vec.transform(X)
        t1 = time.perf_counter()
        preds = clf.predict(Xv).tolist()
        dt = (time.perf_counter() - t1) / len(X)
        confs = softmax(clf.decision_function(Xv)).max(axis=1).tolist()
        metrics = eval_all(X, y, preds, confs)
        metrics["latency_ms_per_sentence"] = round(dt * 1000, 4)
        out["sets"][name] = metrics
        print(f"[eval:{name}] n={len(X)} acc={metrics['accuracy']} "
              f"macro_f1={metrics['macro_f1']} errors={len(metrics['errors'])} "
              f"latency={dt*1000:.3f}ms")
        for cls in INTENT_ORDER:
            pc = metrics["per_class"].get(cls)
            if pc and pc["support"]:
                print(f"  {cls:18s} P={pc['precision']:.3f} R={pc['recall']:.3f} "
                      f"F1={pc['f1']:.3f} n={pc['support']}")
        for e in metrics["errors"]:
            print(f"    [miss] {e['text']}  true={e['expected']} pred={e['predicted']}")

    out_path = A12 / "svc" / "svc_results.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] wrote {out_path} ({time.perf_counter() - t0:.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

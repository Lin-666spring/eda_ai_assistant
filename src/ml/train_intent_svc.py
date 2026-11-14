# -*- coding: utf-8 -*-
"""NLU 意图分类 char-SVC 训练管线 —— char n-gram TF-IDF + LinearSVC 正式固化

a13 批（2026-11-14）：a12 判定 TextCNN 淘汰（char-SVC 五集对比 0 胜 1 平 4 负，
eval112 0.9196 vs 0.8929，延迟差约 2 个数量级，且 TextCNN 依赖 torch 触碰
「torch 不进 exe」红线）后，把 a12 svc/svc_a12.py 的实验管道固化为可重复的
正式训练脚本。管道口径与 a12 逐字一致：

    TfidfVectorizer(analyzer="char", ngram_range=(1, 3), sublinear_tf=True,
                    lowercase=True)
    + LinearSVC(C=网格选择, random_state=42, dual="auto", max_iter=5000)
    C 网格 (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)，按 val accuracy 选择（并列取小 C）

产物 data/models/intent_svc/：
    vectorizer.joblib   char TF-IDF 向量化器（joblib）
    model.joblib        LinearSVC（joblib）
    meta.json           选中的 C、管道参数、类列表、库版本、各集指标摘要

加载路径不依赖 torch：SvcIntentPredictor 仅依赖 joblib + sklearn + numpy
（与 IntentPredictor/BertIntentPredictor 的 classify 契约对齐，可直接被
NLUEngine 互换——工程侧接线由 B 路批次完成）。

用法:
    PYTHONPATH=. python src/ml/train_intent_svc.py
前置:
    python src/ml/generate_nlu_data.py --count 140 --val-split 0.2 --seed 42
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MODEL_DIR = PROJECT_ROOT / "data" / "models" / "intent_svc"
TRAIN_DATA = PROJECT_ROOT / "data" / "nlu_train_train.json"
VAL_DATA = PROJECT_ROOT / "data" / "nlu_train_val.json"
EVAL_SET = PROJECT_ROOT / "data" / "nlu_eval.json"
STRESS_DIR = PROJECT_ROOT / "experiment_results" / "a11_intent_2026_11_13" / "stress"

RANDOM_STATE = 42
C_GRID = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
STRESS_GROUPS = ("group1_compound", "group2_colloquial",
                 "group3_unseen", "group4_boundary")

VECTORIZER_PARAMS = {
    "analyzer": "char",
    "ngram_range": (1, 3),
    "sublinear_tf": True,
    "lowercase": True,
}
CLF_PARAMS = {
    "random_state": RANDOM_STATE,
    "dual": "auto",
    "max_iter": 5000,
}


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def load_json(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate_set(vec, clf, name: str, rows: list[dict]) -> dict:
    """单集评估：acc / macro_f1 / 错误清单 / conf>=0.9 高置信错 / 单句延迟。"""
    from sklearn.metrics import f1_score

    X = [r["text"] for r in rows]
    y = [r["intent"] for r in rows]
    Xv = vec.transform(X)
    t0 = time.perf_counter()
    preds = clf.predict(Xv).tolist()
    latency_ms = (time.perf_counter() - t0) / len(X) * 1000
    confs = softmax(clf.decision_function(Xv)).max(axis=1).tolist()

    errors = [
        {"text": t, "expected": yt, "predicted": yp, "conf": round(c, 4)}
        for t, yt, yp, c in zip(X, y, preds, confs) if yt != yp
    ]
    high_conf_errors = [e for e in errors if e["conf"] >= 0.9]
    return {
        "n": len(X),
        "accuracy": round(float(np.mean(np.array(preds) == np.array(y))), 4),
        "macro_f1": round(float(f1_score(y, preds, average="macro",
                                         zero_division=0)), 4),
        "n_errors": len(errors),
        "n_high_conf_errors_ge0.9": len(high_conf_errors),
        "high_conf_errors": high_conf_errors,
        "errors": errors,
        "latency_ms_per_sentence": round(latency_ms, 4),
    }


def train(vec_params=VECTORIZER_PARAMS, clf_params=CLF_PARAMS,
          c_grid=C_GRID, model_dir: Path = MODEL_DIR) -> dict:
    """网格选 C → 全量重训 → 评估固定集 → 产物落盘，返回 meta dict。"""
    t0 = time.perf_counter()
    train = load_json(TRAIN_DATA)
    val = load_json(VAL_DATA)
    Xtr = [d["text"] for d in train]
    Xva = [d["text"] for d in val]
    ytr = [d["intent"] for d in train]
    yva = [d["intent"] for d in val]
    print(f"[data] train={len(train)} val={len(val)}")

    # ── C 网格（val accuracy 选择，并列取小 C，与 a12 svc_a12.py 一致）──
    grid = []
    for C in c_grid:
        vec = TfidfVectorizer(**vec_params)
        Xtrv = vec.fit_transform(Xtr)
        clf = LinearSVC(C=C, **clf_params)
        clf.fit(Xtrv, ytr)
        va_acc = float(clf.score(vec.transform(Xva), yva))
        tr_acc = float(clf.score(Xtrv, ytr))
        grid.append({"C": C, "val_acc": round(va_acc, 4),
                     "train_acc": round(tr_acc, 4)})
        print(f"[grid] C={C} train_acc={tr_acc:.4f} val_acc={va_acc:.4f}")

    best = max(grid, key=lambda g: (g["val_acc"], -g["C"]))
    print(f"[select] best C={best['C']} (val_acc={best['val_acc']})")

    # ── 终模型（与选参同配置重训）──
    t_fit = time.perf_counter()
    vec = TfidfVectorizer(**vec_params)
    Xtrv = vec.fit_transform(Xtr)
    clf = LinearSVC(C=best["C"], **clf_params)
    clf.fit(Xtrv, ytr)
    fit_s = time.perf_counter() - t_fit
    n_features = len(vec.vocabulary_)
    print(f"[model] features={n_features} fit_s={fit_s:.2f}")

    # ── 固定评估集（eval112 + a11 stress 四组原句）──
    sets_rows = {"reference_eval112": load_json(EVAL_SET)}
    for g in STRESS_GROUPS:
        sets_rows[g] = load_json(STRESS_DIR / f"{g}.json")
    sets = {name: evaluate_set(vec, clf, name, rows)
            for name, rows in sets_rows.items()}
    for name, m in sets.items():
        print(f"[eval:{name}] n={m['n']} acc={m['accuracy']} "
              f"macro_f1={m['macro_f1']} errors={m['n_errors']} "
              f"high_conf(>=0.9)={m['n_high_conf_errors_ge0.9']} "
              f"latency={m['latency_ms_per_sentence']}ms")

    # ── 落盘（joblib + meta.json）──
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(vec, model_dir / "vectorizer.joblib")
    joblib.dump(clf, model_dir / "model.joblib")
    meta = {
        "model": "intent_svc",
        "baseline": "tfidf_char13_linearsvc (a12 svc/svc_a12.py 固化)",
        "timestamp": datetime.now().isoformat(),
        "random_state": RANDOM_STATE,
        "pipeline": {
            "vectorizer": ("TfidfVectorizer char 1-3gram, sublinear_tf, "
                           "lowercase"),
            "vectorizer_params": {k: list(v) if isinstance(v, tuple) else v
                                  for k, v in vec_params.items()},
            "clf": "LinearSVC(dual=auto, max_iter=5000)",
            "clf_params": dict(clf_params),
            "C_grid": list(c_grid),
            "selection": "val accuracy（并列取小 C）",
            "confidence": "softmax(decision_function), not calibrated",
        },
        "best_C": best["C"],
        "grid": grid,
        "val_accuracy": best["val_acc"],
        "n_features": n_features,
        "classes": [str(c) for c in clf.classes_],
        "train_size": len(train),
        "val_size": len(val),
        "fit_seconds": round(fit_s, 3),
        "elapsed_seconds": round(time.perf_counter() - t0, 3),
        "versions": {
            "sklearn": sklearn.__version__,
            "joblib": joblib.__version__,
            "numpy": np.__version__,
            "python": sys.version.split()[0],
        },
        "data": {
            "train": str(TRAIN_DATA.relative_to(PROJECT_ROOT)),
            "val": str(VAL_DATA.relative_to(PROJECT_ROOT)),
            "eval": str(EVAL_SET.relative_to(PROJECT_ROOT)),
            "stress_dir": str(STRESS_DIR.relative_to(PROJECT_ROOT)),
        },
        "sets": sets,
    }
    (model_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[done] artifacts → {model_dir} "
          f"(vectorizer.joblib / model.joblib / meta.json)")
    return meta


class SvcIntentPredictor:
    """char-SVC 意图分类推理封装（加载路径不依赖 torch）。

    依赖仅 joblib + sklearn + numpy；classify 契约与
    IntentPredictor / BertIntentPredictor 对齐：
        intent, confidence, debug = predictor.classify(text)
    """

    MODEL_TAG = "local_char_svc"

    def __init__(self, vectorizer, clf):
        self.vectorizer = vectorizer
        self.clf = clf
        self.labels = [str(c) for c in clf.classes_]

    @staticmethod
    def from_path(model_dir: str | Path) -> "SvcIntentPredictor":
        model_dir = Path(model_dir)
        vectorizer = joblib.load(model_dir / "vectorizer.joblib")
        clf = joblib.load(model_dir / "model.joblib")
        return SvcIntentPredictor(vectorizer, clf)

    def classify(self, text: str) -> tuple[str, float, dict]:
        if not text or not text.strip():
            return ("TEXT_CHAT", 0.0,
                    {"scores": {}, "top_two": [], "reason": "empty_input"})
        Xv = self.vectorizer.transform([text])
        pred = str(self.clf.predict(Xv)[0])
        dec = self.clf.decision_function(Xv)
        prob = softmax(np.atleast_2d(dec))[0]
        scores = {name: round(float(prob[i]), 4)
                  for i, name in enumerate(self.labels)}
        top_two = sorted(scores.items(), key=lambda x: -x[1])[:2]
        debug = {"scores": scores, "top_two": top_two,
                 "model": self.MODEL_TAG}
        return pred, top_two[0][1], debug


def main() -> int:
    meta = train()
    # 自验：从落盘产物冷加载并复测 3 句（证明加载路径不依赖 torch）
    predictor = SvcIntentPredictor.from_path(MODEL_DIR)
    for s in ("检查一下设计规则", "帮我放大一下原理图画布", "BOM里有多少个电阻"):
        pred, conf, debug = predictor.classify(s)
        print(f"[smoke] {s} -> {pred} conf={conf:.4f}")
    print(f"[smoke] classes={predictor.labels}")
    print(f"[meta] best_C={meta['best_C']} val_acc={meta['val_accuracy']} "
          f"sklearn={meta['versions']['sklearn']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

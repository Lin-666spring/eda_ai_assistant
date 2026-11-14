# -*- coding: utf-8 -*-
"""NLU 意图分类 char-SVC 运行时 —— a13-B 工程落地（TextCNN 退役）

2026-11-14 a13 批：意图降级链由「BERT ONNX 主 → TextCNN torch 兜底 →
embedding+关键词」改为「BERT ONNX 主 → char-SVC 后备 → embedding+关键词」
（a12 五集判定 TextCNN 淘汰 + a13 A 路 char-SVC 固化为正式产物
data/models/intent_svc/；TextCNN 产物 data/intent_model.pt 留档不删、
代码不再加载）。

本模块是 char-SVC 的运行时唯一入口，只依赖 numpy + joblib（sklearn 经
joblib 反序列化隐式需要），与 :mod:`src.ml.intent_bert` 同款运行时纪律：
torch 不进运行时（「torch 不进 exe」红线）。

**加载纪律（a13 A 路实测教训）**：经 ``import src.ml.svc_predictor`` 包路径
导入会先执行 src/ml/__init__.py，连带 ``from .intent_classifier import ...``
拉起 torch（TextCNN 训练侧模块顶层 import torch）——torch-less 运行时
（exe）里这会把 BERT/SVC 一起拖死。因此 NLUEngine 按**文件路径** importlib
载入本模块（见 nlu_engine._load_ml_module_by_path），回归测试
tests/test_nlu_fallback_chain.py 以纯净子进程断言 sys.modules 无 torch。

置信口径：decision_function 非概率。classify 返回的 confidence 是
softmax(decision) 原始值（未校准、整体偏低，仅作 debug 参照）；nlu_engine
侧按 ``margin_top = dec_top1 - dec_top2`` 做 margin 归一
（sigmoid(margin/tau)，尺度常数与依据见 nlu_engine._svc_margin_conf），
门控行为的离线量化见 experiment_results/a13_intent_2026_11_14/engineering/。

对外契约与 BertIntentPredictor / IntentPredictor 对齐，NLUEngine 可互换：
    predictor = SvcIntentPredictor.from_path("data/models/intent_svc")
    intent, confidence, debug = predictor.classify("检查电源走线")
    # → ("RULE_CHECK", 0.2x, {"scores": {...}, "top_two": [...],
    #    "model": "local_char_svc", "margin_top": 1.9, ...})
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

MODEL_TAG = "local_char_svc"


def _softmax(z: np.ndarray) -> np.ndarray:
    """数值稳定 softmax（与 train_intent_svc.py 同式）。"""
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


class SvcIntentPredictor:
    """char-SVC 意图分类推理封装（加载路径不依赖 torch）。

    依赖仅 joblib + sklearn（反序列化隐式）+ numpy；classify 契约与
    BertIntentPredictor / IntentPredictor 对齐，debug 额外携带
    ``margin_top``（decision_function top1-top2 差）供 nlu_engine 做
    margin 归一置信。
    """

    MODEL_TAG = MODEL_TAG

    def __init__(self, vectorizer, clf):
        self.vectorizer = vectorizer
        self.clf = clf
        self.labels = [str(c) for c in clf.classes_]

    @staticmethod
    def from_path(model_dir: str | Path) -> "SvcIntentPredictor | None":
        """从产物目录加载；产物缺失/依赖缺失/异常返回 None（引擎降级，勿抛出）。

        目录布局：vectorizer.joblib + model.joblib（meta.json 仅训练侧元信息，
        运行时不读）。
        """
        model_dir = Path(model_dir)
        vec_path = model_dir / "vectorizer.joblib"
        clf_path = model_dir / "model.joblib"
        if not (vec_path.exists() and clf_path.exists()):
            return None
        try:
            import joblib

            vectorizer = joblib.load(vec_path)
            clf = joblib.load(clf_path)
            predictor = SvcIntentPredictor(vectorizer, clf)
            logger.info(
                "SvcIntentPredictor loaded: %d classes, %d features",
                len(predictor.labels),
                len(getattr(vectorizer, "vocabulary_", {})),
            )
            return predictor
        except Exception as e:
            logger.warning("SvcIntentPredictor load failed (%s): %s",
                           model_dir, e)
            return None

    def classify(self, text: str) -> tuple[str, float, dict]:
        """分类一句文本 → (intent, conf_softmax_raw, debug)。

        confidence 为 softmax(decision_function) 最大值（未校准原始口径，
        整体偏低仅作参照）；margin 归一置信由 nlu_engine 按 debug["margin_top"]
        计算。debug["dec_top_two"] 为 decision_function top2（margin 明细）。
        """
        if not text or not text.strip():
            return ("TEXT_CHAT", 0.0,
                    {"scores": {}, "top_two": [], "reason": "empty_input",
                     "model": self.MODEL_TAG})
        Xv = self.vectorizer.transform([text])
        pred = str(self.clf.predict(Xv)[0])
        dec = np.atleast_2d(self.clf.decision_function(Xv))[0]
        prob = _softmax(np.atleast_2d(dec))[0]
        scores = {name: round(float(prob[i]), 4)
                  for i, name in enumerate(self.labels)}
        top_two = sorted(scores.items(), key=lambda x: -x[1])[:2]
        order = np.argsort(-dec)
        top_two_dec = [(self.labels[i], float(dec[i])) for i in order[:2]]
        debug = {
            "scores": scores,
            "top_two": top_two,
            "margin_top": round(top_two_dec[0][1] - top_two_dec[1][1], 6),
            "dec_top_two": [(n, round(v, 6)) for n, v in top_two_dec],
            "model": self.MODEL_TAG,
        }
        return pred, top_two[0][1], debug

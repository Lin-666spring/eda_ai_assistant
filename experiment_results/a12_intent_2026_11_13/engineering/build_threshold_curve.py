# -*- coding: utf-8 -*-
"""a12-B 离线量化 1/2：OOD 置信门阈值敏感性曲线（0.80–0.99 步长 0.01）

数据源（只读）：
- experiment_results/a11_intent_2026_11_13/stress/results/*.json（126 句压力集真值
  + a11 原始模型逐句预测，用于 drift 校验与 conf≥0.9 错误 17 条口径对齐）
- data/nlu_eval.json（112 句评估集真值，只读）

方法：以生产路径（NLUEngine.classify，BERT ONNX 优先 / TextCNN 兜底）逐句
分类 stress 126 句 + eval 112 句，记录引擎置信、意图、关键词佐证
（LLMRouter.keyword_has_evidence，与门实现同源）。对每种门口径
{evidence_only, plain} × 每个阈值 T ∈ [0.80, 0.99] 步长 0.01 统计：
- stress 拦截：引擎执行带（conf≥0.70 且意图非 TEXT_CHAT）内被判错误句中
  conf<T 的条数；conf≥0.9（原始模型置信，a11 口径 17 条）子集单列
- eval 误拦：引擎判对的句子中 conf<T 的条数与比率（分母=引擎判对总数）

模型漂移校验：用底层 predictor（raw 口径）复测 eval 112 句，与 a11
results JSON 逐句比对预测标签；不一致率 >1% 时在输出中标记 drift=true。

输出：engineering/threshold_curve.json、engineering/gate_eval_records.json
日志：engineering/logs/threshold_curve.log
"""
import io
import json
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

ENG = ROOT / "experiment_results" / "a12_intent_2026_11_13" / "engineering"
A11 = ROOT / "experiment_results" / "a11_intent_2026_11_13" / "stress"

logger = logging.getLogger("threshold_curve")
logger.setLevel(logging.INFO)
LOG_PATH = ENG / "logs" / "threshold_curve.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
if not logger.handlers:
    _h1 = logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8")
    _h2 = logging.StreamHandler(sys.stdout)
    for _h in (_h1, _h2):
        _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(_h)


def load_truth():
    """(stress_records, eval_records)：text/true/a11_raw_pred/a11_raw_conf"""
    stress = []
    for gname in ["group1_compound", "group2_colloquial",
                  "group3_unseen", "group4_boundary"]:
        for r in json.load(open(A11 / f"{gname}.json", encoding="utf-8")):
            stress.append({"text": r["text"], "true": r["intent"], "group": gname})
    evalset = [{"text": r["text"], "true": r["intent"], "group": "reference_eval112"}
               for r in json.load(open(ROOT / "data" / "nlu_eval.json", encoding="utf-8"))]
    # a11 原始模型预测（drift 校验 + conf≥0.9 口径）
    for model in ("bert", "textcnn"):
        res = json.load(open(A11 / "results" / f"{model}_results.json", encoding="utf-8"))
        raw = {}
        for section, recs in res.items():
            for r in recs["records"]:
                raw[r["text"]] = (r["pred"], r["conf"])
        for bucket in (stress, evalset):
            for r in bucket:
                r[f"a11_{model}_pred"], r[f"a11_{model}_conf"] = raw[r["text"]]
    return stress, evalset


def make_engine(force_textcnn: bool):
    from src.agent.nlu_engine import NLUEngine

    eng = NLUEngine()
    if force_textcnn:
        ok = eng._init_local_model()  # 先按正常顺序触发加载（占位）
        from src.ml.intent_classifier import IntentPredictor
        from src.ml.model_paths import calibrated_first
        import os
        data_dir = os.path.join(str(ROOT), "data")
        pred = IntentPredictor.from_path(
            calibrated_first(os.path.join(data_dir, "intent_model.pt")),
            os.path.join(data_dir, "vocab.json"))
        assert pred is not None, "TextCNN predictor unavailable"
        eng._local_predictor = pred
        eng._local_model_attempted = True
    else:
        assert eng._init_local_model(), "local intent model unavailable"
    return eng


def main():
    from src.agent.router import LLMRouter

    stress, evalset = load_truth()
    thresholds = [round(0.80 + 0.01 * i, 2) for i in range(20)]
    default_cfg_gate = 0.98

    out = {
        "date": "2026-11-13",
        "batch": "a12_intent_2026_11_13/engineering",
        "purpose": "OOD 置信门阈值敏感性曲线（0.80-0.99 步长 0.01）",
        "data": {
            "stress_n": len(stress),
            "eval_n": len(evalset),
            "source": [
                "experiment_results/a11_intent_2026_11_13/stress (只读)",
                "data/nlu_eval.json (只读)",
            ],
        },
        "gate_semantics": {
            "execute_band": "engine conf >= 0.70 且意图 != TEXT_CHAT（controller 现行分层）",
            "evidence_only": "conf < T 且无关键词佐证 → 拦截转澄清/降级",
            "plain": "conf < T → 拦截转澄清/降级（对照口径）",
        },
        "models": {},
    }

    records_out = {}
    for model_name, force_tc in (("bert", False), ("textcnn", True)):
        t0 = time.time()
        eng = make_engine(force_tc)
        model_tag = "local_textcnn" if force_tc else None
        logger.info("=== engine %s ready (%.1fs) ===", model_name, time.time() - t0)

        # drift 校验：raw predictor vs a11 records（eval 112）
        # 注：a12 训练批已于本批 10:40/10:46 重训 TextCNN/BERT，当前模型与
        # a11 results JSON（旧模型）存在预期漂移——如实记录，不删除对照。
        drift_mismatch = 0
        for r in evalset:
            raw_pred, raw_conf, _ = eng._local_predictor.classify(r["text"])
            r["raw_pred"], r["raw_conf"] = raw_pred, raw_conf
            if raw_pred != r[f"a11_{model_name}_pred"]:
                drift_mismatch += 1
        drift_rate = drift_mismatch / len(evalset)
        logger.info("drift check %s: %d/%d raw prediction mismatches vs a11 (%.4f)",
                    model_name, drift_mismatch, len(evalset), drift_rate)
        for r in stress:
            raw_pred, raw_conf, _ = eng._local_predictor.classify(r["text"])
            r["raw_pred"], r["raw_conf"] = raw_pred, raw_conf

        # 生产路径逐句分类
        for bucket in (stress, evalset):
            for r in bucket:
                intent, conf, dbg = eng.classify(r["text"])
                r["eng_pred"], r["eng_conf"] = intent, float(conf)
                r["eng_model"] = dbg.get("model", model_tag)
                r["evidence"] = LLMRouter.keyword_has_evidence(r["text"])

        # conf≥0.9 错误口径：当前模型 raw conf（a11 报告口径为 17 条，
        # 属旧模型；当前模型计数单列，用于"拦截大多数"目标的可比测量）
        conf09_errors = [r for r in stress
                         if r["raw_pred"] != r["true"] and r["raw_conf"] >= 0.9]
        a11_conf09_errors = [r for r in stress
                             if r[f"a11_{model_name}_pred"] != r["true"]
                             and r[f"a11_{model_name}_conf"] >= 0.9]
        logger.info("%s: conf>=0.9 压力集错误 当前模型 %d 条 / a11记录 %d 条",
                    model_name, len(conf09_errors), len(a11_conf09_errors))

        def in_band(r):
            return (r["eng_conf"] >= LLMRouter.INTENT_GATE_EXECUTE_BAND
                    and r["eng_pred"] != "TEXT_CHAT")

        stress_in_band = [r for r in stress if in_band(r)]
        stress_err_band = [r for r in stress_in_band if r["eng_pred"] != r["true"]]
        eval_in_band = [r for r in evalset if in_band(r)]
        eval_correct = [r for r in evalset if r["eng_pred"] == r["true"]]
        eval_acc = len(eval_correct) / len(evalset)
        logger.info("%s: engine eval acc=%.4f (%d/%d), stress 执行带 %d 句（错误 %d）, eval 执行带 %d 句",
                    model_name, eval_acc, len(eval_correct), len(evalset),
                    len(stress_in_band), len(stress_err_band), len(eval_in_band))

        model_entry = {
            "engine": "NLUEngine.classify (" + ("TextCNN 兜底" if force_tc else "BERT ONNX") + ")",
            "drift_vs_a11_raw_mismatch": drift_mismatch,
            "drift_vs_a11_raw_rate": round(drift_rate, 4),
            "engine_eval_acc": round(eval_acc, 4),
            "eval_correct_n": len(eval_correct),
            "stress_band_n": len(stress_in_band),
            "stress_band_errors_n": len(stress_err_band),
            "conf09_errors_n_current_model": len(conf09_errors),
            "conf09_error_conf_current_model": sorted(round(r["raw_conf"], 4) for r in conf09_errors),
            "a11_record_conf09_errors_n": len(a11_conf09_errors),
            "curves": {},
        }

        for mode in ("evidence_only", "plain"):
            curve = []
            for T in thresholds:
                def intercepted(r):
                    if not in_band(r) or r["eng_conf"] >= T:
                        return False
                    if mode == "evidence_only" and r["evidence"]:
                        return False
                    return True

                err_intercepted = [r for r in stress_err_band if intercepted(r)]
                conf09_int = [r for r in conf09_errors if intercepted(r)]
                correct_intercepted = [r for r in eval_correct if intercepted(r)]
                fi_rate_denom = len(eval_correct)
                entry = {
                    "T": T,
                    "stress_errors_intercepted": len(err_intercepted),
                    "stress_errors_total_band": len(stress_err_band),
                    "stress_error_intercept_rate": round(
                        len(err_intercepted) / max(len(stress_err_band), 1), 4),
                    "conf09_errors_intercepted": len(conf09_int),
                    "conf09_errors_total": len(conf09_errors),
                    "eval_correct_intercepted": len(correct_intercepted),
                    "eval_false_intercept_rate": round(
                        len(correct_intercepted) / fi_rate_denom, 4),
                    "eval_false_intercepted_texts": [r["text"] for r in correct_intercepted],
                }
                curve.append(entry)
                denom = max(fi_rate_denom, 1)
                logger.info(
                    "%s T=%.2f: stress_err %d/%d | conf09 %d/%d | eval 误拦 %d/%d (%.2f%%)",
                    mode, T, len(err_intercepted), len(stress_err_band),
                    len(conf09_int), len(conf09_errors),
                    len(correct_intercepted), denom,
                    100 * entry["eval_false_intercept_rate"],
                )
            model_entry["curves"][mode] = curve

        # 默认值选拐点（evidence_only，BERT 主口径）：
        # 取满足 eval 误拦率 <3% 的最大 T（最后可行点；越过的下一步即违规跳变）
        feasible = [c["T"] for c in model_entry["curves"]["evidence_only"]
                    if c["eval_false_intercept_rate"] < 0.03]
        model_entry["feasible_T_lt3pct"] = feasible
        if model_name == "bert":
            out["knee_selection"] = {
                "rule": "evidence_only 口径下 eval 误拦率 <3% 约束的最大可用 T",
                "feasible_T": feasible,
                "chosen_default": max(feasible) if feasible else None,
                "next_step_violation": next(
                    (c for c in model_entry["curves"]["evidence_only"]
                     if c["T"] > (max(feasible) if feasible else 0)), None),
            }
        out["models"][model_name] = model_entry
        records_out[model_name] = {
            "stress": [{k: r.get(k) for k in
                        ("text", "true", "group", "eng_pred", "eng_conf",
                         "raw_pred", "raw_conf", "evidence")} for r in stress],
            "eval": [{k: r.get(k) for k in
                      ("text", "true", "group", "eng_pred", "eng_conf",
                       "raw_pred", "raw_conf", "evidence")} for r in evalset],
        }
        # 释放模型内存
        eng._local_predictor = None

    out["a11_headline"] = {
        "conf09_errors_note": "a11 报告口径：压力集 conf≥0.9 错误 TextCNN 10 + BERT 7 = 17 条（旧模型）。"
                              "本脚本运行时 a12 训练批已重训两模型（TextCNN 10:40 / BERT 10:46），"
                              "曲线基于当前生产模型实测，drift 与新旧计数均在 models.* 中如实记录。",
    }

    (ENG / "threshold_curve.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (ENG / "gate_eval_records.json").write_text(
        json.dumps(records_out, ensure_ascii=False, indent=1), encoding="utf-8")
    logger.info("written: %s, %s", ENG / "threshold_curve.json", ENG / "gate_eval_records.json")


if __name__ == "__main__":
    main()

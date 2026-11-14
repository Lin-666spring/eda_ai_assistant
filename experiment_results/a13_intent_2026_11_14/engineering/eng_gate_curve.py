# -*- coding: utf-8 -*-
"""a13-B 工程侧离线量化 2/2：门行为曲线 —— 「BERT 不可用、走 SVC 后备」场景

复刻 a12 build_threshold_curve.py 口径（execute band 0.70 / evidence_only /
plain / T 0.80-0.99），跑在**真实 NLUEngine.classify 管线**上（含引擎侧
OOD 压回 conf<0.9 无佐证、MEDIUM_CONFIDENCE 关键词改判、controller 分层），
对比两个引擎配置：

- bert_main   ：BERT ONNX 主路径（a13 产物）——验证「0.98 不动」在 a13 模型
                上仍满足 eval 误拦 <3% 约束；
- svc_fallback：char-SVC 后备（margin 归一 conf = sigmoid(margin/tau)，tau
                网格扫描）——为 SVC 路径单独选置信门阈值。

数据（只读）：data/nlu_eval.json + a11 stress 四组。
输出：engineering/svc_gate_curve.json、engineering/gate_eval_records.json
日志：logs/engineering_gate_curve.log
"""
import io
import json
import logging
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

ENG = ROOT / "experiment_results" / "a13_intent_2026_11_14" / "engineering"
LOG_PATH = ROOT / "experiment_results" / "a13_intent_2026_11_14" / "logs" / \
    "engineering_gate_curve.log"

logger = logging.getLogger("svc_gate_curve")
logger.setLevel(logging.INFO)
logger.handlers.clear()
for _h in (logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8"),
           logging.StreamHandler(sys.stdout)):
    _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_h)

STRESS_GROUPS = ("group1_compound", "group2_colloquial",
                 "group3_unseen", "group4_boundary")
THRESHOLDS = [round(0.80 + 0.01 * i, 2) for i in range(20)]
TAUS = (0.3, 0.4, 0.5, 0.7, 1.0)


def load_truth():
    stress = []
    for g in STRESS_GROUPS:
        for r in json.load(open(
                ROOT / "experiment_results" / "a11_intent_2026_11_13" / "stress" / f"{g}.json",
                encoding="utf-8")):
            stress.append({"text": r["text"], "true": r["intent"], "group": g})
    evalset = [{"text": r["text"], "true": r["intent"],
                "group": "reference_eval112"}
               for r in json.load(open(ROOT / "data" / "nlu_eval.json",
                                       encoding="utf-8"))]
    return stress, evalset


def make_svc_wrapper(tau: float):
    """按文件路径载入 svc_predictor（torch-free），包一层 margin 归一。

    conf_norm = sigmoid(margin_top / tau)；margin_top >= 0（top1 即 argmax）
    ⇒ conf_norm ∈ [0.5, 1.0)，空输入除外（0.0）。
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "svc_predictor", ROOT / "src" / "ml" / "svc_predictor.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    svc = mod.SvcIntentPredictor.from_path(ROOT / "data" / "models" / "intent_svc")
    assert svc is not None

    class _MarginNorm:
        MODEL_TAG = "local_char_svc"

        def classify(self, text):
            intent, conf, dbg = svc.classify(text)
            margin = float(dbg.get("margin_top", 0.0))
            c = 1.0 / (1.0 + math.exp(-margin / tau))
            dbg["conf_softmax_raw"] = conf
            # 本脚本自做 tau 扫描：把 margin_top 改名，避免生产引擎的固定
            # tau=0.4 归一（nlu_engine.classify Step 0）与本层叠加成双重
            # 归一、令 tau 网格坍缩（2026-11-14 首跑后修正）。tau=0.4 档与
            # 生产引擎行为逐句等价（已核对）。
            dbg["margin_top_sweep"] = dbg.pop("margin_top")
            dbg["conf_margin_norm"] = round(c, 4)
            return intent, c, dbg

    return _MarginNorm()


def run_engine(local_predictor, stress, evalset):
    from src.agent.nlu_engine import NLUEngine
    from src.agent.router import LLMRouter

    eng = NLUEngine()
    if local_predictor is None:
        assert eng._init_local_model(), "local intent model unavailable"
    else:
        eng._local_predictor = local_predictor
        eng._local_model_attempted = True

    for bucket in (stress, evalset):
        for r in bucket:
            intent, conf, dbg = eng.classify(r["text"])
            r["eng_pred"], r["eng_conf"] = intent, float(conf)
            r["eng_model"] = dbg.get("model", "")
            r["raw_conf"] = float(conf)  # SVC=margin 归一 / BERT=softmax
            r["evidence"] = LLMRouter.keyword_has_evidence(r["text"])
    return eng


def curve_for(records_stress, records_eval, model_key, extra=None):
    """a12 口径：evidence_only / plain × T 网格，跑在 engine 输出上。"""
    def in_band(r):
        return (r["eng_conf"] >= 0.70 and r["eng_pred"] != "TEXT_CHAT")

    stress_in_band = [r for r in records_stress if in_band(r)]
    stress_err_band = [r for r in stress_in_band if r["eng_pred"] != r["true"]]
    eval_correct = [r for r in records_eval if r["eng_pred"] == r["true"]]
    eval_acc = len(eval_correct) / len(records_eval)
    conf09_errors = [r for r in records_stress
                     if r["eng_pred"] != r["true"] and r["raw_conf"] >= 0.9]

    entry = {
        "engine_eval_acc": round(eval_acc, 4),
        "eval_correct_n": len(eval_correct),
        # 实际执行的正确句（band 内且带佐证或 conf>=0.90 直通，T=0.90 等效口径）
        "eval_execute_n": sum(
            1 for r in eval_correct
            if in_band(r) and (r["evidence"] or r["eng_conf"] >= 0.90)),
        "stress_band_n": len(stress_in_band),
        "stress_band_errors_n": len(stress_err_band),
        "conf09_errors_n": len(conf09_errors),
        "conf09_error_conf": sorted(round(r["raw_conf"], 4)
                                    for r in conf09_errors),
        "curves": {},
    }
    if extra:
        entry.update(extra)

    for mode in ("evidence_only", "plain"):
        curve = []
        for T in THRESHOLDS:
            def intercepted(r):
                if not in_band(r) or r["eng_conf"] >= T:
                    return False
                if mode == "evidence_only" and r["evidence"]:
                    return False
                return True

            err_int = [r for r in stress_err_band if intercepted(r)]
            conf09_int = [r for r in conf09_errors if intercepted(r)]
            corr_int = [r for r in eval_correct if intercepted(r)]
            # 执行了的错误句（拦截后剩余）：band 内未被门拦的错误
            exec_err = [r for r in stress_err_band if not intercepted(r)]
            curve.append({
                "T": T,
                "stress_errors_intercepted": len(err_int),
                "stress_errors_total_band": len(stress_err_band),
                "conf09_errors_intercepted": len(conf09_int),
                "conf09_errors_total": len(conf09_errors),
                "eval_correct_intercepted": len(corr_int),
                "eval_false_intercept_rate": round(
                    len(corr_int) / max(len(eval_correct), 1), 4),
                "eval_false_intercepted_texts": [r["text"] for r in corr_int],
                "stress_executed_errors_n": len(exec_err),
                "stress_executed_error_texts": [
                    f"{r['text']} -> {r['eng_pred']} {r['eng_conf']:.2f}"
                    for r in exec_err],
            })
        entry["curves"][mode] = curve

    feasible = [c["T"] for c in entry["curves"]["evidence_only"]
                if c["eval_false_intercept_rate"] < 0.03]
    entry["feasible_T_lt3pct"] = feasible
    entry["knee_T_max"] = max(feasible) if feasible else None
    return entry


def main():
    stress, evalset = load_truth()
    out = {
        "date": "2026-11-14",
        "batch": "a13_intent_2026_11_14/engineering",
        "purpose": "门行为量化：BERT 主（a13 产物，验证 0.98 沿用）vs "
                   "char-SVC 后备（margin 归一 τ 扫描，独立阈值选择）",
        "pipeline": "真实 NLUEngine.classify（含引擎 OOD 压回 conf<0.9 无佐证、"
                    "conf<0.40 关键词改判；controller 执行带 0.70 / 澄清带 0.40-0.70）",
        "norm_formula": "SVC conf = sigmoid(margin_top/tau), margin_top=dec_top1-dec_top2",
        "thresholds": THRESHOLDS,
        "taus": list(TAUS),
        "models": {},
    }

    # ── BERT 主路径（a13 产物）──
    t0 = time.time()
    st = [dict(r) for r in stress]
    ev = [dict(r) for r in evalset]
    run_engine(None, st, ev)
    entry = curve_for(st, ev, "bert")
    out["models"]["bert_main"] = entry
    logger.info("bert_main: eval_acc=%.4f band=%d(err %d) conf09=%d knee_T=%s (%.1fs)",
                entry["engine_eval_acc"], entry["stress_band_n"],
                entry["stress_band_errors_n"], entry["conf09_errors_n"],
                entry["knee_T_max"], time.time() - t0)
    bert_records = {"stress": st, "eval": ev}

    # ── SVC 后备（τ 扫描）──
    svc_records = {}
    for tau in TAUS:
        t0 = time.time()
        st = [dict(r) for r in stress]
        ev = [dict(r) for r in evalset]
        run_engine(make_svc_wrapper(tau), st, ev)
        entry = curve_for(st, ev, "svc", extra={
            "tau": tau,
            "note": "conf=sigmoid(margin/tau)；raw softmax 参照见 svc_margin_explore.json",
        })
        out["models"][f"svc_tau{tau}"] = entry
        logger.info("svc tau=%.1f: eval_acc=%.4f band=%d(err %d) conf09=%d "
                    "knee_T=%s eval_exec_correct... (%.1fs)",
                    tau, entry["engine_eval_acc"], entry["stress_band_n"],
                    entry["stress_band_errors_n"], entry["conf09_errors_n"],
                    entry["knee_T_max"], time.time() - t0)
        svc_records[str(tau)] = {"stress": st, "eval": ev}

    # torch 隔离断言由 tests/test_nlu_fallback_chain.py 纯净子进程承载
    # （本脚本 BERT 段加载 onnxruntime，SVC 段 torch-free 断言见
    # eng_svc_margin_explore.py 末尾）。
    (ENG / "svc_gate_curve.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (ENG / "gate_eval_records.json").write_text(
        json.dumps({"bert_main": bert_records, "svc": svc_records},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    logger.info("written: svc_gate_curve.json, gate_eval_records.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

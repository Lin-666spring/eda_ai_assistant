# -*- coding: utf-8 -*-
"""a13-B 工程侧离线量化 1/2：char-SVC margin 分布探索（predictor 级）

目的：SVC decision_function 非概率（softmax 决策值整体偏低，a13 A 路实测
各压力组 conf_all 仅 0.21-0.26），直接接 nlu_engine 会全部落在
MEDIUM_CONFIDENCE(0.40) 关键词回退之下、SVC 路径形同虚设。本脚本在
predictor 级测 margin = dec_top1 - dec_top2 的分布，为 nlu_engine 侧的
margin 归一映射 conf = sigmoid(margin / tau) 选定尺度参数候选。

数据（只读）：data/nlu_eval.json + a11 stress 四组原句。
证据口径：LLMRouter.keyword_has_evidence（与门实现同源）。
加载口径：SvcIntentPredictor 按文件路径 importlib 载入（torch-free，
末尾断言 torch 不在 sys.modules）。

输出：engineering/svc_margin_explore.json
日志：logs/engineering_svc_margin_explore.log
"""
import io
import json
import logging
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

ENG = ROOT / "experiment_results" / "a13_intent_2026_11_14" / "engineering"
LOG_PATH = ROOT / "experiment_results" / "a13_intent_2026_11_14" / "logs" / \
    "engineering_svc_margin_explore.log"

logger = logging.getLogger("svc_margin_explore")
logger.setLevel(logging.INFO)
logger.handlers.clear()
for _h in (logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8"),
           logging.StreamHandler(sys.stdout)):
    _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_h)


def load_svc_predictor():
    """按文件路径载入 src/ml/svc_predictor.py，绕过 src/ml/__init__ 的 torch 副作用。"""
    import importlib.util
    mod_path = ROOT / "src" / "ml" / "svc_predictor.py"
    spec = importlib.util.spec_from_file_location("svc_predictor", mod_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SvcIntentPredictor.from_path(ROOT / "data" / "models" / "intent_svc")


def quantiles(xs, ps=(0.05, 0.25, 0.5, 0.75, 0.95)):
    if not xs:
        return {}
    xs = sorted(xs)

    def q(p):
        i = min(int(p * (len(xs) - 1) + 0.5), len(xs) - 1)
        return round(xs[i], 4)
    return {f"p{int(p*100)}": q(p) for p in ps}


def main():
    from src.agent.router import LLMRouter

    predictor = load_svc_predictor()

    sets = {}
    for g in ("group1_compound", "group2_colloquial",
              "group3_unseen", "group4_boundary"):
        rows = json.load(open(
            ROOT / "experiment_results" / "a11_intent_2026_11_13" / "stress" / f"{g}.json",
            encoding="utf-8"))
        sets[g] = [{"text": r["text"], "true": r["intent"]} for r in rows]
    sets["reference_eval112"] = [
        {"text": r["text"], "true": r["intent"]}
        for r in json.load(open(ROOT / "data" / "nlu_eval.json", encoding="utf-8"))]

    TAUS = (0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0)
    out = {
        "date": "2026-11-14",
        "batch": "a13_intent_2026_11_14/engineering",
        "purpose": "char-SVC margin 分布探索（predictor 级）——为 nlu_engine 侧 "
                   "margin 归一 sigmoid(margin/tau) 选尺度参数候选",
        "norm_formula": "conf = 1 / (1 + exp(-margin/tau)), margin = dec_top1 - dec_top2",
        "evidence_source": "LLMRouter.keyword_has_evidence（与门实现同源）",
        "torch_free_load": "SvcIntentPredictor 按文件路径 importlib 载入",
        "sets": {},
    }

    all_correct_margins, all_err_margins = [], []
    for name, rows in sets.items():
        preds = []
        for r in rows:
            pred, conf, dbg = predictor.classify(r["text"])
            margin = float(dbg.get("margin_top", 0.0))
            preds.append({
                "text": r["text"], "true": r["true"], "pred": pred,
                "conf_softmax_raw": conf, "margin": margin,
                "evidence": LLMRouter.keyword_has_evidence(r["text"]),
            })
        correct = [p for p in preds if p["pred"] == p["true"]]
        errors = [p for p in preds if p["pred"] != p["true"]]
        all_correct_margins += [p["margin"] for p in correct]
        all_err_margins += [p["margin"] for p in errors]

        # raw softmax 参照
        raw_ok_ge = {t: sum(1 for p in preds if p["conf_softmax_raw"] >= t)
                     for t in (0.40, 0.70, 0.90)}
        set_entry = {
            "n": len(preds),
            "acc": round(len(correct) / len(preds), 4),
            "margin_correct": quantiles([p["margin"] for p in correct]),
            "margin_errors": quantiles([p["margin"] for p in errors]),
            "margin_correct_all": sorted(round(p["margin"], 4) for p in correct),
            "evidence_rate": round(
                sum(1 for p in preds if p["evidence"]) / len(preds), 4),
            "raw_softmax_ge": raw_ok_ge,
            "raw_softmax_errors_ge070": sum(
                1 for p in errors if p["conf_softmax_raw"] >= 0.70),
            "tau_grid": {},
        }
        # tau 扫描：归一 conf 的落带分布（正确句可用性 / 错误句执行风险）
        for tau in TAUS:
            def norm(m):
                return 1.0 / (1.0 + math.exp(-m / tau))
            c_correct = [norm(p["margin"]) for p in correct]
            c_err = [norm(p["margin"]) for p in errors]
            set_entry["tau_grid"][str(tau)] = {
                "correct_ge_040": sum(1 for c in c_correct if c >= 0.40),
                "correct_ge_070": sum(1 for c in c_correct if c >= 0.70),
                "correct_ge_090": sum(1 for c in c_correct if c >= 0.90),
                "correct_ge_098": sum(1 for c in c_correct if c >= 0.98),
                "errors_ge_070": sum(1 for c in c_err if c >= 0.70),
                "errors_ge_090": sum(1 for c in c_err if c >= 0.90),
                "errors_ge_098": sum(1 for c in c_err if c >= 0.98),
                "correct_conf_median": round(sorted(c_correct)[len(c_correct) // 2], 4)
                if c_correct else None,
            }
        out["sets"][name] = set_entry
        logger.info(
            "[%s] n=%d acc=%.4f | margin 正确 %s 错误 %s | evidence %.2f | "
            "raw softmax >=0.70: %d (err>=0.70: %d)",
            name, len(preds), set_entry["acc"], set_entry["margin_correct"],
            set_entry["margin_errors"], set_entry["evidence_rate"],
            raw_ok_ge.get(0.70, 0), set_entry["raw_softmax_errors_ge070"])

    # 全集合计的 tau 推荐：要求 eval112 正确句 >=0.70 比例最大化且 >=0.90 错误句少
    logger.info("=== 全集合计（correct n=%d, error n=%d）===",
                len(all_correct_margins), len(all_err_margins))
    for tau in TAUS:
        def norm(m):
            return 1.0 / (1.0 + math.exp(-m / tau))
        cc = [norm(m) for m in all_correct_margins]
        ce = [norm(m) for m in all_err_margins]
        logger.info(
            "tau=%-5.1f correct>=0.70 %.3f >=0.90 %.3f | errors>=0.70 %.3f >=0.90 %.3f",
            tau, sum(1 for c in cc if c >= 0.70) / len(cc),
            sum(1 for c in cc if c >= 0.90) / len(cc),
            sum(1 for c in ce if c >= 0.70) / len(ce),
            sum(1 for c in ce if c >= 0.90) / len(ce))

    assert "torch" not in sys.modules, "SVC 加载路径不得引入 torch"
    out["torch_in_sys_modules"] = False

    ENG.mkdir(parents=True, exist_ok=True)
    (ENG / "svc_margin_explore.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("written: %s", ENG / "svc_margin_explore.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

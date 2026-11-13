# -*- coding: utf-8 -*-
"""a12-B 离线量化 2/2：复合句分句兜底命中率对比

数据：
- stress G1 20 句（experiment_results/a11_intent_2026_11_13/stress/group1_compound.json，
  只读；truth: primary=intent / secondary=secondary）
- 自建复合句 ≥10 句（engineering/compound_eval_set.json，本脚本若缺失则只跑 G1）
- data/nlu_eval.json 112 句（只读）用于分句误触发审计

方法（生产路径 NLUEngine.classify，当前生产模型）：
- 基线（不分句）：整句 classify → pred
- 分句：router.split_compound_input → 逐句 classify → 按序意图列表
  （首子句意图 = 主意图预测；软命中 = primary/secondary 至少其一在意图列表）
对比指标：主意图命中率、次意图命中（含软命中/双命中）、尾句偏置计数。
另审计 eval 112 句的分句误触发率（触发且多意图 = 行为改变）。

输出：engineering/compound_split_results.json
日志：engineering/logs/compound_split.log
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

logger = logging.getLogger("compound_split")
logger.setLevel(logging.INFO)
LOG_PATH = ENG / "logs" / "compound_split.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
if not logger.handlers:
    for _h in (logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8"),
               logging.StreamHandler(sys.stdout)):
        _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(_h)

NEW_SENTENCES = [
    # 自建复合句（≥10，双动作连接词骨架；primary=句首主动作, secondary=次动作）
    {"text": "先检查一遍整板DRC，然后把违规项按严重程度排序生成一份清单",
     "intent": "RULE_CHECK", "secondary": "REPORT_GEN"},
    {"text": "统计一下BOM里每个封装用了多少，统计完给我一个元件总数",
     "intent": "BOM_ANALYSIS", "secondary": "LOCAL_ONLY"},
    {"text": "查一下LM358的供电电压范围，顺便找找有没有更便宜的替代型号",
     "intent": "COMPONENT_LOOKUP", "secondary": "BOM_HEALTH"},
    {"text": "先分析一下这块板的电源树，分析完写一份评估报告",
     "intent": "PCB_ANALYSIS", "secondary": "REPORT_GEN"},
    {"text": "帮我写一个检查差分对等长的脚本，写完直接跑一遍全板检查",
     "intent": "CODE_RULE_GEN", "secondary": "RULE_CHECK"},
    {"text": "先看看这张PCB截图有什么问题，然后把发现的问题整理成表格",
     "intent": "VISUAL", "secondary": "REPORT_GEN"},
    {"text": "先把面板收起来，然后查一下0603电阻的封装尺寸",
     "intent": "LOCAL_ONLY", "secondary": "COMPONENT_LOOKUP"},
    {"text": "看看BOM里哪些料快断供了，看完把缺货清单导出成CSV",
     "intent": "BOM_HEALTH", "secondary": "REPORT_GEN"},
    {"text": "先跑一遍DRC，然后给我讲讲什么是爬电距离",
     "intent": "RULE_CHECK", "secondary": "TEXT_CHAT"},
    {"text": "帮我合并BOM，合并完查一下STM32F103的价格",
     "intent": "BOM_ANALYSIS", "secondary": "BOM_HEALTH"},
    {"text": "分析一下这个PCB布局的散热，顺便讲讲热过孔一般怎么设计",
     "intent": "PCB_ANALYSIS", "secondary": "TEXT_CHAT"},
    {"text": "先导出一份HTML BOM，然后看看里面有没有已经EOL的料",
     "intent": "REPORT_GEN", "secondary": "BOM_HEALTH"},
]


def load_sets():
    g1 = [{"text": r["text"], "intent": r["intent"], "secondary": r.get("secondary"),
           "set": "G1_a11_stress"}
          for r in json.load(open(A11 / "group1_compound.json", encoding="utf-8"))]
    new = [dict(r, set="new_selfbuilt") for r in NEW_SENTENCES]
    evalset = [{"text": r["text"], "intent": r["intent"], "secondary": None,
                "set": "reference_eval112"}
               for r in json.load(open(ROOT / "data" / "nlu_eval.json", encoding="utf-8"))]
    return g1, new, evalset


def make_engine():
    from src.agent.nlu_engine import NLUEngine

    eng = NLUEngine()
    assert eng._init_local_model(), "local intent model unavailable"
    return eng


def main():
    from src.agent.router import LLMRouter, split_compound_input

    g1, new, evalset = load_sets()
    eng = make_engine()
    logger.info("engine ready: %s", type(eng._local_predictor).__name__)

    def classify(text):
        intent, conf, dbg = eng.classify(text)
        return intent, float(conf), dbg.get("model", "")

    def evaluate_bucket(records, split_enabled=True):
        detail = []
        for r in records:
            base_intent, base_conf, model_tag = classify(r["text"])
            entry = {
                "text": r["text"], "set": r["set"],
                "primary_true": r["intent"], "secondary_true": r.get("secondary"),
                "baseline_pred": base_intent, "baseline_conf": round(base_conf, 4),
                "model": model_tag,
            }
            clauses = split_compound_input(r["text"]) if split_enabled else []
            entry["clauses"] = clauses
            if clauses:
                clause_preds = []
                for c in clauses:
                    ci, cc, _ = classify(c)
                    clause_preds.append({"clause": c, "intent": ci,
                                         "conf": round(cc, 4)})
                entry["clause_preds"] = clause_preds
                intents = [p["intent"] for p in clause_preds]
                entry["split_primary_pred"] = intents[0]
                entry["split_intents"] = intents
                entry["split_multi_intent"] = len(set(intents)) >= 2
            else:
                entry["split_primary_pred"] = None
                entry["split_intents"] = []
                entry["split_multi_intent"] = False
            detail.append(entry)
        return detail

    def metrics(detail):
        n = len(detail)
        out = {"n": n}
        # 基线（整句）
        out["baseline_primary_hit"] = sum(
            1 for d in detail if d["baseline_pred"] == d["primary_true"])
        soft_base = sum(1 for d in detail
                        if d["baseline_pred"] in
                        {d["primary_true"], d.get("secondary_true")})
        out["baseline_soft_hit"] = soft_base
        out["baseline_tail_bias"] = sum(
            1 for d in detail
            if d["secondary_true"] and d["baseline_pred"] == d["secondary_true"]
            and d["baseline_pred"] != d["primary_true"])
        # 分句（主意图 = 首子句）
        triggered = [d for d in detail if d["clauses"]]
        out["split_triggered"] = len(triggered)
        trig = triggered or [{}]
        out["split_primary_hit_on_triggered"] = sum(
            1 for d in triggered
            if d.get("split_primary_pred") == d["primary_true"])
        # 系统级口径：未触发时保留基线预测
        def sys_primary_hit(d):
            if d["clauses"]:
                return d["split_primary_pred"] == d["primary_true"]
            return d["baseline_pred"] == d["primary_true"]

        def sys_soft_hit(d):
            pool = set(d["split_intents"]) if d["clauses"] else {
                d["baseline_pred"]}
            return d["primary_true"] in pool or (
                d.get("secondary_true") and d["secondary_true"] in pool)

        def sys_both_hit(d):
            pool = set(d["split_intents"]) if d["clauses"] else {
                d["baseline_pred"]}
            return (d["primary_true"] in pool
                    and bool(d.get("secondary_true"))
                    and d["secondary_true"] in pool)

        out["system_primary_hit"] = sum(1 for d in detail if sys_primary_hit(d))
        out["system_soft_hit"] = sum(1 for d in detail if sys_soft_hit(d))
        out["system_both_hit"] = sum(1 for d in detail if sys_both_hit(d))
        out["baseline_both_hit"] = 0  # 整句只产出一个意图，双命中恒为 0
        return out

    results = {"date": "2026-11-13", "engine": "NLUEngine.classify (当前生产模型)",
               "splitter": "src/agent/router.py:split_compound_input", "buckets": {}}

    # G1 + 新句合并评估
    g1_new = g1 + new
    detail = evaluate_bucket(g1_new)
    m = metrics(detail)
    results["buckets"]["compound_total"] = m
    results["buckets"]["compound_total"]["baseline_acc_strict"] = round(
        m["baseline_primary_hit"] / m["n"], 4)
    results["buckets"]["compound_total"]["system_acc_strict"] = round(
        m["system_primary_hit"] / m["n"], 4)
    results["buckets"]["compound_total"]["baseline_soft"] = round(
        m["baseline_soft_hit"] / m["n"], 4)
    results["buckets"]["compound_total"]["system_soft"] = round(
        m["system_soft_hit"] / m["n"], 4)
    logger.info("compound_total(%d): baseline primary=%d soft=%d tail_bias=%d | "
                "triggered=%d system primary=%d soft=%d both=%d",
                m["n"], m["baseline_primary_hit"], m["baseline_soft_hit"],
                m["baseline_tail_bias"], m["split_triggered"],
                m["system_primary_hit"], m["system_soft_hit"], m["system_both_hit"])
    for d in detail:
        logger.info("  [%s] true=%s|%s base=%s(%.2f) -> clauses=%s intents=%s",
                    d["set"][:6], d["primary_true"], d["secondary_true"],
                    d["baseline_pred"], d["baseline_conf"],
                    len(d["clauses"]), d["split_intents"])

    # 分桶
    for name, bucket in (("G1_a11_stress", g1), ("new_selfbuilt", new)):
        bm = metrics(evaluate_bucket(bucket))
        results["buckets"][name] = bm
        logger.info("%s(%d): baseline primary=%d soft=%d | system primary=%d soft=%d both=%d",
                    name, bm["n"], bm["baseline_primary_hit"], bm["baseline_soft_hit"],
                    bm["system_primary_hit"], bm["system_soft_hit"], bm["system_both_hit"])
    results["detail_compound"] = detail

    # eval 112 分句误触发审计
    eval_detail = evaluate_bucket(evalset)
    fp = [d for d in eval_detail if d["split_multi_intent"]]
    results["eval_audit"] = {
        "n": len(evalset),
        "split_triggered": sum(1 for d in eval_detail if d["clauses"]),
        "multi_intent_behavior_change": len(fp),
        "behavior_change_texts": [
            {"text": d["text"], "true": d["primary_true"], "intents": d["split_intents"]}
            for d in fp],
    }
    logger.info("eval112 audit: triggered=%d multi_intent=%d",
                results["eval_audit"]["split_triggered"], len(fp))
    for d in fp:
        logger.info("  BEHAVIOR-CHANGE: %s -> %s (true=%s)", d["text"], d["split_intents"],
                    d["primary_true"])

    # 与置信门交叉：当前模型 conf≥0.9 压力集错误中有多少是复合句
    conf09_compound = [d for d in detail
                       if d["baseline_pred"] != d["primary_true"]
                       and d["baseline_conf"] >= 0.9]
    results["conf09_bridge"] = {
        "note": "当前生产模型在 G1+新句上的 conf≥0.9 错误，分句兜底可转化的子集",
        "count": len(conf09_compound),
        "items": [{"text": d["text"], "baseline_pred": d["baseline_pred"],
                   "split_intents": d["split_intents"],
                   "recovered_primary": d.get("split_primary_pred") == d["primary_true"]}
                  for d in conf09_compound],
    }

    (ENG / "compound_split_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("written: %s", ENG / "compound_split_results.json")


if __name__ == "__main__":
    main()

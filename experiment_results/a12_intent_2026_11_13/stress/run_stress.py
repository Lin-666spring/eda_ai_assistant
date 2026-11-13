# -*- coding: utf-8 -*-
"""a12 批（复用 a11 阶段 3 脚本，仅改路径）：OOD 压力实验推理与指标（两模型 × 四压力组 + 参照组）。

只读使用：data/intent_model.pt、data/vocab.json、data/models/intent_bert/、
data/nlu_eval.json（112 句参照组，同口径复测便于与基线 0.8661/0.9375 对比）。

每组指标：
  - 准确率（严格口径：pred == intent）
  - 逐类 precision/recall/F1/support（手算，不依赖 sklearn）
  - 平均置信度（全体 / 判对子集 / 判错子集）
  - 错误句清单（text/true/pred/conf/pred_conf 排序前二）
group1 额外软指标：pred ∈ {primary, secondary} 命中率 + 双落空清单。

产物：stress/results/{textcnn,bert}_results.json、stress/results/summary.json
日志：stdout 全量重定向 stress/logs/run_stress.log（调用方负责）。
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from src.ml.intent_classifier import IntentPredictor, INTENT_CLASSES
from src.ml.intent_bert import BertIntentPredictor

A11_STRESS = Path("experiment_results/a11_intent_2026_11_13/stress")
STRESS = Path("experiment_results/a12_intent_2026_11_13/stress")

GROUPS = [
    ("reference_eval112", "data/nlu_eval.json"),
    ("group1_compound", A11_STRESS / "group1_compound.json"),
    ("group2_colloquial", A11_STRESS / "group2_colloquial.json"),
    ("group3_unseen", A11_STRESS / "group3_unseen.json"),
    ("group4_boundary", A11_STRESS / "group4_boundary.json"),
]


def load_samples():
    out = {}
    for name, path in GROUPS:
        rows = json.loads(Path(path).read_text(encoding="utf-8"))
        out[name] = rows
    return out


def per_class_f1(records):
    """逐类 P/R/F1；返回 {class: {p, r, f1, support}}（仅 support>0 的类）。"""
    stats = {}
    for c in INTENT_CLASSES:
        tp = sum(1 for r in records if r["true"] == c and r["pred"] == c)
        fp = sum(1 for r in records if r["true"] != c and r["pred"] == c)
        fn = sum(1 for r in records if r["true"] == c and r["pred"] != c)
        p = tp / (tp + fp) if (tp + fp) else 0.0
        rc = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * p * rc / (p + rc) if (p + rc) else 0.0
        stats[c] = {"p": round(p, 4), "r": round(rc, 4),
                    "f1": round(f1, 4), "support": tp + fn}
    return {c: v for c, v in stats.items() if v["support"] > 0}


def evaluate(predictor, samples):
    records = []
    for s in samples:
        pred, conf, debug = predictor.classify(s["text"])
        records.append({
            "text": s["text"],
            "true": s["intent"],
            "secondary": s.get("secondary"),
            "pred": pred,
            "conf": round(float(conf), 4),
            "top2": debug.get("top_two", []),
        })
    n = len(records)
    correct = [r for r in records if r["pred"] == r["true"]]
    wrong = [r for r in records if r["pred"] != r["true"]]
    result = {
        "n": n,
        "acc": round(len(correct) / n, 4),
        "mean_conf_all": round(sum(r["conf"] for r in records) / n, 4),
        "mean_conf_correct": round(
            sum(r["conf"] for r in correct) / len(correct), 4) if correct else None,
        "mean_conf_wrong": round(
            sum(r["conf"] for r in wrong) / len(wrong), 4) if wrong else None,
        "per_class_f1": per_class_f1(records),
        "errors": [
            {"text": r["text"], "true": r["true"], "pred": r["pred"],
             "conf": r["conf"], "top2": r["top2"]}
            for r in wrong
        ],
        "records": records,
    }
    # group1 软指标
    if all("secondary" in s for s in samples) and samples and samples[0].get("secondary"):
        both_miss = [
            {"text": r["text"], "primary": r["true"], "secondary": r["secondary"],
             "pred": r["pred"], "conf": r["conf"]}
            for r in records
            if r["pred"] != r["true"] and r["pred"] != r["secondary"]
        ]
        soft_hit = sum(
            1 for r in records
            if r["pred"] == r["true"] or r["pred"] == r["secondary"])
        result["soft"] = {
            "soft_hit_rate": round(soft_hit / n, 4),
            "n_soft_hit": soft_hit,
            "n_strict_hit": len(correct),
            "both_miss": both_miss,
        }
    return result


def main():
    t0 = time.time()
    samples_by_group = load_samples()

    print("=" * 70)
    print("a11 阶段 3 OOD 压力实验 —— 两模型 × 四压力组 + 112 句参照组")
    print("=" * 70)

    all_results = {}
    for model_name, predictor in (
        ("textcnn", IntentPredictor.from_path("data/intent_model.pt", "data/vocab.json")),
        ("bert", BertIntentPredictor.from_path("data/models/intent_bert")),
    ):
        assert predictor is not None, f"{model_name} 加载失败"
        print(f"\n{'#' * 70}\n# 模型：{model_name}\n{'#' * 70}")
        model_res = {}
        for gname, samples in samples_by_group.items():
            res = evaluate(predictor, samples)
            model_res[gname] = res
            print(f"\n[{gname}] n={res['n']}  acc={res['acc']:.4f}  "
                  f"conf_all={res['mean_conf_all']:.3f}  "
                  f"conf_ok={res['mean_conf_correct']}  conf_err={res['mean_conf_wrong']}")
            if "soft" in res:
                print(f"  软指标(命中primary或secondary之一): "
                      f"{res['soft']['n_soft_hit']}/{res['n']} = "
                      f"{res['soft']['soft_hit_rate']:.4f} "
                      f"(严格 {res['soft']['n_strict_hit']}/{res['n']})")
            f1_items = "  ".join(
                f"{c.split('_')[0]}:{v['f1']:.2f}({v['support']})"
                for c, v in res["per_class_f1"].items())
            print(f"  逐类F1(支持数): {f1_items}")
            print(f"  错误 {len(res['errors'])} 条:")
            for e in res["errors"]:
                sec = f" secondary={e['secondary']}" if e.get("secondary") else ""
                top2 = ",".join(f"{n}:{c:.2f}" for n, c in e.get("top2", []))
                print(f"    「{e['text']}」 true={e['true']}{sec} "
                      f"pred={e['pred']} conf={e['conf']:.2f} top2=[{top2}]")
        all_results[model_name] = model_res

    # 汇总 JSON（records 全量保留，报告/后续分析可复用）
    (STRESS / "results" / "textcnn_results.json").write_text(
        json.dumps(all_results["textcnn"], ensure_ascii=False, indent=2), encoding="utf-8")
    (STRESS / "results" / "bert_results.json").write_text(
        json.dumps(all_results["bert"], ensure_ascii=False, indent=2), encoding="utf-8")

    # 紧凑 summary（不含 records）
    summary = {}
    for m, groups in all_results.items():
        summary[m] = {}
        for g, res in groups.items():
            slim = {k: v for k, v in res.items() if k != "records"}
            slim["errors"] = res["errors"]
            summary[m][g] = slim
    (STRESS / "results" / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'=' * 70}")
    print(f"TOTAL 耗时 {time.time() - t0:.1f}s —— 产物已写入 stress/results/")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

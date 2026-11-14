# -*- coding: utf-8 -*-
"""a13 批 OOD 压力评估：BERT + char-SVC 两口径 × 四压力组 + 参照组。

（a13 起 TextCNN 淘汰，不再评估；char-SVC 从 data/models/intent_svc/
正式产物冷加载，加载路径不依赖 torch —— 经 importlib 按文件路径载入
train_intent_svc 模块，绕开 src/ml/__init__.py 的 torch 依赖。）

只读使用：data/models/intent_bert/、data/models/intent_svc/、
data/nlu_eval.json（112 句参照组）、a11 stress 四组（126 句原句原样复用）。

每组指标：严格 acc、平均置信度（全体/判对/判错）、逐类 P/R/F1、错误清单
（conf + top2）、conf>=0.9 高置信错清单；group1 另含 primary/secondary 软命中。
特别核对项：G4 Pair B（COMPONENT_LOOKUP↔RULE_CHECK 18 句）与 RULE_CHECK
子集准确率、「帮我放大一下原理图画布」句判定与置信。

产物：stress/results/{bert,svc}_results.json、stress/results/summary.json
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from src.ml.intent_bert import BertIntentPredictor

PROJ = Path(".").resolve()
A11_STRESS = PROJ / "experiment_results" / "a11_intent_2026_11_13" / "stress"
OUT = PROJ / "experiment_results" / "a13_intent_2026_11_14" / "stress" / "results"

GROUPS = [
    ("reference_eval112", "data/nlu_eval.json"),
    ("group1_compound", A11_STRESS / "group1_compound.json"),
    ("group2_colloquial", A11_STRESS / "group2_colloquial.json"),
    ("group3_unseen", A11_STRESS / "group3_unseen.json"),
    ("group4_boundary", A11_STRESS / "group4_boundary.json"),
]

CANVAS_SENT = "帮我放大一下原理图画布"
PAIR_B_CLASSES = {"COMPONENT_LOOKUP", "RULE_CHECK"}


def load_svc_predictor():
    """按文件路径载入 train_intent_svc 模块（不触发 src/ml/__init__ → 无 torch）。"""
    mod_path = PROJ / "src" / "ml" / "train_intent_svc.py"
    before = set(sys.modules)
    spec = importlib.util.spec_from_file_location("train_intent_svc_fileload", mod_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    added = set(sys.modules) - before
    assert not any(m == "torch" or m.startswith("torch.") for m in added),         f"SVC 加载路径新增了 torch 依赖: {[m for m in added if 'torch' in m]}"
    return mod.SvcIntentPredictor.from_path(PROJ / "data" / "models" / "intent_svc")


def load_samples():
    return {name: json.loads(Path(p).read_text(encoding="utf-8"))
            for name, p in GROUPS}


def per_class_f1(records):
    stats = {}
    classes = sorted({r["true"] for r in records} | {r["pred"] for r in records})
    for c in classes:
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
        "high_conf_errors_ge0.9": [
            {"text": r["text"], "true": r["true"], "pred": r["pred"],
             "conf": r["conf"], "top2": r["top2"]}
            for r in wrong if r["conf"] >= 0.9
        ],
        "records": records,
    }
    if samples and samples[0].get("secondary"):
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


def special_checks(model_res, g4_texts):
    """G4 Pair B / RULE_CHECK 子集 / 画布句判定。"""
    checks = {}
    recs = [r for r in model_res.get("records_all", []) if r["text"] in g4_texts]
    pair_b = [r for r in recs if r["true"] in PAIR_B_CLASSES]
    rule_only = [r for r in pair_b if r["true"] == "RULE_CHECK"]
    comp_only = [r for r in pair_b if r["true"] == "COMPONENT_LOOKUP"]
    if pair_b:
        checks["g4_pair_b"] = {
            "n": len(pair_b),
            "acc": round(sum(r["pred"] == r["true"] for r in pair_b) / len(pair_b), 4),
            "rule_check_subset": {
                "n": len(rule_only),
                "acc": round(sum(r["pred"] == r["true"] for r in rule_only) / len(rule_only), 4) if rule_only else None,
                "records": rule_only,
            },
            "component_lookup_subset": {
                "n": len(comp_only),
                "acc": round(sum(r["pred"] == r["true"] for r in comp_only) / len(comp_only), 4) if comp_only else None,
            },
        }
    canvas = [r for r in model_res.get("records_all", [])
              if r["text"] == CANVAS_SENT]
    checks["canvas_sentence"] = canvas
    return checks


def main():
    t0 = time.time()
    samples_by_group = load_samples()

    print("=" * 70)
    print("a13 OOD 压力评估 —— BERT + char-SVC 两口径 × 四压力组 + 112 句参照组")
    print("=" * 70)

    # records 平铺一份供画布句检索
    all_results = {}
    for model_name, predictor in (
        ("bert", BertIntentPredictor.from_path("data/models/intent_bert")),
        ("svc", load_svc_predictor()),
    ):
        assert predictor is not None, f"{model_name} 加载失败"
        print(f"\n{'#' * 70}\n# 模型：{model_name}\n{'#' * 70}")
        model_res = {}
        flat_records = []
        for gname, samples in samples_by_group.items():
            res = evaluate(predictor, samples)
            flat_records.extend(res.pop("records"))
            model_res[gname] = res
            hc = res["high_conf_errors_ge0.9"]
            print(f"\n[{gname}] n={res['n']}  acc={res['acc']:.4f}  "
                  f"conf_all={res['mean_conf_all']:.3f}  "
                  f"conf_err={res['mean_conf_wrong']}  "
                  f"高置信错(conf>=0.9)={len(hc)}")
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
                top2 = ",".join(f"{n_}:{c:.2f}" for n_, c in e.get("top2", []))
                print(f"    「{e['text']}」 true={e['true']}{sec} "
                      f"pred={e['pred']} conf={e['conf']:.2f} top2=[{top2}]")
        model_res["records_all"] = flat_records
        g4_texts = {s_["text"] for s_ in samples_by_group["group4_boundary"]}
        model_res["checks"] = special_checks(model_res, g4_texts)
        print(f"\n[特别核对]")
        print(f"  画布句「{CANVAS_SENT}」: "
              + ("; ".join(f"{r['pred']} conf={r['conf']} top2={r['top2']}"
                           for r in model_res["checks"]["canvas_sentence"]) or "未找到"))
        pb = model_res["checks"].get("g4_pair_b", {})
        print(f"  G4 Pair B: {pb.get('acc')} ({pb.get('n')} 句) | "
              f"RULE_CHECK 子集 {pb.get('rule_check_subset', {}).get('acc')} "
              f"({pb.get('rule_check_subset', {}).get('n')} 句)")
        all_results[model_name] = model_res

    OUT.mkdir(parents=True, exist_ok=True)
    for m in ("bert", "svc"):
        res = {k: v for k, v in all_results[m].items() if k != "records_all"}
        (OUT / f"{m}_results.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {}
    for m, groups in all_results.items():
        summary[m] = {}
        for g, res in groups.items():
            if g in ("records_all", "checks"):
                continue
            slim = {k: v for k, v in res.items()
                    if k not in ("records",) and k != "errors"}
            slim["errors"] = res["errors"]
            summary[m][g] = slim
        summary[m]["checks"] = all_results[m]["checks"]
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'=' * 70}")
    print(f"TOTAL 耗时 {time.time() - t0:.1f}s —— 产物已写入 stress/results/")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

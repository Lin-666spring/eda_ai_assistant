# -*- coding: utf-8 -*-
"""Build comparison_report.json / .md for a11 phase-2 same-family baselines.

Reads (all read-only):
  baselines/results/{keyword,tfidf_word12_logreg,tfidf_char13_linearsvc,native_latency}.json
  data/nlu_train_report.json        (TextCNN a11: eval errors)
  data/intent_bert_train_report.json (BERT a11: eval per-class + errors)
  data/nlu_eval.json                (gold, to derive per-class support)
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(r"C:/Users/ASUS/Desktop/eda_ai_assistant")
BASE_DIR = (PROJECT_ROOT / "experiment_results" / "a11_intent_2026_11_13"
            / "baselines")
sys.path.insert(0, str(BASE_DIR))
from common import INTENT_ORDER


def load(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def textcnn_bert_f1(report: dict, gold: list[dict]) -> dict:
    """Per-class P/R/F1 from eval error list + gold support (exact)."""
    support = Counter(d["intent"] for d in gold)
    res = report["results"]
    errors = res["eval_set"]["errors"] if "eval_set" in res else res["errors"]
    fn = Counter(e["expected"] for e in errors)
    fp = Counter(e["predicted"] for e in errors)
    out = {}
    for cls, n in support.items():
        tp = n - fn.get(cls, 0)
        p = tp / (tp + fp.get(cls, 0)) if tp + fp.get(cls, 0) else 0.0
        r = tp / (tp + fn.get(cls, 0)) if tp + fn.get(cls, 0) else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        out[cls] = {"precision": round(p, 4), "recall": round(r, 4),
                    "f1": round(f1, 4), "support": n}
    return out


def macro(pc: dict) -> float:
    return round(sum(v["f1"] for v in pc.values()) / len(pc), 4)


def per_f1(m: dict, cls: str) -> float:
    return m["per_class"][cls]["f1"]


def main() -> int:
    gold = load(PROJECT_ROOT / "data" / "nlu_eval.json")
    kw = load(BASE_DIR / "results" / "keyword.json")
    lr = load(BASE_DIR / "results" / "tfidf_word12_logreg.json")
    svc = load(BASE_DIR / "results" / "tfidf_char13_linearsvc.json")
    lat = load(BASE_DIR / "results" / "native_latency.json")
    tcnn_rep = load(PROJECT_ROOT / "data" / "nlu_train_report.json")
    bert_rep = load(PROJECT_ROOT / "data" / "intent_bert_train_report.json")

    tcnn_pc = textcnn_bert_f1(tcnn_rep, gold)
    bert_pc = textcnn_bert_f1(bert_rep, gold)
    tcnn = {
        "short": "TextCNN", "in_repo": True,
        "name": "TextCNN（自训练, in-repo 现方案）",
        "val_accuracy": tcnn_rep["training"]["best_val_acc"],
        "eval_accuracy": tcnn_rep["results"]["eval_set"]["accuracy"],
        "eval_errors": len(tcnn_rep["results"]["eval_set"]["errors"]),
        "per_class": tcnn_pc, "macro_f1": macro(tcnn_pc),
        "params": lat["textcnn"]["params"],
        "artifact_mb": round(lat["textcnn"]["artifact_bytes"] / 1024 / 1024, 3),
        "latency_ms": lat["textcnn"]["latency_ms_per_sentence"],
        "precision": lat["textcnn"]["precision"],
        "runtime": lat["textcnn"]["runtime"],
        "notes": "2层Conv1D+FC, best epoch 15; 训练约12s(torch CPU); 校准T=1.0721",
    }
    bert = {
        "short": "BERT", "in_repo": True,
        "name": "Rbt3 BERT（微调+ONNX, in-repo 现方案）",
        "val_accuracy": bert_rep["training"]["best_val_acc"],
        "eval_accuracy": bert_rep["results"]["eval_acc"],
        "eval_errors": len(bert_rep["results"]["errors"]),
        "per_class": bert_pc, "macro_f1": macro(bert_pc),
        "params": lat["bert_onnx"]["params_est"],
        "artifact_mb": round(lat["bert_onnx"]["artifact_bytes"] / 1024 / 1024, 2),
        "latency_ms": lat["bert_onnx"]["latency_ms_per_sentence"],
        "precision": lat["bert_onnx"]["precision"],
        "runtime": lat["bert_onnx"]["runtime"],
        "notes": "rbt3 6层, fp16 ONNX; 训练约6min; 内置校准T=1.05, ECE 0.0277",
    }
    kw_n_params = kw["n_keywords"] * 2
    keyword = {
        "short": "Keyword", "in_repo": False,
        "name": "关键词/规则匹配（自动提取400词+人工微调）",
        "val_accuracy": kw["val_accuracy"],
        "eval_accuracy": kw["eval"]["accuracy"],
        "eval_errors": len(kw["eval"]["errors"]),
        "per_class": kw["eval"]["per_class"], "macro_f1": kw["eval"]["macro_f1"],
        "params": kw_n_params, "artifact_mb": None,
        "latency_ms": kw["latency_ms_per_sentence"],
        "precision": "—", "runtime": "纯Python",
        "notes": f"{kw['n_keywords']}关键词(自动400+人工微调30条), 零训练, "
                 f"zero-hit回退{kw.get('n_zero_hit_fallback_eval')}/112句, 人工微调仅用val",
    }
    lr_ent = {
        "short": "TFIDF-LR", "in_repo": False,
        "name": "TF-IDF word1-2gram + LogisticRegression",
        "val_accuracy": lr["val_accuracy"],
        "eval_accuracy": lr["eval"]["accuracy"],
        "eval_errors": len(lr["eval"]["errors"]),
        "per_class": lr["eval"]["per_class"], "macro_f1": lr["eval"]["macro_f1"],
        "params": lr["nnz_weights"], "artifact_mb": None,
        "latency_ms": lr["latency_ms_per_sentence"],
        "precision": "fp32", "runtime": "sklearn",
        "notes": f"jieba分词, {lr['n_features']}特征, C={lr['best_C']}(val选择), "
                 f"训练{lr['fit_seconds']}s",
    }
    svc_ent = {
        "short": "TFIDF-SVC", "in_repo": False,
        "name": "TF-IDF char1-3gram + LinearSVC",
        "val_accuracy": svc["val_accuracy"],
        "eval_accuracy": svc["eval"]["accuracy"],
        "eval_errors": len(svc["eval"]["errors"]),
        "per_class": svc["eval"]["per_class"], "macro_f1": svc["eval"]["macro_f1"],
        "params": svc["nnz_weights"], "artifact_mb": None,
        "latency_ms": svc["latency_ms_per_sentence"],
        "precision": "fp32", "runtime": "sklearn",
        "notes": f"字符级1-3gram, {svc['n_features']}特征, C={svc['best_C']}(val选择), "
                 f"训练{svc['fit_seconds']}s; softmax(决策值)置信度未校准",
    }
    methods = [tcnn, bert, keyword, lr_ent, svc_ent]

    # ---- error overlap ----
    err_texts = {
        "TextCNN": {e["text"] for e in tcnn_rep["results"]["eval_set"]["errors"]},
        "BERT": {e["text"] for e in bert_rep["results"]["errors"]},
        "Keyword": {e["text"] for e in kw["eval"]["errors"]},
        "TFIDF-LR": {e["text"] for e in lr["eval"]["errors"]},
        "TFIDF-SVC": {e["text"] for e in svc["eval"]["errors"]},
    }
    names = list(err_texts)
    pairs = {}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            inter = sorted(err_texts[a] & err_texts[b])
            if inter:
                pairs[f"{a}|{b}"] = inter
    all5 = set.intersection(*err_texts.values())
    repo_common = err_texts["TextCNN"] & err_texts["BERT"]
    base_union = err_texts["Keyword"] | err_texts["TFIDF-LR"] | err_texts["TFIDF-SVC"]

    # ---- advantage / disadvantage axes (best-vs-best per class) ----
    axis_rows = []
    for cls in INTENT_ORDER:
        repo_best = max(per_f1(tcnn, cls), per_f1(bert, cls))
        repo_best_by = ("TextCNN" if per_f1(tcnn, cls) >= per_f1(bert, cls)
                        else "BERT")
        repo_worst = min(per_f1(tcnn, cls), per_f1(bert, cls))
        bl = {m["short"]: m["per_class"][cls]["f1"]
              for m in methods if not m["in_repo"]}
        bl_best = max(bl.values())
        bl_best_by = max(bl, key=bl.get)
        axis_rows.append({
            "class": cls, "support": tcnn_pc[cls]["support"],
            "repo_best": round(repo_best, 4), "repo_best_by": repo_best_by,
            "repo_worst": round(repo_worst, 4),
            "baseline_best": round(bl_best, 4), "baseline_best_by": bl_best_by,
            "baseline_best_f1s": {k: round(v, 4) for k, v in bl.items()},
            "repo_minus_baseline_best": round(repo_best - bl_best, 4),
            "verdict": ("repo_win" if repo_best - bl_best >= 0.08 else
                        "baseline_win" if bl_best - repo_best >= 0.03 else
                        "close"),
        })
    repo_wins = [r for r in axis_rows if r["verdict"] == "repo_win"]
    base_wins = [r for r in axis_rows if r["verdict"] == "baseline_win"]
    close = [r for r in axis_rows if r["verdict"] == "close"]

    diff = {}
    for b in (keyword, lr_ent, svc_ent):
        diff[b["short"]] = {
            cls: {
                "vs_TextCNN": round(per_f1(b, cls) - per_f1(tcnn, cls), 4),
                "vs_BERT": round(per_f1(b, cls) - per_f1(bert, cls), 4),
            } for cls in INTENT_ORDER
        }

    report = {
        "meta": {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "batch": "a11 阶段2: 同类型方向对比实验（3 个轻量基线 vs TextCNN/BERT）",
            "protocol": "train=nlu_train_train.json(1391) / 模型选择与人工微调只用 nlu_train_val.json(156) / "
                        "评估=nlu_eval.json(112句, 与模板库零逐字重叠的纯OOD口径), random_state=42",
            "env_note": "本批新装依赖: scikit-learn 1.9.1, jieba 0.42.1 (仅 baselines 使用, src/ 与 data/ 未改动)",
            "reference_numbers": {"TextCNN": 0.8661, "BERT": 0.9375,
                                  "source": "experiment_results/a11_intent_2026_11_13/subagent_training_summary.md"},
        },
        "overall": methods,
        "per_class_f1": {m["short"]: m["per_class"] for m in methods},
        "per_class_f1_diff_vs_repo": diff,
        "axis_rows": axis_rows,
        "advantage_disadvantage_axes": {
            "verdict_rule": "repo_win: 类内两in-repo最优F1 − 基线最优F1 ≥ +0.08; "
                            "baseline_win: 基线最优F1 − 两in-repo最优F1 ≥ +0.03; 其余 close",
            "repo_significantly_wins": repo_wins,
            "baselines_win": base_wins,
            "close": close,
        },
        "error_overlap": {
            "n_common_to_all_five": len(all5),
            "common_texts": sorted(all5),
            "pairwise_intersections": pairs,
            "per_method_error_counts": {k: len(v) for k, v in err_texts.items()},
            "repo_two_model_common_errors": sorted(repo_common),
            "baseline_union_errors": sorted(base_union),
            "n_baseline_union": len(base_union),
        },
        "cost_comparison": {
            "note": "延迟=112句逐句循环均值(预热后); BERT/TextCNN 实测复现官方 eval 数字 0.9375/0.8661 后才计时",
            "train_time": {"TextCNN": "约12s (torch CPU, 25 epochs)",
                           "BERT": "约6min (rbt3 微调, 20 epochs 早停)",
                           "Keyword": "0s (纯规则)",
                           "TFIDF-LR": f"{lr['fit_seconds']}s (C 网格另计, 每次<0.5s)",
                           "TFIDF-SVC": f"{svc['fit_seconds']}s (C 网格另计, 每次<0.5s)"},
            "params": {m["short"]: m["params"] for m in methods},
            "artifact_mb": {m["short"]: m["artifact_mb"] for m in methods},
            "latency_ms_per_sentence": {m["short"]: m["latency_ms"] for m in methods},
        },
        "artifacts": {
            "scripts": [str(BASE_DIR / f) for f in (
                "common.py", "baseline_keyword.py", "baseline_tfidf_lr.py",
                "baseline_tfidf_svc.py", "measure_native_latency.py",
                "build_comparison.py")],
            "results": [str(BASE_DIR / "results" / f) for f in (
                "keyword.json", "tfidf_word12_logreg.json",
                "tfidf_char13_linearsvc.json", "native_latency.json")],
            "logs": str(BASE_DIR / "logs"),
        },
    }

    out_json = BASE_DIR / "comparison_report.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # ---------------- markdown ----------------
    def fmt(x, nd=4):
        return f"{x:.{nd}f}" if isinstance(x, (int, float)) else ("—" if x is None else str(x))

    def sgn(x):
        return f"+{x:.4f}" if x >= 0 else f"{x:.4f}"

    L = []
    L.append("# A-11 阶段2：同类型轻量意图分类基线对比报告")
    L.append("")
    L.append(f"- 生成时间：{report['meta']['generated_at']}")
    L.append(f"- 协议：{report['meta']['protocol']}")
    L.append(f"- 环境：{report['meta']['env_note']}")
    L.append("- 上游基线数字：TextCNN 0.8661 / BERT 0.9375（a11 阶段1 汇总）")
    L.append("")
    L.append("## 1. 总表（eval 112 句纯 OOD）")
    L.append("")
    L.append("| 方法 | val acc | eval acc | 错误数 | macro-F1 | 参数量(权重/非零系数) | 产物大小 | 单句延迟 | 训练耗时 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    train_time = report["cost_comparison"]["train_time"]
    for m in methods:
        size_s = f"{m['artifact_mb']} MB" if m["artifact_mb"] is not None else "~0(内存对象)"
        L.append(f"| **{m['short']}** | {fmt(m['val_accuracy'])} | **{fmt(m['eval_accuracy'])}** "
                 f"| {m['eval_errors']} | {fmt(m['macro_f1'])} | {m['params']:,} | {size_s} "
                 f"| {m['latency_ms']} ms | {train_time[m['short']]} |")
    L.append("")
    L.append("参数量口径：TextCNN=全部权重(244,298)；BERT=fp16 ONNX 字节/2(≈38.5M)；"
             "TFIDF=非零系数个数；Keyword=关键词条目×2。延迟=112 句逐句循环均值（预热后），"
             "BERT/TextCNN 实测复现官方 eval 数字（0.9375/0.8661）后才计时。")
    L.append("")
    L.append("## 2. 逐类 F1")
    L.append("")
    L.append("| 类别 | 支持数 | TextCNN | BERT | Keyword | TFIDF-LR | TFIDF-SVC |")
    L.append("|---|---|---|---|---|---|---|")
    for cls in INTENT_ORDER:
        sup = tcnn_pc[cls]["support"]
        cells = " | ".join(fmt(m["per_class"][cls]["f1"]) for m in methods)
        L.append(f"| {cls} | {sup} | {cells} |")
    L.append("| **macro-F1** | 112 | " + " | ".join(fmt(m["macro_f1"]) for m in methods) + " |")
    L.append("")
    L.append("## 3. 基线逐类 F1 差值（基线 − in-repo 方案）")
    L.append("")
    for b in (keyword, lr_ent, svc_ent):
        L.append(f"**{b['name']}**")
        L.append("")
        L.append("| 类别 | vs TextCNN | vs BERT |")
        L.append("|---|---|---|")
        for cls in INTENT_ORDER:
            d = diff[b["short"]][cls]
            L.append(f"| {cls} | {sgn(d['vs_TextCNN'])} | {sgn(d['vs_BERT'])} |")
        L.append("")
    L.append("## 4. 错误句重叠")
    L.append("")
    L.append(f"- 五法共同错句：{len(all5)} 条"
             + (" —— " + "、".join(f"「{t}」" for t in sorted(all5)) if all5 else ""))
    L.append(f"- TextCNN∩BERT 共同错句：{len(repo_common)} 条"
             + (" —— " + "、".join(f"「{t}」" for t in sorted(repo_common)) if repo_common else ""))
    L.append(f"- 三基线错误句并集：{len(base_union)} 条（comparison_report.json 里有全清单）")
    L.append("")
    L.append("| 方法 | 错误句数 |")
    L.append("|---|---|")
    for k, v in report["error_overlap"]["per_method_error_counts"].items():
        L.append(f"| {k} | {v} |")
    L.append("")
    L.append("## 5. 优势轴 / 劣势轴（按类，best-vs-best）")
    L.append("")
    L.append(f"判定规则：{report['advantage_disadvantage_axes']['verdict_rule']}")
    L.append("")
    L.append("### 5.1 in-repo 学习方案显著赢的类")
    L.append("")
    L.append("| 类别 | in-repo 最优 | 由谁 | 基线最优 | 由谁 | 领先幅度 |")
    L.append("|---|---|---|---|---|---|")
    for r in repo_wins:
        L.append(f"| {r['class']} | {r['repo_best']:.4f} | {r['repo_best_by']} "
                 f"| {r['baseline_best']:.4f} | {r['baseline_best_by']} "
                 f"| {sgn(r['repo_minus_baseline_best'])} |")
    if not repo_wins:
        L.append("| （无） | | | | | |")
    L.append("")
    L.append("### 5.2 基线追平或反超的类")
    L.append("")
    L.append("| 类别 | TextCNN | BERT | Keyword | TFIDF-LR | TFIDF-SVC | 基线最优 − in-repo最优 |")
    L.append("|---|---|---|---|---|---|---|")
    for r in base_wins:
        f = r["baseline_best_f1s"]
        L.append(f"| {r['class']} | {per_f1(tcnn, r['class']):.4f} | {per_f1(bert, r['class']):.4f} "
                 f"| {f.get('Keyword', 0):.4f} | {f.get('TFIDF-LR', 0):.4f} | {f.get('TFIDF-SVC', 0):.4f} "
                 f"| {sgn(-r['repo_minus_baseline_best'])} |")
    if not base_wins:
        L.append("| （无） | | | | | | |")
    L.append("")
    L.append("### 5.3 接近的类（差距小于判定阈值）")
    L.append("")
    L.append("| 类别 | in-repo 最优 | 基线最优 | 差距 |")
    L.append("|---|---|---|---|")
    for r in close:
        L.append(f"| {r['class']} | {r['repo_best']:.4f} | {r['baseline_best']:.4f} "
                 f"| {sgn(r['repo_minus_baseline_best'])} |")
    L.append("")
    L.append("## 6. 参数量 / 推理成本量级对比")
    L.append("")
    L.append("| 方法 | 参数量 | 相对 BERT | 单句延迟 | 相对 BERT | 产物大小 |")
    L.append("|---|---|---|---|---|---|")
    bert_params = bert["params"]
    bert_lat = bert["latency_ms"]
    for m in methods:
        L.append(f"| {m['short']} | {m['params']:,} | 1/{bert_params // m['params']} "
                 f"| {m['latency_ms']} ms | 1/{bert_lat / m['latency_ms']:.0f} "
                 f"| {fmt(m['artifact_mb'], 2) if m['artifact_mb'] is not None else '~0'} |")
    L.append("")
    L.append("## 7. 小结")
    L.append("")
    L.append("### 本方案（TextCNN/BERT 模板学习）的优势轴")
    L.append("")
    L.append("1. **语义边界类显著占优**：BOM_ANALYSIS BERT F1 0.9565 vs 基线最优 0.8333（+0.1232）、"
             "RULE_CHECK BERT 0.9091 vs SVC 0.8182（+0.0909）、TEXT_CHAT BERT 0.9524 vs 0.8696（+0.0828）。"
             "这三类的判别依赖「查询意图 vs 分析意图」的语义框架（如『BOM里有没有报价异常的元件』是健康类不是分析类），"
             "纯词面特征解决不了。")
    L.append("2. **对未见措辞的鲁棒性**：关键词法在 RULE_CHECK 上 F1 仅 0.4706（TextCNN 0.7692 / BERT 0.9091），"
             "112 句中 7 句零关键词命中被迫回退多数类；『执行一次完整的设计规则检查』『帮我确认一下爬电距离是否满足安规』"
             "这类换说法句子只有学习模型接得住。")
    L.append("3. **置信度可校准、可驱动降级机制**：BERT 内置温度校准（T=1.05, ECE 0.0277），TextCNN 校准 T=1.0721；"
             "SVC 的 softmax(决策值) 不是概率，Keyword 的 softmax 分数里 0.1 就是「零证据」占位。"
             "引擎的低置信度转人工/OOD 阈值机制建立在学习方案的校准概率上。")
    L.append("4. **错误更可检测**：BERT 7 个错误置信度 0.47–0.92、多数 <0.8；关键词法多个错误自带 0.98+ 假高置信"
             "（如『ESP32的datasheet发我一份』→REPORT_GEN conf 0.9733、『帮我定制一条检查差分线等长的规则』→RULE_CHECK conf 0.9855），线上更难拦截。")
    L.append("")
    L.append("### 本方案的劣势轴（基线给出的警示）")
    L.append("")
    L.append("1. **成本差 2~6 个数量级**：BERT 38.5M 参数 / 73.5MB / 4.35ms 每句，"
             "TFIDF-SVC 只有 42,600 个非零系数 / 0.0012ms（约 3600 倍延迟差）、训练 0.06s vs 6 分钟；"
             "Keyword 约 429 个条目、零训练（0.065ms）。低配 CPU/离线场景基线性价比碾压。")
    L.append("2. **LOCAL_ONLY/COMPONENT_LOOKUP/REPORT_GEN 被线性模型反超**：LOCAL_ONLY TFIDF-LR/SVC F1 0.9565 "
             "vs BERT 0.8421（+0.1144）、TextCNN 0.9000；COMPONENT_LOOKUP LR 0.9091 vs TextCNN 0.7000（+0.2091）、"
             "BERT 0.8696（+0.0395）；REPORT_GEN LR/SVC 1.0000 vs TextCNN 0.9167。词汇区分度高的类（页面/文件/版本号、"
             "型号+参数查询、报告导出动词）不需要深度模型，模板覆盖在这些类反而欠拟合。")
    L.append("3. **TextCNN 在 4 个类连轻量基线都不如**：COMPONENT_LOOKUP 0.7000（LR 0.9091）、"
             "RULE_CHECK 0.7692（SVC 0.8182）、BOM_ANALYSIS 0.8000（SVC 0.8333）、BOM_HEALTH 0.8571"
             "（SVC 0.9524）。a11 阶段1 错例最集中的 COMPONENT_LOOKUP 参数问句族，"
             "恰是一个 TF-IDF 线性模型就能吃掉的族。")
    L.append("4. **五法共同错句 1 条暴露词面方法的公共盲区**：「看看这份BOM的构成合不合理」（BOM_ANALYSIS）"
             "被五个方法判成四个不同错误方向——TextCNN→REPORT_GEN、BERT→PCB_ANALYSIS(0.78)、"
             "Keyword→REPORT_GEN(0.30)、LR→BOM_HEALTH(0.24)、SVC→PCB_ANALYSIS(0.17)；"
             "『BOM+评价性问句』缺对象级锚点时（分析的是BOM还是板子），词面特征（深浅皆可）无解，"
             "需模板定向补强或语义级特征。")
    L.append("5. **维护性反证**：关键词基线即便有 val 驱动的 30 条人工微调（429 词条），eval 0.7589 仍是全场最低，"
             "且每扩一类意图需人工补词；学习方案靠模板再生成即可整体抬升"
             "（a11 阶段1 已验证：+26 模板 → val 0.9295）。")
    L.append("")
    L.append("### 结论")
    L.append("")
    L.append("在 112 句纯 OOD 口径下：BERT (0.9375) > TFIDF-SVC (0.9107) > TFIDF-LR (0.8929) > "
             "TextCNN (0.8661) > Keyword (0.7589)。BERT 仍是最强单模型，但 char 1-3gram + LinearSVC 以 "
             "~1/900 的参数量、~1/3600 的延迟达到 BERT−2.7pt、超过 TextCNN +4.5pt，"
             "是极具性价比的 fallback / 端上兜底选项（−2.7pt 换 ~1/900 参数、~1/3600 延迟）；TextCNN 的保留价值在 LOCAL_ONLY 0.9000 与 0.94MB 体积（BERT 的 1/78），"
             "其 COMPONENT_LOOKUP/RULE_CHECK 弱类应优先借鉴 TF-IDF 词级/字符级 n-gram 特征做特征层增强。")
    L.append("")

    out_md = BASE_DIR / "comparison_report.md"
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    print(f"[done] wrote {out_json}")
    print(f"[done] wrote {out_md}")
    print(f"[info] common errors to all five: {len(all5)} -> {sorted(all5)}")
    print(f"[info] repo-win: {[r['class'] for r in repo_wins]}")
    print(f"[info] baseline-win: {[r['class'] for r in base_wins]}")
    print(f"[info] close: {[r['class'] for r in close]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

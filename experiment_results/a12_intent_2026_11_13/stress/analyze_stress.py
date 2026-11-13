# -*- coding: utf-8 -*-
"""a11 阶段 3：压力结果深挖分析（只读 results/*.json，只读推理产物）。

计算报告所需的二次切分：
  1) group1 尾句偏置：pred==primary / pred==secondary / 双落空 计数
  2) group4 每易混对 × 两侧 逐对准确率
  3) 全压力组高置信错误（conf ≥ 0.90）清单
  4) 逐类 F1 相对参照组（112 句）的增量（放大/萎缩视图）
"""
import json
from pathlib import Path

A11_STRESS = Path("experiment_results/a11_intent_2026_11_13/stress")
STRESS = Path("experiment_results/a12_intent_2026_11_13/stress")

results = {
    m: json.loads((STRESS / "results" / f"{m}_results.json").read_text(encoding="utf-8"))
    for m in ("textcnn", "bert")
}

print("=" * 72)
print("0) 总览表（acc / 错误数 / 平均conf / 错误平均conf）")
print("=" * 72)
groups = ["reference_eval112", "group1_compound", "group2_colloquial",
          "group3_unseen", "group4_boundary"]
for g in groups:
    line = f"{g:20s}"
    for m in results:
        r = results[m][g]
        line += f" | {m}: acc={r['acc']:.4f} err={len(r['errors'])} " \
                f"conf={r['mean_conf_all']:.3f}/{r['mean_conf_wrong']}"
    print(line)

print()
for m in results:
    print("=" * 72)
    print(f"1) group1 尾句偏置（{m}）：primary=句首主动作, secondary=句尾动作")
    print("=" * 72)
    recs = results[m]["group1_compound"]["records"]
    p_hit = s_hit = miss = 0
    for r in recs:
        if r["pred"] == r["true"]:
            p_hit += 1
        elif r["pred"] == r.get("secondary"):
            s_hit += 1
        else:
            miss += 1
    n = len(recs)
    print(f"  pred==primary(严格命中): {p_hit}/{n} = {p_hit/n:.2f}")
    print(f"  pred==secondary(只跟住尾句): {s_hit}/{n} = {s_hit/n:.2f}")
    print(f"  双落空: {miss}/{n}")
    if "soft" in results[m]["group1_compound"]:
        s = results[m]["group1_compound"]["soft"]
        print(f"  软指标(至少命中一个): {s['n_soft_hit']}/{n} = {s['soft_hit_rate']:.2f}"
              f"  双落空清单:")
        for e in s["both_miss"]:
            print(f"    「{e['text']}」 primary={e['primary']} secondary={e['secondary']} "
                  f"pred={e['pred']} conf={e['conf']:.2f}")

print()
for m in results:
    print("=" * 72)
    print(f"2) group4 每易混对 × 每侧 准确率（{m}）")
    print("=" * 72)
    recs = results[m]["group4_boundary"]["records"]
    pair_names = {"A": "LOCAL_ONLY vs COMPONENT_LOOKUP",
                  "B": "COMPONENT_LOOKUP vs RULE_CHECK",
                  "C": "BOM_HEALTH vs BOM_ANALYSIS"}
    pair_of = {r["text"]: r["true"] for r in recs}
    import json as _json
    boundary = _json.loads((A11_STRESS / "group4_boundary.json").read_text(encoding="utf-8"))
    pair_by_text = {s["text"]: s["pair"] for s in boundary}
    for pk in "ABC":
        sub = [r for r in recs if pair_by_text[r["text"]] == pk]
        ok = sum(1 for r in sub if r["pred"] == r["true"])
        print(f"  Pair {pk} [{pair_names[pk]}]: {ok}/{len(sub)} = {ok/len(sub):.2f}")
        for cls in sorted({r["true"] for r in sub}):
            ss = [r for r in sub if r["true"] == cls]
            okc = sum(1 for r in ss if r["pred"] == r["true"])
            preds = ", ".join(f"{r['pred']}({r['conf']:.2f})"
                              for r in ss if r["pred"] != r["true"])
            print(f"    {cls:20s}: {okc}/{len(ss)}"
                  + (f"  错→ {preds}" if preds else ""))

print()
for m in results:
    print("=" * 72)
    print(f"3) 高置信错误 conf>=0.90（{m}，四压力组）")
    print("=" * 72)
    for g in groups[1:]:
        for e in results[m][g]["errors"]:
            if e["conf"] >= 0.90:
                print(f"  [{g}] 「{e['text']}」 true={e['true']} "
                      f"pred={e['pred']} conf={e['conf']:.2f}")

print()
print("=" * 72)
print("4) 逐类 F1：压力组 - 参照组 增量（正=保持/放大优势，负=被压力击穿）")
print("=" * 72)
for m in results:
    print(f"\n[{m}]")
    ref = results[m]["reference_eval112"]["per_class_f1"]
    for g in groups[1:]:
        cur = results[m][g]["per_class_f1"]
        deltas = []
        for c, v in ref.items():
            f1_cur = cur.get(c, {}).get("f1", 0.0)
            d = f1_cur - v["f1"]
            deltas.append(f"{c.split('_')[0]}:{d:+.2f}")
        mean_ref = sum(v["f1"] for v in ref.values()) / len(ref)
        mean_cur = (sum(v["f1"] for v in cur.values()) / len(cur)) if cur else 0.0
        print(f"  {g:20s} macroF1 {mean_ref:.2f}→{mean_cur:.2f} ({mean_cur-mean_ref:+.2f})  "
              + "  ".join(deltas))

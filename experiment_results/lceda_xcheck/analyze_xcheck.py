# -*- coding: utf-8 -*-
"""交叉对检分析：本项目引擎 vs 立创EDA专业版DRC（78板 + xd01阳性对照）。

输入: manifest.json + ours_baseline.json + lceda_drc_full/xNN.json（全量条目）
输出: xcheck_report.md + xcheck_summary.json

立创条目结构（实测）:
  item = {"name": <类别>, "list": [{"name": <子类型>, "list": [<实例>]}]}
  实例字段: errorType / errorObjType / ruleName / ruleTypeName / obj1...
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent

# 本项目规则名 → 是否与立创DRC存在重叠（几何/布局判定类候选）
OUR_OVERLAP_RULES = {
    "信号线宽度检查", "电源线载流检查", "走线锐角检查", "过孔密度检查",
    "3W串扰间距检查", "走线板边间距检查", "差分对间距检查", "安装孔禁区检查",
    "板边间距检查", "元件间距检查", "去耦电容距离检查", "晶振布局检查",
    "连接器边沿布局检查", "温度敏感元件布局检查", "走线直角检查",
}

# 立创类别/子类型 → 本项目对应规则（重叠域映射，None=本项目无对应）
LC_TO_OUR = {
    ("Differential Pair Error", None): "差分对间距检查",
    ("Physical Error", "Track"): None,          # ruleName 区分: POWER↔电源线载流, copperThickness*↔信号线宽度
    ("Clearance Error", "Track to Track"): "3W串扰间距检查",
    ("Clearance Error", "Track to Board Outline"): "走线板边间距检查",
    ("Clearance Error", "Pad to Pad"): "元件间距检查",
    ("Clearance Error", "Pad to Board Outline"): "板边间距检查",
    ("Clearance Error", "Via to ..."): None,
    ("Clearance Error in the same footprint", None): None,
}


def parse_items(items: list) -> list[dict]:
    """展平一条板子的立创条目为实例级记录。"""
    out = []
    for it in items:
        if not isinstance(it, str):
            out.append({"cat": "<nonstr>", "sub": "", "rule": "", "raw": str(it)[:120]})
            continue
        try:
            j = json.loads(it)
        except json.JSONDecodeError:
            out.append({"cat": "<unparsed>", "sub": "", "rule": "", "raw": it[:120]})
            continue
        for sub in j.get("list", []):
            for v in sub.get("list", []):
                out.append({
                    "cat": j.get("name", "?"),
                    "sub": sub.get("name", "?"),
                    "rule": str(v.get("ruleName", "?")),
                    "obj": str(v.get("obj1", {}).get("suffix", ""))[:60] if isinstance(v.get("obj1"), dict) else "",
                })
    return out


def main() -> None:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    ours = json.loads((HERE / "ours_baseline.json").read_text(encoding="utf-8"))["boards"]
    full_dir = HERE / "lceda_drc_full"

    rows = []
    lc_inst_total = Counter()   # (cat, sub, rule) → 实例数
    lc_boards_hit = Counter()   # (cat, sub, rule) → 命中板数
    for short in sorted(manifest):
        src = manifest[short]["source"]
        o = ours.get(src, {})
        our_vs = o.get("violations", []) if o.get("ok") else []
        our_rules = Counter(v["rule"] for v in our_vs)
        our_overlap_n = sum(n for r, n in our_rules.items() if r in OUR_OVERLAP_RULES)

        lf = full_dir / f"{short}.json"
        if not lf.exists():
            lf = HERE / "lceda_drc_raw" / f"{short}.json"
        lc = json.loads(lf.read_text(encoding="utf-8")) if lf.exists() else {"ok": False, "error": "missing"}
        insts = parse_items(lc.get("items", [])) if lc.get("ok") else []
        for i in insts:
            lc_inst_total[(i["cat"], i["sub"], i["rule"])] += 1
        for key in {(i["cat"], i["sub"], i["rule"]) for i in insts}:
            lc_boards_hit[key] += 1
        rows.append({
            "short": short, "source": src[:44],
            "ours_n": o.get("n") or 0, "ours_overlap_n": our_overlap_n,
            "ours_own_n": (o.get("n") or 0) - our_overlap_n,
            "lceda_n": lc.get("n") if lc.get("ok") else None,
            "lceda_insts": len(insts),
            "our_rules": dict(our_rules),
            "lceda_inst_detail": [f'{i["cat"]}/{i["sub"]}/{i["rule"]}' for i in insts],
        })

    # 重叠域一致性：立创报出的 (cat,sub,rule) 在同板本项目对应规则是否也触发
    overlap_pairs = []
    for (cat, sub, rule), cnt in lc_inst_total.most_common():
        our_rule = None
        if cat == "Physical Error" and rule == "POWER":
            our_rule = "电源线载流检查"
        elif cat == "Physical Error" and str(rule).startswith("copperThickness"):
            our_rule = "信号线宽度检查"
        elif cat == "Differential Pair Error":
            our_rule = "差分对间距检查"
        else:
            our_rule = LC_TO_OUR.get((cat, sub)) or LC_TO_OUR.get((cat, None))
        boards_hit = lc_boards_hit[(cat, sub, rule)]
        both = sum(
            1 for r in rows
            if any(d.startswith(f"{cat}/{sub}/{rule}") for d in r["lceda_inst_detail"])
            and our_rule and r["our_rules"].get(our_rule)
        ) if our_rule else 0
        overlap_pairs.append({
            "cat": cat, "sub": sub, "rule": rule, "insts": cnt, "boards": boards_hit,
            "our_rule": our_rule, "both_fire_boards": both,
        })

    ours_total = sum(r["ours_n"] for r in rows)
    ours_overlap_total = sum(r["ours_overlap_n"] for r in rows)
    both_zero = sum(1 for r in rows if r["ours_n"] == 0 and (r["lceda_insts"] == 0))
    lc_pos = [r for r in rows if r["lceda_insts"] > 0]

    # 本项目规则实例合计（78板）
    rule_total: Counter = Counter()
    for row in rows:
        for rr, nn in row["our_rules"].items():
            rule_total[rr] += nn


    summary = {
        "boards": len(rows),
        "ours_total": ours_total, "ours_overlap_total": ours_overlap_total,
        "ours_own_total": ours_total - ours_overlap_total,
        "lceda_item_boards": len(lc_pos), "lceda_inst_total": sum(lc_inst_total.values()),
        "both_zero_boards": both_zero,
        "lceda_inventory": [
            {"cat": k[0], "sub": k[1], "rule": k[2], "insts": v, "boards": lc_boards_hit[k]}
            for k, v in lc_inst_total.most_common()
        ],
        "overlap_pairs": overlap_pairs,
    }
    (HERE / "xcheck_summary.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")

    md = [
        "# 立创DRC × 本项目引擎 交叉对检（78板）", "",
        f"- 本项目引擎：{summary['ours_total']} 条违规（重叠域候选规则 {summary['ours_overlap_total']}，"
        f"独有域 {summary['ours_own_total']}）",
        f"- 立创DRC：{summary['lceda_item_boards']} 板报出，共 {summary['lceda_inst_total']} 实例；"
        f"双侧均零：{both_zero} 板",
        "", "## 立创条目清单（类别/子类型/ruleName）", "",
        "| 类别 | 子类型 | ruleName | 实例 | 板数 | 本项目对应规则 | 同板双报 |",
        "|---|---|---|---|---|---|---|",
    ] + [
        f"| {p['cat']} | {p['sub']} | {p['rule']} | {p['insts']} | {p['boards']} | {p['our_rule'] or '—'} | {p['both_fire_boards']} |"
        for p in overlap_pairs
    ] + [
        "", "## 本项目引擎规则TOP（78板合计，标*为重叠域候选）", "",
    ] + [
        f"- {r}: {n}" + ("*" if r in OUR_OVERLAP_RULES else "")
        for r, n in sorted(
            ((r, n) for r, n in rule_total.items()), key=lambda kv: -kv[1]
        )[:20]
    ] + [
        "", "## 正板（立创报出）明细", "",
    ] + [
        f"- {r['short']} {r['source']}: 立创{r['lceda_insts']}实例 {'; '.join(sorted(set(r['lceda_inst_detail']))[:4])} | "
        f"本项目 {r['ours_n']} 条（重叠域 {r['ours_overlap_n']}）"
        for r in lc_pos
    ]
    (HERE / "xcheck_report.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("lceda_inventory", "overlap_pairs")},
                     ensure_ascii=False, indent=2))
    print("[OUT]", HERE / "xcheck_report.md")


if __name__ == "__main__":
    main()

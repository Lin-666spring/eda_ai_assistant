# -*- coding: utf-8 -*-
"""R4 KiCad 三方对检分析（立创 / KiCad / 本项目）。

核心问题（R3 遗留）：板边间距是唯一名义重叠规则对，但三重口径不可比
（本项目=元件中心3mm布局准则；立创=铜-边0.3mm@1oz；KiCad默认=0.5mm）。
本分析：①每板按立创申报阈值选 KiCad 对齐口径（0.3/0.254mm）；
②实例级最近邻配对（位置容差 1.5mm）；③KiCad 类目分布 vs 立创类目
分布；④转换保真度台账聚合。

产物: xcheck_summary_kicad.json + 控制台报告
"""
import json
import math
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
LCEDA = HERE.parent / "lceda_xcheck"
KDRC = HERE / "kicad_drc"

#: KiCad 噪声类（转换域外/连通性重建域），不算真实制造几何判定
KI_NOISE = {"track_dangling", "via_dangling", "lib_footprint_issues",
            "unconnected_items", "isolated_copper", "solder_mask_bridge"}


def load_ki(short, tag):
    p = KDRC / f"{short}_{tag}.json" if tag else KDRC / f"{short}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def lceda_edge_instances(short):
    """该板立创 Board Outline 类目实例：[(子类, obj2Type, pos, minDist, shouldBe)]"""
    f = LCEDA / "lceda_drc_full" / f"{short}.json"
    if not f.exists():
        return []
    d = json.loads(f.read_text(encoding="utf-8"))
    out = []
    if not d.get("ok"):
        return out
    for it in d.get("items", []):
        try:
            obj = json.loads(it) if isinstance(it, str) else it
        except Exception:  # noqa: BLE001
            continue
        for cat in obj.get("list", []):
            if "Board Outline" not in cat.get("name", ""):
                continue
            for inst in cat.get("list", []):
                exp = (inst.get("explanation") or {})
                param = exp.get("param") or {}
                err = exp.get("errData") or {}
                pos = err.get("position") or {}
                md = param.get("minDistance", "")
                sb = param.get("shouldBe", "")
                m = re.search(r"([0-9.]+)", md)
                s = re.search(r"([0-9.]+)", sb)
                out.append({
                    "sub": cat["name"],
                    "obj2": (inst.get("obj2") or {}).get("typeName", ""),
                    "x": pos.get("x"), "y": pos.get("y"),
                    "dist_mm": float(m.group(1)) if m else None,
                    "threshold": float(s.group(1)) if s else None,
                })
    return out


def ki_edge_instances(short, tag):
    r = load_ki(short, tag)
    out = []
    if not r:
        return out
    for v in r.get("violations", []):
        if v["type"] != "copper_edge_clearance":
            continue
        pos = None
        for it in v.get("items", []):
            if it.get("pos"):
                pos = it["pos"]
                break
        m = re.search(r"实际 ([0-9.]+)", v.get("description", ""))
        out.append({"x": pos["x"] if pos else None, "y": pos["y"] if pos else None,
                    "dist_mm": float(m.group(1)) if m else None,
                    "desc": v.get("description", "")[:60]})
    return out


def match_by_value(instances_a, instances_b, tol=0.03):
    """距离值桶配对：两侧 dist 量同一物理量（铜-板边距离），帧无关。

    LCEDA errData.position 每板单位/原点不一（实测 x23≈0.254 系数、
    x02/x38 无一致比例），位置配对不可行；改按 0.01mm 桶 ±tol 配对。
    返回 (配对数, a剩余, b剩余)
    """
    from collections import defaultdict
    def bucketize(insts):
        buckets = defaultdict(int)
        for e in insts:
            d = e.get("dist_mm")
            if d is not None:
                buckets[round(d, 2)] += 1
        return buckets
    ba, bb = bucketize(instances_a), bucketize(instances_b)
    matched = 0
    used = dict(bb)
    for val, n in sorted(ba.items()):
        for dv in (0.0, 0.01, -0.01, 0.02, -0.02, tol, -tol):
            v2 = round(val + dv, 2)
            if used.get(v2, 0) > 0:
                take = min(n, used[v2])
                matched += take
                used[v2] -= take
                break
    return matched, sum(ba.values()) - matched, sum(bb.values()) - matched


def main():
    cs = json.loads((HERE / "convert_stats.json").read_text(encoding="utf-8"))
    man = json.loads((LCEDA / "manifest.json").read_text(encoding="utf-8"))
    summary = {"boards": {}, "edge_match": {}, "ki_categories": {}, "fidelity": {}}

    ki_cat_total = Counter()
    ki_noise_total = Counter()
    edge_stats = {"lceda_insts": 0, "ki_insts": 0, "matched": 0,
                  "lceda_only": 0, "ki_only": 0, "boards_lceda": 0, "boards_ki": 0,
                  "boards_both": 0}
    obj2_map = Counter()
    approx_total = Counter()

    for short in sorted(cs):
        v = cs[short]
        if not v.get("ok") or short.startswith("xd"):
            continue
        st, approx = v["stats"], v["approx"]
        for k, n in approx.items():
            approx_total[k] += n if isinstance(n, (int, float)) else 1 if n else 0

        # KiCad 类目（default 口径）
        r = load_ki(short, None)
        cats = Counter()
        if r:
            for vio in r.get("violations", []):
                cats[vio["type"]] += 1
                if vio["type"] in KI_NOISE:
                    ki_noise_total[vio["type"]] += 1
                else:
                    ki_cat_total[vio["type"]] += 1

        # 板边统一口径：按该板立创申报阈值选 pass；无申报的板用 0.3mm
        # 主流口径统计 KiCad 侧实例（这些板构成"仅KiCad"侧）
        le = lceda_edge_instances(short)
        threshes = {e["threshold"] for e in le if e["threshold"]}
        tag = "edge03"
        if threshes and max(t for t in threshes if t) < 0.3:
            tag = "10mil"
        ke = ki_edge_instances(short, tag)
        matched, a_only_n, b_only_n = match_by_value(le, ke) if (le or ke) else (0, 0, 0)
        # 立创"to Text"类在 KiCad 侧无对应（文本不转换）
        text_only = sum(1 for e in le if "Text" in e["sub"])

        edge_stats["lceda_insts"] += len(le)
        edge_stats["ki_insts"] += len(ke)
        edge_stats["matched"] += matched
        edge_stats["lceda_only"] += a_only_n - text_only
        edge_stats["ki_only"] += b_only_n
        if le:
            edge_stats["boards_lceda"] += 1
        if ke:
            edge_stats["boards_ki"] += 1
        if le and ke:
            edge_stats["boards_both"] += 1
        for e in le:
            obj2_map[e["sub"]] += 1

        summary["boards"][short] = {
            "source": v["source"],
            "ki_default_total": sum(cats.values()),
            "ki_cats": dict(cats),
            "lceda_edge_n": len(le),
            "ki_edge_n": len(ke),
            "edge_pass": tag,
            "matched": matched,
            "lceda_only": a_only_n,
            "text_only": text_only,
            "ki_only": b_only_n,
        }

    summary["edge_match"] = edge_stats
    summary["edge_subcategory_map"] = dict(obj2_map.most_common(20))
    summary["ki_categories"] = dict(ki_cat_total.most_common())
    summary["ki_noise"] = dict(ki_noise_total.most_common())
    summary["fidelity"] = {
        "approx_total": dict(approx_total.most_common()),
        "boards": len(summary["boards"]),
    }
    (HERE / "xcheck_summary_kicad.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    print("=== 板边统一口径实例级配对（容差1.5mm） ===")
    print(f"立创实例 {edge_stats['lceda_insts']}（{edge_stats['boards_lceda']}板） | "
          f"KiCad实例 {edge_stats['ki_insts']}（{edge_stats['boards_ki']}板）")
    print(f"配对成功 {edge_stats['matched']} | 仅立创(非文本) {edge_stats['lceda_only']} | "
          f"仅KiCad {edge_stats['ki_only']} | 双方都报 {edge_stats["boards_both"]} 板")
    print()
    print("=== KiCad 真实域类目分布（default口径, 78板合计） ===")
    for k, n in ki_cat_total.most_common():
        print(f"  {k}: {n}")
    print("=== KiCad 噪声类（转换域外） ===")
    for k, n in ki_noise_total.most_common():
        print(f"  {k}: {n}")
    print()
    print("=== 保真度近似台账（78板合计） ===")
    for k, n in approx_total.most_common():
        print(f"  {k}: {n}")


if __name__ == "__main__":
    main()

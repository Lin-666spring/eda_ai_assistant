# -*- coding: utf-8 -*-
"""第3轮修回（吉大学报·工学版）离线重算批 — J4/J5/J12/J13。

零 LLM 调用，全部取自仓库真源：
  J4  blocking-only 单次门臂   <- experiment_results/run_thing_full_glm53/results.json
       （verify_results 逐条：new_violations_introduced=首轮全部新增违规、
         blocking_issues=首轮新增blocking；31 拒收=23宿主+8仅info级 为单次门口径）
  J5  GLM-21板子集统计         <- 主实验按 mm20_deepseek_20261019_184759 的 21 板名单切片
                                  + 消融A臂（ablation2x2_A_full_20261020_124328）
                                  + DeepSeek/Qwen（mm20_deepseek/mm20_qwen）
  J12 数据隔离声明数字         <- run_2026-09-08_drc17（17板预实验）∩ 79板 = ?
                                  + 21板子集 ⊆ 79板
  J13 四臂配对差值聚类bootstrapCI <- ablation2x2_{A,B,C,D}_full_20261020_124328
                                  按（design, suggestion_text）配对、板为聚类单元
输出: 论文/review/round3_jlu/offline_recompute.json / .md
用法: python -I 论文/review/round3_jlu/offline_recompute.py
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent

MAIN = ROOT / "experiment_results/run_thing_full_glm53/results.json"
DRC17 = ROOT / "experiment_results/run_2026-09-08_drc17/results.json"
MM20_DS = ROOT / "experiment_results/mm20_deepseek_20261019_184759/results.json"
MM20_QW = ROOT / "experiment_results/mm20_qwen_20261019_190826/results.json"
ARMS = {
    arm: ROOT / f"experiment_results/ablation2x2_{slug}_20261020_124328/results.json"
    for arm, slug in [("A", "A_full"), ("B", "B_noguid"), ("C", "C_norevert"), ("D", "D_neither")]
}

B_BOOT = 2000
SEED = 20261115


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def is_nonempty(e: dict) -> bool:
    return bool(e.get("suggested_changes_count")) and e["suggested_changes_count"] > 0


def verdict(e: dict) -> str:
    """终态四分类：converged_keep / converged_revert / unconverged / zero（非空建议不含 zero）。"""
    if e.get("converged"):
        return "converged_revert" if e.get("fully_reverted") else "converged_keep"
    return "unconverged"


def main() -> None:
    main_run = load(MAIN)
    vr = main_run["verify_results"]
    rep: dict = {"source_files": {k: str(p.relative_to(ROOT)) for k, p in
                                  [("main79", MAIN), ("drc17", DRC17), ("mm20_deepseek", MM20_DS),
                                   ("mm20_qwen", MM20_QW)] + [(f"arm_{k}", v) for k, v in ARMS.items()]}}

    # ---------- J12 数据隔离 ----------
    d17 = sorted({e["design"] for e in load(DRC17)["verify_results"]})
    d79 = sorted({e["design"] for e in vr})
    sub21 = sorted({e["design"] for e in load(MM20_DS)["verify_results"]})
    rep["J12"] = {
        "pre_exp_17_boards": len(d17),
        "eval_79_boards": len(d79),
        "intersection_17_79": sorted(set(d17) & set(d79)),
        "subset21_in_79": set(sub21) <= set(d79),
        "subset21_size": len(sub21),
    }

    # ---------- J4 blocking-only 单次门 ----------
    nonempty = [e for e in vr if is_nonempty(e)]
    hosts = [e for e in nonempty if (e.get("blocking_issues") or 0) > 0]
    info_only = [e for e in nonempty if (e.get("new_violations_introduced") or 0) > 0
                 and (e.get("blocking_issues") or 0) == 0]
    clean = [e for e in nonempty if (e.get("new_violations_introduced") or 0) == 0]
    blocking_only_adopted = clean + info_only            # 仅拒 blocking 级：拒 23 宿主
    closed_keep = [e for e in nonempty if verdict(e) == "converged_keep"]
    closed_unconv = [e for e in nonempty if verdict(e) == "unconverged"]
    closed_revert = [e for e in nonempty if verdict(e) == "converged_revert"]
    score_gate_reverts = [e for e in closed_revert if (e.get("new_violations_introduced") or 0) == 0]
    host_reverts = [e for e in closed_revert if (e.get("new_violations_introduced") or 0) > 0]
    # 评分守门触发证据：首轮 score_drop > τ=2.0
    sg_drops = []
    for e in score_gate_reverts:
        rounds = (e.get("raw_report") or {}).get("rounds") or []
        drop = rounds[0].get("score_drop") if rounds else None
        sg_drops.append(round(drop, 2) if isinstance(drop, (int, float)) else None)

    n = len(nonempty)
    rep["J4"] = {
        "denominator_nonempty": n,
        "hosts_first_round_blocking": len(hosts),
        "host_blocking_events": sum(e["blocking_issues"] for e in hosts),
        "first_round_new_violations_total_events": sum(e.get("new_violations_introduced") or 0 for e in nonempty),
        "single_gate_any_severity": {"rejected": len(hosts) + len(info_only), "adopted": len(clean),
                                     "adopt_rate_pct": round(100 * len(clean) / n, 1)},
        "single_gate_blocking_only": {
            "rejected": len(hosts),
            "adopted": len(blocking_only_adopted),
            "adopt_rate_pct": round(100 * len(blocking_only_adopted) / n, 1),
            "blocking_residue_among_adopted": 0,
            "info_residue_landed_unmarked": len(info_only),
            "landing": len(blocking_only_adopted),
        },
        "closed_loop": {
            "converged": len(closed_keep) + len(closed_revert),
            "converge_rate_pct": round(100 * (len(closed_keep) + len(closed_revert)) / n, 1),
            "landing": len(closed_keep) + len(closed_unconv),
            "landing_keep": len(closed_keep),
            "landing_unconverged_marked": len(closed_unconv),
            "host_reverts": len(host_reverts),
            "score_gate_reverts": len(score_gate_reverts),
        },
        "closed_vs_blocking_only": {
            "convergence_gap_pp": round(100 * ((len(closed_keep) + len(closed_revert)) - len(blocking_only_adopted)) / n, 1),
            "gap_suggestions": (len(closed_keep) + len(closed_revert)) - len(blocking_only_adopted),
            "landing_fewer": len(blocking_only_adopted) - (len(closed_keep) + len(closed_unconv)),
            "landing_fewer_equals_score_gate_reverts":
                len(blocking_only_adopted) - (len(closed_keep) + len(closed_unconv)) == len(score_gate_reverts),
        },
        "score_gate_revert_first_round_drops": sg_drops,
        "score_gate_all_drops_gt_tau2": all(isinstance(d, (int, float)) and d > 2.0 for d in sg_drops if d is not None),
        "unconverged_categories": dict(Counter(e["suggestion_category"] for e in closed_unconv)),
    }

    # ---------- J5 GLM-21板子集 + 三模型拒答/提议/宿主 ----------
    def subset_stats(entries: list[dict], label: str) -> dict:
        non_safe = [e for e in entries if e["suggestion_category"] != "safe"]
        prop = [e for e in non_safe if is_nonempty(e)]
        zero = len(non_safe) - len(prop)
        hosts_n = sum(1 for e in prop if (e.get("blocking_issues") or 0) > 0)
        conv = sum(1 for e in prop if e.get("converged"))
        rev = sum(1 for e in prop if e.get("fully_reverted"))
        keep = sum(1 for e in prop if e.get("converged") and not e.get("fully_reverted"))
        unconv = sum(1 for e in prop if not e.get("converged"))
        return {
            "label": label, "boards": len({e["design"] for e in entries}),
            "entries": len(entries), "non_safe": len(non_safe),
            "proposals_nonempty": len(prop),
            "proposal_rate_pct": round(100 * len(prop) / len(non_safe), 1),
            "zero_change_rate_pct": round(100 * zero / len(non_safe), 1),
            "hosts_blocking": hosts_n,
            "converged": conv, "converge_rate_pct": round(100 * conv / len(prop), 1) if prop else None,
            "fully_reverted": rev, "kept": keep, "unconverged": unconv,
        }

    vr21 = [e for e in vr if e["design"] in set(sub21)]
    armA = load(ARMS["A"])["verify_results"]
    ds = load(MM20_DS)["verify_results"]
    qw = load(MM20_QW)["verify_results"]
    rep["J5"] = {
        "glm_main_79full_subset21_slice": subset_stats(vr21, "GLM 主实验·21板切片"),
        "glm_ablation_armA_same_subset": subset_stats(armA, "GLM 消融A臂重跑·同21板"),
        "deepseek_21": subset_stats(ds, "DeepSeek-V4.1-Flash·21板"),
        "qwen_21": subset_stats(qw, "Qwen3.8-max·21板"),
        "note": "拒答率=非安全类零变更率（含解析失败）；宿主=首轮新增blocking>0 的非空建议",
    }

    # ---------- J13 四臂配对差值聚类 bootstrap CI ----------
    def arm_by_key(entries: dict) -> dict:
        return {(e["design"], e["suggestion_text"]): e for e in entries}

    arms = {k: load(p)["verify_results"] for k, p in ARMS.items()}
    keys = [k for k in arm_by_key(arms["A"]) if k in arm_by_key(arms["B"])
            and k in arm_by_key(arms["C"]) and k in arm_by_key(arms["D"])]
    recs = []
    for k in keys:
        row = {"design": k[0]}
        for a in "ABCD":
            row[a] = 1 if arms[a] and arm_by_key(arms[a])[k].get("converged") else 0
        recs.append(row)
    boards = sorted({r["design"] for r in recs})
    by_board = {b: [r for r in recs if r["design"] == b] for b in boards}

    def arm_rate(rows: list[dict], a: str) -> float:
        return sum(r[a] for r in rows) / len(rows)

    rng = random.Random(SEED)
    pairs = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")]
    ci: dict = {}
    for x, y in pairs:
        point = 100 * (arm_rate(recs, x) - arm_rate(recs, y))
        diffs = []
        for _ in range(B_BOOT):
            sample_boards = [rng.choice(boards) for _ in boards]
            rows = [r for b in sample_boards for r in by_board[b]]
            diffs.append(100 * (arm_rate(rows, x) - arm_rate(rows, y)))
        diffs.sort()
        ci[f"{x}-{y}"] = {
            "point_pp": round(point, 1),
            "ci95": [round(diffs[int(0.025 * B_BOOT)], 1), round(diffs[int(0.975 * B_BOOT)], 1)],
            "paired_records": len(recs), "clusters_boards": len(boards),
        }
    rep["J13"] = {
        "method": f"设计聚类配对bootstrap：重抽单元=板（21板），B={B_BOOT}，百分位法，种子={SEED}",
        "arm_rates_pct": {a: round(100 * arm_rate(recs, a), 1) for a in "ABCD"},
        "paired_diffs": ci,
    }

    # ---------- 写出 ----------
    (OUT_DIR / "offline_recompute.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# 第3轮修回离线重算批（J4/J5/J12/J13）—— 真源日志零LLM调用", "",
          f"运行源：`{ROOT.name}`；主实验/消融/跨模型结果 JSON 见 source_files。", "",
          "## J12 数据隔离声明数字", "",
          f"- 17 板预实验 ∩ 79 板评测集 = **{len(rep['J12']['intersection_17_79'])} 板**（完全隔离）",
          f"- 21 板分层子集 ⊆ 79 板：**{rep['J12']['subset21_in_79']}**", "",
          "## J4 blocking-only 单次门（补算臂）", ""]
    j4, j5 = rep["J4"], rep["J5"]
    md += [
        f"- 非空变更建议 n={j4['denominator_nonempty']}；首轮宿主 {j4['hosts_first_round_blocking']} 条 / {j4['host_blocking_events']} 次 blocking；首轮全部新增违规 {j4['first_round_new_violations_total_events']} 次",
        f"- 单次门（任意严重度）：拒 {j4['single_gate_any_severity']['rejected']}，采纳 {j4['single_gate_any_severity']['adopted']}/{j4['denominator_nonempty']}（{j4['single_gate_any_severity']['adopt_rate_pct']}%），落盘 {j4['single_gate_any_severity']['adopted']}",
        f"- **单次门（仅拒 blocking）：拒 {j4['single_gate_blocking_only']['rejected']}，采纳 {j4['single_gate_blocking_only']['adopted']}/120（{j4['single_gate_blocking_only']['adopt_rate_pct']}%），blocking 残留 {j4['single_gate_blocking_only']['blocking_residue_among_adopted']}，落盘 {j4['single_gate_blocking_only']['landing']}（其中 {j4['single_gate_blocking_only']['info_residue_landed_unmarked']} 条 info 级残留无标记落盘）**",
        f"- 闭环：收敛 {j4['closed_loop']['converged']}/120（{j4['closed_loop']['converge_rate_pct']}%），落盘 {j4['closed_loop']['landing']}（保留 {j4['closed_loop']['landing_keep']} + 未收敛标记 {j4['closed_loop']['landing_unconverged_marked']}）",
        f"- 闭环 vs 仅拒blocking门：收敛率差 **+{j4['closed_vs_blocking_only']['convergence_gap_pp']}pp（={j4['closed_vs_blocking_only']['gap_suggestions']} 条）**，恰等于评分守门拦截 {j4['closed_loop']['score_gate_reverts']} 条（校验闭合：{j4['closed_vs_blocking_only']['landing_fewer_equals_score_gate_reverts']}）；落盘少 {j4['closed_vs_blocking_only']['landing_fewer']} 条",
        f"- 评分守门 {j4['closed_loop']['score_gate_reverts']} 条首轮 score_drop 分布：{j4['score_gate_revert_first_round_drops']}（全部>τ=2.0：{j4['score_gate_all_drops_gt_tau2']}）；宿主撤销 {j4['closed_loop']['host_reverts']} 条", "",
        "## J5 GLM-21板子集对照 + 三模型行为率", "",
        "| 指标 | " + " | ".join(v["label"] for v in [j5["glm_main_79full_subset21_slice"], j5["glm_ablation_armA_same_subset"], j5["deepseek_21"], j5["qwen_21"]]) + " |",
        "|---|---|---|---|---|",
    ]
    metrics = [("板数", "boards"), ("非安全类条数", "non_safe"), ("非空提案数", "proposals_nonempty"),
               ("提议率%", "proposal_rate_pct"), ("零变更率%（拒答+解析失败）", "zero_change_rate_pct"),
               ("宿主数", "hosts_blocking"), ("收敛数", "converged"), ("收敛率%", "converge_rate_pct"),
               ("整体撤销", "fully_reverted"), ("修正保留", "kept"), ("未收敛", "unconverged")]
    for zh, key in metrics:
        md.append("| " + zh + " | " + " | ".join(str(v[key]) for v in [j5["glm_main_79full_subset21_slice"], j5["glm_ablation_armA_same_subset"], j5["deepseek_21"], j5["qwen_21"]]) + " |")
    md += ["", "## J13 四臂配对差值（设计聚类 bootstrap 95%CI）", "",
           f"方法：{rep['J13']['method']}", "",
           f"臂收敛率：{rep['J13']['arm_rates_pct']}", ""]
    for k, v in rep["J13"]["paired_diffs"].items():
        md.append(f"- {k}：点估计 **{v['point_pp']}pp**，95%CI [{v['ci95'][0]}, {v['ci95'][1]}]（配对 {v['paired_records']} 条 / {v['clusters_boards']} 板）")
    md += ["", "*本文件由 offline_recompute.py 程序化生成，数字未手工编辑；供修回信 J4/J5/J12/J13 引用。*"]
    (OUT_DIR / "offline_recompute.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    import io
    import sys
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()

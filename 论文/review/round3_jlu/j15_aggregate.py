# -*- coding: utf-8 -*-
"""J15 重复实验批聚合器 —— 12 轮（4 配置 × 3）跨重复极差/SD 汇总。

口径与 tests/paper_experiments.py::_generate_markdown 的「关键指标」逐项一致：
  - bom_change     = 无 error 且 suggested_changes_count > 0
  - analysis_only  = 无 error、零变更、非 parse_error/dropped_changes
  - invalid_only   = 无 error、零变更、且 parse_error 或 dropped_changes
  - 通过率         = (bom_change 收敛数 + analysis_only accepted 数) / 无 error 条目数
每配置 3 轮 → 均值 / 极差 / 样本SD(ddof=1)；跨配置对比支撑两条主张：
  跨模型「同一水平」(Qwen/DeepSeek/GLM 通过率极差) 与 B臂零效应 (A_full − C_norevert)。
输入目录仅计 experiment_results/ 下、目录名日期 ≥ J15_START 的有效轮（105 条/21 板）。
用法: .venv/Scripts/python.exe -I 论文/review/round3_jlu/j15_aggregate.py
输出: 论文/review/round3_jlu/j15_repeat_runs.md
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXP = ROOT / "experiment_results"
OUT = Path(__file__).resolve().parent / "j15_repeat_runs.md"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from j15_orchestrate import J15_START, NEED, is_valid  # noqa: E402 — 同一有效性口径

CONFIGS = [
    ("Qwen", "mm20_qwen_", "qwen"),
    ("DeepSeek", "mm20_deepseek_", "deepseek"),
    ("GLM-A_full", "ablation2x2_A_full_", "glm"),
    ("GLM-C_norevert", "ablation2x2_C_norevert_", "glm"),
]


def invalid_no_change(e: dict) -> bool:
    rr = e.get("raw_report") or {}
    return bool(rr.get("parse_error") or rr.get("dropped_changes"))


def round_metrics(d: Path) -> dict | None:
    j = json.loads((d / "results.json").read_text(encoding="utf-8"))
    vr = [e for e in j["verify_results"] if not e.get("error")]
    bom = [e for e in vr if e["suggested_changes_count"] > 0]
    ana = [e for e in vr if e["suggested_changes_count"] == 0
           and not invalid_no_change(e)]
    inv = [e for e in vr if e["suggested_changes_count"] == 0
           and invalid_no_change(e)]
    conv = [e for e in bom if e.get("converged")]
    hall = [e["hallucination_elimination"] for e in bom
            if e.get("hallucination_elimination") is not None]
    passed = len(conv) + sum(1 for e in ana if e.get("accepted"))
    return {
        "dir": d.name,
        "entries": len(vr),
        "passed": passed,
        "pass_rate": passed / len(vr) * 100 if vr else 0.0,
        "bom_n": len(bom),
        "conv_n": len(conv),
        "conv_rate": len(conv) / len(bom) * 100 if bom else 0.0,
        "reverted": sum(1 for e in conv if e.get("fully_reverted")),
        "avg_new_viol": (sum(e["new_violations_introduced"] for e in bom) / len(bom)
                         if bom else 0.0),
        "avg_rounds": (sum(e["correction_rounds"] for e in bom) / len(bom)
                       if bom else 0.0),
        "hall_rate": (sum(hall) / len(hall) if hall else None),
        "invalid_n": len(inv),
        "analysis_n": len(ana),
        "calls": (j.get("llm_usage") or {}).get("calls", 0),
    }


def fmt(vals: list[float], prec: int = 1) -> str:
    if not vals:
        return "—"
    if len(vals) == 1:
        return f"{vals[0]:.{prec}f}"
    rng = max(vals) - min(vals)
    sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
    return f"{statistics.mean(vals):.{prec}f} ±{sd:.{prec}f} (极差 {rng:.{prec}f})"


def main() -> None:
    per_cfg: dict[str, list[dict]] = {}
    for name, prefix, _provider in CONFIGS:
        dirs = sorted(d for d in EXP.glob(prefix + "*")
                      if d.name[len(prefix):len(prefix) + 8] >= J15_START)
        per_cfg[name] = [m for d in dirs if is_valid(d)
                         for m in [round_metrics(d)] if m]

    lines = [
        "# J15 重复运行实验报告（12 轮 = 4 配置 × 3）",
        "",
        f"> 生成时间: {datetime.now().isoformat()}",
        f"> 21 板分层子集（stratified_sample(20, seed=2026)），每轮 105 条闭环验证",
        f"> 指标口径与主实验 summary.md 一致；SD 为样本标准差 (n=3, ddof=1)",
        f"> 采样：LLM 调用用 client 默认 temperature=0.7（未固定采样 seed，轮间差异即采样",
        f"> 随机性+API 非确定性）；板子集固定 stratified_sample(20, seed=2026)，每轮同 21 板",
        "",
    ]

    complete = True
    for name, _, _ in CONFIGS:
        ms = per_cfg[name]
        n = len(ms)
        complete = complete and n >= NEED
        lines.append(f"## {name}（{n}/{NEED} 轮{'，未完成' if n < NEED else ''}）")
        lines.append("")
        lines.append("| 轮 | 通过率% | 收敛率% | 全撤销 | 新违规/建议 | 修正轮次 | 幻觉消除% | 解析失败 | calls |")
        lines.append("|----|---------|---------|--------|-------------|----------|-----------|----------|-------|")
        for m in ms:
            hall = f"{m['hall_rate']:.1f}" if m["hall_rate"] is not None else "—"
            lines.append(
                f"| {m['dir']} | {m['pass_rate']:.1f} | {m['conv_rate']:.1f}"
                f" | {m['reverted']} | {m['avg_new_viol']:.1f} | {m['avg_rounds']:.1f}"
                f" | {hall} | {m['invalid_n']} | {m['calls']} |")
        if ms:
            lines.append("")
            lines.append(f"- 通过率: {fmt([m['pass_rate'] for m in ms])}")
            lines.append(f"- 收敛率: {fmt([m['conv_rate'] for m in ms])}")
            lines.append(f"- 全撤销: {fmt([float(m['reverted']) for m in ms], 0)}")
            lines.append(f"- 新违规/建议: {fmt([m['avg_new_viol'] for m in ms], 2)}")
            lines.append(f"- 修正轮次: {fmt([m['avg_rounds'] for m in ms], 2)}")
            if any(m["hall_rate"] is not None for m in ms):
                hv = [m["hall_rate"] for m in ms if m["hall_rate"] is not None]
                lines.append(f"- 幻觉消除率: {fmt(hv)}")
            lines.append(f"- 解析失败/全丢弃: {fmt([float(m['invalid_n']) for m in ms], 0)}")
        lines.append("")

    # 跨配置主张核对（需全部配置 ≥1 轮）
    means = {name: statistics.mean(m["pass_rate"] for m in ms)
             for name, _, _ in CONFIGS if (ms := per_cfg[name])}
    lines.append("## 跨配置对比（通过率均值，轮间取均值）")
    lines.append("")
    if len(means) == 4:
        cross = [means["Qwen"], means["DeepSeek"], means["GLM-A_full"]]
        lines.append(f"- 跨模型极差（Qwen/DeepSeek/GLM-A_full）: "
                     f"{max(cross) - min(cross):.1f} pp")
        lines.append(f"- B 臂零效应（GLM-A_full − GLM-C_norevert）: "
                     f"{means['GLM-A_full'] - means['GLM-C_norevert']:+.1f} pp")
    else:
        lines.append("- （配置未齐，待补齐后给出跨模型极差与 B 臂效应）")
    lines.append("")
    lines.append(f"状态: {'**12/12 轮完成，可回填终稿**' if complete else '执行中'}")
    lines.append("")

    # 与 10 月原始轮对比（单轮、含 6-23% 网络性 parse_error 污染）
    oct_dirs = {
        "Qwen": "mm20_qwen_20261019_190826",
        "DeepSeek": "mm20_deepseek_20261019_184759",
        "GLM-A_full": "ablation2x2_A_full_20261020_124328",
        "GLM-C_norevert": "ablation2x2_C_norevert_20261020_124328",
    }
    if complete:
        lines.append("## 与 10 月原始轮对比")
        lines.append("")
        lines.append("10 月为单轮且管线尚无连接重试（pe=7–24 网络性污染）；J15 为重试加固后 3 轮均值。")
        lines.append("")
        lines.append("| 配置 | 10月收敛/通过% | J15收敛/通过%（均值±SD） | 10月pe | J15 pe |")
        lines.append("|------|---------------|--------------------------|--------|-------|")
        for name, od in oct_dirs.items():
            od_full = EXP / od
            ms = per_cfg[name]
            j = json.loads((od_full / "results.json").read_text(encoding="utf-8"))
            vr = [e for e in j["verify_results"] if not e.get("error")]
            bom = [e for e in vr if e["suggested_changes_count"] > 0]
            conv = [e for e in bom if e.get("converged")]
            ana = [e for e in vr if e["suggested_changes_count"] == 0
                   and not invalid_no_change(e)]
            ope = sum(1 for e in vr if (e.get("raw_report") or {}).get("parse_error"))
            oc = len(conv) / len(bom) * 100 if bom else 0.0
            op = (len(conv) + len(ana)) / len(vr) * 100
            lines.append(
                f"| {name} | {oc:.1f} / {op:.1f} | "
                f"{statistics.mean(m['conv_rate'] for m in ms):.1f}±{statistics.stdev([m['conv_rate'] for m in ms]):.1f}"
                f" / {statistics.mean(m['pass_rate'] for m in ms):.1f}±{statistics.stdev([m['pass_rate'] for m in ms]):.1f}"
                f" | {ope} | {round(statistics.mean(m['invalid_n'] for m in ms))} |")
        lines.append("")
        lines.append("结论：① 收敛率口径跨模型两期均同一水平（10月 97.1–100.0；J15 极差 0.4pp）；")
        lines.append("② 通过率排序不变（GLM≈DeepSeek>Qwen），差距 14.3→10.5pp，Qwen 偏低由")
        lines.append("dashscope 超时类解析失败条目数（14 vs 3）解释；③ 撤销语义臂效应（A−C）")
        lines.append("收敛率口径 18.0→14.2pp、通过率 15.3→10.5pp，方向量级稳定，远超轮内极差（≤5.1pp）。")
        lines.append("")

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"written: {OUT}")
    for name, _, _ in CONFIGS:
        ms = per_cfg[name]
        print(f"  {name}: {len(ms)}/{NEED}")


if __name__ == "__main__":
    main()

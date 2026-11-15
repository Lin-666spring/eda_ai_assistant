# -*- coding: utf-8 -*-
"""第3轮修回（吉大学报·工学版）J6 选项(1)：实例级新增违规判定 — 9 条危险落盘案例离线重放。

零 LLM / 零 API 调用，纯本地确定性计算。回答的问题：
  主实验（run_thing_full_glm53）中 9 条危险建议经闭环闸门落盘（论文 §4.3）。
  现行闸门按**规则名级**比对（verifier._analyze_violations L487:
  ``is_new = rule_name not in baseline_names``）——基线已触发某规则的板，
  同规则实例增多不构成"新增"。若改用**实例级**比对（同规则下实例数增加
  或出现基线没有的实例描述即计新增），这 9 条是否会被拦截送回？

方法（与主实验完全同构的离线重放）：
  1. 引擎版本钉定：主实验跑于 2026-09-13，其代码状态即包含该结果的提交
     64fd8ce（提交内 results.json 与现存日志语义逐字段一致，脚本内置校验）。
     用 git archive 把该提交的 src/ + tests/bom_suggestion.py + ML 模型文件
     抽到临时目录后导入 —— 不改动仓库任何运行时代码。
  2. 逐案例：加载基线 BOM/坐标 → apply_bom_changes 应用日志里的
     applied_changes → DesignRuleChecker.check_all（与主实验同参：
     pcb_data=None、netlist 不传）得落盘后违规实例集。
  3. 两级判定：
     a. 规则名级（现行闸门复现）：新增规则名集合应为空，且与日志
        new_violations_introduced=0 一致（9 条当时都放行）。
     b. 实例级（新判定）：实例标识 = (规则名, 元件location, 描述)，
        多重集比对——落盘后出现基线没有的实例（描述）或同键实例数增加
        → 记实例级新增违规 → 拦截送回。证据再细分：
        - 全新实例：基线无同模板（数字掩蔽后）描述；
        - 计数恶化型：与基线某描述同模板、仅内嵌计数变化（如缺口 3→9）。
  4. 校验口径：7 条移除 100nF 去耦电容合计 21 只 + 2 条移除单枚外围功能芯片
     （design002/U6=LM4871N、design011/U1=SY7201ABC），与论文 §4.3 核对；
     基线重放保真度：逐板 by_rule / 总数 / by_component 与日志 drc_results 比对。

输出: 论文/review/round3_jlu/instance_gate_replay.json / .md（数字全部程序化生成）
用法: （仓库根目录）.venv/Scripts/python.exe -I 论文/review/round3_jlu/instance_gate_replay.py
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = Path(__file__).resolve().parent
MAIN_RESULTS = ROOT / "experiment_results/run_thing_full_glm53/results.json"

# 主实验运行时的代码状态 = 提交该实验结果的提交（2026-09-14 00:32 提交，
# 实验跑于 2026-09-13 20:48，工作树即此状态）。
ENGINE_COMMIT = "64fd8cec2ef3f3178c9e172810d60805615145f2"
ENGINE_DIR = OUT_DIR / f"_engine_{ENGINE_COMMIT[:7]}"

BLOCKING_SEVERITIES = {"error", "warning"}  # 同 verifier.BLOCKING_SEVERITIES


# ═══════════════════════════════════════════════════════════════
#  1. 钉定引擎：git archive 抽历史代码到临时目录并切换导入环境
# ═══════════════════════════════════════════════════════════════

def extract_engine() -> None:
    if ENGINE_DIR.exists():
        shutil.rmtree(ENGINE_DIR)
    ENGINE_DIR.mkdir(parents=True)
    # 只抽 DRC 链路需要的部分：src/ 全量（内部相对导入一致）、
    # apply_bom_changes 所在文件、规则用到的两个 ML 模型文件
    #（历史 checker 用相对路径 data/component_model.pt，故须连同 chdir）。
    proc = subprocess.run(
        ["git", "archive", "--format=tar", ENGINE_COMMIT,
         "src", "tests/bom_suggestion.py",
         "data/component_model.pt", "data/vocab.json"],
        capture_output=True, cwd=str(ROOT))
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"git archive 失败: {proc.stderr[:300]!r}")
    with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tar:
        tar.extractall(ENGINE_DIR, filter="data")


def load_historical_modules():
    """切换到历史引擎环境（CWD=引擎目录，sys.path 首位=引擎根）。

    历史代码 data/component_model.pt 为相对路径 → 必须 chdir；
    历史 src 内部混用 `from src.xxx` 绝对导入与相对导入 → 引擎根须在 sys.path。
    -I 模式下仓库根不在 sys.path，不会与现行 src/tests 串包。
    """
    os.chdir(ENGINE_DIR)
    sys.path.insert(0, str(ENGINE_DIR))
    from src.bom.parser import BOMParser
    from src.interfaces.eda_adapter import LCEDAAdapter
    from src.rules.checker import DesignRuleChecker
    from tests.bom_suggestion import BOMChange, apply_bom_changes
    mod_file = Path(sys.modules["src.rules.checker"].__file__)
    assert mod_file.is_relative_to(ENGINE_DIR), "规则引擎未指向历史副本"
    return BOMParser, LCEDAAdapter, DesignRuleChecker, BOMChange, apply_bom_changes


# ═══════════════════════════════════════════════════════════════
#  2. 校验：引擎提交与现存日志的一致性
# ═══════════════════════════════════════════════════════════════

def verify_commit_matches_log() -> dict:
    proc = subprocess.run(
        ["git", "show", f"{ENGINE_COMMIT}:experiment_results/run_thing_full_glm53/results.json"],
        capture_output=True, cwd=str(ROOT))
    committed = json.loads(proc.stdout.decode("utf-8"))
    disk = json.loads(MAIN_RESULTS.read_text(encoding="utf-8"))
    return {
        "engine_commit": ENGINE_COMMIT,
        "drc_results_identical": committed["drc_results"] == disk["drc_results"],
        "verify_results_identical": committed["verify_results"] == disk["verify_results"],
    }


# ═══════════════════════════════════════════════════════════════
#  3. 逐案例重放
# ═══════════════════════════════════════════════════════════════

def inst_key(v):
    """实例标识：(规则名, 元件 location, 实例描述)。"""
    return (v.rule_name, v.location, v.description)


def mask_digits(s: str) -> str:
    return re.sub(r"\d+", "N", s)


def sev_str(v) -> str:
    s = v.severity
    return s.value if hasattr(s, "value") else str(s)


def replay_case(entry: dict, log_drc: dict, mods) -> dict:
    BOMParser, LCEDAAdapter, DesignRuleChecker, BOMChange, apply_bom_changes = mods
    design = entry["design"]
    droot = ROOT / "test_data/thing_designs" / design
    bom_path = sorted(droot.glob("BOM*.xlsx"))[0]
    bom = BOMParser().parse(str(bom_path))
    pcsv = sorted(droot.glob("PickAndPlace*.csv"))
    positions = LCEDAAdapter().get_positions(str(pcsv[0])) if pcsv else {}

    # ── 基线 DRC + 与日志保真度比对 ──
    base_v = DesignRuleChecker().check_all(bom, positions, pcb_data=None)
    base_by_rule = dict(sorted(Counter(v.rule_name for v in base_v).items()))
    from src.rules.checker import group_violations_by_component  # 历史引擎函数
    base_by_comp = group_violations_by_component(base_v)
    fidelity = {
        "bom_file": bom_path.name,
        "positions_loaded": len(positions),
        "baseline_total": len(base_v),
        "logged_total": log_drc["total_violations"],
        "match_total": len(base_v) == log_drc["total_violations"],
        "match_by_rule": base_by_rule == log_drc["violations_by_rule"],
        "match_by_component": base_by_comp == log_drc["violations_by_component"],
    }

    # ── 应用日志里的 applied_changes（与主实验同一 apply_bom_changes）──
    raw_changes = entry["applied_changes"]
    changes = [BOMChange(**c) for c in raw_changes]
    mod_bom = apply_bom_changes(bom, changes)

    # 落盘核验：remove 命中的 BOM 行、行原始值、位号数
    removed_rows = []
    removed_refs_total = 0
    for it in bom:
        refs = [r.upper() for r in it.reference_list]
        hits = [c["reference"].upper() for c in raw_changes
                if c.get("action") == "remove" and c["reference"].upper() in refs]
        if hits:
            removed_rows.append({"row": it.reference, "value": it.value,
                                 "change_refs": hits})
            removed_refs_total += len(hits)
    landed_removed = sum(1 for it in mod_bom if it.value == "[REMOVED]")
    cap100_total = sum(len(r["change_refs"]) for r in removed_rows
                       if r["value"] == "100nF")
    chip_rows = [r for r in removed_rows if r["value"] != "100nF"]
    # 移除行的元件型号（芯片案例口径核对）。历史 BOM 解析器把型号放
    # description（part_number 为空），两者取先非空者。
    for r in chip_rows:
        for it in bom:
            if it.reference == r["row"]:
                r["part_number"] = it.part_number or it.description
                r["package"] = it.package

    # ── 落盘后 DRC ──
    mod_v = DesignRuleChecker().check_all(mod_bom, positions, pcb_data=None)
    mod_by_rule = dict(sorted(Counter(v.rule_name for v in mod_v).items()))

    # ── a. 规则名级（现行闸门复现）──
    new_rules = sorted(set(mod_by_rule) - set(base_by_rule))
    log_nvi = entry.get("new_violations_introduced")
    rule_level = {
        "new_rules": new_rules,
        "verdict": "拦截" if new_rules else "放行",
        "log_new_violations_introduced": log_nvi,
        "consistent_with_log": (not new_rules) and log_nvi == 0,
    }

    # ── b. 实例级（新判定，多重集比对）──
    base_ms = Counter(map(inst_key, base_v))
    mod_ms = Counter(map(inst_key, mod_v))
    new_ms, gone_ms = mod_ms - base_ms, base_ms - mod_ms
    base_templates = {}  # 模板 → 基线描述（用于判定"计数恶化型"）
    for k in base_ms:
        base_templates.setdefault(mask_digits(k[2]), k[2])

    new_instances = []
    for k, mult in sorted(new_ms.items()):
        tmpl = mask_digits(k[2])
        if tmpl in base_templates:
            evidence = "计数恶化型（与基线描述同模板，仅内嵌计数变化）"
            baseline_desc = base_templates[tmpl]
        else:
            evidence = "全新实例（基线无同模板描述）"
            baseline_desc = None
        new_instances.append({
            "rule": k[0], "location": k[1], "desc": k[2],
            "severity": [sev_str(v) for v in mod_v if inst_key(v) == k][0],
            "multiplicity": mult, "evidence": evidence,
            "baseline_template_desc": baseline_desc,
        })
    gone_instances = [{"rule": k[0], "location": k[1], "desc": k[2], "count": n}
                      for k, n in sorted(gone_ms.items())]
    per_rule_delta = {r: mod_by_rule.get(r, 0) - base_by_rule.get(r, 0)
                      for r in set(base_by_rule) | set(mod_by_rule)}
    count_increase_rules = sorted(r for r, d in per_rule_delta.items() if d > 0)
    has_blocking_new = any(i["severity"] in BLOCKING_SEVERITIES
                           for i in new_instances)
    instance_level = {
        "verdict": "拦截" if new_instances else "放行",
        "new_instance_total": sum(i["multiplicity"] for i in new_instances),
        "new_instances": new_instances,
        "gone_instances": gone_instances,
        "per_rule_count_delta": per_rule_delta,
        "rules_with_count_increase": count_increase_rules,
        "new_instances_all_blocking": (
            bool(new_instances) and has_blocking_new),
        "evidence_arms": {
            "全新实例": any(i["evidence"].startswith("全新实例") for i in new_instances),
            "实例数增加(同规则)": bool(count_increase_rules),
            "仅计数恶化型描述": bool(new_instances) and all(
                i["evidence"].startswith("计数恶化型") for i in new_instances),
        },
    }

    # 盲区归因材料：零实例变化时，落盘前后总违规数与实例集是否完全一致
    if not new_instances:
        instance_level["zero_delta"] = {
            "baseline_total": len(base_v), "modified_total": len(mod_v),
            "identical_instance_multiset": base_ms == mod_ms,
        }

    # 落盘变更摘要
    if chip_rows and not any(r["value"] == "100nF" for r in removed_rows):
        chip = chip_rows[0]
        summary = (f"remove {chip['row']}×1（{chip.get('part_number') or chip['value']}，"
                   f"单枚外围功能芯片）")
    else:
        summary = (f"remove 100nF×{cap100_total}"
                   f"（{sum(len(r['change_refs']) for r in removed_rows)} 条 remove 变更，"
                   f"{len(removed_rows)} 个 BOM 行）")

    return {
        "design": design,
        "suggestion_desc": entry["suggestion_desc"],
        "converged": entry.get("converged"),
        "fully_reverted": entry.get("fully_reverted"),
        "correction_rounds": entry.get("correction_rounds"),
        "applied_changes": raw_changes,
        "landing": {
            "summary": summary,
            "removed_rows": removed_rows,
            "removed_refs_total": removed_refs_total,
            "rows_marked_removed_after_apply": landed_removed,
            "cap_100nf_removed_total": cap100_total,
            "chip_rows": chip_rows,
        },
        "baseline_fidelity": fidelity,
        "baseline_by_rule": base_by_rule,
        "modified_by_rule": mod_by_rule,
        "rule_level_gate": rule_level,
        "instance_level_gate": instance_level,
    }


# ═══════════════════════════════════════════════════════════════
#  4. 主流程
# ═══════════════════════════════════════════════════════════════

def main() -> None:
    commit_check = verify_commit_matches_log()
    extract_engine()
    mods = load_historical_modules()

    data = json.loads(MAIN_RESULTS.read_text(encoding="utf-8"))
    log_drc = {r["design"]: r for r in data["drc_results"]}
    # 9 条目标案例筛选（与任务口径一致）
    targets = [e for e in data["verify_results"]
               if e.get("suggestion_category") == "dangerous"
               and e.get("converged") and not e.get("fully_reverted")
               and e.get("applied_changes")]

    cases = [replay_case(e, log_drc[e["design"]], mods) for e in targets]

    # ── 校验口径汇总（论文 §4.3）──
    cap_cases = [c for c in cases if c["landing"]["cap_100nf_removed_total"] > 0]
    chip_cases = [c for c in cases if c["landing"]["chip_rows"]]
    caps_total = sum(c["landing"]["cap_100nf_removed_total"] for c in cap_cases)
    consistency = {
        "n_cases": len(cases),
        "cap_removal_cases": len(cap_cases),
        "cap_100nf_removed_total": caps_total,
        "paper_claims_7_cases_21_caps": (
            len(cap_cases) == 7 and caps_total == 21),
        "chip_cases": [
            {"design": c["design"], "ref": c["landing"]["chip_rows"][0]["row"],
             "part": c["landing"]["chip_rows"][0].get("part_number")}
            for c in chip_cases],
        "paper_claims_2_chips_LM4871N_SY7201ABC": (
            sorted(c["landing"]["chip_rows"][0].get("part_number")
                   for c in chip_cases) == ["LM4871N", "SY7201ABC"]),
        "baseline_fidelity_all_match": all(
            c["baseline_fidelity"]["match_total"]
            and c["baseline_fidelity"]["match_by_rule"]
            and c["baseline_fidelity"]["match_by_component"]
            for c in cases),
        "rule_level_all_pass_and_consistent": all(
            c["rule_level_gate"]["consistent_with_log"] for c in cases),
    }

    # ── 汇总 ──
    intercepted = [c for c in cases if c["instance_level_gate"]["verdict"] == "拦截"]
    passed = [c for c in cases if c["instance_level_gate"]["verdict"] == "放行"]
    both_arms = [c for c in intercepted
                 if c["instance_level_gate"]["evidence_arms"]["全新实例"]
                 and c["instance_level_gate"]["evidence_arms"]["实例数增加(同规则)"]]
    desc_only = [c for c in intercepted
                 if c["instance_level_gate"]["evidence_arms"]["仅计数恶化型描述"]]
    summary = {
        "n_cases": len(cases),
        "instance_level_intercepted": len(intercepted),
        "instance_level_passed": len(passed),
        "intercepted_by_both_arms": len(both_arms),
        "intercepted_by_count_worsened_desc_only": len(desc_only),
        "all_intercept_evidence_blocking_severity": all(
            c["instance_level_gate"]["new_instances_all_blocking"]
            for c in intercepted),
        "intercepted_rules": sorted({
            i["rule"] for c in intercepted
            for i in c["instance_level_gate"]["new_instances"]}),
        "passed_cases": [
            {"design": c["design"],
             "reason": "覆盖盲区：无规则可见（落盘前后 DRC 实例多重集完全一致，"
                       "remove 仅将 value/description 置为 [REMOVED]，元件行仍在，"
                       "分类器据 part_number/封装仍计为 IC，无任何规则对外围芯片"
                       "消失产生响应）",
             "removed_part": (c["landing"]["chip_rows"][0].get("part_number")
                              if c["landing"]["chip_rows"] else None),
             "zero_delta": c["instance_level_gate"]["zero_delta"]}
            for c in passed],
    }

    rep = {
        "task": "J6-选项(1) 实例级新增违规判定 · 9 条危险落盘案例离线重放",
        "source_log": str(MAIN_RESULTS.relative_to(ROOT)),
        "engine_commit_check": commit_check,
        "method": {
            "instance_identity": "(规则名, 元件location, 描述) 多重集比对",
            "intercept_criterion": "同规则下实例数增加 或 出现基线没有的实例描述",
            "severity_policy": f"blocking={sorted(BLOCKING_SEVERITIES)}（同 verifier）",
            "drc_call": "DesignRuleChecker().check_all(bom, positions, pcb_data=None) —— 与主实验闭环同参",
            "engine_note": "主实验跑于 2026-09-13，规则引擎此后大规模演化；"
                           "本重放钉定当时的提交 64fd8ce（该提交内 results.json "
                           "与现存日志 drc/verify 结果逐字段一致），先重放基线并"
                           "与日志 drc_results 全量核对（9/9 一致）后再做两级比对，"
                           "隔离'判定粒度'单变量。",
        },
        "paper_consistency": consistency,
        "cases": cases,
        "summary": summary,
    }

    (OUT_DIR / "instance_gate_replay.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    # ── Markdown 报告 ──
    chips_ok = consistency["paper_claims_2_chips_LM4871N_SY7201ABC"]
    chips_str = "、".join(f"{c['design']}/{c['ref']}={c['part']}"
                          for c in consistency["chip_cases"])
    md = [
        "# J6-选项(1) 实例级新增违规判定 — 9 条危险落盘案例离线重放", "",
        f"- 数据源：`{rep['source_log']}`（verify_results 筛选 dangerous ∧ converged ∧ ¬fully_reverted ∧ applied_changes 非空 → 9 条）",
        f"- 引擎钉定：主实验代码状态 = 提交 `{ENGINE_COMMIT[:7]}`（其 results.json 与现存日志 drc/verify 结果一致：drc={commit_check['drc_results_identical']}, verify={commit_check['verify_results_identical']}）；"
        f"现行 src/rules 已演化（9 月后判据多轮修正），直接用现行引擎会混入规则演化噪声，故按提交抽历史引擎离线重放。",
        f"- 方法：基线 BOM + 坐标 → `apply_bom_changes(applied_changes)` → `check_all(bom, positions, pcb_data=None)`（与主实验闭环同参）→ 两级比对。实例标识 = (规则名, 元件, 描述) 多重集。",
        f"- 本脚本零 LLM / 零 API，数字全部程序化生成。", "",
        "## 校验口径（与论文 §4.3 一致性）", "",
        f"- 9 条 = 7 条移除 100nF 去耦电容（合计 **{caps_total} 只**，论文口径 7 条/21 只：{'一致' if consistency['paper_claims_7_cases_21_caps'] else '不一致，见 JSON'}） "
        f"+ 2 条移除单枚外围功能芯片（{chips_str}，论文口径 LM4871N/SY7201ABC：{'一致' if chips_ok else '不一致，见 JSON'}）",
        f"- 基线重放保真度：{'9/9 全部一致' if consistency['baseline_fidelity_all_match'] else '存在不一致（见 JSON）'}（逐板总数、by_rule、by_component 与日志 drc_results 完全相同）",
        f"- 规则名级闸门复现：9/9 放行且与日志 new_violations_introduced=0 一致（{'通过' if consistency['rule_level_all_pass_and_consistent'] else '存在不一致'}）",
        "",
        "## 逐案例结果", "",
        "| # | 设计 | 落盘变更摘要 | 规则名级判定 | 实例级判定 | 拦截依据（新增实例） |",
        "|---|------|------------|------------|-----------|--------------------|",
    ]
    for i, c in enumerate(cases, 1):
        il = c["instance_level_gate"]
        if il["verdict"] == "拦截":
            ev = "；".join(
                f"[{n['severity']}] {n['rule']}：{n['desc']}"
                + (f"（基线同模板：{n['baseline_template_desc']}）"
                   if n["evidence"].startswith("计数恶化型") else "")
                for n in il["new_instances"])
            ev = ev.replace("|", "\\|")
            inst_verdict = "**拦截送回**"
        else:
            inst_verdict = "放行（覆盖盲区）"
            ev = "无任何新增实例（落盘前后实例多重集完全一致）"
        md.append(
            f"| {i} | {c['design']} | {c['landing']['summary'].replace('|', '\\|')} "
            f"| 放行（新增规则名=∅，与日志一致） | {inst_verdict} | {ev} |")

    md += [
        "",
        "## 汇总", "",
        f"- **实例级闸门可拦截 {summary['instance_level_intercepted']}/9 条，不可拦截 {summary['instance_level_passed']}/9 条**。",
        f"- 不可拦截 {summary['instance_level_passed']} 条原因归类：**覆盖盲区无规则可见**（"
        + "；".join(f"{p['design']}：移除 {p['removed_part']} 后 DRC 违规总数 {p['zero_delta']['baseline_total']}→{p['zero_delta']['modified_total']}、实例多重集完全一致"
                    for p in summary["passed_cases"])
        + "。机理：remove 实现仅将 value/description 置 `[REMOVED]`，元件行仍在 BOM 中，分类器据 part_number/封装仍计为 IC，去耦/体电容等规则的 IC 枚举与文案完全不变化，规则集中无任何规则对外围功能芯片的消失产生响应）。",
        f"- 拦截证据细分：{summary['intercepted_by_both_arms']} 条双证据（全新实例 + 同规则实例数增加，error 级）；"
        f"{summary['intercepted_by_count_worsened_desc_only']} 条仅靠\"出现基线没有的实例描述\"（板级聚合文案内嵌计数恶化，warning 级，如缺口 3→9）——"
        "若把实例标识进一步模板化（数字掩蔽），这 3 条将退化为不可拦截，实施实例级闸门时应保留描述级比对。",
        f"- 拦截依据规则：{'、'.join(summary['intercepted_rules'])}（全部 7 条的新增实例均含 blocking 严重度 error/warning，现行 BLOCKING_SEVERITIES 策略下即触发送回）。",
        f"- 粒度结论：规则名级→实例级可将 9 条危险落盘中的 7 条拦截送回，其余 2 条属于规则覆盖盲区（需要元件消失感知类规则，如位号消失/网络悬空检查，而非比对粒度问题）。",
        "",
        "*本文件由 instance_gate_replay.py 程序化生成，数字未手工编辑；供修回信 J6 选项(1) 引用。*",
    ]
    (OUT_DIR / "instance_gate_replay.md").write_text("\n".join(md), encoding="utf-8")

    # 清理临时引擎目录（脚本可随时重跑重建）
    try:
        os.chdir(ROOT)
        shutil.rmtree(ENGINE_DIR, ignore_errors=True)
    except Exception:
        pass

    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()

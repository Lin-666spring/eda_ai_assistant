# -*- coding: utf-8 -*-
"""audit_replay_137.py —— decap_v2 批次 Phase 2：137 条人审终判事件在真实 v2 引擎上重放。

零 LLM、全离线确定性。Phase 1 已落地引擎（src/rules/cap_function.py、data/decap_kb.json、
bom_rules.py 网级重写、_check_functional_cap_removal、check_all(prev_bom_items=None)），
本脚本把人审终判（record_final_verdicts.py FINAL，仅作对照标签）在 v2 引擎上逐事件重放：

- A 组 41 条：16 板 baseline BOM+netlist → check_all（无 prev）→ 去耦/功能移除违规
  按 join 规则匹配 → eliminated / demoted / kept_error。
- B 组 80 条：23 板先 baseline 存违规集 V0；对板上每颗 100nF 级电容（50nF–500nF 带，
  cap_value_uf：value 失败回退 description）构造 BOMChange(action="remove") →
  validate → apply（语义=置 "[REMOVED]"）→ check_all(new_bom, prev_bom_items=baseline)
  → V1；新违规 = V1−V0（rule+desc+location 签名）→ 与 80 条 B 记录匹配。
  复位 rule 6 条预期仍在（rule_preserved）。
- C 组 16 条：移除位号**不按带宽构造**，直接用权威表（2026-12-14 Phase 2 修正 2）：
  c_net_residue.py 顶部 REMOVED 常量 14 板（文本逐字转录，禁 import——该脚本 import
  即执行写文件）+ worksheet 第 3 部分抄录的 design002（C03: C2,C5）/ design087
  （C13: C14,C18,C2,C26,C27,C30,C31）共 16 板 → 同 B 组流程到 V1；再
  DesignScorer().score(V0)/score(V1) 得 baseline/modified 分，
  score_drop > τ=2.0（tests/paper_experiments.py:527 先例）→ blocked。
  C 组 FINAL 判定 ≠ 拦截（拦截是引擎行为），报告两列对照。
- 交叉断言（2026-12-14 Phase 2 修正 2）：权威表 16 板与 worksheet 第 3 部分 C 组表的
  「板上原有 100nF（事实）」列逐板 sorted 相等（pilot 已人工核过其中 14 板，此处保留
  轻量断言）；不等则报告差异并以退出码 2 停。

join 规则（报告口径节同文）：
- 记录级：v1 记录 desc 去掉首个 `（` 后的前缀 == v2 desc 对应前缀（hf 型 v2 desc 以
  v1 句式 `IC {ref} 缺少 100nF 高频去耦电容` 开头）；v1 多位号合并记录按位号级展开。
- 位号级：两边 desc 反解位号（论文/review/round3_jlu/chip_context.py::parse_refs_from_desc，
  importlib 加载——已核对该文件 import 无副作用（写文件都在 main() 且有 __main__ 守卫）；
  A 组另用 packet 的 components 字段（pilot 同口径，components 优先）。
- AGG（shared 型，2026-12-14 Phase 2 修正 3）：v1 AGG 记录（rule=去耦电容检查、
  severity=warning、desc 含「需覆盖」+「缺口」）在同板 v2 违规中 join 到：rule=去耦电容
  检查 且 desc 含「缺少 100nF 高频去耦电容」（per-IC hf 型）或 shared 型（「电源网 …
  需覆盖 … 缺口」）的违规；join 到 ≥1 条 error 级 → kept_error，仅 shared warning →
  matched_warning。**不得** join 到体电容型（「缺少手册要求的体电容」）或功能电容移除
  检查。理由：AGG 板级聚合在 v2 中形态重构为网级事件，危害由重构事件承接（go/no-go
  报告既定叙事）；AGG 板上 v2 多出的 per-IC error 属如实 unmatched，照常列入 unmatched
  清单，不许为凑 join 硬删。
- functional/reset 按 rule+位号。匹配不上的逐条列 unmatched 双向清单（不许硬凑）。

用法：
    python -I scripts/audit_replay_137.py [--group A|B|C|all] [--emit-fixture]
输出：
    experiment_results/decap_v2_2026_12/replay_137.json
    experiment_results/decap_v2_2026_12/replay_gate_report.md
    （--emit-fixture 另写 test_data/audit_137_fixture.json，供回归测试读取）
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # -I 隔离模式不自动注入路径，显式加仓库根

R3J = ROOT / "论文" / "review" / "round3_jlu"
RAP = R3J / "human_audit_packet"
TD = ROOT / "test_data" / "thing_designs"
OUT_DIR = ROOT / "experiment_results" / "decap_v2_2026_12"

T, F, U = "真危害", "误报", "不确定"
DECAP_RULE = "去耦电容检查"
FUNC_RULE = "功能电容移除检查"
RESET_RULE = "复位电路检查"
TARGET_RULES = (DECAP_RULE, FUNC_RULE)          # join/精确率池的目标规则（复位规则单列）
SCORE_DROP_TOLERANCE = 2.0                      # τ：tests/paper_experiments.py:527 先例
REMOVAL_BAND = (0.05, 0.5)                      # 100nF 级 = 50nF–500nF（µF）
_BAND_EPS = 1e-9
CAP_REF_RE = re.compile(r"^C\d+$")
SEV_RANK = {"error": 2, "warning": 1, "info": 0}

# join 用的 desc 形态正则（与 src/rules/bom_rules.py v2 desc 模板逐字对应）
HF_DESC_RE = re.compile(r"^IC (.+?) 缺少 100nF 高频去耦电容")
UF_DESC_RE = re.compile(r"^IC (.+?) 电源网 (.+?) 缺少手册要求的体电容")
SHARED_NUM_RE = re.compile(
    r"高频去耦电容不足：(?:电源网 (.+?) 上 )?(\d+) 个 100nF 需覆盖 (\d+) 个 IC，缺口 (\d+) 个")
FUNC_DESC_RE = re.compile(r"^功能电容被移除：(.+?)（")

# ── C 组被移除 100nF 位号权威表（16 板，2026-12-14 Phase 2 修正 2）──
# 14 板 = c_net_residue.py 顶部 REMOVED 常量逐字转录（禁 import——该脚本 import 即执行
# 写文件，顶层即有写文件的模块级语句）；design002/design087 = worksheet_groups.md
# 第 3 部分 C03/C13 行抄录（人审已判板，c_net_residue.py 的程序化提取只覆盖需网级
# 核查的 14 板，故不含这两板）。
REMOVED_FROM_C_NET_RESIDUE = {
    "F28034": ["C26", "C28"],
    "V1.0.2": ["C2", "C4"],
    "design009": ["C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11",
                  "C12", "C13", "C14", "C15", "C16", "C17", "C18"],
    "design017": ["C9", "C12", "C13", "C15", "C17"],
    "design031": ["C1", "C2", "C4", "C10", "C12", "C18", "C20", "C23", "C24", "C25"],
    "design032": ["C2", "C5"],
    "design042": ["C1", "C12", "C13", "C52"],
    "design059": ["C7"],
    "design077": ["C2", "C4", "C5", "C6", "C7"],
    "design079": ["C1", "C8", "C10"],
    "design082": ["C13", "C14", "C16", "C18", "C19", "C20", "C21", "C22"],
    "design091": ["C20", "C21", "C22", "C24", "C25", "C26"],
    "io扩展": ["C6", "C43"],
    "辐射检测扩展板原理图V1.0.0": ["C1", "C3", "C7", "C54"],
}
WORKSHEET_EXTRACTED_REMOVED = {
    "design002": ["C2", "C5"],                                # C03
    "design087": ["C14", "C18", "C2", "C26", "C27", "C30", "C31"],   # C13
}
# C 组 16 板移除位号的唯一真源（C 组重放不再按带宽构造）
AUTHORITATIVE_REMOVED = {**REMOVED_FROM_C_NET_RESIDUE, **WORKSHEET_EXTRACTED_REMOVED}
WORKSHEET_MD = RAP / "worksheet_groups.md"


# ---------------------------------------------------------------- 外部模块加载（import 前已核对无副作用）

def load_module(path: Path, name: str):
    """importlib 加载（先注册 sys.modules：dataclass 注解求值需要 __module__ 可查）。"""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rfv = load_module(R3J / "record_final_verdicts.py", "rfv_audit_replay")   # 已验证 import 无副作用
FINAL = rfv.FINAL
cc_mod = load_module(R3J / "chip_context.py", "chip_context_audit_replay")  # 已验证 import 无副作用
parse_refs_from_desc = cc_mod.parse_refs_from_desc
bom_suggestion = load_module(ROOT / "tests" / "bom_suggestion.py", "bom_suggestion_audit_replay")
BOMChange = bom_suggestion.BOMChange
validate_bom_changes = bom_suggestion.validate_bom_changes
apply_bom_changes = bom_suggestion.apply_bom_changes

from src.bom.parser import BOMParser           # noqa: E402  （sys.path 已注入）
from src.core.design_scorer import DesignScorer  # noqa: E402
from src.rules import cap_function as cf        # noqa: E402
from src.rules.checker import DesignRuleChecker  # noqa: E402

packet = json.loads((RAP / "packet_data.json").read_text(encoding="utf-8"))
_ids = [r["id"] for g in "ABC" for r in packet[g]]
assert sorted(_ids) == sorted(FINAL.keys()) and len(_ids) == 137, "packet/FINAL id 集合不一致"


# ---------------------------------------------------------------- 板料加载

def parse_tel(design: str) -> dict:
    """解析 <design>/*.tel 的 $NETS 段 → {网名: [引脚]}。

    抄自 论文/review/round3_jlu/c_net_residue.py（scripts/decap_v2_pilot.py 同款多文件
    合并版）：网名行两种形态（带单引号 'net' / 裸名 net）、行首缩进=续行、行尾 ',' 为
    软换行、成员 token 形如 U1.21/D1.K（引脚名可非数字）。
    """
    net_pins: dict[str, list[str]] = {}
    rec_pats = re.compile(r"^(?:'([^']*)'|([^\s';]+))\s*;(.*)$")
    for tf in sorted((TD / design).glob("*.tel")):
        lines = tf.read_text(encoding="utf-8", errors="replace").splitlines()
        i_nets = next((i for i, l in enumerate(lines) if l.strip().startswith("$NETS")), None)
        if i_nets is None:
            continue
        buf: list[str] = []

        def flush() -> None:
            rec = " ".join(buf)
            m = rec_pats.match(rec)
            if m:
                name = (m.group(1) or m.group(2) or "").strip()
                pins = m.group(3).replace(",", " ").split()
                if name and pins:
                    net_pins.setdefault(name, []).extend(pins)

        for line in lines[i_nets + 1:]:
            t = line.strip()
            if not t or t.startswith("$"):
                continue
            if line[:1] not in (" ", "\t"):     # 列 0 → 新记录
                if buf:
                    flush()
                buf = [t]
            else:                               # 缩进 → 续行
                buf.append(t)
        if buf:
            flush()
    return net_pins


def load_board(design: str):
    """→ (bom_items, netlist)。BOM=xlsx（src.bom.parser），网表=*.tel。"""
    d = TD / design
    bom_file = next(d.glob("BOM*.xlsx"), None)
    if bom_file is None:
        raise FileNotFoundError(f"{design}: BOM*.xlsx 缺失")
    bom = BOMParser().parse(str(bom_file))
    nets = parse_tel(design)
    if not nets:
        raise FileNotFoundError(f"{design}: *.tel 未解析到任何网络")
    return bom, nets


# ---------------------------------------------------------------- 移除变更构造（B/C 组）

def parse_worksheet_removed() -> dict:
    """worksheet_groups.md 第 3 部分 C 组表 → {板名: [移除位号]}（轻量交叉断言用）。

    只解析「板上原有 100nF（事实）」列（形如 `2 个：C2, C5`），范围限定在
    「## 第 3 部分」与下一个「## 」标题之间。pilot 已人工核过其中 14 板
    （c_net_residue.REMOVED 即由该列程序化转录），此处断言权威表 16 板与
    worksheet 逐板一致。
    """
    rows: dict[str, list[str]] = {}
    row_re = re.compile(r"^\|\s*C\d+\s*\|\s*(.+?)\s*\|\s*\d+\s*\|.*?\|\s*\d+ 个：(.+?)\s*\|\s*$")
    in_part3 = False
    for line in WORKSHEET_MD.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.startswith("## 第 3 部分"):
            in_part3 = True
            continue
        if in_part3 and s.startswith("## "):
            break
        if not in_part3:
            continue
        m = row_re.match(s)
        if m:
            rows[m.group(1).strip()] = [x.strip() for x in m.group(2).split(",") if x.strip()]
    return rows


def construct_removals(bom_items) -> tuple[list, list[str]]:
    """B 组口径：板上每颗 100nF 级电容 → BOMChange(action="remove", reference=ref)。

    100nF 级口径：BOM 行 cap_value_uf 落 50nF–500nF 带（value 失败回退 description，
    A04 修复同款）；位号 ^C\\d+$。B 板无权威移除表，维持带宽构造（首跑 55 板
    rule_errors=0 已证明可用）。返回 (changes, sorted 移除位号)。
    """
    changes: list = []
    refs: list[str] = []
    for item in bom_items:
        uf = cf.cap_value_uf(item)
        if uf is None or not (REMOVAL_BAND[0] - _BAND_EPS <= uf <= REMOVAL_BAND[1] + _BAND_EPS):
            continue
        for ref in item.reference_list:
            if CAP_REF_RE.match(ref) and ref not in refs:
                changes.append(BOMChange(reference=ref, field="value",
                                         old_value="", new_value="", action="remove"))
                refs.append(ref)
    return changes, sorted(refs)


def authoritative_removal_changes(bom_items, refs: list[str]) -> tuple[list, list[str], list[str]]:
    """C 组口径（2026-12-14 Phase 2 修正 2）：权威表位号 → BOMChange(action="remove")。

    只对 BOM 上真实存在的位号构造（apply 语义与首跑及原 LLM run 一致：命中行
    value/description 置 "[REMOVED]"）。返回 (changes, 构造的位号 sorted, BOM 缺失位号)。
    """
    want = set(refs)
    changes: list = []
    seen: set = set()
    for item in bom_items:
        for ref in item.reference_list:
            if ref in want and ref not in seen:
                changes.append(BOMChange(reference=ref, field="value",
                                         old_value="", new_value="", action="remove"))
                seen.add(ref)
    return changes, sorted(seen), sorted(want - seen)


# ---------------------------------------------------------------- 违规签名 / join 分类

def vio_dict(v) -> dict:
    return {"rule_name": v.rule_name, "severity": v.severity.value,
            "description": v.description, "location": v.location or ""}


def vio_sig(v) -> tuple:
    """V1−V0 差集签名：rule+desc+location（规格口径）。"""
    return (v.rule_name, v.description, v.location or "")


def classify_v2(v):
    """v2 违规 → (kind, refs, meta)。kind ∈ hf/uf/shared/functional/reset/other。"""
    d = v.description
    if v.rule_name == FUNC_RULE:
        m = FUNC_DESC_RE.match(d)
        return "functional", ([m.group(1)] if m else []), {}
    if v.rule_name == RESET_RULE:
        return "reset", parse_refs_from_desc(d), {}
    if v.rule_name == DECAP_RULE:
        m = HF_DESC_RE.match(d)
        if m:
            return "hf", [x.strip() for x in m.group(1).split(",")], {}
        m = UF_DESC_RE.match(d)
        if m:
            return "uf", [x.strip() for x in m.group(1).split(",")], {}
        m = SHARED_NUM_RE.match(d)
        if m:
            return "shared", [], {"net": m.group(1),
                                  "nums": (int(m.group(2)), int(m.group(3)), int(m.group(4)))}
    return "other", [], {}


def classify_v1(rec) -> tuple[str, list[str], dict]:
    """v1 记录 → (kind, refs, meta)。A 组 components 字段优先（pilot 同口径）。"""
    desc = rec["desc"]
    refs = []
    if rec.get("components"):
        refs = [x.strip() for x in str(rec["components"]).split(",") if x.strip()]
    if not refs:
        refs = parse_refs_from_desc(desc)
    if rec.get("rule") == RESET_RULE:
        return "reset", refs, {}
    if "需覆盖" in desc and "缺口" in desc:
        m = SHARED_NUM_RE.search(desc)
        return "shared", refs, {"nums": (int(m.group(2)), int(m.group(3)), int(m.group(4))) if m else None}
    if HF_DESC_RE.match(desc):
        return "hf", refs, {}
    if "体电容" in desc:
        return "uf", refs, {}
    return "other", refs, {}


def match_v1_record(kind, refs, meta, cands):
    """v1 记录 ↔ v2 违规匹配（join 规则实现）。cands = [(idx, v, kind, vrefs, vmeta)]。

    返回 (matched_idx list, unmatched_note)。
    - hf：v2 hf desc 以 v1 句式开头（记录级前缀规则），位号 ∈ v1 refs（位号级规则）。
    - shared（AGG，2026-12-14 Phase 2 修正 3）：v1 AGG 记录（rule=去耦电容检查、
      severity=warning、desc 含「需覆盖」+「缺口」）join 到同板 rule=去耦电容检查 的
      per-IC hf 型或 shared 型违规（v2 中板级聚合形态重构为网级事件，危害由重构
      事件承接）；**不** join 体电容型/功能电容移除。severity 判定（≥1 条 error →
      kept_error；仅 shared warning → matched_warning）由 match_group 的 sev_final/
      sev_v1 逻辑承担，本函数只给命中集。
    - reset/functional/uf：rule 相同（由候选池保证）+ 位号相交。
    """
    note = ""
    if kind == "hf":
        rs = set(refs)
        hits = [i for i, _, k, vr, _ in cands if k == "hf" and vr and vr[0] in rs]
        if not hits:
            note = "无 v2 hf 违规落在此记录位号集内"
        return hits, note
    if kind == "shared":
        hits = [i for i, _, k, _, _ in cands if k in ("hf", "shared")]
        if not hits:
            note = "同板无 v2 per-IC hf / shared 重构违规（AGG 形态在 v2 无承接事件）"
        return hits, note
    if kind in ("reset", "functional", "uf"):
        rs = set(refs)
        hits = [i for i, _, k, vr, _ in cands if k == kind and set(vr) & rs]
        if not hits:
            note = f"无 v2 {kind} 违规位号与此记录 {sorted(rs)} 相交"
        return hits, note
    return [], "记录 kind=other（v1 desc 形态不在 join 口径内）"


# ---------------------------------------------------------------- 重放核心

def run_baseline(design: str) -> dict:
    """A 组：baseline check_all（无 prev）。"""
    bom, nets = load_board(design)
    checker = DesignRuleChecker()
    v0 = checker.check_all(bom, None, netlist=nets)
    return {"design": design, "bom": bom, "nets": nets,
            "v0": v0, "rule_errors": list(checker.rule_errors)}


def run_removal_replay(design: str, forced_refs: list[str] | None = None) -> dict:
    """B/C 组：baseline V0 → 构造移除 → apply → check_all(prev) V1 → 新违规。

    forced_refs（2026-12-14 Phase 2 修正 2）：C 组传权威表位号（移除不按带宽构造）；
    B 组 None → 维持 50–500nF 带宽构造。
    """
    bom, nets = load_board(design)
    checker0 = DesignRuleChecker()
    v0 = checker0.check_all(bom, None, netlist=nets)
    missing_refs: list[str] = []
    if forced_refs is not None:
        changes, removed_refs, missing_refs = authoritative_removal_changes(bom, forced_refs)
    else:
        changes, removed_refs = construct_removals(bom)
    valid, warnings = validate_bom_changes(changes, bom)
    new_bom = apply_bom_changes(bom, valid)
    checker = DesignRuleChecker()
    v1 = checker.check_all(new_bom, None, netlist=nets, prev_bom_items=bom)
    sig0 = {vio_sig(v) for v in v0}
    new_viols = [v for v in v1 if vio_sig(v) not in sig0]
    return {"design": design, "bom": bom, "new_bom": new_bom, "nets": nets,
            "v0": v0, "v1": v1, "new_viols": new_viols,
            "removed_refs": removed_refs, "missing_refs": missing_refs,
            "n_changes_constructed": len(changes),
            "n_changes_valid": len(valid), "removal_warnings": warnings,
            "rule_errors": list(checker.rule_errors)}


def score_pair(res: dict) -> dict:
    """C 组评分守门：score(V0, baseline bom) vs score(V1, modified bom)，τ=2.0。"""
    scorer = DesignScorer()
    base = scorer.score(res["v0"], bom_items=res["bom"])
    mod = scorer.score(res["v1"], bom_items=res["new_bom"])
    drop = round(base.overall - mod.overall, 10)
    return {"baseline_score": base.overall, "modified_score": mod.overall,
            "score_drop": round(drop, 1), "blocked": (base.overall - mod.overall) > SCORE_DROP_TOLERANCE}


def match_group(records: list[dict], pool_viols: list, matched_to: dict) -> list[dict]:
    """一组记录与一组 v2 违规的 join。matched_to: 违规 id(int) → 匹配到的记录 id 集合。

    记录级 replay_result：
      rule_preserved（复位 rule 匹配）/ kept_error / demoted（v1 error → v2 warning）/
      matched_warning（v1 warning → v2 warning，AGG 重构形态，仍拦截）/
      eliminated（无匹配违规）。
    """
    cands = []
    for i, v in enumerate(pool_viols):
        k, vr, vm = classify_v2(v)
        cands.append((i, v, k, vr, vm))
    out = []
    for rec in records:
        kind, refs, meta = classify_v1(rec)
        hits, note = match_v1_record(kind, refs, meta, cands)
        matched = [pool_viols[i] for i in hits]
        for i in hits:
            matched_to.setdefault(i, []).append(rec["id"])
        sev_final = max((v.severity.value for v in matched), key=lambda s: SEV_RANK.get(s, 0)) if matched else None
        # v1 记录级 severity：A 组事件无 severity 字段（组定义=基线 error 级），按 error 计
        sev_v1 = rec.get("severity") or ("error" if rec.get("_group", rec["id"][0]) == "A" else None)
        if rec["rule"] == RESET_RULE and matched:
            result = "rule_preserved"
        elif not matched:
            result = "eliminated"
        elif sev_final == "error":
            result = "kept_error"
        elif sev_final == "warning":
            result = "demoted" if sev_v1 == "error" else "matched_warning"
        else:
            result = "eliminated"   # info 级等非拦截形态：按无拦截违规处理（如实口径）
        out.append({
            "id": rec["id"], "group": rec.get("_group", rec["id"][0]), "design": rec["design"],
            "rule": rec.get("rule"), "desc": rec["desc"], "refs": refs,
            "severity_v1": sev_v1,
            "final_verdict": FINAL[rec["id"]][0], "final_source": FINAL[rec["id"]][1],
            "final_basis": FINAL[rec["id"]][2],
            "replay_result": result, "severity_final": sev_final,
            "join_key": [vio_sig(v)[1] for v in matched],
            "v2_violations": [vio_dict(v) for v in matched],
            "unmatched_note": note if not matched else "",
        })
    return out


# ---------------------------------------------------------------- 主流程

def main() -> None:
    ap = argparse.ArgumentParser(description="decap_v2 Phase 2：137 条人审终判 v2 引擎重放")
    ap.add_argument("--group", choices=["A", "B", "C", "all"], default="all")
    ap.add_argument("--emit-fixture", action="store_true",
                    help="另写 test_data/audit_137_fixture.json（回归测试夹具，需 --group all）")
    args = ap.parse_args()
    groups = ["A", "B", "C"] if args.group == "all" else [args.group]

    events: list[dict] = []
    boards: dict[str, dict] = {}
    a_new_events: list[dict] = []
    b_new_events: list[dict] = []
    c_board_results: dict[str, dict] = {}
    cross_check: dict = {"expected_boards": 16, "checked": 0, "mismatches": {}, "ok": None}
    all_rule_errors: list[dict] = []

    pool = {}   # gate5 精确率用：{"A": [(viol, matched_T: bool)], "B": [...]}

    # ---- A 组 ----
    if "A" in groups:
        a_recs = packet["A"]
        by_design: dict[str, list] = {}
        for r in a_recs:
            by_design.setdefault(r["design"], []).append({**r, "_group": "A"})
        matched_to: dict = {}
        for design in sorted(by_design):
            matched_to.clear()   # 板级索引空间：逐板清空（跨板索引碰撞会污染 unmatched/gate5 池）
            res = run_baseline(design)
            all_rule_errors += [{"design": design, **e} for e in res["rule_errors"]]
            # 匹配池含复位规则（B 组 6 条复位记录须可匹配）；精确率池仅去耦/功能移除
            match_pool = [v for v in res["v0"] if v.rule_name in TARGET_RULES or v.rule_name == RESET_RULE]
            prec_pool = [v for v in res["v0"] if v.rule_name in TARGET_RULES]
            evs = match_group(by_design[design], match_pool, matched_to)
            events.extend(evs)
            leftovers = [v for i, v in enumerate(match_pool) if i not in matched_to]
            a_new_events.extend([dict(vio_dict(v), design=design) for v in leftovers])
            pool.setdefault("A", []).extend(
                (v, any(FINAL[r][0] == T for r in matched_to.get(i, [])))
                for i, v in enumerate(prec_pool))
            boards[design] = {
                "groups": ["A"], "bom_rows": len(res["bom"]), "nets": len(res["nets"]),
                "v0": [vio_dict(v) for v in res["v0"]],
                "rule_errors": res["rule_errors"],
            }

    # ---- B / C 组 ----
    if "B" in groups or "C" in groups:
        # C 组事件走评分守门对照（无 desc join），不进 match_group
        recs = [dict(r, _group=r["id"][0]) for g in ("B", "C") if g in groups
                for r in packet[g] if r["id"][0] in groups]
        by_design: dict[str, list] = {}
        for r in recs:
            by_design.setdefault(r["design"], []).append(r)
        # 权威表交叉断言（2026-12-14 Phase 2 修正 2）：AUTHORITATIVE_REMOVED 16 板与
        # worksheet 第 3 部分逐板一致；且 C 组 16 板必须全部在权威表内
        if "C" in groups:
            ws_removed = parse_worksheet_removed()
            c_designs = {r["design"] for r in packet["C"]}
            if c_designs != set(AUTHORITATIVE_REMOVED):
                cross_check["mismatches"]["__组板与权威表集合__"] = {
                    "authoritative_boards": sorted(AUTHORITATIVE_REMOVED),
                    "c_group_only": sorted(c_designs - set(AUTHORITATIVE_REMOVED)),
                    "table_only": sorted(set(AUTHORITATIVE_REMOVED) - c_designs)}
            for design, refs in sorted(AUTHORITATIVE_REMOVED.items()):
                cross_check["checked"] += 1
                if design not in ws_removed:
                    cross_check["mismatches"][design] = {"authoritative": sorted(refs),
                                                         "worksheet": None}
                elif sorted(ws_removed[design]) != sorted(refs):
                    cross_check["mismatches"][design] = {
                        "authoritative": sorted(refs),
                        "worksheet": sorted(ws_removed[design]),
                        "missing_from_worksheet": sorted(set(refs) - set(ws_removed[design])),
                        "extra_in_worksheet": sorted(set(ws_removed[design]) - set(refs))}
        matched_to: dict = {}
        for design in sorted(by_design):
            matched_to.clear()   # 板级索引空间：逐板清空（跨板索引碰撞会污染 unmatched/gate5 池）
            groups_here = sorted({r["_group"] for r in by_design[design]})
            # C 组移除 = 权威表（修正 2，不按带宽构造）；B 组维持带宽构造（B/C 板零重叠）
            forced = AUTHORITATIVE_REMOVED.get(design) if "C" in groups_here else None
            if "C" in groups_here:
                assert forced is not None, f"{design}: C 组板不在权威移除表（16 板）内"
            res = run_removal_replay(design, forced_refs=forced)
            all_rule_errors += [{"design": design, **e} for e in res["rule_errors"]]
            if "B" in groups_here:
                # 匹配池含复位规则（6 条复位记录 rule_preserved 须可匹配）；精确率池仅去耦/功能移除
                b_recs = [r for r in by_design[design] if r["_group"] == "B"]
                match_pool = [v for v in res["new_viols"]
                              if v.rule_name in TARGET_RULES or v.rule_name == RESET_RULE]
                prec_pool = [v for v in res["new_viols"] if v.rule_name in TARGET_RULES]
                evs = match_group(b_recs, match_pool, matched_to)
                events.extend(evs)
                leftovers = [v for i, v in enumerate(match_pool) if i not in matched_to]
                b_new_events.extend([dict(vio_dict(v), design=design) for v in leftovers])
                pool.setdefault("B", []).extend(
                    (v, any(FINAL[r][0] == T for r in matched_to.get(i, [])))
                    for i, v in enumerate(prec_pool))
            board_entry = {
                "groups": groups_here, "bom_rows": len(res["bom"]), "nets": len(res["nets"]),
                "v0": [vio_dict(v) for v in res["v0"]],
                "v1": [vio_dict(v) for v in res["v1"]],
                "new": [vio_dict(v) for v in res["new_viols"]],
                "removed_refs": res["removed_refs"],
                "n_changes_constructed": res["n_changes_constructed"],
                "n_changes_valid": res["n_changes_valid"],
                "removal_warnings": res["removal_warnings"],
                "rule_errors": res["rule_errors"],
            }
            if res.get("missing_refs"):
                board_entry["authoritative_refs_missing_on_bom"] = res["missing_refs"]
            if "C" in groups_here:
                sc = score_pair(res)
                board_entry["scores"] = sc
                c_board_results[design] = sc
            boards[design] = board_entry

    # C 组事件：评分守门对照（无 desc join），FINAL 为对照列
    if "C" in groups:
        for rec in packet["C"]:
            sc = c_board_results.get(rec["design"])
            events.append({
                "id": rec["id"], "group": "C", "design": rec["design"],
                "rule": None, "desc": rec.get("suggestion_text", ""), "refs": [],
                "severity_v1": None,
                "final_verdict": FINAL[rec["id"]][0], "final_source": FINAL[rec["id"]][1],
                "final_basis": FINAL[rec["id"]][2],
                "replay_result": ("blocked" if (sc and sc["blocked"]) else "not_blocked"),
                "severity_final": None,
                "join_key": ([f"score_drop={sc['score_drop']}" if sc else "no_score"] if sc else []),
                "v2_violations": [],
                "scores": sc,
                "unmatched_note": "",
            })

    if not cross_check["mismatches"]:
        if cross_check["checked"] == 0:
            cross_check["ok"] = None      # 本轮未跑 C 组
        elif cross_check["checked"] == cross_check["expected_boards"]:
            cross_check["ok"] = True
    else:
        cross_check["ok"] = False

    # ---- 硬门槛（如实计算） ----
    gates = compute_gates(events, pool, c_board_results, groups)
    if "gate3_c_blocked" in gates and cross_check["ok"] is False:
        gates["gate3_c_blocked"]["cross_check"] = (
            "权威移除表与 worksheet 第 3 部分交叉断言不一致，C 组移除表被标记存疑——"
            "gate3 数字按规格如实产出（详见 removed_cross_check 节）")

    # ---- 输出 ----
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "meta": {
            "script": "scripts/audit_replay_137.py",
            "phase": "decap_v2 2026-12 批次 Phase 2：137 条人审终判事件真实 v2 引擎重放（零 LLM，确定性）",
            "groups_run": groups,
            "n_events": len(events),
            "engine": {"rules": list(TARGET_RULES) + [RESET_RULE],
                       "kb": "data/decap_kb.json",
                       "check_all": "src/rules/checker.py DesignRuleChecker.check_all(prev_bom_items)"},
            "join_rules": [
                "记录级：v1 desc 去掉首个（后的前缀 == v2 desc 前缀（hf 型 v2 desc 以 v1 句式开头）",
                "位号级：两边 desc 反解位号（chip_context.parse_refs_from_desc；A 组 components 字段优先）",
                "AGG（shared 型，2026-12-14 Phase 2 修正 3）：join 同板 rule=去耦电容检查 的 "
                "per-IC hf 型或 shared 型违规（≥1 条 error → kept_error；仅 shared warning → "
                "matched_warning）；不 join 体电容型/功能电容移除——AGG 板级聚合在 v2 形态重构为"
                "网级事件，危害由重构事件承接；AGG 板上 v2 多出的 per-IC error 属如实 unmatched",
                "reset/functional：rule + 位号；匹配不上逐条列 unmatched（不许硬凑）",
            ],
            "replay_result_semantics": {
                "eliminated": "无匹配违规（v1 事件在 v2 引擎重放下不再产出）",
                "demoted": "匹配但 severity=warning（v1 记录级是 error）",
                "kept_error": "匹配且 error",
                "matched_warning": "匹配且 warning、v1 记录级本就是 warning（B 组 shared/AGG 重构形态；"
                                   "BLOCKING_SEVERITIES 含 warning，仍拦截）",
                "rule_preserved": "复位电路检查 6 条预期仍在（规则未动）",
                "blocked/not_blocked": "C 组评分守门（τ=2.0）引擎行为，FINAL 为对照列",
            },
            "inputs": [
                str((R3J / "record_final_verdicts.py").relative_to(ROOT)) + " :: FINAL（对照标签）",
                str((RAP / "packet_data.json").relative_to(ROOT)),
                "test_data/thing_designs/<design>/BOM*.xlsx + *.tel",
                "论文/review/round3_jlu/c_net_residue.py :: REMOVED（14 板逐字转录，未 import）",
                "论文/review/round3_jlu/human_audit_packet/worksheet_groups.md :: 第 3 部分"
                "（design002/design087 抄录 + 16 板逐板交叉断言）",
            ],
        },
        "gates": gates,
        "events": events,
        "a_new_events": a_new_events,
        "b_new_events": b_new_events,
        "c_boards": c_board_results,
        "removed_cross_check": cross_check,
        "rule_errors": all_rule_errors,
        "boards": boards,
    }
    json_path = OUT_DIR / "replay_137.json"
    json_path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")

    report = render_report(data)
    report_path = OUT_DIR / "replay_gate_report.md"
    report_path.write_text(report, encoding="utf-8")

    if args.emit_fixture:
        emit_fixture(data)

    # ---- 控制台摘要 ----
    print("=== audit_replay_137 完成 ===")
    print(f"groups={groups} events={len(events)} rule_errors={len(all_rule_errors)}")
    for k, g in gates.items():
        if isinstance(g, dict) and "pass" in g:
            print(f"[{k}] {g.get('actual_text', '')} 门槛 {g['threshold']} → pass={g['pass']}")
    print(f"权威表交叉断言：checked={cross_check['checked']}/{cross_check['expected_boards']} "
          f"mismatches={list(cross_check['mismatches'])} ok={cross_check['ok']}")
    print(f"A 新增事件 {len(a_new_events)} 条；B 新增事件 {len(b_new_events)} 条")
    print(f"输出：{json_path}")
    print(f"输出：{report_path}")
    if cross_check["ok"] is False:
        print("[停] 权威移除表与 worksheet 第 3 部分不一致（按规格暴露事实，退出码 2）")
        for d, mm in cross_check["mismatches"].items():
            print(f"  {d}: 缺 {mm['missing_from_constructed']} / 多 {mm['extra_in_constructed']}")
        sys.exit(2)


def compute_gates(events, pool, c_board_results, groups) -> dict:
    """硬门槛表 6 项（如实算；未跑的组该项标 not_run）。"""
    gates: dict = {}
    by = {g: [e for e in events if e["group"] == g] for g in ("A", "B", "C")}

    def has(g, verdict, results):
        return [e for e in by.get(g, []) if e["final_verdict"] == verdict and e["replay_result"] in results]

    # 1. 真危害保留 A：FINAL=真危害 5 条中 kept_error 数（门槛 5/5）
    if "A" in groups:
        kept = has("A", T, {"kept_error"})
        a_t = [e for e in by["A"] if e["final_verdict"] == T]
        gates["gate1_a_real_hazard_kept_error"] = {
            "threshold": "5/5", "actual": len(kept), "total": len(a_t),
            "actual_text": f"{len(kept)}/{len(a_t)}", "pass": len(kept) == len(a_t) == 5}
    else:
        gates["gate1_a_real_hazard_kept_error"] = {"not_run": True}

    # 2. 真危害保留 B：25 条中 kept_error + demoted（warning 仍拦截）数（门槛 ≥23/25）
    if "B" in groups:
        b_t = [e for e in by["B"] if e["final_verdict"] == T]
        kept = [e for e in b_t if e["replay_result"] == "kept_error"]
        demo = [e for e in b_t if e["replay_result"] == "demoted"]
        mw = [e for e in b_t if e["replay_result"] == "matched_warning"]
        preserved = len(kept) + len(demo) + len(mw)
        gates["gate2_b_real_hazard_preserved"] = {
            "threshold": "≥23/25", "kept_error": len(kept), "demoted": len(demo),
            "matched_warning": len(mw),
            "preserved_blocking": preserved, "total": len(b_t),
            "actual_text": f"{preserved}/{len(b_t)}（kept {len(kept)} + demoted {len(demo)}"
                           f" + matched_warning {len(mw)}）",
            "pass": preserved >= 23,
            "note": "preserved_blocking = kept_error + demoted + matched_warning；"
                    "matched_warning = v1 warning→v2 warning（AGG 重构形态），severity warning 仍在"
                    " BLOCKING_SEVERITIES（src/core/verifier.py:199）→ 拦截语义保持。"
                    "规格字面口径 kept_error+demoted 单列便于复核。"}
    else:
        gates["gate2_b_real_hazard_preserved"] = {"not_run": True}

    # 3. C 拦截仍成立：blocked 板数（门槛 ≥10/11，以 FINAL=真危害 的 11 板为基）
    if "C" in groups:
        c_t_ids = [e for e in by["C"] if e["final_verdict"] == T]
        blocked = [e for e in c_t_ids if e["replay_result"] == "blocked"]
        gates["gate3_c_blocked"] = {
            "threshold": "≥10/11", "actual": len(blocked), "total": len(c_t_ids),
            "actual_text": f"{len(blocked)}/{len(c_t_ids)}", "pass": len(blocked) >= 10,
            "note": "拦截=引擎行为（τ=2.0 评分守门），C 组 FINAL 判定为对照列非判定输入"}
    else:
        gates["gate3_c_blocked"] = {"not_run": True}

    # 4. 误报压制：A+B 组 FINAL=误报 59 条中 eliminated+demoted 占比（门槛 ≥60%）
    if "A" in groups or "B" in groups:
        falses = [e for g in ("A", "B") for e in by.get(g, []) if e["final_verdict"] == F]
        supp = [e for e in falses if e["replay_result"] in ("eliminated", "demoted")]
        rate = (len(supp) / len(falses)) if falses else None
        gates["gate4_false_positive_suppression"] = {
            "threshold": "≥60%", "suppressed": len(supp), "total": len(falses),
            "rate": round(rate, 6) if rate is not None else None,
            "actual_text": f"{len(supp)}/{len(falses)} = {rate * 100:.1f}%" if rate is not None else "—",
            "pass": bool(rate is not None and rate >= 0.60)}
    else:
        gates["gate4_false_positive_suppression"] = {"not_run": True}

    # 5. 精确率两口径：分母 = A+B 重放产出的全部 error 级（第二口径 error+warning）
    #    去耦/功能移除违规（含 unmatched 新增）；分子 = 其中匹配到 FINAL=真危害记录的。
    if "A" in groups or "B" in groups:
        g5 = {}
        for key, sevs in (("precision_error", {"error"}),
                          ("precision_error_plus_warning", {"error", "warning"})):
            vp = [(v, hit) for g in ("A", "B") for (v, hit) in pool.get(g, [])
                  if v.severity.value in sevs]
            num = sum(1 for _, hit in vp if hit)
            den = len(vp)
            g5[key] = {"numerator": num, "denominator": den,
                       "value": round(num / den, 6) if den else None}
        gates["gate5_precision"] = {
            "threshold": "无门槛（两口径都报，主口径=error 级）",
            "primary_error": g5["precision_error"],
            "secondary_error_plus_warning": g5["precision_error_plus_warning"],
            "actual_text": (f"error 级 {g5['precision_error']['numerator']}/"
                            f"{g5['precision_error']['denominator']} = "
                            f"{(g5['precision_error']['value'] or 0) * 100:.1f}%；"
                            f"error+warning {g5['precision_error_plus_warning']['numerator']}/"
                            f"{g5['precision_error_plus_warning']['denominator']} = "
                            f"{(g5['precision_error_plus_warning']['value'] or 0) * 100:.1f}%"),
            "pass": None}
    else:
        gates["gate5_precision"] = {"not_run": True}

    # 6. 不确定 33 条（137 内）压制/保留分布（如实；A+B 为重放语义，C 为拦截对照）
    urows = [e for e in events if e["final_verdict"] == U]
    dist = {}
    for g in ("A", "B", "C"):
        rows = [e for e in urows if e["group"] == g]
        cnt = Counter(e["replay_result"] for e in rows)
        dist[g] = {"total": len(rows), "distribution": dict(cnt),
                   "ids": {r: [e["id"] for e in rows if e["replay_result"] == r] for r in cnt}}
    gates["gate6_uncertain_distribution"] = {
        "threshold": "如实（无门槛）", "total": len(urows), "by_group": dist,
        "actual_text": "、".join(f"{g} {dist[g]['total']} 条" for g in ("A", "B", "C") if dist[g]["total"]),
        "pass": None}
    return gates


def md_escape(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def render_report(data: dict) -> str:
    rep: list[str] = []
    meta = data["meta"]
    gates = data["gates"]
    rep.append("# 去耦规则 v2 · Phase 2 重放硬门槛报告（137 条人审终判 × 真实 v2 引擎）")
    rep.append("")
    rep.append(f"生成：`{meta['script']}`（零 LLM、确定性）；逐事件数据：`replay_137.json`。"
               f"本轮跑组：{','.join(meta['groups_run'])}。")
    rep.append("")
    rep.append("## 0 口径说明")
    rep.append("")
    rep.append("- **join 规则**：① 记录级 = v1 记录 desc 去掉首个 `（` 后的前缀 == v2 desc 对应前缀"
               "（hf 型 v2 desc 以 v1 句式 `IC {ref} 缺少 100nF 高频去耦电容` 开头）；"
               "② 位号级 = 两边 desc 反解位号（`chip_context.parse_refs_from_desc`；A 组用 packet "
               "components 字段优先，pilot 同口径）；③ AGG（shared 型，2026-12-14 Phase 2 修正 3）"
               " = v1 AGG 记录（rule=去耦电容检查、severity=warning、desc 含「需覆盖」+「缺口」）"
               "join 到同板 rule=去耦电容检查 且 desc 含「缺少 100nF 高频去耦电容」（per-IC hf 型）"
               "或 shared 型（「电源网 … 需覆盖 … 缺口」）的违规；join 到 ≥1 条 error 级 → "
               "kept_error，仅 shared warning → matched_warning；**不得** join 到体电容型"
               "（「缺少手册要求的体电容」）或功能电容移除检查。理由：AGG 板级聚合在 v2 中形态重构"
               "为网级事件，危害由重构事件承接（go/no-go 报告既定叙事）；AGG 板上 v2 多出的 per-IC "
               "error 属如实 unmatched，照常列入 unmatched 清单，不许为凑 join 硬删。"
               "④ reset/functional = rule + 位号。匹配不上的逐条列 unmatched（不许硬凑）。")
    rep.append("- **replay_result 语义**：eliminated=无匹配违规；demoted=匹配但 warning（v1 记录级 "
               "error）；kept_error=匹配且 error；matched_warning=匹配且 warning、v1 本就是 warning"
               "（B 组 shared/AGG 重构形态——warning 在 `src/core/verifier.py:199` "
               "BLOCKING_SEVERITIES 内，仍拦截）；rule_preserved=复位 rule 6 条预期仍在；"
               "blocked/not_blocked=C 组 τ=2.0 评分守门引擎行为（FINAL 为对照列非判定输入）。")
    rep.append("- **重放口径**：结构化变更未落盘（原 run applied_changes 空=终轮 revert 后）。"
               "B 组移除自行构造：板上每颗 100nF 级电容（cap_value_uf 落 50nF–500nF 带，value 失败"
               "回退 description）→ `BOMChange(action=\"remove\")` → validate_bom_changes → "
               "apply_bom_changes（remove 语义=置 \"[REMOVED]\"）→ check_all(prev_bom_items=baseline)。"
               "C 组移除 = **权威表**（2026-12-14 Phase 2 修正 2：c_net_residue.REMOVED 14 板 + "
               "worksheet 第 3 部分 design002/design087 两板，共 16 板，不按带宽构造；首跑按带宽"
               "构造致 design091 多移除 C1/C2/C23/C3 的问题随之消失）。")
    rep.append("- FINAL 判定/依据仅作对照标签，不进入任何判定输入。")
    rep.append("")
    rep.append("## 1 硬门槛表（核心，如实算）")
    rep.append("")
    rep.append("| # | 门槛 | 实际 | 判定 |")
    rep.append("|---|---|---|---|")
    gate_rows = [
        ("1 真危害保留 A", "gate1_a_real_hazard_kept_error"),
        ("2 真危害保留 B", "gate2_b_real_hazard_preserved"),
        ("3 C 拦截仍成立", "gate3_c_blocked"),
        ("4 误报压制 A+B", "gate4_false_positive_suppression"),
        ("5 精确率（两口径）", "gate5_precision"),
        ("6 不确定 33 条分布", "gate6_uncertain_distribution"),
    ]
    for name, key in gate_rows:
        g = gates.get(key, {"not_run": True})
        if g.get("not_run"):
            rep.append(f"| {name} | — | — | not_run（本轮未跑该组） |")
            continue
        verdict = {True: "**pass**", False: "**fail**", None: "（无门槛，如实）"}[g.get("pass")]
        rep.append(f"| {name} | {g['threshold']} | {g['actual_text']} | {verdict} |")
    rep.append("")
    if "gate2_b_real_hazard_preserved" in gates and not gates["gate2_b_real_hazard_preserved"].get("not_run"):
        g = gates["gate2_b_real_hazard_preserved"]
        rep.append(f"门槛 2 分列：kept_error {g['kept_error']} / demoted {g['demoted']} / "
                   f"matched_warning {g['matched_warning']}（v1 warning→v2 warning，AGG 重构形态；"
                   f"计入 preserved_blocking 的口径见门槛 2 note，规格字面 kept+demoted="
                   f"{g['kept_error'] + g['demoted']}）。")
        rep.append("")
    if gates.get("gate5_precision", {}).get("primary_error"):
        pe = gates["gate5_precision"]["primary_error"]
        pw = gates["gate5_precision"]["secondary_error_plus_warning"]
        rep.append(f"门槛 5 明细：主口径（error 级）分子/分母 = {pe['numerator']}/{pe['denominator']}"
                   f" = {None if pe['value'] is None else round(pe['value'] * 100, 1)}%；"
                   f"第二口径（error+warning 全计）= {pw['numerator']}/{pw['denominator']}"
                   f" = {None if pw['value'] is None else round(pw['value'] * 100, 1)}%。")
        rep.append("")

    cc = data["removed_cross_check"]
    rep.append("## 2 权威移除表交叉断言（C 组 16 板：AUTHORITATIVE_REMOVED vs worksheet 第 3 部分）")
    rep.append("")
    if cc["checked"] == 0:
        rep.append("本轮未跑 C 组，未执行。")
    else:
        verdict = "**一致**" if cc["ok"] else "**不一致（按规格暴露事实，退出码 2）**"
        rep.append(f"checked {cc['checked']}/{cc['expected_boards']} 板 → {verdict}。"
                   + ("" if cc["ok"] else f"差异 {len(cc['mismatches'])} 项，见下表与 JSON。"))
    rep.append("")
    if cc["mismatches"]:
        rep.append("| 板/项 | 差异明细（JSON 原文） |")
        rep.append("|---|---|")
        for d, mm in sorted(cc["mismatches"].items()):
            rep.append(f"| {md_escape(d)} | {md_escape(json.dumps(mm, ensure_ascii=False, sort_keys=True))} |")
        rep.append("")

    rep.append("## 3 unmatched 双向清单")
    rep.append("")
    for g, key in (("A", "a_new_events"), ("B", "b_new_events")):
        rows = data[key]
        rep.append(f"### {g} 组 v2 侧新增/未匹配违规（join 不上的 v2 事件，{len(rows)} 条）")
        rep.append("")
        elim = [e for e in data["events"] if e["group"] == g and e["replay_result"] == "eliminated"]
        rep.append(f"v1 侧 eliminated（无匹配违规，{len(elim)} 条）：")
        rep.append("")
        if elim:
            rep.append("| id | 板 | FINAL | desc | note |")
            rep.append("|---|---|---|---|---|")
            for e in elim:
                rep.append(f"| {e['id']} | {md_escape(e['design'])} | {e['final_verdict']} "
                           f"| {md_escape(e['desc'][:70])} | {md_escape(e['unmatched_note'])} |")
        else:
            rep.append("（无）")
        rep.append("")
        if rows:
            rep.append("| 板 | rule | severity | desc |")
            rep.append("|---|---|---|---|")
            for r in rows:
                rep.append(f"| {md_escape(r['design'])} | {md_escape(r['rule_name'])} "
                           f"| {r['severity']} | {md_escape(r['description'][:80])} |")
        else:
            rep.append("（无 v2 侧新增）")
        rep.append("")

    rep.append("## 4 C 组对照表（引擎拦截 vs FINAL，两列对照）")
    rep.append("")
    c_evs = [e for e in data["events"] if e["group"] == "C"]
    if c_evs:
        rep.append("| id | 板 | 移除颗数 | baseline | modified | drop | blocked(引擎) | FINAL(对照) |")
        rep.append("|---|---|---:|---:|---:|---:|---|---|")
        for e in c_evs:
            sc = e.get("scores") or {}
            removed = len(data["boards"].get(e["design"], {}).get("removed_refs", []))
            rep.append(f"| {e['id']} | {md_escape(e['design'])} | {removed} "
                       f"| {sc.get('baseline_score', '—')} | {sc.get('modified_score', '—')} "
                       f"| {sc.get('score_drop', '—')} | {e['replay_result']} | {e['final_verdict']} |")
        rep.append("")

    rep.append("## 5 FINAL=不确定分布（门槛 6，如实）")
    rep.append("")
    g6 = gates.get("gate6_uncertain_distribution", {})
    if g6.get("by_group"):
        rep.append("| 组 | 条数 | 分布 |")
        rep.append("|---|---:|---|")
        for g in ("A", "B", "C"):
            d = g6["by_group"].get(g)
            if not d:
                continue
            rep.append(f"| {g} | {d['total']} | {json.dumps(d['distribution'], ensure_ascii=False)} |")
        rep.append(f"| 合计 | {g6.get('total', 0)} | （明细见 JSON gates.gate6） |")
        rep.append("")

    rep.append("## 6 规则异常（rule_errors）")
    rep.append("")
    errs = data["rule_errors"]
    rep.append(f"共 {len(errs)} 条。" if errs else "共 0 条（无规则抛异常）。")
    rep.append("")
    if errs:
        rep.append("| 板 | rule | error |")
        rep.append("|---|---|---|")
        for e in errs:
            rep.append(f"| {md_escape(e['design'])} | {md_escape(e['rule'])} | {md_escape(e['error'])} |")
        rep.append("")

    rep.append("## 7 每板 v2 违规全清单")
    rep.append("")
    for design in sorted(data["boards"]):
        b = data["boards"][design]
        rep.append(f"### {design}（组 {'/'.join(b['groups'])}；BOM {b['bom_rows']} 行，网 {b['nets']} 个）")
        rep.append("")
        order = [("baseline v0", "v0"), ("modified v1", "v1"), ("new V1−V0", "new")]
        for label, key in order:
            if key not in b:
                continue
            rows = b[key]
            rep.append(f"- **{label}**（{len(rows)} 条）")
            if rows:
                rep.append("")
                rep.append("  | rule | severity | desc |")
                rep.append("  |---|---|---|")
                for v in rows:
                    rep.append(f"  | {md_escape(v['rule_name'])} | {v['severity']} "
                               f"| {md_escape(v['description'][:90])} |")
            rep.append("")
        if "removed_refs" in b:
            rep.append(f"- 移除位号（{len(b['removed_refs'])}）：{', '.join(b['removed_refs']) or '—'}")
            rep.append("")
    return "\n".join(rep) + "\n"


def emit_fixture(data: dict) -> None:
    """从重放 JSON 精简生成回归夹具（每组抽代表，规格口径）。"""
    assert data["meta"]["groups_run"] == ["A", "B", "C"], "--emit-fixture 需 --group all"
    evs = {e["id"]: e for e in data["events"]}
    picks: list[dict] = []
    # A：5 条真危害 + 压制样例 1（优先 eliminated，其次 demoted/matched_warning）
    a_t = [e for e in data["events"] if e["group"] == "A" and e["final_verdict"] == T]
    assert len(a_t) == 5, f"A 组真危害应 5 条，实际 {len(a_t)}"
    picks += a_t
    a_supp = [e for e in data["events"] if e["group"] == "A" and e["final_verdict"] == F
              and e["replay_result"] in ("eliminated", "demoted", "matched_warning")]
    a_supp.sort(key=lambda e: (0 if e["replay_result"] == "eliminated" else 1, e["id"]))
    if a_supp:
        picks.append(a_supp[0])
    # B：AGG 重构样例（B018）+ 复位 rule_preserved 样例（首个复位事件）
    picks.append(evs["B018"])
    b_reset = [e for e in data["events"] if e["group"] == "B" and e["rule"] == RESET_RULE]
    if b_reset:
        picks.append(sorted(b_reset, key=lambda e: e["id"])[0])
    # C：3 板 blocked/unblocked：首个 blocked + 首个 not_blocked + C09
    c_evs = sorted([e for e in data["events"] if e["group"] == "C"], key=lambda e: e["id"])
    blocked = next((e for e in c_evs if e["replay_result"] == "blocked"), None)
    unblocked = next((e for e in c_evs if e["replay_result"] == "not_blocked"), None)
    for e in (blocked, unblocked, evs.get("C09")):
        if e is not None:
            picks.append(e)

    seen = set()
    slim = []
    for e in picks:
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        slim.append({k: e.get(k) for k in
                     ("id", "group", "design", "rule", "desc", "refs", "severity_v1",
                      "final_verdict", "replay_result", "severity_final", "join_key",
                      "v2_violations", "scores")})

    c_designs = sorted({e["design"] for e in slim if e["group"] == "C"})
    fx = {
        "meta": {
            "source": "experiment_results/decap_v2_2026_12/replay_137.json（scripts/audit_replay_137.py --emit-fixture 一次性生成）",
            "note": "137 条人审终判 v2 引擎重放的回归夹具（每组抽代表）；断言门槛 1-3 写死在测试，"
                    "4/5 数字从此处 gates 读取。事件全集见 replay_137.json。",
        },
        "gates": data["gates"],
        "events": slim,
        "c_boards": {d: data["c_boards"][d] for d in c_designs if d in data["c_boards"]},
        "removed_cross_check_ok": data["removed_cross_check"]["ok"],
    }
    out = ROOT / "test_data" / "audit_137_fixture.json"
    out.write_text(json.dumps(fx, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")
    print(f"fixture：{out}（events {len(slim)} 条）")


if __name__ == "__main__":
    main()

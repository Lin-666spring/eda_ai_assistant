"""金样触发计数快照 —— 批4 2026-10-10 引入。

78 板 .epro2 金样语料在本地（test_data/_incoming_epro2/78，gitignore 不入库），
缺席时整文件 skip。在场时锁定**每条规则的触发总数**：判据意外漂移、规则被
静默丢注册（mixin 模块级 def 事故）、或某规则意外归零，都会在这里红灯。

有意调整判据/增删规则的批次：跑 `python /tmp/golden_audit.py out.json`（或等价
内联脚本，见本文件实现）重算后，同步更新 _SNAPSHOT 并在批次 README 记录差异。

计数依赖 torch ML 分类（_classify_component）——纯运行时依赖环境（无 torch）
走规则回退会得到不同计数，故 importorskip 保持与开发环境一致口径。
"""
from __future__ import annotations

import pytest

pytest.importorskip("torch", reason="金样计数依赖 ML 分类口径（requirements-dev）")

from pathlib import Path

_GOLDEN_DIR = Path(__file__).resolve().parents[1] / "test_data" / "_incoming_epro2" / "78"
pytestmark = pytest.mark.skipif(
    not _GOLDEN_DIR.is_dir(), reason="金样语料不在库（本地目录 test_data/_incoming_epro2/78）")

# 基线：判据修正批落定后（2026-10-13，评审遗留 4 误报族：DC-DC 反馈/差分等长/
# 去耦模组目标/载流使能网），78 板全量 .epro2（BOM+坐标+网表+铜）。
# 差异记录见 experiment_results/criteria_fix_2026_10_13/README.md
# 2026-10-24 A-9 ic_* 增强重训批（元件分类器换 best-epoch 无泄漏新权重 +
# 校准产物运行时优先加载）：去耦电容检查 130→125、去耦电容距离 20→22、
# 晶振布局 0→1。计数依赖 ML 分类口径（见本文件 docstring），本次为有意换基。
# 差异记录见 experiment_results/a9_ic_augment_2026_10_24/README.md
# 2026-10-24 P1 修复批（主代理重定基）：批次C 判据修正（P1-13 EIA 记法 /
# P1-14 电容单位感知 / P1-15 跨格间距 / P1-16 底层焊盘 Y 镜像 / P1-17 电压轨
# token）落地后重算 —— 金样语料无 R 记法/100uH/25V 类触发样本，P1-13/14/17
# 零漂移；唯一变化 铜皮连接检查 29→28（P1-16 底层焊盘坐标修正的边界影响），
# 总触发数 1547→1546。差异记录见 experiment_results/p1_fix_2026_10_24/README.md
# 2026-10-28 快照选择修复批（主代理重定基）：_last_pcb_doc_uuid 改为
# "最后一个含铜快照"——x20/x23/x33/x37 四板尾部快照是新建空板（零走线），
# 旧逻辑静默丢整板铜。已验证旧逻辑重算=旧快照完全一致（漂移 100% 归因本
# 修复）。铜皮连接 28→24（4 板"无铜皮数据"提示消失）、地平面连续性 5→1
# （4 板"未检测到GND铺铜"消失）、几何/载流/位号类规则普涨，总触发
# 1546→1627。差异记录见 experiment_results/kicad_xcheck/README.md
# 2026-11-13 a12 批（主代理重定基）：ComponentClassifier 温度重选
# T 0.6687→0.5987（NLL 邻域按 ECE 二次选择）致元件分类口径微变，
# 去耦电容检查 125→126（+1），其余 78 板规则零漂移。
# 差异记录见 experiment_results/a12_intent_2026_11_13/README.md
# 2026-12-14 decap_v2 批（主代理重定基）：去耦电容检查网级重写（KB 手册/身份驱动，
# data/decap_kb.json + src/rules/cap_function.py）+ 功能电容移除检查新规则（金样语料
# 无 prev_bom_items 重放场景，基线检查零触发）——去耦电容检查 126→172（实测重算），
# 其余 78 板规则零漂移。差异记录见 experiment_results/decap_v2_2026_12/README.md
# 2026-12-14 Phase 2 hf 带宽修正后二次重定基（172→220）：hf 满足带 [value_nf, ×10]
# → [0.5×, max(2×, 200nF)]、HF_CLASS_BAND 上沿 1µF→500nF（1µF 体电容非专用高频位），
# 板上违规如实增多；实测重算唯一漂移=去耦电容检查 172→220，其余 78 板规则零漂移。
_SNAPSHOT = {
    '3W 串扰间距检查': 78,
    'DC-DC 反馈网络检查': 3,
    'EMI 滤波器布局检查': 13,
    'EMI 滤波检查': 11,
    'ESD 保护检查': 48,
    'I2C 上拉电阻检查': 12,
    'LED 限流电阻检查': 1,
    'PDN 目标阻抗分析': 78,
    '上下拉电阻检查': 3,
    '位号连续性检查': 54,
    '信号线宽度检查': 6,
    '光学定位点检查': 69,
    '功率回路面积检查': 33,
    '去耦电容检查': 220,
    '去耦电容距离检查': 24,
    '参数范围检查': 24,
    '地平面连续性检查': 1,
    '复位电路检查': 2,
    '多电源引脚去耦检查': 1,
    '天线净空区检查': 24,
    '天线效应检查': 13,
    '安装孔禁区检查': 11,
    '封装一致性检查': 2,
    '差分对等长检查': 70,
    '开关电源布局检查': 33,
    '悬空引脚检查': 5,
    '时钟信号包地检查': 109,
    '晶振布局检查': 1,
    '晶振负载电容检查': 6,
    '晶振频率匹配': 30,
    '未连接引脚检查': 7,
    '板边间距检查': 51,
    '模数分离检查': 3,
    '测试点覆盖检查': 50,
    '温度敏感元件布局检查': 3,
    '热焊盘检查': 2,
    '特征阻抗匹配检查': 147,
    '环路面积检查': 31,
    '电容温度系数检查': 35,
    '电容耐压降额检查': 7,
    '电感饱和电流检查': 37,
    '电池电压分压器检查': 2,
    '电源极性保护检查': 4,
    '电源滤波检查': 8,
    '电源线载流检查': 37,
    '电源轨去耦网络': 12,
    '短桩线检查': 17,
    '磁珠隔离检查': 6,
    '调试接口检查': 15,
    '走线板边间距检查': 2,
    '走线直角检查': 78,
    '走线锐角检查': 8,
    '过孔密度检查': 5,
    '过孔热焊盘检查': 63,
    '连接器边沿布局检查': 43,
    '铜皮连接检查': 24,
    '高速信号参考平面检查': 40,
}


def test_golden_trigger_counts():
    from collections import Counter

    from src.pcb.epro2_parser import Epro2Parser, bom_rows_to_items
    from src.rules.checker import DesignRuleChecker

    parser = Epro2Parser()
    checker = DesignRuleChecker()
    counts: Counter = Counter()
    rule_errors = Counter()
    boards = 0
    for f in sorted(_GOLDEN_DIR.rglob("*.epro2")):
        try:
            pcb = parser.parse(str(f))
        except Exception:
            continue
        boards += 1
        bom_items = bom_rows_to_items(pcb.bom_items)
        positions = {
            ref: {"x": v.get("x", 0), "y": v.get("y", 0), "rotation": v.get("rotation", 0),
                  "layer": v.get("side") or v.get("layer", ""), "package": v.get("footprint_name", "")}
            for ref, v in pcb.component_positions.items()
        }
        netlist = {name: list(net.pins) for name, net in pcb.nets.items() if net.pins}
        violations = checker.check_all(bom_items, positions, netlist=netlist, pcb_data=pcb)
        for v in violations:
            counts[v.rule_name] += 1
        for e in checker.rule_errors:
            rule_errors[e["rule"]] += 1

    assert boards == 78, f"金样板数变化: {boards} != 78（语料被增删？）"
    assert not rule_errors, f"规则异常必须为 0: {dict(rule_errors)}"
    drift = {r: (counts.get(r, 0), _SNAPSHOT.get(r, 0))
             for r in set(counts) | set(_SNAPSHOT)
             if counts.get(r, 0) != _SNAPSHOT.get(r, 0)}
    assert not drift, (
        "金样触发数漂移（实际, 快照）：\n" +
        "\n".join(f"  {r}: {a} != {s}" for r, (a, s) in sorted(drift.items())) +
        "\n若为本批次有意变化：重算计数并同步 _SNAPSHOT，批次 README 记录差异"
    )

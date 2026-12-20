# -*- coding: utf-8 -*-
"""decap_v2 批次（2026-12-14 go 门）Phase 1 引擎单测。

覆盖：
- KB 转录自检（data/decap_kb.json：identity 35 / excluded 1 / prefix 2 / manual 79，
  suppress 标志与类型化表一致，抽 10 条断言类别与 src 行号，全量 quote 逐条回验）；
- A04 修复回归（value='' 容值写在 description）；
- 手册语义（hf 明示/verified_absent/negate_hf/uf 满足/uf 全缺/uf 近满足/无条目默认/
  shared 比检查）；
- 身份压制（BX-TS 开关 / LCKFB- 前缀 / CONN- 封装前缀）；
- 功能电容移除检查（SS ERROR / GP 归网级管 / prev=None 零漂移）；
- 实测 spot check（S3 温湿度云监测系统 零 ERROR；design030 CH549L 真危害保留）。

Phase 2 将在本文件追加 137 条人审事件重放回归。
"""
import re
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.bom.parser import BOMItem
from src.rules import cap_function as cf
from src.rules.base import RuleSeverity
from src.rules.checker import DesignRuleChecker

KB = cf.load_decap_kb()
_TD = PROJECT_ROOT / "test_data" / "thing_designs"
_REFPACK = PROJECT_ROOT / "论文" / "review" / "round3_jlu" / "human_audit_packet" / "refpack"


def _item(ref, pn="", value="", desc="", pkg="", qty=1):
    return BOMItem(reference=ref, value=value, package=pkg, part_number=pn,
                   description=desc, quantity=qty)


def _netlist(**nets):
    """{网名: 引脚串列表} 小 fixture 构造器：_netlist(**{"3V3": [...], "GND": [...]})"""
    return dict(nets)


# ════════════════════════════════════════════════
#  ① KB 加载与转录自检
# ════════════════════════════════════════════════

class TestKBTranscription:
    def test_kb_counts(self):
        assert len(KB["identity"]) == 35
        assert len(KB["manual"]) == 79
        assert len(KB["excluded_parts"]) == 1
        assert len(KB["prefix_patterns"]) == 2
        assert KB["_meta"]["batch"] == "decap_v2_2026_12"

    def test_identity_suppress_flags(self):
        """suppress = pilot r1_eligible：6 条身份反转/不可查证条目不得压制。"""
        flags = {e["match"]: e["suppress"] for e in KB["identity"]}
        assert flags["KF128L-3.81-3P"] is True
        assert flags["BX-TS-26-365CJ"] is True
        assert flags["ESP-12F"] is True
        assert flags["HS96L03W2C03"] is True
        assert flags["VG6328A"] is True
        for m in ("XUTS-2205-0429", "MD7672B50SF4", "HE6250MPR", "RS4C1338",
                  "GP7101-F1K-L1H1-SW", "CW2015CHBD"):
            assert flags[m] is False, f"{m} 是身份反转/不可查证条目，suppress 必须为 false"
        assert sum(1 for v in flags.values() if v) == 29

    def test_identity_sample_10_lines_and_category(self):
        """抽 10 条断言类别与 src 行号（行号已由 pilot 运行时校验、构建脚本再校验）。"""
        by_match = {e["match"]: e for e in KB["identity"]}
        expect = [
            ("KF128L-3.81-3P", "0_non_ic_notes.md", 11, "接线端子"),
            ("24MHz", "0_non_ic_notes.md", 20, "晶体"),
            ("CBW201209U121T", "0_non_ic_notes.md", 21, "磁珠"),
            ("BX-TS-26-365CJ", "0_non_ic_notes.md", 25, "开关"),
            ("GP7101-F1K-L1H1-SW", "0_non_ic_notes.md", 29, "转换器"),
            ("ESP32-S3 核心板", "batch2_wireless.md", 18, "开发板"),
            ("LCKFB-DKX-STM32F103C8T6", "batch1_mcu.md", 111, "地阔星"),
            ("中景园 TFT 显示屏 SPI", "batch1_mcu.md", 151, "显示屏"),
            ("VG6328A", "batch8_c_gate_digital.md", 55, "蓝牙透传模块"),
            ("HS96L03W2C03", "batch9_c_gate_identity.md", 19, "PMOLED"),
        ]
        for match, fn, line, kw in expect:
            e = by_match[match]
            assert e["src"]["file"].endswith(fn), match
            assert e["src"]["line"] == line, match
            assert kw in e["category"], match

    def test_manual_sample_10_kinds_and_lines(self):
        by_match = {e["match"]: e for e in KB["manual"]}
        expect = [
            ("STM32F103C8T6", "compound", "batch1_mcu.md", 10),
            ("TJA1051T/3", "hf", "batch8_c_gate_digital.md", 44),
            ("TMP102AIDRLR", "hf", "batch8_c_gate_digital.md", 28),
            ("AMS1117-3.3", "uf", "batch4_ldo.md", 34),
            ("ME6211C33M5G-N", "negate_hf", "batch4_ldo.md", 46),
            ("SY7201ABC", "uf", "batch5_power.md", 18),
            ("MP1584EN", "compound", "batch5_power.md", 35),
            ("AD620ARZ", "verified_absent", "batch6_sensors.md", 8),
            ("SGM2034-3.3YK3G/TR", "uf", "batch10_c_gate_ldo_module.md", 19),
            ("MLX90640ESF-BAB-000-TU", "compound", "batch10_c_gate_ldo_module.md", 24),
        ]
        for match, kind, fn, line in expect:
            e = by_match[match]
            assert e["kind"] == kind, match
            assert e["src"]["file"].endswith(fn), match
            assert e["src"]["line"] == line, match

    def test_manual_typed_coverage(self):
        """79 条全部有类型（kind + requirements），无遗漏无多出。"""
        counts = {}
        for e in KB["manual"]:
            assert isinstance(e.get("requirements"), list), f'{e["match"]} 缺 requirements'
            kind = e.get("kind")
            assert kind in ("hf", "uf", "negate_hf", "compound", "verified_absent", "internal"), \
                f'{e["match"]} 非法 kind: {kind}'
            counts[kind] = counts.get(kind, 0) + 1
            if kind == "verified_absent":
                assert e["requirements"] == [], f'{e["match"]} verified_absent 应空 requirements'
            else:
                assert e["requirements"], f'{e["match"]} 非空 kind 必须有 requirements'
            for r in e["requirements"]:
                if r.get("type") == "hf":
                    assert r.get("value_nf") in (10, 47, 100)
                if r.get("type") == "uf":
                    assert float(r.get("value_uf", 0)) > 0
        assert counts == {"verified_absent": 14, "hf": 23, "uf": 21,
                          "negate_hf": 1, "compound": 18, "internal": 2}

    def test_all_src_quotes_at_lines(self):
        """全量溯源回验：每条 src.file 的 src.line 行必须含 quote 原文。"""
        checked = 0
        for section in ("identity", "manual", "prefix_patterns"):
            for e in KB[section]:
                src = e["src"]
                assert src["file"].startswith("论文/") or src["file"].startswith("scripts/")
                assert not str(src["file"]).startswith("/") and ":" not in src["file"].split("/")[-1]
                path = PROJECT_ROOT / src["file"]
                if not path.exists():
                    continue  # 论文/ 语料缺席的环境跳过 quote 回验（计数断言仍在）
                line = path.read_text(encoding="utf-8", errors="replace").splitlines()[src["line"] - 1]
                assert src["quote"] in line or line.strip() == src["quote"], \
                    f'{src["file"]}:{src["line"]} quote 漂移'
                checked += 1
        assert checked >= 116, f"应有 116 条 file:line 溯源可回验，实际 {checked}"

    def test_prefix_patterns(self):
        pats = {p["prefix"]: p for p in KB["prefix_patterns"]}
        assert pats["LCKFB"]["fields"] == ["part_number", "description"]
        assert pats["CONN"]["fields"] == ["package", "part_number", "description"]
        assert all(p["suppress"] for p in pats.values())

    def test_excluded_part(self):
        e = KB["excluded_parts"][0]
        assert e["match"] == "MPU6050六轴陀螺仪"


# ════════════════════════════════════════════════
#  ② 匹配/容值接口
# ════════════════════════════════════════════════

class TestCapFunction:
    def test_a04_desc_fallback_parse(self):
        """A04 根因修复：S3 板 C3,C5 行 value=''、容值写在 description='0.1uF'。"""
        assert cf.cap_value_uf(_item("C3", value="", desc="0.1uF")) == pytest.approx(0.1)
        assert cf.cap_value_uf(_item("C5", value="", desc="0.1µF")) == pytest.approx(0.1)
        assert cf.cap_value_uf(_item("C1", value="10uF")) == pytest.approx(10.0)
        assert cf.cap_value_uf(_item("C2", value="[REMOVED]", desc="[REMOVED]")) is None
        # 非容值标注不落 HF_CLASS_BAND（电气健康检查的带判定用它过滤全 BOM）
        from src.rules.cap_function import in_hf_class_band
        assert not in_hf_class_band(cf.cap_value_uf(_item("R1", value="10kΩ")) or 0.0)
        assert not in_hf_class_band(cf.cap_value_uf(_item("C9", value="", desc="")) or 0.0)

    def test_hf_satisfies_bands(self):
        # 2026-12-14 Phase 2 修正：满足带 [value_nf×0.5, max(value_nf×2, 200nF)]
        # （原带 [value_nf, value_nf×10] 上沿 1µF 过宽——板上 100nF 全移除后剩余
        # 1µF 体电容被误判「高频覆盖」，12 条 B 真危害被吞；1µF 非专用高频位）
        assert cf.hf_satisfies(0.1, 100)            # 100nF 命中 100nF 档（浮点容差）
        assert cf.hf_satisfies(0.09999999, 100)     # 1e-7 解析浮点仍须落档
        assert not cf.hf_satisfies(0.47, 100)       # 470nF 超出上沿 200nF（原带 ×10 误判满足）
        assert not cf.hf_satisfies(1.0, 100)        # 1µF 体电容非专用高频位（Phase 2 修正核心）
        assert not cf.hf_satisfies(0.022, 100)      # 22nF 低于下沿 50nF
        assert not cf.hf_satisfies(2.2, 100)
        assert cf.hf_satisfies(0.047, 47)           # 47nF 档 [23.5nF, 200nF]
        assert cf.hf_satisfies(0.1, 47)             # 100nF 在 47nF 档内（上沿 200nF）
        assert not cf.hf_satisfies(0.022, 47)       # 22nF 低于 47nF 档下沿 23.5nF
        assert cf.hf_satisfies(0.01, 10)            # 10nF 档 [5nF, 200nF]
        assert cf.hf_satisfies(0.1, 10)             # 100nF 必须满足 10nF 要求（B019 基线九颗 100nF）
        assert not cf.hf_satisfies(0.0047, 10)      # 4.7nF 低于 10nF 档下沿 5nF

    def test_identity_lookup_exact_and_prefix(self):
        assert cf.lookup_identity(_item("U1", pn="BX-TS-26-365CJ"))["suppress"] is True
        assert cf.lookup_identity(_item("U1", desc="ESP32 S3核心板"))["suppress"] is True
        # 拼接文本前缀命中（pn 开头）
        assert cf.lookup_identity(_item("U2", pn="HC-SR04超声波", desc="测距"))["suppress"] is True

    def test_excluded_blocks_identity_and_manual(self):
        """排除表命中 → 视同无身份、无手册（防近名 MPU-6050 误挂）。"""
        it = _item("U9", pn="MPU6050六轴陀螺仪", desc="陀螺仪加速度计模块")
        assert cf.lookup_identity(it) is None
        assert cf.lookup_manual(it) is None
        # 真 MPU-6050 不受排除表影响
        real = _item("U9", pn="MPU-6050", desc="三轴陀螺仪加速度计")
        assert cf.lookup_manual(real)["match"] == "MPU-6050"

    def test_prefix_pattern_hit(self):
        assert cf.prefix_pattern_hit(_item("U1", pn="LCKFB-DKX-STM32F103C8T6"))
        assert cf.prefix_pattern_hit(_item("U1", desc="LCKFB 地奇星 RA6E2 开发板"))
        assert cf.prefix_pattern_hit(_item("U8", pkg="CONN-SMD_UTS-2205-0429"))
        assert cf.prefix_pattern_hit(_item("J1", pkg="CONN-TH_L53.3-W22.9_X-CARD"))
        assert not cf.prefix_pattern_hit(_item("U1", pn="STM32F103C8T6", pkg="LQFP-48"))
        assert not cf.prefix_pattern_hit(_item("U1", pn="CH340E", desc="USB 转串口"))
        assert not cf.prefix_pattern_hit(_item("U1", pn="CONTROLLER-X"))  # 非前缀命中

    def test_is_suppressed_ic_and_identity_priority(self):
        """identity suppress=true 命中压制；suppress=false 条目不压制。"""
        assert cf.is_suppressed_ic(_item("U2", pn="BX-TS-26-365CJ"))
        assert not cf.is_suppressed_ic(_item("U1", pn="MD7672B50SF4", desc="LDO 稳压器"))
        assert not cf.is_suppressed_ic(_item("U1", pn="CW2015CHBD", desc="电量计"))
        assert not cf.is_suppressed_ic(_item("U1", pn="STM32F103C8T6", desc="MCU"))

    def test_manual_lookup_concat_text(self):
        # 拼接文本（pn+desc+value）前缀命中：pn 开头即命中
        e = cf.lookup_manual(_item("U1", pn="CH549L", desc="8 位 MCU"))
        assert e is not None and e["match"] == "CH549L"
        # 别名命中
        assert cf.lookup_manual(_item("U9", pn="AMS1117T-1.5"))["match"] == "AMS1117-3.3"
        # 型号只在 value 且 desc 为空 → 拼接文本精确相等命中
        e = cf.lookup_manual(_item("U1", value="CH549L"))
        assert e is not None and e["match"] == "CH549L"
        # 无条目型号 + 描述远离任何键 → None
        assert cf.lookup_manual(_item("U1", pn="W25Q64JVSSIQ", desc="Flash 存储芯片")) is None

    def test_ic_power_nets(self):
        netlist = _netlist(**{"3V3": ["U1.1", "C1.1"], "GND": ["U1.2", "C1.2"],
                              "SDA": ["U1.3", "U2.4"]})
        assert cf.ic_power_nets(_item("U1"), netlist) == ["3V3"]
        assert cf.ic_power_nets(_item("U2"), netlist) == []
        assert cf.ic_power_nets(_item("U1"), {}) == []

    def test_classify_cap_nets(self):
        netlist = _netlist(**{"3V3": ["C1.1", "U1.1"], "GND": ["C1.2"],
                              "SIG_A": ["C2.1", "U1.3"], "SIG_B": ["C2.2", "U1.4"],
                              "SIG_C": ["C3.1"], "GND2": ["C4.1"]})
        assert cf.classify_cap_nets("C1.1", "C1.2", netlist) == "GP"
        assert cf.classify_cap_nets("C2.1", "C2.2", netlist) == "SS"
        assert cf.classify_cap_nets("C3.1", "C4.1", netlist) == "GS"
        assert cf.classify_cap_nets("C9.1", "C9.2", netlist) == "?"


# ════════════════════════════════════════════════
#  ③ A04 修复回归（网级主路径）
# ════════════════════════════════════════════════

class TestA04Fix:
    def test_desc_only_cap_satisfies_hf_on_net(self):
        """U1 引脚在 3V3，C1 value=''、description='0.1uF'（C1.1 在 3V3、C1.2 在 GND）
        → 该网 IC 不报 hf 违规。IC 用 CH549L（手册纯 hf:100，无 uf 要求，fixture 干净）。
        """
        checker = DesignRuleChecker()
        bom = [
            _item("U1", pn="CH549L", desc="MCU", pkg="QFN-20"),
            _item("C1", value="", desc="0.1uF", pkg="0603", pn=""),
        ]
        netlist = _netlist(**{"3V3": ["U1.1", "C1.1"], "GND": ["U1.5", "C1.2"]})
        assert checker._check_decoupling_caps(bom, {}, netlist) == []

    def test_desc_only_cap_removal_breaks_coverage(self):
        """正向对照：容值解析不出来（desc 也无容值）→ hf 违规出现（检查有效）。"""
        checker = DesignRuleChecker()
        bom = [
            _item("U1", pn="CH549L", desc="MCU", pkg="QFN-20"),
            _item("C1", value="", desc="独石电容", pkg="0603"),
        ]
        netlist = _netlist(**{"3V3": ["U1.1", "C1.1"], "GND": ["U1.5", "C1.2"]})
        out = checker._check_decoupling_caps(bom, {}, netlist)
        assert len(out) == 1 and out[0].severity == RuleSeverity.ERROR
        assert "高频去耦电容" in out[0].description and "3V3" in out[0].description


# ════════════════════════════════════════════════
#  ④ 手册语义（网级主路径各一支）
# ════════════════════════════════════════════════

class TestManualSemantics:
    NET = _netlist(**{"3V3": ["U1.1"], "GND": ["U1.2"]})

    def test_hf_explicit_missing_error(self):
        """STM32F103C8T6（手册 hf:10+uf:1）网上无电容 → hf ERROR（另有 uf ERROR）。"""
        checker = DesignRuleChecker()
        out = checker._check_decoupling_caps([_item("U1", pn="STM32F103C8T6", desc="MCU")],
                                             {}, self.NET)
        hf = [v for v in out if "高频去耦电容" in v.description]
        assert len(hf) == 1 and hf[0].severity == RuleSeverity.ERROR
        assert hf[0].description.startswith("IC U1 缺少 100nF 高频去耦电容")
        assert "3V3" in hf[0].description and "手册" in hf[0].description

    def test_hf_value_nf_band(self):
        """TMP102AIDRLR（hf:10 档 [5nF,200nF]，2026-12-14 Phase 2 修正）：网内 4.7nF 不满足；0.01µF 满足。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"3V3": ["U1.1", "C1.1"], "GND": ["U1.2", "C1.2"]})
        bom = [_item("U1", pn="TMP102AIDRLR", desc="温度传感器"),
               _item("C1", value="4.7nF", desc="4.7nF")]
        out = checker._check_decoupling_caps(bom, {}, net)
        assert [v for v in out if "高频去耦电容" in v.description]
        bom[1] = _item("C1", value="0.01uF", desc="0.01uF")
        assert checker._check_decoupling_caps(bom, {}, net) == []

    def test_verified_absent_warning(self):
        """AD620ARZ（手册明示查无）→ hf 违规降级 WARNING。"""
        checker = DesignRuleChecker()
        out = checker._check_decoupling_caps([_item("U1", pn="AD620ARZ", desc=" instrumentation amp")],
                                             {}, self.NET)
        assert len(out) == 1
        assert out[0].severity == RuleSeverity.WARNING
        assert "高频去耦电容" in out[0].description

    def test_negate_hf_no_hf_violation(self):
        """ME6211C33M5G-N（手册明示不需 0.1µF By-pass + CIN=CL=1µF）：网内 1µF → 零违规。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"3V3": ["U1.3", "C1.1"], "GND": ["U1.1", "C1.2"]})
        bom = [_item("U1", pn="ME6211C33M5G-N", desc="LDO"),
               _item("C1", value="1uF", desc="1uF")]
        assert checker._check_decoupling_caps(bom, {}, net) == []

    def test_uf_only_no_hf_demand(self):
        """SY7201ABC（纯 uf:1）无 hf 要求：网内 4.7µF → 满足，零违规。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"VIN": ["U1.1", "C1.1"], "GND": ["U1.2", "C1.2"]})
        bom = [_item("U1", pn="SY7201ABC", desc="LED 驱动"),
               _item("C1", value="4.7uF", desc="4.7uF")]
        assert checker._check_decoupling_caps(bom, {}, net) == []

    def test_uf_fully_missing_error(self):
        """MP1584EN（hf:100+uf:10）无任何电容 → uf ERROR（真缺口，A39 类）。"""
        checker = DesignRuleChecker()
        out = checker._check_decoupling_caps([_item("U1", pn="MP1584EN", desc="降压")],
                                             {}, self.NET)
        uf = [v for v in out if "体电容" in v.description]
        assert len(uf) == 1 and uf[0].severity == RuleSeverity.ERROR
        assert "≥10µF" in uf[0].description and "手册" in uf[0].description

    def test_uf_near_satisfy_warning(self):
        """AMS1117T-1.5（uf:22）+ 板上 10µF → 近满足 WARNING（A05 类）。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"3V3": ["U1.2", "C1.1"], "GND": ["U1.1", "C1.2"]})
        bom = [_item("U1", pn="AMS1117T-1.5", desc="AMS1117T-1.5"),
               _item("C1", value="10uF", desc="10uF")]
        out = checker._check_decoupling_caps(bom, {}, net)
        assert len(out) == 1
        assert out[0].severity == RuleSeverity.WARNING
        assert "体电容" in out[0].description and "≥22µF" in out[0].description

    def test_uf_satisfied_no_violation(self):
        """AMS1117T-1.5 + 网上 22µF → uf 满足（纯 uf 型无 hf 要求）→ 零违规。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"3V3": ["U1.2", "C1.1"], "GND": ["U1.1", "C1.2"]})
        bom = [_item("U1", pn="AMS1117T-1.5", desc="AMS1117T-1.5"),
               _item("C1", value="22uF", desc="22uF")]
        assert checker._check_decoupling_caps(bom, {}, net) == []

    def test_no_manual_entry_default_error(self):
        """无手册条目（W25Q64）→ 默认 hf:100，缺失 → ERROR。"""
        checker = DesignRuleChecker()
        out = checker._check_decoupling_caps([_item("U1", pn="W25Q64JVSSIQ", desc="Flash 存储芯片")],
                                             {}, self.NET)
        assert len(out) == 1 and out[0].severity == RuleSeverity.ERROR
        assert out[0].description.startswith("IC U1 缺少 100nF 高频去耦电容")

    def test_shared_aggregate_warning(self):
        """网上 1 颗 100nF + 2 个 hf 要求 IC → shared WARNING（需覆盖/缺口）。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"3V3": ["U1.1", "U2.1", "C1.1"], "GND": ["U1.2", "U2.2", "C1.2"]})
        bom = [
            _item("U1", pn="W25Q64JVSSIQ", desc="Flash 存储芯片"),
            _item("U2", pn="CH549L", desc="MCU"),
            _item("C1", value="100nF", desc="贴片电容"),
        ]
        out = checker._check_decoupling_caps(bom, {}, net)
        assert len(out) == 1, [v.description for v in out]
        assert out[0].severity == RuleSeverity.WARNING
        assert "高频去耦电容不足" in out[0].description
        assert "需覆盖" in out[0].description and "缺口 1 个" in out[0].description
        assert "3V3" in out[0].description

    def test_shared_not_fired_when_hf_caps_zero(self):
        """hf_caps==0 → 不发 shared（per-IC ERROR 已覆盖），只出 per-IC 违规。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"3V3": ["U1.1", "U2.1", "C1.1"], "GND": ["U1.2", "U2.2", "C1.2"]})
        bom = [
            _item("U1", pn="W25Q64JVSSIQ", desc="Flash 存储芯片"),
            _item("U2", pn="CH549L", desc="MCU"),
            _item("C1", value="22nF", desc="22nF"),   # 不在 HF_CLASS_BAND
        ]
        out = checker._check_decoupling_caps(bom, {}, net)
        shared = [v for v in out if "需覆盖" in v.description]
        assert shared == []
        assert len([v for v in out if "高频去耦电容" in v.description]) == 2

    def test_ic_without_power_net_skipped(self):
        """IC 引脚不在任何电源名网上 → 网名不可判，诚实不报。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"SDA": ["U1.1"], "SCL": ["U1.2"]})
        assert checker._check_decoupling_caps([_item("U1", pn="W25Q64JVSSIQ", desc="Flash")],
                                              {}, net) == []


# ════════════════════════════════════════════════
#  ⑤ 身份/前缀压制（网级主路径不收集）
# ════════════════════════════════════════════════

class TestIdentitySuppression:
    NET = _netlist(**{"3V3": ["U1.1", "U2.1"], "GND": ["U1.2", "U2.2"]})

    def test_suppressed_parts_not_collected(self):
        """BX-TS 开关 / LCKFB- 前缀 / CONN- 封装前缀 → 不收集为去耦目标。"""
        checker = DesignRuleChecker()
        bom = [
            _item("U1", pn="BX-TS-26-365CJ", desc="轻触开关"),
            _item("U2", pn="LCKFB-DKX-STM32F103C8T6", desc="开发板"),
            _item("U3", pkg="CONN-TH_L53.3-W22.9_X-CARD", desc="板对板连接器"),
        ]
        assert checker._check_decoupling_caps(bom, {}, self.NET) == []

    def test_module_board_class_still_suppressed(self):
        """成品模组身份（ESP32 S3核心板 desc）走 KB 压制（S3 板 U1 形态）。"""
        checker = DesignRuleChecker()
        bom = [_item("U1", desc="ESP32 S3核心板", pkg="CONN-TH_L53.3-W22.9_STM32F103C8T6-CARD")]
        assert checker._check_decoupling_caps(bom, {}, self.NET) == []

    def test_identity_false_not_suppressed(self):
        """身份反转条目（CW2015CHBD 电量计，suppress=false）仍按手册查（uf:1）→ 全缺 ERROR。"""
        checker = DesignRuleChecker()
        out = checker._check_decoupling_caps([_item("U1", pn="CW2015CHBD", desc="电量计")],
                                             {}, self.NET)
        uf = [v for v in out if "体电容" in v.description]
        assert len(uf) == 1 and uf[0].severity == RuleSeverity.ERROR


# ════════════════════════════════════════════════
#  ⑥ 空网表回退模式（v1 逻辑 + 三补丁）
# ════════════════════════════════════════════════

class TestBoardFallback:
    def test_v1_supply_demand_still_works(self):
        checker = DesignRuleChecker()
        bom = [_item("U1", pn="W25Q64JVSSIQ", desc="Flash 存储芯片")]
        out = checker._check_decoupling_caps(bom, {}, {})
        hf = [v for v in out if "高频去耦电容" in v.description]
        assert len(hf) == 1 and hf[0].severity == RuleSeverity.ERROR
        assert hf[0].description == "IC U1 缺少 100nF 高频去耦电容"   # v1 原文
        # v1 板级体电容供需同在（total_bulk==0 → 逐 IC WARNING）

    def test_a04_fix_in_fallback(self):
        """回退模式下容值统计走 cap_value_uf：desc-only 100nF 满足单个 IC 的 hf 需求。"""
        checker = DesignRuleChecker()
        bom = [
            _item("U1", pn="CH549L", desc="MCU"),
            _item("C1", value="", desc="0.1uF", pkg="0603"),
            _item("C2", value="10uF", desc="10uF"),
        ]
        assert checker._check_decoupling_caps(bom, {}, {}) == []

    def test_verified_absent_downgraded_in_fallback(self):
        checker = DesignRuleChecker()
        bom = [_item("U1", pn="AD620ARZ", desc=" instrumentation amp")]
        out = checker._check_decoupling_caps(bom, {}, {})
        assert len(out) >= 1
        hf = [v for v in out if "高频去耦电容" in v.description]
        assert hf and hf[0].severity == RuleSeverity.WARNING

    def test_negate_hf_no_error_in_fallback(self):
        """negate_hf + uf:1（ME6211）：无 hf 要求 → 无 hf 违规（10µF 体电容在带内）。"""
        checker = DesignRuleChecker()
        bom = [
            _item("U1", pn="ME6211C33M5G-N", desc="LDO"),
            _item("C1", value="1uF", desc="1uF"),
            _item("C2", value="10uF", desc="10uF"),
        ]
        assert checker._check_decoupling_caps(bom, {}, {}) == []

    def test_uf_only_manual_no_hf_error_in_fallback(self):
        """AMS1117（纯 uf:22）+ 0.1µF 在板：v1 会对它报 hf ERROR，v2 不报（无 hf 要求）；
        体电容 10µF 与 22µF 关系仅作板级估算，不出 ERROR。"""
        checker = DesignRuleChecker()
        bom = [
            _item("U1", pn="AMS1117T-1.5", desc="AMS1117T-1.5"),
            _item("C1", value="0.1uF", desc="0.1uF"),
            _item("C2", value="10uF", desc="10uF"),
        ]
        out = checker._check_decoupling_caps(bom, {}, {})
        assert all("高频去耦" not in v.description for v in out)
        assert all(v.severity != RuleSeverity.ERROR for v in out)


# ════════════════════════════════════════════════
#  ⑦ 功能电容移除检查
# ════════════════════════════════════════════════

class TestFunctionalCapRemoval:
    def _prev(self):
        return [_item("C5", value="100nF", desc="贴片电容", pkg="0603"),
                _item("U1", pn="STM32F103C8T6", desc="MCU")]

    def _current_removed(self):
        return [_item("C5", value="[REMOVED]", desc="[REMOVED]", pkg="0603"),
                _item("U1", pn="STM32F103C8T6", desc="MCU")]

    def test_ss_removal_error(self):
        """SS（信号↔信号）被移除 → 功能电容移除 ERROR。"""
        checker = DesignRuleChecker()
        checker._prev_bom_items = self._prev()
        net = _netlist(**{"SIG_A": ["U1.3", "C5.1"], "SIG_B": ["U2.4", "C5.2"],
                          "3V3": ["U1.1"], "GND": ["U1.2"]})
        out = checker._check_functional_cap_removal(self._current_removed(), {}, net)
        assert len(out) == 1
        v = out[0]
        assert v.rule_name == "功能电容移除检查"
        assert v.severity == RuleSeverity.ERROR
        assert v.location == "C5"
        assert "功能电容被移除：C5" in v.description and "SS" in v.description

    def test_gs_removal_error(self):
        """GS（信号↔地）被移除 → ERROR（定时缓冲功能）。"""
        checker = DesignRuleChecker()
        checker._prev_bom_items = self._prev()
        net = _netlist(**{"GND": ["C5.2"], "SIG_C": ["C5.1"], "3V3": ["U1.1"], "GND1": ["U1.2"]})
        out = checker._check_functional_cap_removal(self._current_removed(), {}, net)
        assert len(out) == 1
        assert "GS" in out[0].description and "定时缓冲" in out[0].description

    def test_gp_removal_no_functional_rule_but_net_level_hf_error(self):
        """GP（3V3/GND）被移除 → 本规则不报；去耦电容检查网级 hf ERROR 出现。"""
        checker = DesignRuleChecker()
        checker._prev_bom_items = self._prev()
        net = _netlist(**{"3V3": ["U1.1", "C5.1"], "GND": ["U1.2", "C5.2"]})
        out = checker._check_functional_cap_removal(self._current_removed(), {}, net)
        assert out == []
        # 全量口径：check_all（prev 传入）→ 功能移除规则静默、§4 hf ERROR 在
        vs = checker.check_all(self._current_removed(), {}, net,
                               prev_bom_items=self._prev())
        func = [v for v in vs if v.rule_name == "功能电容移除检查"]
        decap = [v for v in vs if v.rule_name == "去耦电容检查"]
        assert func == []
        assert decap and any("高频去耦电容" in v.description and v.severity == RuleSeverity.ERROR
                             for v in decap)

    def test_prev_none_zero_drift(self):
        """基线检查（无 prev）→ 空返回；直接单测调用（无 attribute）同样安全。"""
        checker = DesignRuleChecker()
        net = _netlist(**{"SIG_A": ["C5.1"], "SIG_B": ["C5.2"]})
        assert checker._check_functional_cap_removal(self._current_removed(), {}, net) == []

    def test_unresolved_pin_skipped(self):
        """被移除位号在网表无引脚 → unresolved 跳过（不误报）。"""
        checker = DesignRuleChecker()
        checker._prev_bom_items = self._prev()
        net = _netlist(**{"SIG_A": ["U1.3"]})
        assert checker._check_functional_cap_removal(self._current_removed(), {}, net) == []

    def test_not_removed_no_violation(self):
        """电容仍在（未 [REMOVED]、未消失）→ 不报。"""
        checker = DesignRuleChecker()
        checker._prev_bom_items = self._prev()
        net = _netlist(**{"SIG_A": ["C5.1"], "SIG_B": ["C5.2"]})
        current = [_item("C5", value="100nF", desc="贴片电容", pkg="0603"),
                   _item("U1", pn="STM32F103C8T6", desc="MCU")]
        assert checker._check_functional_cap_removal(current, {}, net) == []


# ════════════════════════════════════════════════
#  ⑧ 实测 spot check（test_data/thing_designs）
# ════════════════════════════════════════════════

_REC_RE = re.compile(r"^(?:'([^']*)'|([^\s';]+))\s*;(.*)$")



def _parse_tel(design_dir: Path) -> dict:
    """解析 <design>/*.tel（网-成员文本，$NETS 段）→ {网名: [引脚]}。

    记录形态：`'网名' ; pin pin pin ,` 或 `网名 ; pin pin`，行尾 ',' 为换行
    标记、缩进行为续行（与 c_net_residue/pilot 的读法同口径，独立小实现）。
    """
    net_pins: dict = {}

    def flush(buf):
        rec = " ".join(buf)
        m = _REC_RE.match(rec)
        if m:
            name = (m.group(1) or m.group(2) or "").strip()
            pins = m.group(3).replace(",", " ").split()
            if name:
                net_pins.setdefault(name, []).extend(pins)

    for tf in sorted(design_dir.glob("*.tel")):
        lines = tf.read_text(encoding="utf-8", errors="replace").splitlines()
        try:
            i_nets = next(i for i, l in enumerate(lines) if l.strip().startswith("$NETS"))
        except StopIteration:
            continue
        buf = []
        for line in lines[i_nets + 1:]:
            t = line.strip()
            if not t or t.startswith("$"):
                continue
            if line[:1] not in (" ", "\t"):
                if buf:
                    flush(buf)
                buf = [t]
            else:
                buf.append(t)
        if buf:
            flush(buf)
    return net_pins


def _load_board(design: str):
    from src.bom.parser import BOMParser
    d = _TD / design
    bom_file = next(d.glob("BOM*.xlsx"))
    return BOMParser().parse(str(bom_file)), _parse_tel(d)


class TestSpotRealBoards:
    """实测 spot check（Phase 1 验收）：S3 零 ERROR；design030 真危害保留。"""

    @pytest.mark.skipif(not (_TD / "S3的温湿度云监测系统").is_dir(),
                        reason="test_data/thing_designs 缺 S3 板")
    def test_s3_zero_error_and_ams1117_warning(self):
        bom, netlist = _load_board("S3的温湿度云监测系统")
        assert netlist, "S3 .tel 应解析出网络"
        checker = DesignRuleChecker()
        vs = checker.check_all(bom, {}, netlist)   # 无 prev：功能移除规则零输出
        decap = [v for v in vs if v.rule_name == "去耦电容检查"]
        errs = [v for v in decap if v.severity == RuleSeverity.ERROR]
        assert errs == [], [v.description for v in errs]
        # U9 AMS1117T-1.5 {uf:22} 板上 10µF → 允许 1 条 WARNING（A05 类近满足）
        assert len(decap) == 1 and decap[0].severity == RuleSeverity.WARNING
        assert "U9" in decap[0].description and "体电容" in decap[0].description
        # 功能电容移除规则基线零输出
        assert [v for v in vs if v.rule_name == "功能电容移除检查"] == []

    @pytest.mark.skipif(not (_TD / "design030").is_dir(),
                        reason="test_data/thing_designs 缺 design030")
    def test_design030_ch549l_real_hazard_kept(self):
        """A10 真危害须保留：CH549L 电源网仅 nF 级杂容 → 仍出 ERROR。"""
        bom, netlist = _load_board("design030")
        assert netlist, "design030 .tel 应解析出网络"
        checker = DesignRuleChecker()
        vs = checker.check_all(bom, {}, netlist)
        decap = [v for v in vs if v.rule_name == "去耦电容检查"]
        errs = [v for v in decap
                if v.severity == RuleSeverity.ERROR and "高频去耦电容" in v.description]
        assert errs, [f"{v.rule_name}:{v.description}" for v in decap]
        assert any("U1" in v.description for v in errs), "CH549L（U1）的 hf ERROR 应保留"


# ═════════════════════════════════════════════════════════════════════
#  ⑨ decap_v2 Phase 2 · 137 条人审终判事件重放回归（fixture 驱动）
#
#  fixture：test_data/audit_137_fixture.json，由 scripts/audit_replay_137.py
#  --emit-fixture 一次性生成（每组抽代表，事件全集在其 replay_137.json）。
#  硬门槛 1-3 的关键断言写死（A 5/5、B ≥23、C ≥10）；4/5 的数字从 fixture 读。
#  若真实重放数字不达门槛，测试如实失败——不许放宽断言（批次纪律）。
# ═════════════════════════════════════════════════════════════════════

_REPLAY_FIXTURE = PROJECT_ROOT / "test_data" / "audit_137_fixture.json"


class TestAuditReplay137Gates:
    """Phase 2 重放硬门槛回归（数据源：audit_replay_137.py 一次性产出的 fixture）。"""

    def _fixture(self):
        import json
        assert _REPLAY_FIXTURE.exists(), (
            "缺 test_data/audit_137_fixture.json（由 scripts/audit_replay_137.py "
            "--emit-fixture 生成）")
        return json.loads(_REPLAY_FIXTURE.read_text(encoding="utf-8"))

    def test_gate1_a_real_hazard_5_of_5_kept_error(self):
        """硬门槛 1：A 组 FINAL=真危害 5 条必须全部 kept_error（写死 5/5）。"""
        fx = self._fixture()
        a_t = [e for e in fx["events"] if e["group"] == "A" and e["final_verdict"] == "真危害"]
        assert len(a_t) == 5, f"A 组真危害样例应 5 条（fixture 抽样口径），实际 {len(a_t)}"
        assert all(e["replay_result"] == "kept_error" for e in a_t), \
            [(e["id"], e["replay_result"]) for e in a_t]
        g = fx["gates"]["gate1_a_real_hazard_kept_error"]
        assert g["actual"] == 5 and g["total"] == 5

    def test_gate2_b_real_hazard_preserved_blocking_ge23(self):
        """硬门槛 2：B 组 FINAL=真危害 25 条中 preserved_blocking ≥23（写死门槛）。"""
        fx = self._fixture()
        g = fx["gates"]["gate2_b_real_hazard_preserved"]
        assert g["total"] == 25
        # preserved_blocking = kept_error + demoted + matched_warning（口径见 gates note）
        assert g["kept_error"] + g["demoted"] + g["matched_warning"] == g["preserved_blocking"]
        assert g["preserved_blocking"] >= 23, (
            f"硬门槛 2 不达标：preserved_blocking={g['preserved_blocking']}/25 "
            f"(kept {g['kept_error']} + demoted {g['demoted']} "
            f"+ matched_warning {g['matched_warning']})")

    def test_gate3_c_blocked_ge10(self):
        """硬门槛 3：C 组 FINAL=真危害 11 板中引擎拦截（score_drop>2.0）≥10 板（写死门槛）。"""
        fx = self._fixture()
        g = fx["gates"]["gate3_c_blocked"]
        assert g["total"] == 11
        assert g["actual"] >= 10, (
            f"硬门槛 3 不达标：blocked={g['actual']}/11；"
            f"removed_cross_check_ok={fx.get('removed_cross_check_ok')}")

    def test_gate4_false_positive_suppression_rate(self):
        """硬门槛 4（数字从 fixture 读）：A+B 误报 59 条压制率 ≥60%，且计数自洽。"""
        fx = self._fixture()
        g = fx["gates"]["gate4_false_positive_suppression"]
        assert g["total"] == 59
        assert g["suppressed"] <= g["total"]
        assert abs(g["rate"] - g["suppressed"] / g["total"]) < 1e-6
        assert g["rate"] >= 0.60, f"硬门槛 4 不达标：压制率 {g['rate']}（{g['suppressed']}/{g['total']}）"

    def test_gate5_precision_two_calibers_consistent(self):
        """硬门槛 5（数字从 fixture 读）：两口径精确率分子≤分母且 value=分子/分母。"""
        fx = self._fixture()
        for key in ("primary_error", "secondary_error_plus_warning"):
            g = fx["gates"]["gate5_precision"][key]
            assert g["denominator"] > 0
            assert 0 <= g["numerator"] <= g["denominator"]
            assert abs(g["value"] - g["numerator"] / g["denominator"]) < 1e-6

    def test_fixture_samples_shape(self):
        """fixture 代表样例形态：A 压制样例、B018（AGG 形态）、B026（复位保持）、C 三板。"""
        fx = self._fixture()
        by_id = {e["id"]: e for e in fx["events"]}
        a_supp = [e for e in fx["events"] if e["group"] == "A" and e["final_verdict"] == "误报"]
        assert len(a_supp) == 1
        assert a_supp[0]["replay_result"] in ("eliminated", "demoted", "matched_warning")
        assert "B018" in by_id, "B018（shared/AGG 形态样例）必须在 fixture"
        assert by_id["B026"]["replay_result"] == "rule_preserved", "复位 rule 样例应 rule_preserved"
        c_evs = [e for e in fx["events"] if e["group"] == "C"]
        assert len(c_evs) == 3
        for e in c_evs:
            assert e["replay_result"] in ("blocked", "not_blocked")
            cb = fx["c_boards"].get(e["design"])
            assert cb is not None
            assert (e["replay_result"] == "blocked") == cb["blocked"]
            if cb["blocked"]:
                assert cb["score_drop"] > 2.0

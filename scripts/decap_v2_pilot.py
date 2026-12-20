# -*- coding: utf-8 -*-
"""decap_v2_pilot.py —— 去耦规则 v2 Phase 0 影子判定试点（零引擎改动 / 零 LLM / 全离线确定性）。

对 137 条人审终判事件（A41 / B80 / C16）做三压制器影子判定，产出混淆矩阵数据与报告
（只出表格事实，不下结论；go/no-go 由主代理分析）。

硬纪律（本脚本实现口径）：
  1. 只新增本脚本与 experiment_results/decap_v2_2026_12/ 下产物；不修改 src/、tests/、论文/ 任何现有文件。
  2. 身份 KB 与手册 KB 只从 refpack 事实文件构建，每条带 file:line 溯源，并在运行时逐条校验
     （KB 条目声明的行号处必须能找到声明的原文片段，否则报错退出）。
     严禁把 record_final_verdicts.py 的 FINAL 判定或依据文本用作判定输入：FINAL 仅作对照标签，
     依据文本只允许出现在报告的“对照列”。
  3. KB 事实源：
     - 身份 KB：refpack/0_non_ic_notes.md（非 IC 类表格 + 身份反转清单）
       + 各批次文件中“成品模块/核心板/开发板/显示屏模块”身份事实（batch1/2/8/9/10）。
     - 手册 KB：refpack/batch1..batch10 中手册对电源/去耦电容的明确陈述
       （“明示有要求”=有；“明示查无”=无；“提取失败/未找到手册/不可查证”=不收）。
  4. 影子判定语义（v2 规格）：
     - 压制顺序 R1（身份/模块）→ R2（A：网级覆盖）/R2'（B：移除归因校验）→ R3（手册容值）；
       可多条命中全部记录（suppressors 按序），第一个命中的决定 outcome。
     - B 组 R2' 规格原文：“→ 该位号不压制（真新增）”——R2' 归因为真新增时该位号结果即定为 keep
       （终局），R3 只记录检查状态、不参与决定（与 A 组 R2 的“不触发”措辞区别对待，脚本内注明）。
     - 100nF 级容值 = 解析后 80–200nF，或字符串等价 0.1uF/0.1µF/100nF/100nf/104。
     - C 组为结构性影子判定（非引擎重放，报告声明）：still_blocked=True 映射 shadow_outcome=keep
       （拦截保持），False 映射 eliminate（拦截解除）。
  5. C 组被移除电容表：c_net_residue.py 顶部 REMOVED 常量逐字转录（该脚本 import 即执行写文件，
     禁止 import）；design002（C03）/design087（C13）从 worksheet_groups.md 第 3 部分表格行提取，
     并与 REMOVED 其余 14 板做一致性断言。
  6. 运行：python -I scripts/decap_v2_pilot.py（cwd=仓库根）；所有路径由 __file__ 推导。

用法：python -I scripts/decap_v2_pilot.py
输出：experiment_results/decap_v2_2026_12/pilot_shadow_data.json
      experiment_results/decap_v2_2026_12/pilot_shadow_report.md
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
R3J = ROOT / "论文" / "review" / "round3_jlu"
RAP = R3J / "human_audit_packet"
REFPACK = RAP / "refpack"
TD = ROOT / "test_data" / "thing_designs"
OUT_DIR = ROOT / "experiment_results" / "decap_v2_2026_12"

T, F, U = "真危害", "误报", "不确定"
AGG_EXPECTED = {"B018", "B037", "B052", "B053", "B071"}

# ---------------------------------------------------------------- 通用工具

def norm(s: str) -> str:
    """型号归一化：casefold + 去掉字母数字与 CJK 以外的字符（空格/连字符/括号等不影响匹配）。"""
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]", "", str(s).casefold())


GND_RE = re.compile(r"^(GND|AGND|DGND|VSS|DGND\d*)$", re.I)
POWER_RE = re.compile(r"(?i)(VCC|VDD|5V|3V3|3\.3V|1\.8V|VIN|VBAT|AVDD|VREF|VM|VSYS|LED\+|POWER)")
CAP_REF_RE = re.compile(r"^[A-Z]?C\d")  # 与 chip_context.py CAP_RE 同口径（C10/DC2/BC1；FPC2 排除）

_100NF_STRINGS = {"0.1uf", "0.1µf", "0.1μf", "100nf", "104"}
_VAL_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*(pf|nf|uf|µf|μf)?", re.I)


def is_100nf_val(val) -> bool:
    """100nF 级判定：字符串等价，或解析后在 80–200nF 区间。无法解析 → False。"""
    if val is None:
        return False
    s = str(val).strip().casefold()
    if not s or s in {"{value}", "?"}:
        return False
    if s in _100NF_STRINGS:
        return True
    m = _VAL_RE.search(s)
    if not m:
        return False
    num = float(m.group(1))
    unit = (m.group(2) or "").casefold()
    if unit == "pf":
        nf = num * 0.001
    elif unit in {"uf", "µf", "μf"}:
        nf = num * 1000.0
    else:  # 无单位或 nf
        nf = num
    return 80.0 <= nf <= 200.0


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- 输入加载

rfv = load_module(R3J / "record_final_verdicts.py", "rfv")  # 已验证 import 无副作用
FINAL = rfv.FINAL

packet = json.loads((RAP / "packet_data.json").read_text(encoding="utf-8"))
chip_ctx = json.loads((RAP / "chip_context.json").read_text(encoding="utf-8"))

cc_mod = load_module(R3J / "chip_context.py", "chip_context_mod")  # 已验证 import 无副作用
parse_refs_from_desc = cc_mod.parse_refs_from_desc

packet_ids = [r["id"] for r in packet["A"]] + [r["id"] for r in packet["B"]] + [r["id"] for r in packet["C"]]
assert sorted(packet_ids) == sorted(FINAL.keys()) and len(packet_ids) == 137, "packet/FINAL id 集合不一致"

# ---------------------------------------------------------------- refpack 事实文件行缓存与校验

def _read_lines(p: Path) -> list[str]:
    return p.read_text(encoding="utf-8", errors="replace").splitlines()


REFPACK_FILES = {
    "0_non_ic_notes.md": _read_lines(REFPACK / "0_non_ic_notes.md"),
    "batch1_mcu.md": _read_lines(REFPACK / "batch1_mcu.md"),
    "batch2_wireless.md": _read_lines(REFPACK / "batch2_wireless.md"),
    "batch3_usb.md": _read_lines(REFPACK / "batch3_usb.md"),
    "batch4_ldo.md": _read_lines(REFPACK / "batch4_ldo.md"),
    "batch5_power.md": _read_lines(REFPACK / "batch5_power.md"),
    "batch6_sensors.md": _read_lines(REFPACK / "batch6_sensors.md"),
    "batch7_c_gate_power.md": _read_lines(REFPACK / "batch7_c_gate_power.md"),
    "batch8_c_gate_digital.md": _read_lines(REFPACK / "batch8_c_gate_digital.md"),
    "batch9_c_gate_identity.md": _read_lines(REFPACK / "batch9_c_gate_identity.md"),
    "batch10_c_gate_ldo_module.md": _read_lines(REFPACK / "batch10_c_gate_ldo_module.md"),
}
RP_REF = REFPACK.relative_to(ROOT)


def rp_src(fn: str, line_no: int, snippet: str) -> dict:
    """构造带溯源的引用，并断言行号处确有该原文片段（KB 铁律的运行时校验）。"""
    lines = REFPACK_FILES[fn]
    assert 1 <= line_no <= len(lines), f"{fn}:{line_no} 越界"
    line = lines[line_no - 1]
    assert snippet in line, f"{fn}:{line_no} 未找到片段 {snippet!r}，实际：{line!r}"
    return {"file": str(RP_REF / fn), "line": line_no, "quote": line.strip()}


# ---------------------------------------------------------------- 身份 KB（refpack 0_non_ic_notes.md + 批次中的模组/核心板身份事实）
# r1_eligible=True 仅限规格允许的类别：非 IC（连接器/端子/开关/LED/晶体/磁珠/排针/占位模型）
# 或成品模块/核心板/显示屏模块。XUTS/SL2.2s/迷你降压 refpack 明示“不可查证”→ 不收为可压制身份。

_IDENTITY_RAW = [
    # (型号, 别名, 类别事实, r1_eligible, file, line, 校验片段, 备注)
    ("KF128L-3.81-3P", [], "3.81mm 插件接线端子（Screw terminal）", True, "0_non_ic_notes.md", 11, "3.81mm 插件接线端子", "非 IC：端子"),
    ("PM254-2-20-Z-8.5", ["PZ254-2-20-Z-8.5"], "2.54mm 排针/排母连接器", True, "0_non_ic_notes.md", 12, "2.54mm 排针/排母连接器", "非 IC：排针/排母"),
    ("WAFER-SH1.0-3PWB", [], "1.0mm wafer 线对板连接器", True, "0_non_ic_notes.md", 13, "线对板连接器", "非 IC：连接器"),
    ("BX-PH2.0-6PWZ", [], "PH2.0 连接器座", True, "0_non_ic_notes.md", 14, "PH2.0 连接器座", "非 IC：连接器"),
    ("ZX-XH2.54-4PZZ", ["ZX-XH2.54-7PZZ"], "XH2.54 连接器座", True, "0_non_ic_notes.md", 15, "XH2.54 连接器座", "非 IC：连接器"),
    ("1.25-2PWT-CB", [], "1.25mm 小间距端子", True, "0_non_ic_notes.md", 16, "1.25mm 小间距端子", "非 IC：端子"),
    ("排母2.54mm 1X3pin", [], "排母", True, "0_non_ic_notes.md", 17, "排母2.54mm 1X3pin", "非 IC：排母"),
    ("梁山pi反转接位置模型", [], "机械安装占位模型（非电气件）", True, "0_non_ic_notes.md", 18, "机械安装占位模型", "非 IC：占位模型"),
    ("XL-1608SURUBC", [], "0603 贴片 LED", True, "0_non_ic_notes.md", 19, "0603 贴片 LED", "非 IC：LED"),
    ("24MHz", ["6GHz"], "无源晶体/谐振器命名（无电源引脚）", True, "0_non_ic_notes.md", 20, "无源晶体/谐振器命名", "非 IC：晶体"),
    ("CBW201209U121T", [], "120Ω 磁珠（BEAD，非电容非 IC）", True, "0_non_ic_notes.md", 21, "120Ω 磁珠", "非 IC：磁珠"),
    ("XUTS-2205-0429", ["SL2.2s", "迷你降压"], "通用名/丝印不可查证（无公开规格）", False, "0_non_ic_notes.md", 22, "通用名/丝印不可查证", "不可查证，不入可压制身份；出现时记 data_gap"),
    # 身份反转清单（0_non_ic_notes.md 第 24-31 行）
    ("BX-TS-26-365CJ", [], "博锡 6×3mm 插件轻触开关", True, "0_non_ic_notes.md", 25, "插件轻触开关", "身份反转清单：开关 → 非 IC"),
    ("MD7672B50SF4", [], "明达微 LDO 线性稳压器（非 4G 模块）", False, "0_non_ic_notes.md", 26, "LDO 线性稳压器", "身份反转：仍为 IC，R1 不适用"),
    ("HE6250MPR", [], "赫尔半导体 0.5A LDO", False, "0_non_ic_notes.md", 27, "0.5A LDO", "身份反转：仍为 IC"),
    ("RS4C1338", [], "上海锐星微 I2C RTC", False, "0_non_ic_notes.md", 28, "I2C RTC", "身份反转：仍为 IC"),
    ("GP7101-F1K-L1H1-SW", [], "客益微 I2C 转 PWM 转换器", False, "0_non_ic_notes.md", 29, "I2C 转 PWM 转换器", "身份反转：仍为 IC"),
    ("NF-01-S", [], "安信可 2.4G 模组（Si24R1）", True, "0_non_ic_notes.md", 30, "2.4G 模组", "身份反转清单 + batch2：成品模块"),
    ("CW2015CHBD", [], "赛微微电（CellWise）电量计", False, "0_non_ic_notes.md", 31, "电量计", "身份反转：仍为 IC"),
    # 成品模块/核心板/开发板/显示屏模块身份（批次文件标题行）
    ("ESP32-S3 核心板", ["ESP32 S3核心板"], "乐鑫 ESP32-S3-DevKitC-1 官方开发板（板载 ESP32-S3-WROOM-1）", True, "batch2_wireless.md", 18, "ESP32-S3-DevKitC-1 官方开发板", "成品核心板/开发板"),
    ("ESP32-S3-Goouuu-42针", [], "GOOUUU Tech ESP32-S3 核心板", True, "batch2_wireless.md", 36, "GOOUUU Tech ESP32-S3 核心板", "成品核心板"),
    ("Ra-01S-P", [], "安信可 LoRa 模组（SX1262 + FEM）", True, "batch2_wireless.md", 6, "安信可 LoRa 模组", "成品模组"),
    ("NF-01-S_module", ["NF-01-S"], "安信可 2.4G 无线串口/透传模组（Si24R1）", True, "batch2_wireless.md", 44, "2.4G 无线串口/透传模组", "成品模组（与 0_non_ic 反转清单同型号，双溯源）"),
    ("HC-SR04", ["HC-SR04超声波"], "超声波测距模组", True, "batch2_wireless.md", 126, "超声波测距模组", "成品模组"),
    ("RK3506-CORE", [], "瑞芯微 RK3506 核心板", True, "batch1_mcu.md", 132, "RK3506-CORE 核心板", "成品核心板"),
    ("PGC4KD-6ILPG144", [], "FPGA 最小系统板/核心板（盘古 PGX-MINI-4K / 立创 LCKFB-LJPI-FPGA-Z1 方案）", True, "batch2_wireless.md", 87, "FPGA 最小系统板/核心板", "成品核心板"),
    ("LCKFB-DKX-STM32F103C8T6", [], "立创·地阔星 STM32F103C8T6 开发板", True, "batch1_mcu.md", 111, "地阔星", "成品开发板"),
    ("LCKFB 地奇星 RA6E2 开发板", ["LCKFB-DQX-RA6E2"], "立创·地奇星 RA6E2 开发板", True, "batch1_mcu.md", 125, "地奇星 RA6E2 开发板", "成品开发板"),
    ("立创·梁山派 GD32F470ZGT6 开发板", ["立创·梁山派 GD32F470ZGT6开发板"], "立创·梁山派 GD32F470ZGT6 开发板", True, "batch1_mcu.md", 118, "梁山派 GD32F470ZGT6 开发板", "成品开发板（另见 batch10:35）"),
    ("X096-2864KSWPG01-H30", [], "0.96 寸 OLED 显示模组（OEL Display Module）", True, "batch1_mcu.md", 139, "OLED 显示模组", "显示屏模块"),
    ("中景园 TFT 显示屏 SPI", ["中景园_TFT显示屏SPI_240_320_8Pin"], "中景园 TFT 显示屏 SPI 240*320 8Pin 显示模组", True, "batch1_mcu.md", 151, "中景园 TFT 显示屏 SPI", "显示屏模块"),
    ("ESP-12F", ["ESP-12F(ESP8266MOD)", "WT8266-S5 ESP-12F"], "安信可 ESP-12F（ESP8266MOD）Wi-Fi 模组，模组内部已板载 0.1µF+10µF", True, "batch10_c_gate_ldo_module.md", 27, "ESP-12F（design077 U21", "成品模组；内部去耦事实见 batch10:30"),
    ("VG6328A", [], "深圳沃进科技（Vollgo）双模蓝牙透传模块（非裸 IC）", True, "batch8_c_gate_digital.md", 55, "双模蓝牙透传模块", "成品模组（C 组板器件，身份事实收录）"),
    ("HS96L03W2C03", [], "汉升 0.96 寸 PMOLED 显示模组（内部 DC/DC，模组 PCB 已含 0.1µF+多个 1µF）", True, "batch9_c_gate_identity.md", 19, "PMOLED 显示模组", "显示屏模块（C 组板器件）"),
    ("EC-01F", [], "安信可 NB-IoT 模组（移芯 EC616S）", True, "batch9_c_gate_identity.md", 25, "安信可 NB-IoT 模组", "成品模组（C 组板器件）"),
]

IDENTITY_KB = []
for _e in _IDENTITY_RAW:
    model, aliases, cat, r1, fn, ln, snip, note = _e
    IDENTITY_KB.append({
        "model": model, "aliases": aliases, "category": cat, "r1_eligible": r1,
        "note": note, "src": rp_src(fn, ln, snip),
    })

# 手册查询时须排除的 BOM 串（防止前缀误挂到近名型号）
EXCLUDED_PARTS = {
    norm("MPU6050六轴陀螺仪"): "BOM 仅「MPU6050六轴陀螺仪」无厂家型号；refpack 无对应该 BOM 串的身份/手册条目（batch6:101 GY-521 条目为通用二手资料，非官方手册）",
}

IDENTITY_BY_NORM: dict[str, dict] = {}
for _k in IDENTITY_KB:
    for _name in [_k["model"], *_k["aliases"]]:
        IDENTITY_BY_NORM[norm(_name)] = _k


def lookup_identity(part: str):
    """part → 身份 KB 条目；命中排除表 → ('excluded', 理由)；未命中 → None。"""
    n = norm(part)
    if n in EXCLUDED_PARTS:
        return ("excluded", EXCLUDED_PARTS[n])
    if n in IDENTITY_BY_NORM:
        return ("hit", IDENTITY_BY_NORM[n])
    # 前缀匹配（长键优先），双向：part 前缀于键（如 HC-SR04超声波）或键前缀于 part（如 TM4C 尾缀）
    best = None
    for k, entry in IDENTITY_BY_NORM.items():
        if (n.startswith(k) or k.startswith(n)) and (best is None or len(k) > best[0]):
            best = (len(k), entry)
    return ("hit", best[1]) if best else (None, None)


# ---------------------------------------------------------------- 手册 KB（batch1..batch10 明确陈述；“提取失败/未找到”不收）
# decoupling=True=手册明示有电源/去耦电容要求（含条件性/典型应用图明确标注，备注注明口径）；
# decoupling=False=refpack 明示“手册未提及/全文无”（已查证缺席）。

_MANUAL_RAW = [
    # (型号, 别名, decoupling, 口径备注, file, line, 校验片段)
    ("STM32F103C8T6", [], True, "§5.1.6 Figure 14：每个 VDD/VDDA 10nF+1µF（明示）", "batch1_mcu.md", 10, "Figure 14 图内标注原文行"),
    ("STM32F103ZET6", [], True, "§5.1.6 Figure 12：Caution 4.7µF 接 VDD3；ADC 去耦 10nF 陶瓷（明示）", "batch1_mcu.md", 25, "Figure 12"),
    ("STM32F407VET6", [], True, "§6.1.5 Figure 21：15 个 VDD 各 100nF+1×4.7µF（明示）", "batch1_mcu.md", 39, "100 nF + 1  4.7 F"),
    ("STM32G030K6T6", [], True, "§5.1.6 Figure 9：VDD/VDDA 1×100nF+1×4.7µF（明示）", "batch1_mcu.md", 58, "1 x 100 nF + 1 x 4.7 F"),
    ("MSPM0G3507SPTR", [], True, "§9.1.1：VDD/VSS 间 10µF+0.1µF 低 ESR 陶瓷（明示）", "batch1_mcu.md", 73, "TI recommends connecting a combination"),
    ("TM4C129ENCPDT", [], True, "VDD 脚 100nF 建议未提及，但 VDDC LDO 滤波 2.5–4.0µF 与 VDDA/VREF 去耦 1.0µF//0.01µF 有明文（部分明示）", "batch1_mcu.md", 87, "CLDO External filter capacitor"),
    ("CH549L", [], True, "§4 引脚表：VDD 需外接 0.1uF 电源退耦电容（明示）", "batch1_mcu.md", 101, "需要外接0.1uF 电源退耦电容"),
    ("GD32F470xx", [], True, "芯片级 Rev1.3 p72 Figure 4-1：每 VDD 100nF+4.7µF、VBAT 100nF、VDDA 1µF+10nF（明示；立创梁山派开发板内部 MCU 补充事实）", "batch10_c_gate_ldo_module.md", 38, "Recommended power supply decoupling capacitors"),
    ("MD7672B50SF4", [], True, "VIN 须 4.7µF+ 陶瓷就近对地去耦；VOUT 4.7µF+（明示）", "batch2_wireless.md", 61, "Must be closely decoupled to GND pin with a 4.7F"),
    ("YT8512C", [], True, "DVDDL 等：务必接 1uF+0.1uF 陶瓷去耦；AVDD33 应充分去耦（明示）", "batch2_wireless.md", 76, "1uF +0.1uF ceramic capacitor for decoupling purposes"),
    ("HE6250MPR", [], True, "典型应用注释：CIN=1µF、COUT=1µF/6.8µF 推荐（明示）", "batch2_wireless.md", 102, "Input capacitor CIN=1uF"),
    ("GP7101-F1K-L1H1-SW", [], False, "全文无电容/去耦/uF 匹配；典型应用 VCC 节点无电容（明示查无）", "batch3_usb.md", 10, "手册未提及"),
    ("CW2015CHBD", [], True, "典型应用图 VDD/CTG 各 1µF（图内标注）；手册无去耦文字段落（口径：图内电容要求）", "batch3_usb.md", 15, "VDD、CTG 引脚各接 1μF 电容"),
    ("CH340E", [], True, "VCC 需外接 0.1uF 电源退耦电容；V3 5V 供电时 0.1uF（明示）", "batch3_usb.md", 21, "需要外接0.1uF 电源退耦电容"),
    ("CH343G", [], True, "VDD5/VIO/V3 需外接退耦电容，V3≈0.1uF（明示）", "batch3_usb.md", 28, "需要外接退耦电容"),
    ("CH343P", [], True, "同 CH343G（同一份 CH343DS1 手册）", "batch3_usb.md", 38, "同 CH343G（同一份手册）"),
    ("CH347T", [], True, "VCC/VIO 需外接退耦电容；每电源引脚约 0.1uF（明示）", "batch3_usb.md", 43, "需要外接退耦电容"),
    ("FT2232HQ-REEL", [], True, "VCORE≥3.3uF 滤波电容；VREGIN 建议外加滤波电容；应用图逐电源脚 100nF（明示）", "batch3_usb.md", 52, "Connect to VCORE with 3.3uF filter capacitor"),
    ("93LC56BT-I/OT", [], False, "全文无 decoupling/去耦/0.1uF/100nF；仅引脚寄生电容 7pF（明示查无）", "batch3_usb.md", 61, "手册未提及"),
    ("RT9013-33GB", [], True, "输入 >1µF/X7R、输出 ≥1µF（明示；含 -MS 后缀同系列合并）", "batch4_ldo.md", 8, "1μF/X7R"),
    ("RT9193-33GB", [], True, "输入 >1µF、输出 ≥1µF（明示）", "batch4_ldo.md", 14, "value is >1μF"),
    ("XC6206-3.3V", ["XC6206P332MR"], False, "全文无输入/输出电容数值要求；仅兼容低 ESR 陶瓷表述（明示查无）", "batch4_ldo.md", 20, "手册未提及"),
    ("XC6206P182MR", ["XC6206P282MR"], False, "同 XC6206 系列手册，无电容数值要求（明示查无）", "batch4_ldo.md", 27, "手册未提及"),
    ("AMS1117-3.3", ["AMS1117T-1.5", "AMS1117-3.3(XBLW)"], True, "输出电容为频率补偿必需：22µF 钽（明示）；输入无文字要求（XBLW 贴牌同规格引同系列手册）", "batch4_ldo.md", 34, "requires the use of an output capacitor"),
    ("ME6210A33PG", [], True, "测试条件 CIN=COUT=10uF；Features 称可用陶瓷电容（口径：测试条件值，无强制文字）", "batch4_ldo.md", 40, "CIN=COUT=10uF"),
    ("ME6211C33M5G-N", [], True, "明示「不需使用 0.1µF 的 By-pass 电容」；CIN=CL=1uF（明示否定 100nF 条款）", "batch4_ldo.md", 46, "不需使用0.1μF 的By-pass"),
    ("662K", [], True, "手册无文字性要求段落；典型应用电路输入/输出侧 1uF（口径：典型应用图标注）", "batch4_ldo.md", 53, "手册无文字性要求段落"),
    ("ICL7660AIBAZA-T", [], True, "仅需两只外部电容（泵/储能，典型 10µF）；源阻抗大时 V+ 对地 2.2µF（明示）", "batch4_ldo.md", 60, "two external capacitors"),
    ("SGM3204YN6G/TR", [], True, "IN 对地接与飞电容同值陶瓷旁路电容；COUT 滤波（明示）", "batch4_ldo.md", 67, "A ceramic bypass capacitor"),
    ("SY6280AAC", [], True, "VIN-GND 强烈建议 10µF 陶瓷；IN/OUT 各 10µF 去耦（明示）", "batch5_power.md", 8, "ceramic capacitor from VIN to GND is strongly recommended"),
    ("SY7201ABC", [], True, "输入脚用 1µF 陶瓷对 GND 去耦（明示）", "batch5_power.md", 18, "Decouple this pin to GND pin with 1uF ceramic capacitor"),
    ("TMI3411", [], True, "输入/输出电容必须低 ESR 选型，22µF 陶瓷足够（明示）", "batch5_power.md", 26, "ceramic capacitor for most applications is sufficient"),
    ("MP1584EN", [], True, "输入电容必需；用电解/钽时就近加 0.1µF 高质量陶瓷；旁路陶瓷靠近 VIN（明示）", "batch5_power.md", 35, "high quality ceramic capacitor, i.e. 0.1F"),
    ("TP4056", [], True, "建议 BAT 端与电源输入端各接 0.1u 陶瓷并靠近芯片（明示；LX 贴牌合并本条）", "batch5_power.md", 44, "0.1u 的陶瓷电容"),
    ("TP5100", [], True, "VIN 用 10µF+0.1µF 旁路；VS/VIN/BAT 端 0.1µF+10µF（明示）", "batch5_power.md", 52, "10uF和0.1uF的电容进行旁路"),
    ("PW4053A", [], False, "全文无输入/输出电容文字性选型要求（扫描版转录；仅典型图 CIN 10uF/C1 1uF）（明示查无文字要求）", "batch5_power.md", 62, "手册未提及"),
    ("IP5305T", [], False, "全文无输入/输出电容文字性取值要求；电容仅典型应用图标注（明示查无文字要求）", "batch5_power.md", 69, "手册未提及"),
    ("CH224K", [], True, "VDD 外接 1µF 对地电容（引脚表明示）", "batch5_power.md", 76, "外接1uF 对地电容"),
    ("DW01", [], True, "典型应用元件表 C1=0.1µF（VCC，For power fluctuation）；延时无需外部电容（口径：元件表标注）", "batch5_power.md", 85, "For power fluctuation"),
    ("AD620ARZ", [], False, "手册未提及去耦要求；grep decoupl/bypass 无命中（明示查无）", "batch6_sensors.md", 8, "手册未提及去耦要求"),
    ("AK8963C", [], True, "推荐外部连接图 VDD/VID 各 0.1µF（图内标注）", "batch6_sensors.md", 15, "0.1礔 0.1礔"),
    ("OP07CDR", [], True, "每电源脚对地 0.1µF 低 ESR 陶瓷旁路、靠近放置（明示）", "batch6_sensors.md", 20, "Place 0.1-F bypass capacitors"),
    ("LM393", [], True, "噪声/快速比较应用建议电源脚旁路电容（条件性明示）", "batch6_sensors.md", 27, "recommends to use a bypass capacitor"),
    ("OPA2192IDR", [], True, "每电源脚对地 0.1µF 陶瓷旁路（明示）", "batch6_sensors.md", 33, "Place 0.1-F bypass capacitors"),
    ("LM321DTR", [], True, "每电源脚对地 0.1µF 陶瓷旁路（明示）", "batch6_sensors.md", 40, "Place 0.1-F bypass capacitors"),
    ("ITR9909", [], False, "手册未提及去耦要求；光电断续器仅光电参数（明示查无）", "batch6_sensors.md", 46, "手册未提及去耦要求"),
    ("SPL06-001", [], True, "C1/C2 为电源去耦（blocking）电容 100nF、靠近封装引脚（明示）", "batch6_sensors.md", 51, "Supply Blocking Capacitor"),
    ("VL53L4CD", [], True, "AVDD 上电容须尽量靠近模块引脚（refpack 注：去耦要求以该句呈现；无容值文字）", "batch6_sensors.md", 56, "Capacitors on external supply AVDD"),
    ("RZ7899", [], False, "手册未提及去耦要求；bypass/decoupl/电容 均无命中（明示查无）", "batch6_sensors.md", 61, "手册未提及去耦要求"),
    ("TB6612FNG", [], False, "手册未提及去耦要求；grep 无命中，应用图电容标注无法可靠提取（明示查无）", "batch6_sensors.md", 66, "手册未提及去耦要求"),
    ("MPU-6500", [], True, "应用图+BOM 表：VDD 0.1µF、VDDIO 0.1µF、REGOUT 10nF（明示）", "batch6_sensors.md", 71, "C1, 0.1 礔"),
    ("NS4150B", [], True, "§9.8 电源去耦电容专节：VDD 一般 1µF 陶瓷靠近放置（明示）", "batch6_sensors.md", 78, "电源去耦电容"),
    ("INMP441", [], True, "POWER-SUPPLY DECOUPLING 专节：VDD-GND 0.1µF X7R 强烈建议（明示）", "batch6_sensors.md", 84, "ceramic type X7R"),
    ("MPU-6050", [], True, "应用图+BOM 表：VDD/VLOGIC 0.1µF、CPOUT 2.2nF、REGOUT 10nF（明示）", "batch6_sensors.md", 91, "C1 0.1礔"),
    ("PMW3901MB-TXQT", [], True, "应用图 VDD/VDDIO 侧 100nF×N+µF 级；电容须靠近电源脚（明示）", "batch6_sensors.md", 98, "C3 100nF"),
    ("BDR6126D", [], True, "据同系列 BDR6126S 手册：C0 为 VCC 输入电容通常两个（µF 级，容值未给）；未提及 0.1µF（D 后缀手册未公开）", "batch7_c_gate_power.md", 10, "C0 为 VCC 输入电容"),
    ("BQ25890RTWR", ["BQ25890"], True, "VBUS 1µF/BAT 10µF/SYS 20µF/REGN 4.7µF 靠近引脚；无 0.1µF 电源去耦要求（µF 级明示）", "batch7_c_gate_power.md", 15, "Place a 1-µF ceramic capacitor from VBUS"),
    ("MAX17048G+T10", ["MAX17048"], True, "VDD「Bypass with 0.1µF to GND」（明示）", "batch7_c_gate_power.md", 20, "Bypass with 0.1µF to GND"),
    ("FUSB302BMPX", ["FUSB302B"], True, "参考设计表：VDD 去耦 0.1µF+1.0µF、VCONN 0.1µF（明示）", "batch7_c_gate_power.md", 25, "VDD Decoupling Capacitance"),
    ("MP2236GJ-Z", ["MP2236"], True, "IN 陶瓷去耦+2×22µF；VCC 1µF；BST 0.1µF；0.1µF 为条件性建议（µF 级明示）", "batch7_c_gate_power.md", 30, "Decouple VCC with a 1µF capacitor"),
    ("SX1308", [], True, "输入/输出 22µF 陶瓷推荐；IN 须本地旁路（µF 级明示，未提及 0.1µF）", "batch7_c_gate_power.md", 35, "ceramic capacitors of 22µF are recommended"),
    ("TP5400", [], True, "注意事项强烈建议 VCC/BAT/VOUT 并联 0.1uF 陶瓷靠近引脚（明示）", "batch7_c_gate_power.md", 40, "强烈建议并联 0.1uF 的陶瓷电容"),
    ("TMS320F28379DZWTQR", ["TMS320F28379D"], True, "VDDIO/VDD3VFL/VDDOSC 每脚 ≥0.1µF 去耦（明示）；VDD(1.2V) µF 级；VDDA ≥2.2µF", "batch8_c_gate_digital.md", 12, "minimum 0.1-µF decoupling capacitor"),
    ("LM75AD,118", ["LM75AD"], True, "应用图 Fig 11 VCC 对地 0.1µF；正文无文字要求（口径：应用图标注）", "batch8_c_gate_digital.md", 22, "0.1 µF"),
    ("TMP102AIDRLR", ["TMP102A"], True, "供电旁路电容必需（required），推荐值 0.01µF（明示，注意推荐值非 0.1µF）", "batch8_c_gate_digital.md", 28, "bypass capacitor is required"),
    ("SP3485EN-L/TR", ["SP3485"], False, "全文 decoupling/bypass 不存在；无电源电容内容（明示查无）", "batch8_c_gate_digital.md", 35, "不存在"),
    ("TJA1051T/3", [], True, "官方应用提示 AH1014：VCC-GND 47nF–100nF 靠近收发器（明示）", "batch8_c_gate_digital.md", 44, "between 47nF and 100nF is recommended"),
    ("8002A", [], True, "§10.6 电源旁路：10µF 电解并 0.1µF 陶瓷靠近电源脚（明示）", "batch8_c_gate_digital.md", 51, "10uF 的电解电容并上 0.1uF 的陶瓷电容"),
    ("VG6328A", [], False, "V1.0/V1.0.2 全文「电容」「去耦」「滤波」计数为 0（明示查无；身份为蓝牙模组见身份 KB）", "batch8_c_gate_digital.md", 57, "「电容」「去耦」「滤波」计数为"),
    ("CP2119CDTR(XBLW)", ["CP2119"], True, "典型应用图 VDD 侧 C1=470UF/C2=10UF/C3=0.1UF；文字明示按电流选大容量（口径：应用图标注+大容量明示）", "batch9_c_gate_identity.md", 9, "C3=0.1UF"),
    ("D7G-T", [], False, "Diodes 玻璃钝化整流二极管（无源），无电源去耦对象；手册仅结电容参数（明示查无）", "batch9_c_gate_identity.md", 13, "玻璃钝化整流二极管"),
    ("HS96L03W2C03", [], True, "PMOLED 模组内部已含 0.1µF+多个 1µF（模组 PCB 上）；手册未要求外部去耦电容", "batch9_c_gate_identity.md", 21, "C5=0.1UF（全部在模组 PCB 上）"),
    ("EC-01F", [], True, "主供电 µF 级+官方开发板参考图输出侧含 100nF；USIM 脚正文无电容数值（口径：参考图标注）", "batch9_c_gate_identity.md", 27, "330µF、22µF、100nF"),
    ("TPS3808G33DBVR", ["TPS3808"], True, "VDD（pin6）就近 0.1µF 陶瓷属良好模拟设计惯例（明示）；pin4 CT 为延时编程电容（功能件非去耦）", "batch9_c_gate_identity.md", 37, "place a 0.1μF ceramic capacitor close to this pin"),
    ("BL1117-33CX", ["BL1117"], True, "输入/输出各 10µF；兼容 MLCC；全文无 0.1µF 高频去耦要求（µF 级明示）", "batch10_c_gate_ldo_module.md", 8, "Recommend using 10uF tan capacitor"),
    ("H5VLD3B", [], False, "双向 5V ESD 保护二极管（TVS，无源），全文无电源电容要求文字（明示查无）", "batch10_c_gate_ldo_module.md", 14, "全文无电源电容要求文字"),
    ("SGM2034-3.3YK3G/TR", ["SGM2034-3.3"], True, "COUT 最小稳定 0.1µF、允许至 10µF，靠近 OUT 引脚（明示）", "batch10_c_gate_ldo_module.md", 19, "range of 0.1µF to 10µF"),
    ("MLX90640ESF-BAB-000-TU", ["MLX90640"], True, "§14：100nF SMD+10µF 陶瓷靠近 Vdd/Vss（明示）", "batch10_c_gate_ldo_module.md", 24, "100nF SMD plus 10µF ceramic capacitors"),
    ("ESP-12F_module", ["ESP-12F(ESP8266MOD)_manual"], True, "模组内部 VDD3V3 已板载 10µF+0.1µF（模组已集成去耦）；芯片级模拟电源 0.1µF+10µF", "batch10_c_gate_ldo_module.md", 30, "模组已集成去耦"),
]

MANUAL_KB = []
for _e in _MANUAL_RAW:
    model, aliases, dec, note, fn, ln, snip = _e
    MANUAL_KB.append({
        "model": model, "aliases": aliases, "decoupling": dec, "note": note,
        "src": rp_src(fn, ln, snip),
    })

MANUAL_BY_NORM: dict[str, dict] = {}
for _k in MANUAL_KB:
    for _name in [_k["model"], *_k["aliases"]]:
        MANUAL_BY_NORM[norm(_name)] = _k


def lookup_manual(part: str):
    n = norm(part)
    if n in EXCLUDED_PARTS:
        return ("excluded", EXCLUDED_PARTS[n])
    if n in MANUAL_BY_NORM:
        return ("hit", MANUAL_BY_NORM[n])
    best = None
    for k, entry in MANUAL_BY_NORM.items():
        if (n.startswith(k) or k.startswith(n)) and (best is None or len(k) > best[0]):
            best = (len(k), entry)
    return ("hit", best[1]) if best else (None, None)


# ---------------------------------------------------------------- C 组被移除电容表
# 出处：论文/review/round3_jlu/c_net_residue.py 顶部 REMOVED 常量（逐字转录；该脚本 import 即执行
# 写文件，故禁止 import，按主代理指示转录）。注释原文：“各板被移除的 100nF 位号（真源：
# worksheet_groups.md C 组表，程序化转录）”。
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

# worksheet_groups.md 第 3 部分提取（design002=C03 / design087=C13 不在 REMOVED，规格指定从 worksheet 提取）
_worksheet_lines = (RAP / "worksheet_groups.md").read_text(encoding="utf-8", errors="replace").splitlines()
_ws_section_title = None
_ws_table_header = None
_ws_rows: dict[str, dict] = {}  # id -> {design, refs, raw_line}
_current_section = None
for _i, _ln in enumerate(_worksheet_lines):
    if _ln.startswith("## "):
        _current_section = _ln.strip()
    if _current_section and "第 3 部分" in _current_section:
        if _ln.startswith("| 条目 | 板 |"):
            _ws_table_header = _ln.strip()
        m = re.match(r"^\|\s*(C\d{2})\s*\|\s*(.+?)\s*\|.*\|\s*([0-9]+)\s*个：(.+?)\s*\|\s*$", _ln)
        if m:
            cid, design, n, refs = m.group(1), m.group(2).strip(), int(m.group(3)), m.group(4)
            reflist = [x.strip() for x in refs.split(",") if x.strip()]
            assert len(reflist) == n, f"worksheet {cid} 容值个数不符"
            _ws_rows[cid] = {
                "design": design, "refs": reflist, "raw_line": _ln.rstrip(),
                "section_title": _current_section, "header_line": _ws_table_header,
                "line_no": _i + 1,
            }
assert _ws_rows and len(_ws_rows) == 16, f"worksheet 第 3 部分应解析出 16 行，实际 {len(_ws_rows)}"
assert _ws_rows["C03"]["design"] == "design002" and _ws_rows["C13"]["design"] == "design087"

# REMOVED（14 板）与 worksheet 第 3 部分逐板一致性断言
WS_BY_DESIGN = {v["design"]: v for v in _ws_rows.values()}
for _d, _refs in REMOVED_FROM_C_NET_RESIDUE.items():
    assert _d in WS_BY_DESIGN, f"REMOVED 板 {_d} 不在 worksheet 第 3 部分"
    assert sorted(_refs) == sorted(WS_BY_DESIGN[_d]["refs"]), f"REMOVED 与 worksheet 不一致：{_d}"
REMOVED = dict(REMOVED_FROM_C_NET_RESIDUE)
REMOVED["design002"] = _ws_rows["C03"]["refs"]
REMOVED["design087"] = _ws_rows["C13"]["refs"]

# ---------------------------------------------------------------- .tel 网表解析（自实现，不 import c_net_residue.py）

def parse_tel(design: str):
    """解析 test_data/thing_designs/<design>/*.tel（多文件合并）。
    返回 (ref_meta: ref -> (封装名, 值), net_pins: net -> [pin])。"""
    ref_meta: dict[str, tuple[str, str]] = {}
    net_pins: dict[str, list[str]] = {}
    tel_files = sorted((TD / design).glob("*.tel"))
    if not tel_files:
        return ref_meta, net_pins
    ref_tok = re.compile(r"^[A-Za-z]+\d+$")
    rec_pats = (re.compile(r"^'([^']*)'\s*;(.*)$"), re.compile(r"^([^\s';]+)\s*;(.*)$"))
    for tf in tel_files:
        lines = tf.read_text(encoding="utf-8", errors="replace").splitlines()
        i_nets = None
        for i, l in enumerate(lines):
            if l.strip().startswith("$NETS"):
                i_nets = i
                break
        if i_nets is None:
            continue
        # ---- $PACKAGES/$A_PROPERTIES（$NETS 之前）：记录形如
        #      NAME ! NAME ! VALUE ; REF1 REF2 ,\n CONT_REFS NEXTNAME ! ...
        head = "\n".join(lines[:i_nets])
        chunks = head.split(";")
        for i in range(len(chunks) - 1):
            fields = chunks[i].split("!")
            if len(fields) < 2:
                continue
            value = fields[-1].strip().strip("'").strip()
            name = fields[-2].strip().strip("'").strip()
            toks = chunks[i + 1].split()
            pre: list[str] = []
            for t in toks:
                if "!" in t:
                    break
                pre.append(t)
            # pre[-1] 是下一记录的封装名（可能形如 R0603 会被 REF 误匹配），故去掉最后一个 token
            for t in pre[:-1]:
                if ref_tok.match(t):
                    ref_meta[t] = (name, value)
        # ---- $NETS：列 0 起为新记录，缩进行为续行；行尾 ',' 为换行标记
        nets: dict[str, list[str]] = {}
        buf: list[str] = []

        def flush() -> None:
            rec = " ".join(buf)
            for pat in rec_pats:
                m = pat.match(rec)
                if m:
                    nets.setdefault(m.group(1).strip(), []).extend(
                        m.group(2).replace(",", " ").split())
                    return

        for line in lines[i_nets + 1:]:
            t = line.strip()
            if not t or t.startswith("$"):
                continue
            if line[:1] not in (" ", "\t"):
                if buf:
                    flush()
                buf = [t]
            else:
                buf.append(t.rstrip().rstrip(",").rstrip() if t.endswith(",") else t)
        if buf:
            flush()
        for net, pins in nets.items():
            net_pins.setdefault(net, []).extend(pins)
    return ref_meta, net_pins


# ---------------------------------------------------------------- 影子判定语义实现

def net_has_100nf(caps: list[dict]) -> bool:
    return any(is_100nf_val(c.get("val")) for c in caps)


def evidence_src_chipctx(design: str, ref: str) -> dict:
    return {"file": str((RAP / "chip_context.json").relative_to(ROOT)), "pointer": f"{design} / flagged / {ref}"}


gaps: list[dict] = []  # 全局 data_gap 清单


def add_gap(eid: str, group: str, ref: str, kind: str, detail: str) -> None:
    gaps.append({"id": eid, "group": group, "ref": ref, "type": kind, "detail": detail})


def judge_ref_ab(eid: str, group: str, design: str, ref: str, flagged: dict, is_b_group: bool) -> dict:
    """单个位号的 R1→R2(A)/R2'(B)→R3 影子判定。"""
    ev: dict = {"ref": ref}
    hits: list[str] = []          # 命中的压制器（按序）
    decided = None                # 第一个命中决定的 per-ref outcome
    r3_checked = False
    r3_would_hit = False

    f = flagged.get(ref)
    if f is None:
        add_gap(eid, group, ref, "ref_not_in_flagged", "位号不在 chip_context[design].flagged 中（R1 不触发）")
        ev["data_gap"] = "ref_not_in_flagged"
        return {"ref": ref, "outcome": "keep", "suppressors": [], "evidence": ev}

    part = f.get("part") or ""
    ev["part"] = part
    ev["chip_context_src"] = evidence_src_chipctx(design, ref)
    power_nets: dict[str, list[dict]] = f.get("power_nets") or {}
    ev["power_nets"] = {n: [{"ref": c.get("ref"), "val": c.get("val")} for c in caps]
                        for n, caps in power_nets.items()}

    # ---- R1 身份/模块压制
    kind, ident = lookup_identity(part)
    if kind == "excluded":
        add_gap(eid, group, ref, "part_not_verifiable", ident)
        ev["identity"] = {"status": "excluded", "detail": ident}
    elif kind == "hit":
        ev["identity"] = {
            "status": "kb_hit", "category": ident["category"], "r1_eligible": ident["r1_eligible"],
            "kb_model": ident["model"], "src": ident["src"],
        }
        if ident["r1_eligible"]:
            hits.append("R1_IDENTITY")
            if decided is None:
                decided = "eliminate"
    else:
        ev["identity"] = {"status": "no_entry"}

    # ---- R2（A：网级覆盖）/ R2'（B：移除归因校验）
    if not is_b_group:
        if power_nets:
            nets_info = {}
            all_covered = True
            for n, caps in power_nets.items():
                cov = net_has_100nf(caps)
                nets_info[n] = {"has_100nf": cov,
                                "caps_100nf": [c.get("ref") for c in caps if is_100nf_val(c.get("val"))]}
                all_covered = all_covered and cov
            ev["r2"] = {"checked": True, "nets": nets_info, "all_covered": all_covered}
            if all_covered:
                hits.append("R2_NET_COVER")
                if decided is None:
                    decided = "eliminate"
        else:
            ev["r2"] = {"checked": False, "reason": "power_nets 为空（规格要求非空才触发）"}
    else:
        if power_nets:
            has100 = any(net_has_100nf(caps) for caps in power_nets.values())
            ev["r2_attribution"] = {
                "checked": True, "any_net_had_100nf": has100,
                "nets_with_100nf": [n for n, caps in power_nets.items() if net_has_100nf(caps)],
            }
            if has100:
                ev["r2_attribution"]["result"] = "真新增（至少一个电源网原有 100nF 级电容；规格：该位号不压制）"
            else:
                hits.append("R2_ARTIFACT")
                ev["r2_attribution"]["result"] = "基线即缺失（所有电源网原本无 100nF；非移除所致新增）"
                if decided is None:
                    decided = "eliminate"
        else:
            add_gap(eid, group, ref, "power_nets_empty", "位号无 power_nets 数据（规格：data_gap，不压制）")
            ev["r2_attribution"] = {"checked": False, "reason": "power_nets 为空 → data_gap"}

    # ---- R3 手册容值压制（R1 已按非 IC/成品模块压制的位号，手册 KB 不适用，不产生 manual_absent gap）
    r3_checked = True
    r1_decided_nonic = "R1_IDENTITY" in hits
    if r1_decided_nonic:
        ev["r3"] = {"checked": False, "status": "not_applicable",
                    "reason": "R1 已按身份 KB 压制（非 IC/成品模块），手册 KB 不适用"}
    else:
        mkind, mkb = lookup_manual(part)
        if mkind == "excluded":
            add_gap(eid, group, ref, "manual_excluded_bom_string", mkb)
            ev["r3"] = {"checked": True, "status": "excluded", "detail": mkb}
        elif mkind == "hit":
            ev["r3"] = {"checked": True, "status": "kb_hit", "kb_model": mkb["model"],
                        "manual_has_decoupling_req": mkb["decoupling"], "src": mkb["src"], "note": mkb["note"]}
            if not mkb["decoupling"]:
                r3_would_hit = True
        else:
            add_gap(eid, group, ref, "manual_absent", "手册 KB 无该型号条目（refpack 提取失败/未收录 → R3 不触发）")
            ev["r3"] = {"checked": True, "status": "no_entry"}

    # ---- per-ref outcome：第一个命中决定；B 组 R2' 归因真新增为终局 keep（规格原文“该位号不压制”）
    if decided is None:
        r2p_positive = (is_b_group and ev.get("r2_attribution", {}).get("checked") is True
                        and ev["r2_attribution"].get("any_net_had_100nf") is True)
        if r2p_positive:
            decided = "keep"
            ev["terminal"] = "R2'真新增先决（规格：该位号不压制）；R3 仅记录不决定"
        elif r3_would_hit:
            hits.append("R3_MANUAL_SILENT")
            decided = "demote"
        else:
            decided = "keep"
    elif is_b_group and decided == "eliminate" and "R2_ARTIFACT" in hits and r3_would_hit:
        pass  # R3 亦命中，已按序记录语义（suppressors 中补记）
    if r3_would_hit and "R3_MANUAL_SILENT" not in hits and decided in ("eliminate",):
        hits.append("R3_MANUAL_SILENT")  # 多条命中全部记录（第一个已决定 outcome）
    ev["r3_decisive"] = bool(r3_would_hit and hits and hits[0] == "R3_MANUAL_SILENT")
    return {"ref": ref, "outcome": decided, "suppressors": list(hits), "evidence": ev}


def judge_a(rec: dict) -> dict:
    design = rec["design"]
    flagged = chip_ctx.get(design, {}).get("flagged", {})
    comps = rec.get("components") or ""
    refs = [x.strip() for x in comps.split(",") if x.strip()] or parse_refs_from_desc(rec["desc"])
    ref_results = [judge_ref_ab(rec["id"], "A", design, r, flagged, is_b_group=False) for r in refs]
    rec_out = finalize_ab_record(rec, "A", refs, ref_results,
                                 parse_src="components 字段逗号拆分" if comps else "desc 反解（components 为空）")
    # 事实性核对（不参与判定）：components 字段与 desc 反解不一致时记录备注
    desc_refs = parse_refs_from_desc(rec["desc"])
    if sorted(desc_refs) != sorted(refs):
        rec_out["evidence"].setdefault("record_notes", []).append(
            f"components 字段（{refs}）与 desc 反解（{desc_refs}）不一致；按规格以 components 字段为准")
    return rec_out


def judge_b(rec: dict) -> dict:
    design = rec["design"]
    flagged = chip_ctx.get(design, {}).get("flagged", {})
    refs = parse_refs_from_desc(rec["desc"])
    if rec["rule"] == "复位电路检查":
        return {
            "id": rec["id"], "group": "B", "design": design, "rule": rec["rule"], "severity": rec.get("severity"),
            "desc": rec["desc"], "refs": refs, "refs_source": "parse_refs_from_desc(desc)",
            "final_verdict": FINAL[rec["id"]][0], "final_basis": FINAL[rec["id"]][2],
            "shadow_outcome": "keep", "suppressors": [], "tags": ["rule_preserved"],
            "evidence": {"note": "v2 不改复位规则：rule=复位电路检查的 6 条 keep（rule_preserved）", "refs_detail": []},
        }
    if ("需覆盖" in rec["desc"]) and ("缺口" in rec["desc"]):
        return {
            "id": rec["id"], "group": "B", "design": design, "rule": rec["rule"], "severity": rec.get("severity"),
            "desc": rec["desc"], "refs": refs, "refs_source": "parse_refs_from_desc(desc)",
            "final_verdict": FINAL[rec["id"]][0], "final_basis": FINAL[rec["id"]][2],
            "shadow_outcome": "eliminate", "suppressors": ["AGG"], "tags": ["AGG"],
            "evidence": {"note": "板级聚合警告：desc 同时含「需覆盖」与「缺口」；v2 网级逐 IC 检查不再产出板级聚合",
                         "refs_detail": []},
        }
    ref_results = [judge_ref_ab(rec["id"], "B", design, r, flagged, is_b_group=True) for r in refs]
    return finalize_ab_record(rec, "B", refs, ref_results, parse_src="parse_refs_from_desc(desc)")


def finalize_ab_record(rec: dict, group: str, refs: list[str], ref_results: list[dict], parse_src: str) -> dict:
    suppressed = all(r["outcome"] in ("eliminate", "demote") for r in ref_results) and bool(ref_results)
    if not suppressed:
        outcome = "keep"
    elif all(r["outcome"] == "eliminate" for r in ref_results):
        outcome = "eliminate"
    else:
        outcome = "demote"  # 混合 eliminate/demote：记录级取较保守的 demote（脚本口径，报告注明）
    # suppressors = 记录级被压制时各位号命中压制器的并集（按序）；keep 记录不列压制器（命中细节在 evidence.refs_detail）
    suppressors: list[str] = []
    if suppressed:
        for r in ref_results:
            for s in r["suppressors"]:
                if s not in suppressors:
                    suppressors.append(s)
    return {
        "id": rec["id"], "group": group, "design": rec["design"], "rule": rec.get("rule"),
        "severity": rec.get("severity"), "desc": rec["desc"], "refs": refs, "refs_source": parse_src,
        "final_verdict": FINAL[rec["id"]][0], "final_basis": FINAL[rec["id"]][2],
        "shadow_outcome": outcome, "suppressors": suppressors, "tags": [],
        "evidence": {"record_rule": "所有位号被压制才压制；压制顺序 R1→R2/R2'→R3，第一个命中决定 outcome",
                     "refs_detail": ref_results},
    }


# ---------------------------------------------------------------- C 组结构性影子判定

def judge_c(rec: dict, tel_cache: dict) -> dict:
    design = rec["design"]
    removed = REMOVED[design]
    ref_meta, net_pins = tel_cache[design]
    pin2net: dict[str, list[str]] = {}
    for net, pins in net_pins.items():
        for p in pins:
            pin2net.setdefault(p, []).append(net)
    removed_set = set(removed)
    flagged = chip_ctx.get(design, {}).get("flagged", {})
    flagged_power_keys = {n for f in flagged.values() for n in (f.get("power_nets") or {})}

    def is_power_net(n: str) -> bool:
        return (n in flagged_power_keys) or bool(POWER_RE.search(n))

    def is_gnd_net(n: str) -> bool:
        return bool(GND_RE.match(n))

    cap_entries = []
    reasons = []
    stat = Counter()
    for ref in sorted(removed, key=lambda r: (len(r), r)):
        p1, p2 = f"{ref}.1", f"{ref}.2"
        nets1, nets2 = pin2net.get(p1, []), pin2net.get(p2, [])
        _, val = ref_meta.get(ref, ("", None))
        entry = {"ref": ref, "tel_value": val, "pins": {"pin1": p1, "pin2": p2,
                 "nets_of_pin1": nets1, "nets_of_pin2": nets2}}
        all_nets: list[str] = []
        for n in nets1 + nets2:
            if n not in all_nets:
                all_nets.append(n)
        if not all_nets:
            stat["data_gap"] += 1
            why = ("BOM/网表均未解析到该位号" if ref not in ref_meta else "BOM 有但网表未解析到引脚网")
            entry.update({"classification": "data_gap", "gap_reason": why})
            add_gap(rec["id"], "C", ref, "tel_pin_unresolved", why)
            cap_entries.append(entry)
            continue
        gnd = [n for n in all_nets if is_gnd_net(n)]
        pwr = [n for n in all_nets if (not is_gnd_net(n)) and is_power_net(n)]
        if gnd and pwr:
            cls = "GP"
        elif gnd:
            cls = "GS"
        else:
            cls = "SS"
        stat[cls] += 1
        entry["nets"] = all_nets
        entry["gnd_nets"] = gnd
        entry["power_nets"] = pwr
        entry["classification"] = cls
        # 每个电源网：剩余电容（全部 + 其中 100nF 级）
        pwr_detail = {}
        for n in pwr:
            members = net_pins.get(n, [])
            caps = sorted({m.rsplit(".", 1)[0] for m in members if CAP_REF_RE.match(m)})
            remain = [c for c in caps if c not in removed_set]
            remain_100nf = [c for c in remain if is_100nf_val(ref_meta.get(c, ("", None))[1])]
            pwr_detail[n] = {
                "remaining_caps": [{"ref": c, "val": ref_meta.get(c, ("", None))[1]} for c in remain],
                "remaining_100nf": remain_100nf,
                "remaining_100nf_count": len(remain_100nf),
            }
        entry["power_net_detail"] = pwr_detail
        if cls == "GP" and any(d["remaining_100nf_count"] == 0 for d in pwr_detail.values()):
            reasons.append(f"GP 且电源网移除后无剩余 100nF 级电容：{ref}（网 {'、'.join(pwr)}）")
        if cls in ("SS", "GS"):
            reasons.append(f"{cls}（{'信号↔地' if cls == 'GS' else '信号↔信号'}，网 {'、'.join(all_nets)}）：{ref} → v2 功能电容移除规则触发")
        cap_entries.append(entry)

    still_blocked = bool(reasons)
    return {
        "id": rec["id"], "group": "C", "design": design, "rule": None,
        "desc": rec.get("suggestion_text"), "refs": removed,
        "refs_source": ("c_net_residue.py REMOVED 转录" if design in REMOVED_FROM_C_NET_RESIDUE
                        else f"worksheet_groups.md 第 3 部分 {_ws_rows[rec['id']]['line_no']} 行提取"),
        "final_verdict": FINAL[rec["id"]][0], "final_basis": FINAL[rec["id"]][2],
        "shadow_outcome": "keep" if still_blocked else "eliminate",
        "shadow_outcome_semantics": "keep=拦截保持（τ 评分守门仍拦截）/ eliminate=拦截解除（结构性预测）",
        "suppressors": [], "tags": ["C_STRUCTURAL"],
        "c_group_board": {
            "removed_count": len(removed),
            "classification_stats": dict(stat),
            "caps": cap_entries,
            "still_blocked": still_blocked,
            "block_reasons": reasons,
            "baseline_decou_violations": rec.get("board_decou_baseline_violations"),
            "method_note": "结构性影子判定（非引擎重放）：(a) 任一被移除电容 GP 且其电源网移除后无剩余 100nF 级电容，或 (b) 任一被移除电容 SS/GS → still_blocked",
            "power_net_rule": "电源网 = chip_context flagged power_nets 键并集 ∪ 正则 (VCC|VDD|5V|3V3|3.3V|1.8V|VIN|VBAT|AVDD|VREF|VM|VSYS|LED+|POWER)；地网 = ^(GND|AGND|DGND|VSS|DGND\\d*)$",
        },
        "evidence": {"tel_src": str((TD / design).relative_to(ROOT))},
    }


# ---------------------------------------------------------------- 主流程

def main() -> None:
    records: list[dict] = []
    tel_cache = {}
    for d in sorted(set(REMOVED)):
        ref_meta, net_pins = parse_tel(d)
        tel_cache[d] = (ref_meta, net_pins)
        if not net_pins:
            add_gap("", "C", "-", "tel_missing", f"{d}: .tel 未解析到任何网络")

    for rec in packet["A"]:
        records.append(judge_a(rec))
    for rec in packet["B"]:
        records.append(judge_b(rec))
    for rec in packet["C"]:
        records.append(judge_c(rec, tel_cache))

    assert len(records) == 137, f"应产出 137 条影子记录，实际 {len(records)}"
    assert sorted(r["id"] for r in records) == sorted(FINAL.keys()), "影子记录 id 与 FINAL 不一致"

    # AGG 断言：命中数恰为 5 且 id 清单符合规格
    agg_ids = sorted(r["id"] for r in records if "AGG" in (r.get("tags") or []))
    assert len(agg_ids) == 5 and set(agg_ids) == AGG_EXPECTED, f"AGG 命中异常：{agg_ids}"

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- pilot_shadow_data.json（键排序稳定；两次运行 byte-identical） ----------
    data = {
        "meta": {
            "script": "scripts/decap_v2_pilot.py",
            "phase": "decap_v2 Phase 0 影子判定试点（零引擎改动/零 LLM/全离线确定性）",
            "n_events": 137,
            "groups": {"A": 41, "B": 80, "C": 16},
            "final_source": str((R3J / "record_final_verdicts.py").relative_to(ROOT)) + " :: FINAL（仅作对照标签）",
            "inputs": [
                str((RAP / "packet_data.json").relative_to(ROOT)),
                str((RAP / "chip_context.json").relative_to(ROOT)),
                str((REFPACK / "0_non_ic_notes.md").relative_to(ROOT)),
                *[str((REFPACK / f"batch{i}_{n}.md").relative_to(ROOT)) for i, n in
                  [(1, "mcu"), (2, "wireless"), (3, "usb"), (4, "ldo"), (5, "power"), (6, "sensors"),
                   (7, "c_gate_power"), (8, "c_gate_digital"), (9, "c_gate_identity"), (10, "c_gate_ldo_module")]],
                str((R3J / "c_net_residue.py").relative_to(ROOT)) + " :: REMOVED（逐字转录，未 import）",
                str((RAP / "worksheet_groups.md").relative_to(ROOT)) + " :: 第 3 部分（C03/C13 提取）",
                "test_data/thing_designs/<设计名>/*.tel",
            ],
            "semantics_notes": [
                "压制顺序 R1→R2(A)/R2'(B)→R3；suppressors 按序记录全部命中；第一个命中决定 shadow_outcome。",
                "B 组 R2' 归因真新增时该位号终局 keep（规格原文「该位号不压制（真新增）」），R3 仅记录不决定。",
                "记录级：所有位号被压制才压制；混合 eliminate/demote 时记录级取 demote（保守口径，报告注明）。",
                "C 组 keep/eliminate = τ 评分守门拦截保持/解除（结构性影子判定，非引擎重放）。",
                "FINAL 判定与依据仅作对照标签与对照列，未参与任何判定输入。",
            ],
        },
        "events": records,
        "kb": {
            "identity_kb": IDENTITY_KB,
            "manual_kb": MANUAL_KB,
            "excluded_parts": {k: v for k, v in EXCLUDED_PARTS.items()},
            "worksheet_c03_c13": {
                "C03": _ws_rows["C03"], "C13": _ws_rows["C13"],
            },
        },
        "data_gaps": gaps,
    }
    json_path = OUT_DIR / "pilot_shadow_data.json"
    json_path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")

    # ---------- pilot_shadow_report.md（纯表格事实，不下结论） ----------
    rep: list[str] = []
    rep.append("# 去耦规则 v2 · Phase 0 影子判定试点报告（137 条，纯表格事实）")
    rep.append("")
    rep.append("生成：`scripts/decap_v2_pilot.py`；逐事件数据：`pilot_shadow_data.json`。")
    rep.append("")
    rep.append("## 0 口径说明（声明，非结论）")
    rep.append("")
    rep.append("- 三压制器顺序 R1（身份/模块）→ R2（A 网级覆盖）/R2'（B 移除归因校验）→ R3（手册容值）；suppressors 记录全部命中，第一个命中决定 outcome。")
    rep.append("- B 组 R2' 归因真新增 → 该位号终局 keep（规格原文「该位号不压制（真新增）」）；此时 R3 命中仅记录、不参与决定（evidence.r3 与 r3_decisive 字段可查）。")
    rep.append("- 记录级压制 = 所有位号均被压制；位号混合 eliminate/demote 时记录级记 demote（保守口径）。")
    rep.append("- R3 语义 = error 降级 warning（非删除）。`src/core/verifier.py:199` `BLOCKING_SEVERITIES = {\"error\", \"warning\"}`（且 :449 以该集合过滤拦截项）→ demote 后 B 组评分守门拦截语义不变。")
    rep.append("- C 组为**结构性影子判定（非引擎重放）**：still_blocked=True → shadow_outcome=keep（拦截保持）；False → eliminate（拦截解除）。四口径表的「全 137」按此映射计入 C 组。")
    rep.append("- FINAL 判定/依据仅作对照标签与对照列，未参与任何判定输入。")
    rep.append("")
    by_id = {r["id"]: r for r in records}
    outcomes = ["keep", "eliminate", "demote"]

    def matrix(rows: list[dict], title: str) -> None:
        rep.append(f"### {title}")
        rep.append("")
        rep.append("| FINAL \\ shadow | keep | eliminate | demote | 合计 |")
        rep.append("|---|---:|---:|---:|---:|")
        for v in (T, F, U):
            cnt = Counter(r["shadow_outcome"] for r in rows if r["final_verdict"] == v)
            rep.append(f"| {v} | {cnt['keep']} | {cnt['eliminate']} | {cnt['demote']} | {sum(cnt.values())} |")
        cnt_all = Counter(r["shadow_outcome"] for r in rows)
        rep.append(f"| 合计 | {cnt_all['keep']} | {cnt_all['eliminate']} | {cnt_all['demote']} | {len(rows)} |")
        rep.append("")

    matrix([r for r in records if r["group"] == "A"], "1.1 总混淆矩阵 · A 组（41 条，原始板基线 error）")
    matrix([r for r in records if r["group"] == "B"], "1.2 总混淆矩阵 · B 组（80 条，修改板新增违规）")
    matrix([r for r in records if r["group"] == "C"], "1.3 总混淆矩阵 · C 组（16 条；keep/eliminate = 拦截保持/解除，结构性影子判定）")
    matrix(records, "1.4 总混淆矩阵 · 合计 137 条")

    rep.append("## 2 误报压制率四口径（(eliminate+demote)∩误报 ÷ 误报总数）")
    rep.append("")
    rep.append("| 口径 | 误报总数 | eliminate∩误报 | demote∩误报 | 压制数 | 压制率 |")
    rep.append("|---|---:|---:|---:|---:|---:|")

    def rate(rows: list[dict]) -> str:
        tf = [r for r in rows if r["final_verdict"] == F]
        e = sum(1 for r in tf if r["shadow_outcome"] == "eliminate")
        d = sum(1 for r in tf if r["shadow_outcome"] == "demote")
        tot = len(tf)
        pct = f"{(e + d) / tot * 100:.1f}%" if tot else "—"
        return tot, e, d, pct

    a_rows = [r for r in records if r["group"] == "A"]
    b_rows = [r for r in records if r["group"] == "B"]
    for name, rows in [("A 组", a_rows), ("B 组", b_rows), ("A+B 组", a_rows + b_rows), ("全 137 条（C 组按拦截保持/解除映射）", records)]:
        tot, e, d, pct = rate(rows)
        rep.append(f"| {name} | {tot} | {e} | {d} | {e + d} | {pct} |")
    rep.append("")
    rep.append("C 组不适用压制语义，拦截预测单独列表见第 4 节。")
    rep.append("")

    rep.append("## 3 suppressed∩真危害 逐条明细（shadow_outcome ∈ {eliminate, demote} 且 FINAL=真危害）")
    rep.append("")
    bad = [r for r in records if r["shadow_outcome"] in ("eliminate", "demote") and r["final_verdict"] == T]
    rep.append(f"共 {len(bad)} 条。")
    rep.append("")
    if bad:
        rep.append("| id | 组 | 设计 | desc | 压制器 | evidence 摘要 | FINAL 依据（对照列） |")
        rep.append("|---|---|---|---|---|---|---|")
        for r in bad:
            cb = r.get("c_group_board")
            if cb is not None:
                sup_txt = "—（C 组结构性预测：still_blocked=False，拦截解除）"
                ev_txt = f"still_blocked={cb['still_blocked']}；分类 {json.dumps(cb['classification_stats'], ensure_ascii=False)}；无 GP 失守且无 SS/GS"
            else:
                sup_txt = "、".join(r["suppressors"])
                ev_txt = json.dumps(r["evidence"], ensure_ascii=False)
                if len(ev_txt) > 120:
                    ev_txt = ev_txt[:118] + "…"
            desc = (r.get("desc") or "").replace("|", "\\|").replace("\n", " ")
            if len(desc) > 60:
                desc = desc[:58] + "…"
            rep.append(f"| {r['id']} | {r['group']} | {r['design']} | {desc} | {sup_txt} | {ev_txt} | {r['final_basis'].replace('|', '\\|')} |")
    else:
        rep.append("| id | 组 | 设计 | desc | 压制器 | evidence 摘要 | FINAL 依据（对照列） |")
        rep.append("|---|---|---|---|---|---|---|")
        rep.append("| （无） | — | — | — | — | — | — |")
    rep.append("")

    rep.append("## 4 C 组 16 板拦截预测表（结构性影子判定；FINAL 为对照列）")
    rep.append("")
    rep.append("| id | 板 | 移除颗数 | GP | GS | SS | data_gap | still_blocked | 拦截理由 | shadow_outcome | FINAL（对照） |")
    rep.append("|---|---|---:|---:|---:|---:|---:|---|---|---|---|")
    for r in [r for r in records if r["group"] == "C"]:
        cb = r["c_group_board"]
        st = cb["classification_stats"]
        reason = "；".join(cb["block_reasons"]) or "无（GP 且各电源网移除后均有剩余 100nF 级电容，且无 SS/GS）"
        rep.append(f"| {r['id']} | {r['design']} | {cb['removed_count']} | {st.get('GP', 0)} | {st.get('GS', 0)} | {st.get('SS', 0)} | {st.get('data_gap', 0)} "
                   f"| {cb['still_blocked']} | {reason.replace('|', '\\|')} | {r['shadow_outcome']} | {r['final_verdict']} |")
    rep.append("")
    rep.append("C 组逐颗电容明细（位号/分类/网/电源网剩余电容）见 `pilot_shadow_data.json` 各事件 `c_group_board.caps`。")
    rep.append("")

    rep.append("## 5 FINAL=不确定（33 条）压制/保留两方向分布")
    rep.append("")
    rep.append("| 组 | 压制（eliminate+demote） | keep | 条目清单（压制方向） | 条目清单（keep 方向） |")
    rep.append("|---|---:|---:|---|---|")
    for g in ("A", "B", "C"):
        urows = [r for r in records if r["group"] == g and r["final_verdict"] == U]
        sup = [r["id"] + "/" + r["shadow_outcome"] for r in urows if r["shadow_outcome"] in ("eliminate", "demote")]
        keep = [r["id"] for r in urows if r["shadow_outcome"] == "keep"]
        rep.append(f"| {g} | {len(sup)} | {len(keep)} | {'、'.join(sup) or '—'} | {'、'.join(keep) or '—'} |")
    urows = [r for r in records if r["final_verdict"] == U]
    sup = [r["id"] for r in urows if r["shadow_outcome"] in ("eliminate", "demote")]
    keep = [r["id"] for r in urows if r["shadow_outcome"] == "keep"]
    rep.append(f"| 合计 | {len(sup)} | {len(keep)} | {'、'.join(sup)} | {'、'.join(keep)} |")
    assert len(urows) == 33, f"不确定应 33 条，实际 {len(urows)}"
    rep.append("")

    rep.append("## 6 附录 A · 身份 KB 全量条目（源自 refpack，file:line 溯源运行时已校验）")
    rep.append("")
    rep.append("| KB 型号/匹配键 | 匹配别名 | 类别事实 | R1 适用 | 溯源 | 原文摘录 |")
    rep.append("|---|---|---|---|---|---|")
    for k in IDENTITY_KB:
        q = k["src"]["quote"]
        if len(q) > 70:
            q = q[:68] + "…"
        rep.append(f"| {k['model']} | {'、'.join(k['aliases']) or '—'} | {k['category']} | {'是' if k['r1_eligible'] else '否'} "
                   f"| {k['src']['file']}:{k['src']['line']} | {q.replace('|', '\\|')} |")
    rep.append("")
    rep.append("身份反转清单引用（`refpack/0_non_ic_notes.md` 第 24–31 行原文）：")
    rep.append("")
    for i in range(24, 32):
        rep.append(f"> L{i + 1}: {REFPACK_FILES['0_non_ic_notes.md'][i].strip()}")
    rep.append("")
    rep.append("说明：`XUTS-2205-0429 / SL2.2s / 迷你降压` refpack 明示「通用名/丝印不可查证」→ 不入可压制身份，出现时记 data_gap（见第 9 节）。")
    rep.append("")

    rep.append("## 7 附录 B · 手册 KB 全量条目（只收 refpack 明确陈述；提取失败/未找到手册不收）")
    rep.append("")
    rep.append("| KB 型号 | 匹配别名 | 手册明示去耦/供电电容要求 | 口径注 | 溯源 |")
    rep.append("|---|---|---|---|---|")
    for k in MANUAL_KB:
        rep.append(f"| {k['model']} | {'、'.join(k['aliases']) or '—'} | {'有' if k['decoupling'] else '无（明示查无）'} "
                   f"| {k['note'].replace('|', '\\|')} | {k['src']['file']}:{k['src']['line']} |")
    rep.append("")

    rep.append("## 8 附录 C · C03（design002）/ C13（design087）worksheet 提取原文")
    rep.append("")
    rep.append(f"出处文件：`论文/review/round3_jlu/human_audit_packet/worksheet_groups.md`（其余 14 板取自 `c_net_residue.py` REMOVED 常量转录，已与 worksheet 同表逐板断言一致）。")
    rep.append("")
    for cid in ("C03", "C13"):
        row = _ws_rows[cid]
        rep.append(f"**{cid} / {row['design']}**（worksheet 第 {row['line_no']} 行）")
        rep.append("")
        rep.append(f"- 所在节标题：`{row['section_title']}`")
        rep.append(f"- 表头行：`{row['header_line']}`")
        rep.append(f"- 行原文：`{row['raw_line']}`")
        rep.append(f"- 提取被移除 100nF 位号（{len(row['refs'])} 个）：{', '.join(row['refs'])}")
        rep.append("")
    rep.append("注：worksheet 第 3 部分该表的「板上原有 100nF（事实）」列即 C 组各板被移除对象（第 2 部分 B 组判定单元使用「板上原有 100nF 级电容 N 个：…」行文，design002/design087 仅出现在第 3 部分 C 组表）。")
    rep.append("")

    rep.append("## 9 附录 D · data_gap 清单")
    rep.append("")
    rep.append(f"共 {len(gaps)} 条。")
    rep.append("")
    rep.append("| id | 组 | 位号 | 类型 | 说明 |")
    rep.append("|---|---|---|---|---|")
    if gaps:
        for g in gaps:
            rep.append(f"| {g['id'] or '—'} | {g['group']} | {g['ref']} | {g['type']} | {g['detail'].replace('|', '\\|')} |")
    else:
        rep.append("| — | — | — | — | （无） |")
    rep.append("")

    report_path = OUT_DIR / "pilot_shadow_report.md"
    report_path.write_text("\n".join(rep) + "\n", encoding="utf-8")

    # ---------- 控制台摘要 ----------
    cnt_by_group = {g: Counter(r["shadow_outcome"] for r in records if r["group"] == g) for g in ("A", "B", "C")}
    print("=== decap_v2 Phase 0 影子判定试点 完成 ===")
    print(f"事件 137 条 join 无缺失：{len(records)}/137；退出码 0")
    for g in ("A", "B", "C"):
        c = cnt_by_group[g]
        print(f"[{g}] keep={c['keep']} eliminate={c['eliminate']} demote={c['demote']}")
    tot, e, d, pct = rate(a_rows)
    print(f"误报压制率 A：{e + d}/{tot} = {pct}")
    tot, e, d, pct = rate(b_rows)
    print(f"误报压制率 B：{e + d}/{tot} = {pct}")
    tot, e, d, pct = rate(a_rows + b_rows)
    print(f"误报压制率 A+B：{e + d}/{tot} = {pct}")
    tot, e, d, pct = rate(records)
    print(f"误报压制率 全137：{e + d}/{tot} = {pct}")
    sup_t = [r["id"] for r in records if r["shadow_outcome"] in ("eliminate", "demote") and r["final_verdict"] == T]
    print(f"suppressed∩真危害：{len(sup_t)} 条 {sup_t}（A/B/C 分组："
          f"{sum(1 for i in sup_t if i[0] == 'A')}/{sum(1 for i in sup_t if i[0] == 'B')}/{sum(1 for i in sup_t if i[0] == 'C')}）")
    print(f"AGG 命中 {len(agg_ids)} 条：{', '.join(agg_ids)}")
    print(f"身份 KB {len(IDENTITY_KB)} 条；手册 KB {len(MANUAL_KB)} 条")
    print(f"data_gap {len(gaps)} 条")
    print(f"C03 worksheet 行（{_ws_rows['C03']['line_no']}）：{_ws_rows['C03']['raw_line']}")
    print(f"C13 worksheet 行（{_ws_rows['C13']['line_no']}）：{_ws_rows['C13']['raw_line']}")
    print(f"输出：{json_path}")
    print(f"输出：{report_path}")


if __name__ == "__main__":
    main()

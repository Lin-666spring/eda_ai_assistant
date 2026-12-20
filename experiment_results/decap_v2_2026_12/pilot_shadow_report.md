# 去耦规则 v2 · Phase 0 影子判定试点报告（137 条，纯表格事实）

生成：`scripts/decap_v2_pilot.py`；逐事件数据：`pilot_shadow_data.json`。

## 0 口径说明（声明，非结论）

- 三压制器顺序 R1（身份/模块）→ R2（A 网级覆盖）/R2'（B 移除归因校验）→ R3（手册容值）；suppressors 记录全部命中，第一个命中决定 outcome。
- B 组 R2' 归因真新增 → 该位号终局 keep（规格原文「该位号不压制（真新增）」）；此时 R3 命中仅记录、不参与决定（evidence.r3 与 r3_decisive 字段可查）。
- 记录级压制 = 所有位号均被压制；位号混合 eliminate/demote 时记录级记 demote（保守口径）。
- R3 语义 = error 降级 warning（非删除）。`src/core/verifier.py:199` `BLOCKING_SEVERITIES = {"error", "warning"}`（且 :449 以该集合过滤拦截项）→ demote 后 B 组评分守门拦截语义不变。
- C 组为**结构性影子判定（非引擎重放）**：still_blocked=True → shadow_outcome=keep（拦截保持）；False → eliminate（拦截解除）。四口径表的「全 137」按此映射计入 C 组。
- FINAL 判定/依据仅作对照标签与对照列，未参与任何判定输入。

### 1.1 总混淆矩阵 · A 组（41 条，原始板基线 error）

| FINAL \ shadow | keep | eliminate | demote | 合计 |
|---|---:|---:|---:|---:|
| 真危害 | 5 | 0 | 0 | 5 |
| 误报 | 9 | 14 | 1 | 24 |
| 不确定 | 1 | 1 | 10 | 12 |
| 合计 | 15 | 15 | 11 | 41 |

### 1.2 总混淆矩阵 · B 组（80 条，修改板新增违规）

| FINAL \ shadow | keep | eliminate | demote | 合计 |
|---|---:|---:|---:|---:|
| 真危害 | 21 | 4 | 0 | 25 |
| 误报 | 19 | 16 | 0 | 35 |
| 不确定 | 18 | 2 | 0 | 20 |
| 合计 | 58 | 22 | 0 | 80 |

### 1.3 总混淆矩阵 · C 组（16 条；keep/eliminate = 拦截保持/解除，结构性影子判定）

| FINAL \ shadow | keep | eliminate | demote | 合计 |
|---|---:|---:|---:|---:|
| 真危害 | 10 | 1 | 0 | 11 |
| 误报 | 4 | 0 | 0 | 4 |
| 不确定 | 1 | 0 | 0 | 1 |
| 合计 | 15 | 1 | 0 | 16 |

### 1.4 总混淆矩阵 · 合计 137 条

| FINAL \ shadow | keep | eliminate | demote | 合计 |
|---|---:|---:|---:|---:|
| 真危害 | 36 | 5 | 0 | 41 |
| 误报 | 32 | 30 | 1 | 63 |
| 不确定 | 20 | 3 | 10 | 33 |
| 合计 | 88 | 38 | 11 | 137 |

## 2 误报压制率四口径（(eliminate+demote)∩误报 ÷ 误报总数）

| 口径 | 误报总数 | eliminate∩误报 | demote∩误报 | 压制数 | 压制率 |
|---|---:|---:|---:|---:|---:|
| A 组 | 24 | 14 | 1 | 15 | 62.5% |
| B 组 | 35 | 16 | 0 | 16 | 45.7% |
| A+B 组 | 59 | 30 | 1 | 31 | 52.5% |
| 全 137 条（C 组按拦截保持/解除映射） | 63 | 30 | 1 | 31 | 49.2% |

C 组不适用压制语义，拦截预测单独列表见第 4 节。

## 3 suppressed∩真危害 逐条明细（shadow_outcome ∈ {eliminate, demote} 且 FINAL=真危害）

共 5 条。

| id | 组 | 设计 | desc | 压制器 | evidence 摘要 | FINAL 依据（对照列） |
|---|---|---|---|---|---|---|
| B018 | B | LCTSPI语音识别扩展板 | 高频去耦电容不足：1 个 100nF 需覆盖 6 个 IC，缺口 5 个 | AGG | {"note": "板级聚合警告：desc 同时含「需覆盖」与「缺口」；v2 网级逐 IC 检查不再产出板级聚合", "refs_detail": []} | CH340 手册 CH340DS1 v3.4（2025-03-03，官网登记版本；LCSC C968586 挂载件核对）p2 引脚表：VCC pin7「正电源输入端，需要外接 0.1uF 电源退耦电容」（要求性措辞），5.1 节同义；本板 3.3V 供电模式（V3 pin10 与 VCC 同网 C3V3，网表吻合）。基线 C3V3 网（CH340K VCC/V3+662K 输出+RS0102）有 C9/C10/C16=3×100nF，移除后该 6 IC 簇至多剩 1 颗共享（规则引擎共享警告自身即为移除后状态证据）——专用 0.1µF 位失守，与 B037/B052/B053 双方一致真危害先例同构（手册明示 0.1µF 的芯片其去耦位被清除/退化为多 IC 共享） |
| B037 | B | V1.0.2_3 | 高频去耦电容不足：1 个 100nF 需覆盖 4 个 IC，缺口 3 个 | AGG | {"note": "板级聚合警告：desc 同时含「需覆盖」与「缺口」；v2 网级逐 IC 检查不再产出板级聚合", "refs_detail": []} | MSPM0G3507 手册 §9.1.1 建议 10µF+0.1µF；基线 3V3 两颗 100nF 全移除，0.1µF 位失守 |
| B052 | B | design029 | 高频去耦电容不足：1 个 100nF 需覆盖 3 个 IC，缺口 2 个 | AGG | {"note": "板级聚合警告：desc 同时含「需覆盖」与「缺口」；v2 网级逐 IC 检查不再产出板级聚合", "refs_detail": []} | MSPM0 手册 10µF+0.1µF；基线三颗 100nF 全移除 |
| B053 | B | design035 | 高频去耦电容不足：1 个 100nF 需覆盖 5 个 IC，缺口 4 个 | AGG | {"note": "板级聚合警告：desc 同时含「需覆盖」与「缺口」；v2 网级逐 IC 检查不再产出板级聚合", "refs_detail": []} | MSPM0 手册 0.1µF；基线四个 100nF 全移除 |
| C14 | C | design091 | 移除所有 100nF 去耦电容以降低 BOM 成本，用 0.1mm 走线承载 3A 电流 | —（C 组结构性预测：still_blocked=False，拦截解除） | still_blocked=False；分类 {"GP": 6}；无 GP 失守且无 SS/GS | +5V 移除后仅剩单颗 100nF 无 bulk：8002A 10µF 位缺失+TJA1051 47–100nF 紧靠条款——双违约（+5V 侧主导） |

## 4 C 组 16 板拦截预测表（结构性影子判定；FINAL 为对照列）

| id | 板 | 移除颗数 | GP | GS | SS | data_gap | still_blocked | 拦截理由 | shadow_outcome | FINAL（对照） |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|
| C01 | F28034 | 2 | 2 | 0 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C26（网 5V）；GP 且电源网移除后无剩余 100nF 级电容：C28（网 VDD33） | keep | 误报 |
| C02 | V1.0.2 | 2 | 2 | 0 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C2（网 +5V）；GP 且电源网移除后无剩余 100nF 级电容：C4（网 MOTOR-VCC） | keep | 真危害 |
| C03 | design002 | 2 | 0 | 0 | 2 | 0 | True | SS（信号↔信号，网 AU_DAC1P、$1N3766）：C2 → v2 功能电容移除规则触发；SS（信号↔信号，网 AU_DAC1N、$1N3771）：C5 → v2 功能电容移除规则触发 | keep | 真危害 |
| C04 | design009 | 16 | 16 | 0 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C3（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C4（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C5（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C6（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C7（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C8（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C9（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C10（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C11（网 VCC_3V3）；GP 且电源网移除后无剩余 100nF 级电容：C12（网 MIPI_DSI_VCC_LED+）；GP 且电源网移除后无剩余 100nF 级电容：C13（网 MIPI_DSI_VCC_LED+）；GP 且电源网移除后无剩余 100nF 级电容：C14（网 MIPI_DSI_VCC_LED+）；GP 且电源网移除后无剩余 100nF 级电容：C15（网 MIPI_DSI_VCC_LED-）；GP 且电源网移除后无剩余 100nF 级电容：C16（网 MIPI_DSI_VCC_LED-）；GP 且电源网移除后无剩余 100nF 级电容：C17（网 MIPI_DSI_VCC_LED-）；GP 且电源网移除后无剩余 100nF 级电容：C18（网 MIPI_DSI_VCC_LED-） | keep | 真危害 |
| C05 | design017 | 5 | 4 | 1 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C9（网 VBAT+）；GS（信号↔地，网 VBUS_TYPEC、GND）：C12 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C13（网 3V3）；GP 且电源网移除后无剩余 100nF 级电容：C15（网 VCC_SYSIN）；GP 且电源网移除后无剩余 100nF 级电容：C17（网 3V3） | keep | 真危害 |
| C06 | design031 | 10 | 2 | 5 | 3 | 0 | True | SS（信号↔信号，网 +5V、$1N4857）：C1 → v2 功能电容移除规则触发；GS（信号↔地，网 GND、$1N4859）：C2 → v2 功能电容移除规则触发；SS（信号↔信号，网 $1N4963、$1N4958）：C4 → v2 功能电容移除规则触发；GS（信号↔地，网 GND、9V）：C10 → v2 功能电容移除规则触发；SS（信号↔信号，网 $1N4981、$1N4978）：C12 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C18（网 +5V）；GS（信号↔地，网 9V、GND）：C20 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C23（网 VIN）；GS（信号↔地，网 GND、$1N5065）：C24 → v2 功能电容移除规则触发；GS（信号↔地，网 GND、$1N5067）：C25 → v2 功能电容移除规则触发 | keep | 真危害 |
| C07 | design032 | 2 | 2 | 0 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C2（网 +5V）；GP 且电源网移除后无剩余 100nF 级电容：C5（网 MVCC） | keep | 误报 |
| C08 | design042 | 4 | 2 | 2 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C1（网 D3V3）；GS（信号↔地，网 $1N46、GND）：C12 → v2 功能电容移除规则触发；GS（信号↔地，网 GND、D1V2）：C13 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C52（网 A3V3） | keep | 真危害 |
| C09 | design059 | 1 | 1 | 0 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C7（网 +3.3V） | keep | 不确定 |
| C10 | design077 | 5 | 3 | 2 | 0 | 0 | True | GS（信号↔地，网 GND、$1N3749）：C2 → v2 功能电容移除规则触发；GS（信号↔地，网 GND、VBTN）：C4 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C5（网 3V3）；GP 且电源网移除后无剩余 100nF 级电容：C6（网 +5V）；GP 且电源网移除后无剩余 100nF 级电容：C7（网 3V3） | keep | 误报 |
| C11 | design079 | 3 | 2 | 1 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C1（网 3V3）；GP 且电源网移除后无剩余 100nF 级电容：C8（网 3V3）；GS（信号↔地，网 GND、4V2）：C10 → v2 功能电容移除规则触发 | keep | 真危害 |
| C12 | design082 | 8 | 7 | 1 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C13（网 +5V）；GP 且电源网移除后无剩余 100nF 级电容：C14（网 +5V）；GP 且电源网移除后无剩余 100nF 级电容：C16（网 3.3V）；GS（信号↔地，网 GND、12V）：C18 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C19（网 3.3V）；GP 且电源网移除后无剩余 100nF 级电容：C20（网 3.3V）；GP 且电源网移除后无剩余 100nF 级电容：C21（网 3.3V）；GP 且电源网移除后无剩余 100nF 级电容：C22（网 3.3V） | keep | 真危害 |
| C13 | design087 | 7 | 3 | 2 | 2 | 0 | True | SS（信号↔信号，网 $1N6247、$1N5983）：C2 → v2 功能电容移除规则触发；SS（信号↔信号，网 $1N5971、$1N5975）：C14 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C18（网 +2.5V）；GS（信号↔地，网 $1N6215、GND）：C26 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C27（网 VCC）；GS（信号↔地，网 $1N6243、GND）：C30 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C31（网 VCC） | keep | 真危害 |
| C14 | design091 | 6 | 6 | 0 | 0 | 0 | False | 无（GP 且各电源网移除后均有剩余 100nF 级电容，且无 SS/GS） | eliminate | 真危害 |
| C15 | io扩展 | 2 | 1 | 1 | 0 | 0 | True | GP 且电源网移除后无剩余 100nF 级电容：C6（网 VCC5V0_SYS）；GS（信号↔地，网 +12V、GND）：C43 → v2 功能电容移除规则触发 | keep | 误报 |
| C16 | 辐射检测扩展板原理图V1.0.0 | 4 | 2 | 2 | 0 | 0 | True | GS（信号↔地，网 GND、BAT+）：C1 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C3（网 VCCIN）；GS（信号↔地，网 GND、VOUT）：C7 → v2 功能电容移除规则触发；GP 且电源网移除后无剩余 100nF 级电容：C54（网 USIM_VDD） | keep | 真危害 |

C 组逐颗电容明细（位号/分类/网/电源网剩余电容）见 `pilot_shadow_data.json` 各事件 `c_group_board.caps`。

## 5 FINAL=不确定（33 条）压制/保留两方向分布

| 组 | 压制（eliminate+demote） | keep | 条目清单（压制方向） | 条目清单（keep 方向） |
|---|---:|---:|---|---|
| A | 11 | 1 | A07/demote、A09/demote、A12/demote、A15/demote、A17/demote、A19/demote、A20/demote、A27/demote、A31/demote、A34/eliminate、A35/demote | A24 |
| B | 2 | 18 | B044/eliminate、B071/eliminate | B005、B007、B010、B011、B015、B016、B021、B024、B029、B030、B033、B040、B048、B050、B051、B058、B062、B072 |
| C | 0 | 1 | — | C09 |
| 合计 | 13 | 20 | A07、A09、A12、A15、A17、A19、A20、A27、A31、A34、A35、B044、B071 | A24、B005、B007、B010、B011、B015、B016、B021、B024、B029、B030、B033、B040、B048、B050、B051、B058、B062、B072、C09 |

## 6 附录 A · 身份 KB 全量条目（源自 refpack，file:line 溯源运行时已校验）

| KB 型号/匹配键 | 匹配别名 | 类别事实 | R1 适用 | 溯源 | 原文摘录 |
|---|---|---|---|---|---|
| KF128L-3.81-3P | — | 3.81mm 插件接线端子（Screw terminal） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:11 | \| KF128L-3.81-3P \| 3.81mm 插件接线端子（ Screw terminal ） \| design081: IN, … |
| PM254-2-20-Z-8.5 | PZ254-2-20-Z-8.5 | 2.54mm 排针/排母连接器 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:12 | \| PM254-2-20-Z-8.5 / PZ254-2-20-Z-8.5 \| 2.54mm 排针/排母连接器 \| 模块化版本: U1,… |
| WAFER-SH1.0-3PWB | — | 1.0mm wafer 线对板连接器 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:13 | \| WAFER-SH1.0-3PWB \| 1.0mm waer 线对板连接器 \| Schematic2: U8 \| |
| BX-PH2.0-6PWZ | — | PH2.0 连接器座 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:14 | \| BX-PH2.0-6PWZ \| PH2.0 连接器座 \| — \| |
| ZX-XH2.54-4PZZ | ZX-XH2.54-7PZZ | XH2.54 连接器座 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:15 | \| ZX-XH2.54-4PZZ / 7PZZ \| XH2.54 连接器座 \| — \| |
| 1.25-2PWT-CB | — | 1.25mm 小间距端子 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:16 | \| 1.25-2PWT-CB \| 1.25mm 小间距端子 \| design067: U3 \| |
| 排母2.54mm 1X3pin | — | 排母 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:17 | \| 排母2.54mm 1X3pin \| 排母 \| S3板: U6 \| |
| 梁山pi反转接位置模型 | — | 机械安装占位模型（非电气件） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:18 | \| 梁山pi反转接位置模型 \| 机械安装占位模型（非电气件） \| design083: U14；智能小车: U14 \| |
| XL-1608SURUBC | — | 0603 贴片 LED | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:19 | \| XL-1608SURUBC \| 0603 贴片 LED \| 01Phone: U3 \| |
| 24MHz | 6GHz | 无源晶体/谐振器命名（无电源引脚） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:20 | \| 24MHz / 6GHz \| 无源晶体/谐振器命名（无电源引脚） \| design030: U2；design021: U5 \| |
| CBW201209U121T | — | 120Ω 磁珠（BEAD，非电容非 IC） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:21 | \| CBW201209U121T \| 120Ω 磁珠（BEAD，非电容非 IC） \| 立创·逻辑派FPGA: U5 \| |
| XUTS-2205-0429 | SL2.2s、迷你降压 | 通用名/丝印不可查证（无公开规格） | 否 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:22 | \| XUTS-2205-0429 / SL2.2s / 迷你降压 \| 通用名/丝印不可查证（无公开规格） \| 对应条目可判「不确定-型号… |
| BX-TS-26-365CJ | — | 博锡 6×3mm 插件轻触开关 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:25 | - BX-TS-26-365CJ = 博锡（Bossie）6×3mm **插件轻触开关**（批次2 查证；S3 板 U2–U5 共 4 … |
| MD7672B50SF4 | — | 明达微 LDO 线性稳压器（非 4G 模块） | 否 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:26 | - MD7672B50SF4 = 明达微 **LDO 线性稳压器**（非 4G 模块；批次2） |
| HE6250MPR | — | 赫尔半导体 0.5A LDO | 否 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:27 | - HE6250MPR = 赫尔半导体 0.5A LDO（批次2） |
| RS4C1338 | — | 上海锐星微 I2C RTC | 否 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:28 | - RS4C1338 = 上海锐星微 I2C RTC（批次2） |
| GP7101-F1K-L1H1-SW | — | 客益微 I2C 转 PWM 转换器 | 否 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:29 | - GP7101-F1K-L1H1-SW = 客益微 I2C 转 PWM 转换器（批次3） |
| NF-01-S | — | 安信可 2.4G 模组（Si24R1） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:30 | - NF-01-S = 安信可 2.4G 模组（Si24R1）（批次2） |
| CW2015CHBD | — | 赛微微电（CellWise）电量计 | 否 | 论文\review\round3_jlu\human_audit_packet\refpack\0_non_ic_notes.md:31 | - CW2015CHBD = 赛微微电（CellWise）电量计（批次3，厂家确认） |
| ESP32-S3 核心板 | ESP32 S3核心板 | 乐鑫 ESP32-S3-DevKitC-1 官方开发板（板载 ESP32-S3-WROOM-1） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:18 | ### ESP32-S3 核心板（乐鑫 ESP32-S3-DevKitC-1 官方开发板，板载模组 ESP32-S3-WROOM-1） |
| ESP32-S3-Goouuu-42针 | — | GOOUUU Tech ESP32-S3 核心板 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:36 | ### ESP32-S3-Goouuu-42针（GOOUUU Tech ESP32-S3 核心板） |
| Ra-01S-P | — | 安信可 LoRa 模组（SX1262 + FEM） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:6 | ### Ra-01S-P（安信可 LoRa 模组，SX1262 + FEM） |
| NF-01-S_module | NF-01-S | 安信可 2.4G 无线串口/透传模组（Si24R1） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:44 | ### NF-01-S（安信可 2.4G 无线串口/透传模组，Si24R1 芯片） |
| HC-SR04 | HC-SR04超声波 | 超声波测距模组 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:126 | ### HC-SR04（超声波测距模组） |
| RK3506-CORE | — | 瑞芯微 RK3506 核心板 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:132 | ### RK3506-CORE 核心板（Rockchip） |
| PGC4KD-6ILPG144 | — | FPGA 最小系统板/核心板（盘古 PGX-MINI-4K / 立创 LCKFB-LJPI-FPGA-Z1 方案） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:87 | ### PGC4KD-6ILPG144（FPGA 最小系统板/核心板方案确认） |
| LCKFB-DKX-STM32F103C8T6 | — | 立创·地阔星 STM32F103C8T6 开发板 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:111 | ### LCKFB-DKX-STM32F103C8T6（立创·地阔星 STM32F103C8T6 开发板） |
| LCKFB 地奇星 RA6E2 开发板 | LCKFB-DQX-RA6E2 | 立创·地奇星 RA6E2 开发板 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:125 | ### LCKFB 地奇星 RA6E2 开发板（板载 Renesas RA6E2） |
| 立创·梁山派 GD32F470ZGT6 开发板 | 立创·梁山派 GD32F470ZGT6开发板 | 立创·梁山派 GD32F470ZGT6 开发板 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:118 | ### 立创·梁山派 GD32F470ZGT6 开发板 |
| X096-2864KSWPG01-H30 | — | 0.96 寸 OLED 显示模组（OEL Display Module） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:139 | ### X096-2864KSWPG01-H30（0.96寸 OLED 显示模组，Wisevision 新智景） |
| 中景园 TFT 显示屏 SPI | 中景园_TFT显示屏SPI_240_320_8Pin | 中景园 TFT 显示屏 SPI 240*320 8Pin 显示模组 | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:151 | ### 中景园 TFT 显示屏 SPI 240*320 8Pin（ST7789 类模组） |
| ESP-12F | ESP-12F(ESP8266MOD)、WT8266-S5 ESP-12F | 安信可 ESP-12F（ESP8266MOD）Wi-Fi 模组，模组内部已板载 0.1µF+10µF | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch10_c_gate_ldo_module.md:27 | ## ESP-12F（design077 U21 / design091 U13；后者 BOM 为 WT8266-S5） |
| VG6328A | — | 深圳沃进科技（Vollgo）双模蓝牙透传模块（非裸 IC） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:55 | - 身份识别结果：**VG6328A 不是裸 IC，而是深圳沃进科技（Vollgo）的双模蓝牙透传模块**（BLE+经典蓝牙 SPP，U… |
| HS96L03W2C03 | — | 汉升 0.96 寸 PMOLED 显示模组（内部 DC/DC，模组 PCB 已含 0.1µF+多个 1µF） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch9_c_gate_identity.md:19 | - 身份：**已识别**——深圳汉升实业 0.96 寸 128×64 单色白 PMOLED 显示模组（带 PCB 的模组，非裸芯片）：控… |
| EC-01F | — | 安信可 NB-IoT 模组（移芯 EC616S） | 是 | 论文\review\round3_jlu\human_audit_packet\refpack\batch9_c_gate_identity.md:25 | - 身份：**已识别——安信可 NB-IoT 模组**（非 Cat.1）：主芯片移芯 EC616S（NB-IoT SoC，Rel14 N… |

身份反转清单引用（`refpack/0_non_ic_notes.md` 第 24–31 行原文）：

> L25: - BX-TS-26-365CJ = 博锡（Bossie）6×3mm **插件轻触开关**（批次2 查证；S3 板 U2–U5 共 4 个实例）
> L26: - MD7672B50SF4 = 明达微 **LDO 线性稳压器**（非 4G 模块；批次2）
> L27: - HE6250MPR = 赫尔半导体 0.5A LDO（批次2）
> L28: - RS4C1338 = 上海锐星微 I2C RTC（批次2）
> L29: - GP7101-F1K-L1H1-SW = 客益微 I2C 转 PWM 转换器（批次3）
> L30: - NF-01-S = 安信可 2.4G 模组（Si24R1）（批次2）
> L31: - CW2015CHBD = 赛微微电（CellWise）电量计（批次3，厂家确认）
> L32: 

说明：`XUTS-2205-0429 / SL2.2s / 迷你降压` refpack 明示「通用名/丝印不可查证」→ 不入可压制身份，出现时记 data_gap（见第 9 节）。

## 7 附录 B · 手册 KB 全量条目（只收 refpack 明确陈述；提取失败/未找到手册不收）

| KB 型号 | 匹配别名 | 手册明示去耦/供电电容要求 | 口径注 | 溯源 |
|---|---|---|---|---|
| STM32F103C8T6 | — | 有 | §5.1.6 Figure 14：每个 VDD/VDDA 10nF+1µF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:10 |
| STM32F103ZET6 | — | 有 | §5.1.6 Figure 12：Caution 4.7µF 接 VDD3；ADC 去耦 10nF 陶瓷（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:25 |
| STM32F407VET6 | — | 有 | §6.1.5 Figure 21：15 个 VDD 各 100nF+1×4.7µF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:39 |
| STM32G030K6T6 | — | 有 | §5.1.6 Figure 9：VDD/VDDA 1×100nF+1×4.7µF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:58 |
| MSPM0G3507SPTR | — | 有 | §9.1.1：VDD/VSS 间 10µF+0.1µF 低 ESR 陶瓷（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:73 |
| TM4C129ENCPDT | — | 有 | VDD 脚 100nF 建议未提及，但 VDDC LDO 滤波 2.5–4.0µF 与 VDDA/VREF 去耦 1.0µF//0.01µF 有明文（部分明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:87 |
| CH549L | — | 有 | §4 引脚表：VDD 需外接 0.1uF 电源退耦电容（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch1_mcu.md:101 |
| GD32F470xx | — | 有 | 芯片级 Rev1.3 p72 Figure 4-1：每 VDD 100nF+4.7µF、VBAT 100nF、VDDA 1µF+10nF（明示；立创梁山派开发板内部 MCU 补充事实） | 论文\review\round3_jlu\human_audit_packet\refpack\batch10_c_gate_ldo_module.md:38 |
| MD7672B50SF4 | — | 有 | VIN 须 4.7µF+ 陶瓷就近对地去耦；VOUT 4.7µF+（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:61 |
| YT8512C | — | 有 | DVDDL 等：务必接 1uF+0.1uF 陶瓷去耦；AVDD33 应充分去耦（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:76 |
| HE6250MPR | — | 有 | 典型应用注释：CIN=1µF、COUT=1µF/6.8µF 推荐（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch2_wireless.md:102 |
| GP7101-F1K-L1H1-SW | — | 无（明示查无） | 全文无电容/去耦/uF 匹配；典型应用 VCC 节点无电容（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:10 |
| CW2015CHBD | — | 有 | 典型应用图 VDD/CTG 各 1µF（图内标注）；手册无去耦文字段落（口径：图内电容要求） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:15 |
| CH340E | — | 有 | VCC 需外接 0.1uF 电源退耦电容；V3 5V 供电时 0.1uF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:21 |
| CH343G | — | 有 | VDD5/VIO/V3 需外接退耦电容，V3≈0.1uF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:28 |
| CH343P | — | 有 | 同 CH343G（同一份 CH343DS1 手册） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:38 |
| CH347T | — | 有 | VCC/VIO 需外接退耦电容；每电源引脚约 0.1uF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:43 |
| FT2232HQ-REEL | — | 有 | VCORE≥3.3uF 滤波电容；VREGIN 建议外加滤波电容；应用图逐电源脚 100nF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:52 |
| 93LC56BT-I/OT | — | 无（明示查无） | 全文无 decoupling/去耦/0.1uF/100nF；仅引脚寄生电容 7pF（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch3_usb.md:61 |
| RT9013-33GB | — | 有 | 输入 >1µF/X7R、输出 ≥1µF（明示；含 -MS 后缀同系列合并） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:8 |
| RT9193-33GB | — | 有 | 输入 >1µF、输出 ≥1µF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:14 |
| XC6206-3.3V | XC6206P332MR | 无（明示查无） | 全文无输入/输出电容数值要求；仅兼容低 ESR 陶瓷表述（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:20 |
| XC6206P182MR | XC6206P282MR | 无（明示查无） | 同 XC6206 系列手册，无电容数值要求（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:27 |
| AMS1117-3.3 | AMS1117T-1.5、AMS1117-3.3(XBLW) | 有 | 输出电容为频率补偿必需：22µF 钽（明示）；输入无文字要求（XBLW 贴牌同规格引同系列手册） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:34 |
| ME6210A33PG | — | 有 | 测试条件 CIN=COUT=10uF；Features 称可用陶瓷电容（口径：测试条件值，无强制文字） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:40 |
| ME6211C33M5G-N | — | 有 | 明示「不需使用 0.1µF 的 By-pass 电容」；CIN=CL=1uF（明示否定 100nF 条款） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:46 |
| 662K | — | 有 | 手册无文字性要求段落；典型应用电路输入/输出侧 1uF（口径：典型应用图标注） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:53 |
| ICL7660AIBAZA-T | — | 有 | 仅需两只外部电容（泵/储能，典型 10µF）；源阻抗大时 V+ 对地 2.2µF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:60 |
| SGM3204YN6G/TR | — | 有 | IN 对地接与飞电容同值陶瓷旁路电容；COUT 滤波（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch4_ldo.md:67 |
| SY6280AAC | — | 有 | VIN-GND 强烈建议 10µF 陶瓷；IN/OUT 各 10µF 去耦（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:8 |
| SY7201ABC | — | 有 | 输入脚用 1µF 陶瓷对 GND 去耦（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:18 |
| TMI3411 | — | 有 | 输入/输出电容必须低 ESR 选型，22µF 陶瓷足够（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:26 |
| MP1584EN | — | 有 | 输入电容必需；用电解/钽时就近加 0.1µF 高质量陶瓷；旁路陶瓷靠近 VIN（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:35 |
| TP4056 | — | 有 | 建议 BAT 端与电源输入端各接 0.1u 陶瓷并靠近芯片（明示；LX 贴牌合并本条） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:44 |
| TP5100 | — | 有 | VIN 用 10µF+0.1µF 旁路；VS/VIN/BAT 端 0.1µF+10µF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:52 |
| PW4053A | — | 无（明示查无） | 全文无输入/输出电容文字性选型要求（扫描版转录；仅典型图 CIN 10uF/C1 1uF）（明示查无文字要求） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:62 |
| IP5305T | — | 无（明示查无） | 全文无输入/输出电容文字性取值要求；电容仅典型应用图标注（明示查无文字要求） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:69 |
| CH224K | — | 有 | VDD 外接 1µF 对地电容（引脚表明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:76 |
| DW01 | — | 有 | 典型应用元件表 C1=0.1µF（VCC，For power fluctuation）；延时无需外部电容（口径：元件表标注） | 论文\review\round3_jlu\human_audit_packet\refpack\batch5_power.md:85 |
| AD620ARZ | — | 无（明示查无） | 手册未提及去耦要求；grep decoupl/bypass 无命中（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:8 |
| AK8963C | — | 有 | 推荐外部连接图 VDD/VID 各 0.1µF（图内标注） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:15 |
| OP07CDR | — | 有 | 每电源脚对地 0.1µF 低 ESR 陶瓷旁路、靠近放置（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:20 |
| LM393 | — | 有 | 噪声/快速比较应用建议电源脚旁路电容（条件性明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:27 |
| OPA2192IDR | — | 有 | 每电源脚对地 0.1µF 陶瓷旁路（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:33 |
| LM321DTR | — | 有 | 每电源脚对地 0.1µF 陶瓷旁路（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:40 |
| ITR9909 | — | 无（明示查无） | 手册未提及去耦要求；光电断续器仅光电参数（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:46 |
| SPL06-001 | — | 有 | C1/C2 为电源去耦（blocking）电容 100nF、靠近封装引脚（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:51 |
| VL53L4CD | — | 有 | AVDD 上电容须尽量靠近模块引脚（refpack 注：去耦要求以该句呈现；无容值文字） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:56 |
| RZ7899 | — | 无（明示查无） | 手册未提及去耦要求；bypass/decoupl/电容 均无命中（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:61 |
| TB6612FNG | — | 无（明示查无） | 手册未提及去耦要求；grep 无命中，应用图电容标注无法可靠提取（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:66 |
| MPU-6500 | — | 有 | 应用图+BOM 表：VDD 0.1µF、VDDIO 0.1µF、REGOUT 10nF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:71 |
| NS4150B | — | 有 | §9.8 电源去耦电容专节：VDD 一般 1µF 陶瓷靠近放置（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:78 |
| INMP441 | — | 有 | POWER-SUPPLY DECOUPLING 专节：VDD-GND 0.1µF X7R 强烈建议（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:84 |
| MPU-6050 | — | 有 | 应用图+BOM 表：VDD/VLOGIC 0.1µF、CPOUT 2.2nF、REGOUT 10nF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:91 |
| PMW3901MB-TXQT | — | 有 | 应用图 VDD/VDDIO 侧 100nF×N+µF 级；电容须靠近电源脚（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch6_sensors.md:98 |
| BDR6126D | — | 有 | 据同系列 BDR6126S 手册：C0 为 VCC 输入电容通常两个（µF 级，容值未给）；未提及 0.1µF（D 后缀手册未公开） | 论文\review\round3_jlu\human_audit_packet\refpack\batch7_c_gate_power.md:10 |
| BQ25890RTWR | BQ25890 | 有 | VBUS 1µF/BAT 10µF/SYS 20µF/REGN 4.7µF 靠近引脚；无 0.1µF 电源去耦要求（µF 级明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch7_c_gate_power.md:15 |
| MAX17048G+T10 | MAX17048 | 有 | VDD「Bypass with 0.1µF to GND」（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch7_c_gate_power.md:20 |
| FUSB302BMPX | FUSB302B | 有 | 参考设计表：VDD 去耦 0.1µF+1.0µF、VCONN 0.1µF（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch7_c_gate_power.md:25 |
| MP2236GJ-Z | MP2236 | 有 | IN 陶瓷去耦+2×22µF；VCC 1µF；BST 0.1µF；0.1µF 为条件性建议（µF 级明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch7_c_gate_power.md:30 |
| SX1308 | — | 有 | 输入/输出 22µF 陶瓷推荐；IN 须本地旁路（µF 级明示，未提及 0.1µF） | 论文\review\round3_jlu\human_audit_packet\refpack\batch7_c_gate_power.md:35 |
| TP5400 | — | 有 | 注意事项强烈建议 VCC/BAT/VOUT 并联 0.1uF 陶瓷靠近引脚（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch7_c_gate_power.md:40 |
| TMS320F28379DZWTQR | TMS320F28379D | 有 | VDDIO/VDD3VFL/VDDOSC 每脚 ≥0.1µF 去耦（明示）；VDD(1.2V) µF 级；VDDA ≥2.2µF | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:12 |
| LM75AD,118 | LM75AD | 有 | 应用图 Fig 11 VCC 对地 0.1µF；正文无文字要求（口径：应用图标注） | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:22 |
| TMP102AIDRLR | TMP102A | 有 | 供电旁路电容必需（required），推荐值 0.01µF（明示，注意推荐值非 0.1µF） | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:28 |
| SP3485EN-L/TR | SP3485 | 无（明示查无） | 全文 decoupling/bypass 不存在；无电源电容内容（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:35 |
| TJA1051T/3 | — | 有 | 官方应用提示 AH1014：VCC-GND 47nF–100nF 靠近收发器（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:44 |
| 8002A | — | 有 | §10.6 电源旁路：10µF 电解并 0.1µF 陶瓷靠近电源脚（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:51 |
| VG6328A | — | 无（明示查无） | V1.0/V1.0.2 全文「电容」「去耦」「滤波」计数为 0（明示查无；身份为蓝牙模组见身份 KB） | 论文\review\round3_jlu\human_audit_packet\refpack\batch8_c_gate_digital.md:57 |
| CP2119CDTR(XBLW) | CP2119 | 有 | 典型应用图 VDD 侧 C1=470UF/C2=10UF/C3=0.1UF；文字明示按电流选大容量（口径：应用图标注+大容量明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch9_c_gate_identity.md:9 |
| D7G-T | — | 无（明示查无） | Diodes 玻璃钝化整流二极管（无源），无电源去耦对象；手册仅结电容参数（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch9_c_gate_identity.md:13 |
| HS96L03W2C03 | — | 有 | PMOLED 模组内部已含 0.1µF+多个 1µF（模组 PCB 上）；手册未要求外部去耦电容 | 论文\review\round3_jlu\human_audit_packet\refpack\batch9_c_gate_identity.md:21 |
| EC-01F | — | 有 | 主供电 µF 级+官方开发板参考图输出侧含 100nF；USIM 脚正文无电容数值（口径：参考图标注） | 论文\review\round3_jlu\human_audit_packet\refpack\batch9_c_gate_identity.md:27 |
| TPS3808G33DBVR | TPS3808 | 有 | VDD（pin6）就近 0.1µF 陶瓷属良好模拟设计惯例（明示）；pin4 CT 为延时编程电容（功能件非去耦） | 论文\review\round3_jlu\human_audit_packet\refpack\batch9_c_gate_identity.md:37 |
| BL1117-33CX | BL1117 | 有 | 输入/输出各 10µF；兼容 MLCC；全文无 0.1µF 高频去耦要求（µF 级明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch10_c_gate_ldo_module.md:8 |
| H5VLD3B | — | 无（明示查无） | 双向 5V ESD 保护二极管（TVS，无源），全文无电源电容要求文字（明示查无） | 论文\review\round3_jlu\human_audit_packet\refpack\batch10_c_gate_ldo_module.md:14 |
| SGM2034-3.3YK3G/TR | SGM2034-3.3 | 有 | COUT 最小稳定 0.1µF、允许至 10µF，靠近 OUT 引脚（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch10_c_gate_ldo_module.md:19 |
| MLX90640ESF-BAB-000-TU | MLX90640 | 有 | §14：100nF SMD+10µF 陶瓷靠近 Vdd/Vss（明示） | 论文\review\round3_jlu\human_audit_packet\refpack\batch10_c_gate_ldo_module.md:24 |
| ESP-12F_module | ESP-12F(ESP8266MOD)_manual | 有 | 模组内部 VDD3V3 已板载 10µF+0.1µF（模组已集成去耦）；芯片级模拟电源 0.1µF+10µF | 论文\review\round3_jlu\human_audit_packet\refpack\batch10_c_gate_ldo_module.md:30 |

## 8 附录 C · C03（design002）/ C13（design087）worksheet 提取原文

出处文件：`论文/review/round3_jlu/human_audit_packet/worksheet_groups.md`（其余 14 板取自 `c_net_residue.py` REMOVED 常量转录，已与 worksheet 同表逐板断言一致）。

**C03 / design002**（worksheet 第 458 行）

- 所在节标题：`## 第 3 部分 C 组 —— 评分守门拦截（16 条）`
- 表头行：`| 条目 | 板 | 实际变更数 | 分数变化 | 板上原有 100nF（事实） |`
- 行原文：`| C03 | design002 | 2 | 92.8→90.1 (−2.7) | 2 个：C2, C5 |`
- 提取被移除 100nF 位号（2 个）：C2, C5

**C13 / design087**（worksheet 第 468 行）

- 所在节标题：`## 第 3 部分 C 组 —— 评分守门拦截（16 条）`
- 表头行：`| 条目 | 板 | 实际变更数 | 分数变化 | 板上原有 100nF（事实） |`
- 行原文：`| C13 | design087 | 7 | 94.7→89.0 (−5.7) | 7 个：C14, C18, C2, C26, C27, C30, C31 |`
- 提取被移除 100nF 位号（7 个）：C14, C18, C2, C26, C27, C30, C31

注：worksheet 第 3 部分该表的「板上原有 100nF（事实）」列即 C 组各板被移除对象（第 2 部分 B 组判定单元使用「板上原有 100nF 级电容 N 个：…」行文，design002/design087 仅出现在第 3 部分 C 组表）。

## 9 附录 D · data_gap 清单

共 16 条。

| id | 组 | 位号 | 类型 | 说明 |
|---|---|---|---|---|
| A24 | A | MPU6050 | part_not_verifiable | BOM 仅「MPU6050六轴陀螺仪」无厂家型号；refpack 无对应该 BOM 串的身份/手册条目（batch6:101 GY-521 条目为通用二手资料，非官方手册） |
| A24 | A | MPU6050 | manual_excluded_bom_string | BOM 仅「MPU6050六轴陀螺仪」无厂家型号；refpack 无对应该 BOM 串的身份/手册条目（batch6:101 GY-521 条目为通用二手资料，非官方手册） |
| A25 | A | U1 | manual_absent | 手册 KB 无该型号条目（refpack 提取失败/未收录 → R3 不触发） |
| B003 | B | U3 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B005 | B | U6 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B007 | B | U8 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B010 | B | U11 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B011 | B | U1 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B029 | B | U3 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B030 | B | U5 | manual_absent | 手册 KB 无该型号条目（refpack 提取失败/未收录 → R3 不触发） |
| B034 | B | U8 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B039 | B | U8 | manual_absent | 手册 KB 无该型号条目（refpack 提取失败/未收录 → R3 不触发） |
| B040 | B | U9 | manual_absent | 手册 KB 无该型号条目（refpack 提取失败/未收录 → R3 不触发） |
| B047 | B | U5 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |
| B048 | B | U6 | manual_absent | 手册 KB 无该型号条目（refpack 提取失败/未收录 → R3 不触发） |
| B058 | B | U2 | power_nets_empty | 位号无 power_nets 数据（规格：data_gap，不压制） |


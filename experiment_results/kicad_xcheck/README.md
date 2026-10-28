# R4 批：KiCad DRC 三方交叉对检（2026-10-28）

立创专业版 ↔ KiCad 9.0.9 ↔ 本项目引擎，78 板同板对检。目标（承接 R3 遗留）：
**板边间距三重口径不可比 → 统一口径实例级比对**；KiCad 作为第二个外部
DRC 参照的类目分布；epro2→KiCad 转换保真度台账。

## 一、管线

```
epro2 (78板, 最后含铜快照)
  └─ epro2_to_kicad.py 机械转换 → .kicad_pcb (78/78)
       板框→Edge.Cuts  LINE→segment  ARC铜→arc  VIA→via
       FOOTPRINT PAD 全字段（RECT/ROUND/OVAL/ELLIPSE/POLYGON + 孔/槽/偏移/旋转）
       POUR→zone+POURED静态填充  FILL/POLY铜形→zone实体填充
  └─ kicad_drc_batch.py 双/三口径无头 DRC
       default  : KiCad 原生默认（铜-铜0.2mm、板边0.5mm、无线宽下限）
       10mil    : 板边 0.254mm（对齐立创 0.254 申报值）
       edge03   : 板边 0.300mm（对齐立创 copperThickness1oz 主流申报值）
```

口径注入方式：同名 `.kicad_pro` 写 `board.design_settings.rules.min_copper_edge_clearance`，
跑完即删（default 口径无 .kicad_pro）。

## 二、转换保真度（转换不是黑盒）

**机械对账（vs 生产解析器 Epro2Parser，78 板逐板）**：segments/vias/pads
三列零差（例：x69 24121 段/2052 孔/3550 盘全对）。render 目检（x01 顶视）
通过：焊盘成阵、板框圆角正常、无镜像/偏移病理。

**阳性对照（管线有效性，排除"全绿=管线坏"）**：
- xd01k：目标快照内最宽网络走线 55.1mil→2mil(0.0508mm)。KiCad 默认口径
  **无最小线宽约束**（0.0508mm 不报）；注入 `min_track_width=0.1524mm`
  （立创 6mil 口径）后**恰好报 1 条** track_width，指向该走线（实际0.0508 vs 0.1524）。
- xd02k：走线端点移至板框 min-x +4mil（0.1016mm）。default(0.5mm) 与
  edge03(0.3mm) 双口径均**新增** copper_edge_clearance 且精确指向该走线。

**近似台账（78 板合计，全部记录在 convert_stats.json）**：
- 弧离散为弦 155,497 处（弦差自适应 ≤0.02mm）
- 覆铜挖孔零宽钥匙孔缝合 17,149 处（KiCad filled_polygon 单环无孔语义）
- orphan PAD_NET 2,115（与生产解析器同丢弃口径）
- 奇数铜层板补空内层凑偶 3 板（见下）
- 铜层文本不转换 0 板；POLYGON 焊盘外接矩形退化 0 处（多环缝合处理）
- 21 板板框存在未闭合段（invalid_outline 132 条；立创槽形/开槽特征，
  KiCad 仍按 Edge.Cuts 线段级距离判定板边）

**发现的 KiCad 9.0.9 缺陷**：奇数铜层数（3/5 层）的板**无法载入**——
`pcbnew.SaveBoard` 自存的 3/5 层空板同样失败（2/4/6 层正常）。78 板语料
中 3 板（x08/x10/x44）为 3/5 层，用"补一层无图元空内层凑偶"绕过，
不影响任何判定域。已单列记录，供后续报 KiCad 上游。

## 三、板边间距：统一口径实例级比对（R3 遗留收口）

三重口径本体（不可比性来源）：

| 检查方 | 判定对象 | 阈值 | 判定期望 |
|---|---|---|---|
| 本项目 | 元件中心距板框 | 3.0mm | 布局准则（功能贴边件豁免） |
| 立创 | 铜层-板框 | 0.3mm@copperThickness1oz（个别 0.254/8mil） | 可制造性 |
| KiCad | 铜层-板框 | 0.5mm 默认 / 注入 0.254 / 0.3 | 可制造性 |

统一到立创申报口径（0.3mm 主，0.254mm 辅）后的结果：

- **立创**：581 实例 / 13 板（含板内同封装重复计数，如 x31 的 183×"in the same footprint"）
- **KiCad**：700 实例 / 41 板（edge03 口径）
- **双方都报**：10 板；**距离值桶配对**（0.01mm 桶 ±0.03mm；立创
  errData.position 每板单位/原点不一致，位置配对不可行）**配对 147 实例**
  （立创侧 25.3%）：x40 37/39、x02 25/36、x31 62/389、x38 22/72——
  配对实例两侧距离值一致 ≤0.03mm，同时构成**板框转换保真度的量化证据**
  （若 Edge.Cuts 有平移/缩放，距离值将整体失配）。
- **仅立创 433**：集中在板内重复计数口径（"in the same footprint"）与
  TearDrop/Slot 类目（本项目转换不含泪滴）。
- **仅 KiCad 553（31 板）**：立创在这些板零板边报告——`copperThickness1oz`
  为**工程级规则**（默认不启用，13 板系工程自带配置），KiCad 则恒判。
  该分歧是"商用 DRC 结果依赖工程配置"的直接实证，也是引入确定性第二
  外部参照的价值所在。
- 其中 451/700 实例位于 14 块有板框告警的板上（槽形特征），该部分以
  Edge.Cuts 线段级距离为准，报告数字按全量统计并单独标注。

**结论**：板边规则在统一"铜层-板框 0.3mm"口径后实现了首次实例级比对：
两侧在立创启用该规则的板上高度同域（10/13 板双报），值级一致率 25.3%
（受立创重复计数与泪滴类目稀释）；口径差异本体（元件中心 3mm vs 铜层
0.3mm）确认了 R3 的判断——本项目板边规则是布局语义层，与两个可制造性
DRC 分属不同判定层，"重叠"是名义的。

## 四、KiCad 类目分布（default 口径，78 板 60,695 条，中位 555/板）

真实域：clearance 15,042｜via_diameter 3,662｜drill_out_of_range 3,552｜
shorting_items 3,265｜copper_edge_clearance(0.5mm) 2,013｜annular_width 1,997｜
hole_clearance 1,487｜zones_intersect 557｜hole_to_hole 342｜…

噪声域（转换域外，分析时过滤）：track_dangling 11,230｜via_dangling 7,774｜
lib_footprint_issues 5,776｜isolated_copper 1,912｜solder_mask_bridge 1,800

与 R3 立创类目分布同构：两外部 DRC 的产出都集中于制造几何（铜-铜间距/
过孔/钻孔/板边），本项目 68 规则的主产出集中于器件参数语义与布局语义
——三方互补性在第二个外部参照上复现。R3 的"未做交叉对检"局限至此
升级为：**已与两个外部 DRC（商用立创专业版 + 开源 KiCad）完成同板对检**。

## 五、附：K0 前置修复（本批发现并已落地）

R4 批量转换前发现生产解析器快照选择缺陷：`.epru` 尾部的无铜 PCB 快照
（新建空板/第二块板）被当作最新板——78 板实测 4 例（x20 LW焊台/x23 MoCM0/
x33 MeXcon泰山派键盘/x37 多协议充电站），旧逻辑**静默丢整板铜**。

- 修复：`_last_pcb_doc_uuid` 改"最后一个含铜快照，全空回退最后一个"
  （`src/pcb/epro2_parser.py`），eprj3 转换器同口径。
- 验证：旧逻辑重算 = 旧金样快照完全一致（漂移 100% 归因本修复）；
  74/78 板选择不变；新增 3 个回归测试；金样重定基 1546→1627。
- 影响：4 板本项目基线 3/3/3/3 → 21/4/41/27 条（+81）；4 板 eprj3 重建后
  立创重跑（前板/PCB_FPCtoFPC0.5/泰山派扩展板/下层）；R3 的 78 板合计
  1553 条应读作 1634 条（详见 lceda_xcheck/xcheck_report.md 增补节）。

## 六、产物索引

| 文件 | 内容 |
|---|---|
| `epro2_to_kicad.py` | 转换器（全字段焊盘/铜ARC/板框/覆铜静态填充/近似台账） |
| `kicad_drc_batch.py` | 双口径批跑（default/10mil） |
| `kicad_boards/xNN.kicad_pcb` | 78 板转换产物（+xd01k/xd02k 阳性对照板） |
| `kicad_drc/xNN.json` `_10mil` `_edge03` | 三口径 DRC JSON（78×3） |
| `convert_stats.json` | 每板统计+近似台账 |
| `reconcile.py` | 机械对账（vs Epro2Parser） |
| `make_dirty_kicad.py` + `dirty/` | 阳性对照注入源 |
| `xcheck_summary_kicad.json` + `analyze_kicad_xcheck.py` | 三方分析 |
| `field_survey.py` / `probe_zone.kicad_pcb` | 前置探针（zone 静态填充行为/字段普查） |

复现：`python epro2_to_kicad.py && python kicad_drc_batch.py && python analyze_kicad_xcheck.py`
（KiCad 9.0.9 绝对路径 `D:\KiCad\9.0\bin\kicad-cli.exe`）

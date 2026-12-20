# decap_v2 批次（2026-12）· 去耦规则 v2 人审对齐

批次目的：**人审 → 根因 → 定点修复 → 同标注集回归**。以 137 条双标注人审终判事件
（A41 基线 error / B80 blocking 新增 / C16 评分守门）为同一标注集，定位 v1 去耦规则的
误报/漏报根因，在引擎层定点修复（KB 驱动网级重写），再在同标注集上回归测量硬门槛。
**不回填论文**（论文数字以各自批次产物为准）。

- 事件与终判真源：`论文/review/round3_jlu/human_audit_packet/packet_data.json` +
  `论文/review/round3_jlu/record_final_verdicts.py :: FINAL`（终判仅作对照标签，不进判定输入）。
- **CONN 前缀规则的溯源注记说明**：KB `prefix_patterns` 中 CONN 条目的 `src` 指向
  `record_final_verdicts.py:117`（B039 人审终判依据）——这是**静态出处注记**（记录该规则
  的事实来源），引擎运行时不读 FINAL/终判文件；KB 运行时唯一入口是 `src/rules/cap_function.py`。

## Phase 0 · 影子判定试点（2026-12-14，零引擎改动）

产物（本目录）：`pilot_shadow_report.md`（混淆矩阵与压制明细）、`pilot_shadow_data.json`
（逐事件数据，KB 带 refpack file:line 溯源）、`go_no_go.md`（主代理 go/no-go 分析）。

go 门数字（`go_no_go.md`）：误报合计压制原始影子 **31/59 = 52.5%**（门槛 ≥60%，不达标）
→ 校准投影 **53/59 = 89.8%**；真危害误压制原始 **5 条**（B018/B037/B052/B053 AGG×4 + C14）
→ 校准投影 0–1 条。结论 **GO**，4 项校准修正进 Phase 1（手册驱动容值要求 / 每网共享比 /
R1 模式规则扩展 / before-after 移除归因）。

## Phase 1 · 引擎定点修复（2026-12-14）

| 改动 | 文件 | 内容 |
|---|---|---|
| KB 接口（唯一） | `src/rules/cap_function.py` | 归一化匹配 / 身份压制 / 手册查询 / 容值与网级判定原语（`data/decap_kb.json`：identity 35 + excluded 1 + prefix 2 + manual 79，全部 refpack file:line 溯源） |
| 去耦电容检查网级重写 | `src/rules/bom_rules.py` | `_decap_net_level`：hf 高频去耦（verified_absent 降 WARNING）+ uf 体电容（手册明示值，近满足比 → WARNING）+ shared 按电源网聚合（WARNING）；netlist 为空回退 v1 板级逻辑（补丁①②③） |
| 功能电容移除检查（新规则） | `src/rules/bom_rules.py` | `_check_functional_cap_removal`：prev_bom_items 中存在、本轮被移除且两引脚跨 SS/GS 网 → ERROR；GP 归网级去耦管 |
| check_all 扩展 | `src/rules/checker.py` | `check_all(..., prev_bom_items=None)` 可选参（None=基线检查，功能移除规则零输出） |
| 单测 | `tests/test_decap_v2_batch_2026_12.py` | 46 用例（KB 转录自检 / A04 / 手册语义 / 身份压制 / 回退模式 / 功能移除 / 实测 spot check） |

### Phase 1 落地偏离（11 条）

完整清单以 Phase 1 子代理收口汇报为准（主代理留痕）；其中可在仓库内溯源复核的口径偏离如下：

1. **uf 近满足比 0.45×**（规格原文写 0.5×）：`src/rules/bom_rules.py:160` 注释——规格同段把
   「A05 的 AMS1117 22µF vs 板上 10µF」划为 WARNING（10/22≈0.455 < 0.5）且 S3 板验收要求
   零 ERROR，两处矛盾以影子判定语义为准取 0.45。
2. **verified_absent（手册明示查无）→ hf 违规降 WARNING**（`go_no_go.md` 决策②既定，
   `bom_rules._hf_requirement`）。
3. **negate_hf / 纯 uf 型手册条目无 hf 要求**（R3 否定类压过 R2' 默认，B069 语义落地）。
4. **shared 比检查触发条件**：网内 hf 电容数==0 不发（per-IC hf ERROR 已覆盖该形态），
   1 ≤ hf_caps < 该网 hf 要求 IC 数才发 WARNING（`bom_rules.py:352` 注释）。
5. **HF_CLASS_BAND 通用统计带（50nF–1µF，原设）** 比 per-IC hf 满足带略宽（47nF 也计入
   「高频电容」）；Phase 2 已将上沿收窄至 500nF（见下）。
6. **data_gap 细化**：电容两引脚网名解析不到 → 分类 "?"（诚实不报/留痕），与 pilot 的
   data_gap 口径对齐（`cap_function.classify_cap_nets` docstring）。
7. **功能电容移除检查不报 GP**（电源↔地=去耦电容，归网级覆盖管）、网解析不到留痕日志不报。
8. **netlist 为空的回退模式三补丁**：容值统计走 `cap_value_uf`（A04 同修）/ IC 收集并入 KB
   身份压制 / verified_absent·无 hf 要求的 IC 不报 ERROR。
9. **手册匹配文本 = part_number+description+value 拼接后归一化前缀互含**（真实立创 BOM
   型号常只写在其中一个字段，pilot 同口径）。
10. **identity suppress=false 条目（6 条身份反转/不可查证）不压制**（r1_eligible 口径，
    引擎侧由 `cap_function.is_suppressed_ic` 保证）。
11. **uf 缺口按 IC 聚合、desc 罗列全部缺口网**（「IC X 电源网 A、B 缺少手册要求的体电容」；
    v1 形态是板级 10µF 供需估算，非手册驱动逐 IC 判定）。

## Phase 2 · 同标注集回归（2026-12-14，含 Phase 2 修正收口）

产物：`replay_137.json`（逐事件）/ `replay_gate_report.md`（门槛报告）/
`scripts/audit_replay_137.py`（零 LLM、确定性重放）/ `test_data/audit_137_fixture.json`
（回归夹具，脚本 `--emit-fixture` 一次性生成）。重放口径：B 组移除自行构造（板上每颗
50–500nF 带电容 → `BOMChange(action="remove")` → validate → apply →
`check_all(prev_bom_items=baseline)`）；**C 组移除 = 权威表**（`c_net_residue.REMOVED`
14 板 + worksheet 第 3 部分 design002/design087 两板，共 16 板，不按带宽构造；
首跑按带宽构造致 design091 多移除 C1/C2/C23/C3 的问题随之消失）；τ=2.0 评分守门
（`tests/paper_experiments.py:527` 先例）。权威表与 worksheet 第 3 部分交叉断言 16/16 一致。

### hf 带宽修正记录（Phase 2 收口，2026-12-14）

Phase 2 首跑 gate2/gate3 不达标，根因：**hf 满足带 [value_nf, value_nf×10] 过宽**
（100nF 要求 → 上沿 1µF）——板上 100nF 全部移除后，剩余 1µF 体电容被误判「高频覆盖」，
per-IC hf / shared 违规不再产出，12 条 B 真危害被吞、C 组评分差缩水至 0.1–2.0。
该带宽源自 **Phase 1 主代理简报的规格错误**；pilot 影子判定的真实语义是 80–200nF 级
（`scripts/decap_v2_pilot.py:23`），**pilot 语义为契约**。主代理拍板修正（引擎语义修正，
2026-12-14）：

| 项 | 修正前 | 修正后 | 文件 |
|---|---|---|---|
| `hf_satisfies` 满足带 | [value_nf, value_nf×10] nF | **[value_nf×0.5, max(value_nf×2, 200)] nF**（100nF 要求 → [50,200]nF；10nF 要求（STM32F103）→ [5,200]nF 必须仍含 100nF（B019 基线九颗 100nF 移除前须判满足）；47nF → [23.5,200]nF；保留 1e-6 容差） | `src/rules/cap_function.py` |
| `HF_CLASS_BAND` 上沿 | 1µF | **500nF**（shared 统计带与 electrical_check「有去耦」判定共用此常量，自动同步） | `src/rules/cap_function.py` |

缘由（人审终判语义）：**「专用 0.1µF 位失守」**——1µF 体电容非专用高频位
（MSPM0 §9.1.1、CH340DS1 p2 类手册明示 0.1µF/100nF 专用位）。
配套 join/移除口径修正：③ AGG（shared 型）记录 join 规则（join 到同板 rule=去耦电容检查
的 per-IC hf 型或 shared 型违规；≥1 条 error → kept_error，仅 shared warning →
matched_warning；不 join 体电容型/功能移除）＋ ② C 组移除集用权威表（见上）。
另重放脚本 bookkeeping 修正（不影响门槛 1–4 记录侧结果）：`matched_to` 逐板清空，
消除跨板池索引碰撞对 unmatched 清单与门槛 5 分子/分母的污染。
AGG 板级聚合在 v2 中形态重构为网级事件，危害由重构事件承接（go/no-go 报告既定叙事）；
AGG 板上 v2 多出的 per-IC error 属如实 unmatched，照常列入 unmatched 清单，不许为凑 join 硬删。

### 硬门槛表（Phase 2 终版，实测）

| # | 门槛 | 要求 | 实际 | 判定 |
|---|---|---|---|---|
| 1 | 真危害保留 A | 5/5 | **5/5**（kept_error：A10/A13/A32/A39/A40） | **pass** |
| 2 | 真危害保留 B | ≥23/25 | **25/25**（kept 25 = 首跑 13 + per-IC 回归 8【B008/B014/B043/B045/B055/B056/B060/B068】+ AGG join 4【B018/B037/B052/B053】；demoted 0 + matched_warning 0） | **pass** |
| 3 | C 拦截仍成立 | ≥10/11 | **3/11**（blocked：C05 design017 3.1、C06 design031 3.3、C08 design042 2.4） | **fail** |
| 4 | 误报压制 A+B | ≥60% | **55/59 = 93.2%**（未压制 4：A25 kept_error + B026/B070/B075 复位 rule_preserved） | **pass** |
| 5 | 精确率（两口径） | 如实 | 主口径 error 级 **48/121 = 39.7%**；第二口径 error+warning **48/141 = 34.0%** | （无门槛） |
| 6 | 不确定 33 条分布 | 如实 | A 12（demoted 8 + eliminated 4）；B 20（demoted 5 / eliminated 6 / kept_error 6【B021/B030/B040/B044/B048/B071】/ rule_preserved 3）；C 1（not_blocked） | （无门槛） |

**门 3 fail 如实停住（批次纪律：不许再改语义）**。 Blocked 的 3 板恰是移除后 per-IC hf
ERROR 密集产出的板（design017×4 / design031×8+功能移除×8 / design042×8）；其余 8 条
真危害板 drop 落在 0.3–1.7，结构性原因（如实归因，非放宽理由）：

- **IC 电源网在网表中不可判**（v2 诚实不报）：C02 V1.0.2 的 2 个 IC 全部无电源网名
  （2.54 排针 / ZX-QC66 模组），C04 design009、C11 design079、C13 design087 各有 1 个无网 IC；
- **移除对象是信号类电容**：C03 design002 的 C2/C5 两引脚跨 SS 网（功能移除 ERROR×2 如实
  产出，但该规则未入评分维度映射，对 score 无贡献）；C12 design082 仅 1 个 IC（U18，手册
  纯 uf:22µF 型无 hf 要求），100nF 移除对其不构成 hf 事件；
- **剩余电容满足窄带**（已知残留）：C14 design091 3V3 剩 C23=100nF、+5V 剩 C2=100nF，
  满足 [50,200]nF 带——与首跑 C14 blocked 的形态反转（首跑按带宽多移除 4 颗所致）；
- **评分稀释**：C16（drop 1.7）、C04（1.6）、C02（1.6）、C11（1.3）距离 τ=2.0 一步之遥——
  去耦违规仅计入 power 维（权重 1.2/5.8）且平方根衰减；功能移除 ERROR 未入
  `RULE_DIMENSION_MAP`，对 score 无贡献。改评分口径（新增维度映射/调权重）属引擎语义
  变更，超出本次收口授权，留主代理决策。

### gate5 精确率口径注（如实）

分母 121（A 11 + B 110）中 B 侧含 **功能电容移除检查 ERROR 62 条**（v1 无对应记录形态，
全部如实 unmatched——B 组重放移除按 50–500nF 带构造，SS/GS 类电容被移除如实触发新规则）
与手册未取得 IC 的保守 error；分子 48 = 匹配到 FINAL=真危害记录的 error 级违规
（含 AGG 4 条 join 到的 per-IC hf）。与首跑（69/103 = 67.0%）对比的两点口径差异，如实
披露：① 带宽收窄后 v2 违规如实增多，分母 103 → 121；② 本轮修正重放脚本 bookkeeping
缺陷——`matched_to` 此前跨板共享、池索引碰撞使首跑分子被污染偏高（且 unmatched 清单被
低估），现逐板清空，分子/分母均为干净口径。两因素叠加，主口径 67.0% → 39.7%。
门槛 5 无门槛值，两口径如实报。

### unmatched 双向清单（计数与关键条目，全量见 `replay_gate_report.md` §3）

- **v1 侧 eliminated**：A 26 条 / B 38 条（误报压制主力 + data_gap 6 条
  B005/B007/B010/B011/B029/B058）。
- **v2 侧新增/未匹配违规**：A 6 条（uf warning 1 + uf error 2 + other warning 3）；
  B 64 条 = **功能电容移除检查 ERROR 62 条**（v1 无此规则，无记录可 join）+ per-IC hf
  ERROR 2 条（design022 位号 UART1、design073 U1——两板无对应 B 记录）。
  AGG 5 板（B018/B037/B052/B053/B071）的 per-IC hf ERROR 均已 join 到对应 AGG 记录，
  无「多出未 join」残留。

## 金样漂移记录（78 板 .epro2，两次重定基均一行 diff）

- **2026-12-14 Phase 1**：去耦电容检查 **126 → 172**（`tests/test_golden_snapshot.py`
  `_SNAPSHOT` 单行重定基；实测重算确认唯一漂移，其余 78 板规则零漂移、rule_errors=0）。
- **2026-12-14 Phase 2 hf 带宽修正后二次重定基**：去耦电容检查 **172 → 220**（满足带
  收窄后板上违规如实增多；实测重算再次确认唯一漂移，其余 78 板规则零漂移、rule_errors=0、
  78 板全解析）。
- 功能电容移除检查 0 触发（金样为基线检查、无 prev_bom_items 重放场景，符合预期）。

## 残留披露

- **复位 3 误报仍在**：B026/B070/B075（rule=复位电路检查，v2 范围外，规则未动）——重放
  6 条复位记录（B026/B050/B051/B070/B072/B075）全部 rule_preserved，3 条误报与 3 条不确定
  的同形复位事件在 v2 下仍照常产出。
- **C 组拦截对照残留**：C07（design032，FINAL=误报）与 C10（design077，FINAL=误报）
  score_drop>2.0 被拦截（误拦）；C14（design091，FINAL=真危害）未被拦截（漏拦，上文已知
  残留）；C01/C15（FINAL=误报）未被拦截。引擎拦截 ≠ 人审判定，两列对照见门槛报告第 4 节。
- **A25 不可查证**：「迷你降压」（FINAL=误报·模块原则）重放 kept_error——KB 身份表按
  refpack「通用名不可查证」不压制（suppress=false），保守保留（gate4 唯一 A 侧未压制项）。
- **data_gap（网级证据缺失）**：B005/B007/B010/B011/B029/B058 的 IC 电源网在网表中不可判
  → 网级检查诚实不报 → eliminated（人审同口径多为不确定）。
- **不确定 kept_error 6 条**：B021/B030/B040/B048（手册未取得，按「无条目默认 100nF
  error」保守保留）+ B044 + B071（带宽收窄后由 eliminated 转为如实保留）。
- **评分盲区**：功能电容移除检查 ERROR 未入 `RULE_DIMENSION_MAP`（design002 类 SS 移除
  对 score 无贡献）——与门 3 fail 直接相关，留主代理决策，本次不修。

## 收口决定（2026-12-20，用户拍板）

门 3 处置取**如实归档**：本批数字不再改动，blocked 3/11 如实入档；补 `RULE_DIMENSION_MAP`
缺口 + τ 校准列为下一批次首项（连同已知残留一并处理方向：C02/C04/C11/C13 data_gap 网名、
C12 纯 uf 型、C14 剩余电容满足窄带）。提交前核验（2026-12-20）：本批 46 用例 + 金样 78 板
+ 规则数断言 = **88 passed / 1 failed**，唯一红为门 3 如实断言（未放宽），与 2026-12-14
归档状态零漂移。

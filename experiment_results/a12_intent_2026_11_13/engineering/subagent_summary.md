# a12-B 子代理执行汇总 — 意图侧工程改进（OOD 置信门 + 复合句分句兜底）

- 日期：2026-11-13 ｜ 执行：a12-B 执行代理 ｜ 调度：主代理（ANALYSIS_2026-11-13 §四c #3）
- 工程产物目录：`experiment_results/a12_intent_2026_11_13/engineering/`
- 纪律遵守：未改动 `src/ml/`、`data/` 任何文件（只读引用）；a11 stress / eval
  数据只读；全部指标取离线量化 JSON，未挑阈值美化。

## 1) OOD 置信门

### 实装

- `src/config.py:NLUConfig`（新）：`intent_confidence_gate_enabled` /
  `intent_confidence_gate`（默认 0.98，env `NLU_CONFIDENCE_GATE_THRESHOLD` 可覆盖）/
  `intent_confidence_gate_evidence_only`（默认 True）/ `compound_split_enabled`。
- `src/agent/router.py`：`LLMRouter.confidence_gate_intercept`（门判定，仅作用于
  controller 执行带 conf≥0.70 且意图非 TEXT_CHAT）+ `LLMRouter.keyword_has_evidence`
  （与 NLUEngine OOD 门同口径的关键词佐证判定）。
- `src/core/controller.py:_try_ai`：执行带内命中门 → `_degrade_by_confidence_gate`
  （NLU 在场复用现有澄清追问机制；NLU 缺席落 TEXT_CHAT 兜底并提示不确定）。

### 默认值 0.98 的依据（threshold_curve.json，当前生产模型实测）

量化的硬约束：拦截压力集 conf≥0.9 错误的大多数，同时 eval 正确句误拦率 <3%。

| 口径 | 阈值 | conf≥0.9 错误拦截 | eval 正确句误拦 |
|---|---|---|---|
| evidence-only（默认） | **0.98** | BERT 1/4、TextCNN 1/7 | BERT 1/103=**0.97%**、TextCNN 0/94=**0.00%** |
| evidence-only | 0.99 | 同上 | BERT 4/103=**3.88%（违约）** |
| plain（对照） | 0.80–0.81 | **0/4**（唯一 <3% 可行区） | BERT 1.94–1.94%、TextCNN 6.38% |
| plain（对照） | 0.97–0.98 | BERT 2/4、TextCNN 4/7 | BERT 21–25%、TextCNN 24–27%（违约） |

- **选拐点规则**：evidence-only 口径下满足 <3% 误拦的最大 T（0.98 = 最后可行点；
  越过 0.99 即违约），同时该点是约束内最大拦截窗口。
- **负结果（如实报告）**：a11 报告的「conf≥0.9 错误 17 条的大多数」目标，
  纯置信阈值口径不可达——那批错误（当前模型复核 BERT 4 条中 3 条带完整关键词
  佐证、margin 0.87–0.99）与 eval 高置信正确句在 (text, conf, top2) 上不可分，
  任何 <3% 误拦的阈值都拦不到它们。曲线已量化该不可行域（plain 全段违约或零拦截）。
- **当前模型口径的系统级覆盖**（BERT）：conf≥0.9 压力集错误 4 条 = 置信门拦 1
  （无佐证拼音句「现在ruan件开的是哪个wenjian哦」0.9538）+ **分句兜底恢复 2**
  （均为 G1 复合句）+ 残余 1（「帮我放大一下原理图画布」→VISUAL 0.9857，画布类
  LOCAL_ONLY 措辞域，须模板批解决）。工程两项合计 3/4。
- 注：a11 报告 17 条（TextCNN 10 + BERT 7）基于旧模型；量化运行时 a12 训练批
  已重训（TextCNN 10:40 / BERT 10:46），drift（eval raw 预测不一致 BERT 8.04% /
  TextCNN 18.75%）如实记录于 threshold_curve.json，曲线全部按当前生产模型实测。

## 2) 复合句分句兜底

### 实装

- `src/agent/router.py`：`split_compound_input`（标点+强连接词切分，头部填充词/
  完成式前缀剥离，需 ≥2 子句且带复合信号；上限 5 子句）、`format_compound_reply`。
- `src/core/controller.py:_classify_compound_input`：`_try_ai` 内、整句意图路由前
  接线；分句逐句过 NLU，≥2 个不同意图 → 按序返回结构化子任务识别结果（各子句
  意图+置信+低于置信门标注不确定），由 Agent Loop/用户消化；同类 → 回落整句正常路由。

### 命中率提升（compound_split_results.json，BERT 生产路径）

| 集合 | n | 主意图命中 基线→分句 | 软命中 基线→分句 | 双意图命中 |
|---|---|---|---|---|
| G1（a11 stress，只读） | 20 | 0.700 → **0.950**（+25pp） | 0.900 → **1.000** | 0 → 15/20 |
| 自建复合句 | 12 | 0.833 → **1.000** | 0.917 → **1.000** | 0 → 8/12 |
| 合计 | 32 | 0.750 → **0.969** | 0.906 → **1.000** | 0 → 23/32 (0.719) |

- **eval 112 句误触发审计：触发 0 次、多意图行为改变 0 次**（触发需复合信号，
  纯标点枚举不触发）。
- 已知缺口（如实）：无连接词真复合句（G1 #2，1/20）不触发；conf≥0.9 桥接子集
  3 条全部主意图恢复（compound_split_results.json: conf09_bridge）。

## 3) 代码改动文件清单

| 文件 | 改动 |
|---|---|
| `src/config.py` | +NLUConfig（4 配置项，env 可覆盖）+ AppConfig.nlu 字段（+35 行） |
| `src/agent/router.py` | +复合句分句/格式化 + 置信门判定/佐证判定（+178 行） |
| `src/core/controller.py` | +_try_ai 两处接线 + _classify_compound_input + _degrade_by_confidence_gate（+81 行） |
| `tests/test_intent_gate_compound.py` | 新增回归测试 44 例（配置/门/分句/格式化/controller 集成） |

`src/ml/`、`data/` 零改动（并发训练批的改动非本代理所为）。

## 4) 测试结果

- 定向：`tests/test_intent_gate_compound.py` **44 passed**；相邻回归
  test_router / test_controller / test_controller_nlu / test_route_semantics /
  test_nlu_engine / test_agent_loop / test_boot 合计 **229 passed**。
- 全量 pytest：**1570 passed, 1 failed**（`test_golden_snapshot::test_golden_trigger_counts`，
  去耦电容检查 126 != 125）。
  **失败归因（非本代理）**：该测试锁定 78 板金样 DRC 触发数，计数依赖元件分类
  ML 权重（`_classify_component` → calibrated-first 加载）；并发 a12 训练代理于
  10:46 重写 `data/component_model_calibrated.pt`（data/calibration_report.json
  时间戳 10:46:29，`src/ml/calibrate.py` 亦有改动）→ 单板单元件分类翻转 →
  +1 触发。本代理改动仅 intent 路由三文件，与该路径零交集。按调度纪律如实记录，
  待训练批落定后由重定基流程同步 _SNAPSHOT。

## 5) 产物清单（engineering/）

| 文件 | 说明 |
|---|---|
| `threshold_curve.json` | 两模型 × {evidence_only, plain} × T∈[0.80,0.99] 步长 0.01 全曲线 + drift + 选拐点 |
| `gate_eval_records.json` | 238 句（stress 126 + eval 112）生产路径逐句引擎预测/置信/佐证 |
| `compound_split_results.json` | G1+新句 32 句基线/分句逐句明细 + eval 审计 + conf≥0.9 桥接 |
| `compound_eval_set.json` | 自建复合句 12 句（primary/secondary 标注） |
| `compound_split_report.md` | 分句兜底验证报告 |
| `build_threshold_curve.py` / `build_compound_split_eval.py` | 离线量化脚本（可重跑） |
| `logs/*.log` | 两脚本完整日志 + 补丁/修复脚本存档 |
| `subagent_summary.md` | 本文件 |

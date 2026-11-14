# A-13 意图批执行汇总（subagent · B 路：TextCNN 淘汰的工程落地）

- 执行日期：2026-11-14（09:35–10:00 +08:00）
- 工作目录：`C:\Users\ASUS\Desktop\eda_ai_assistant`；Python `.venv\Scripts\python.exe`；未装新依赖
- 任务：a13 B 路 —— 意图降级链由「BERT ONNX 主 → TextCNN torch 兜底 → embedding+关键词」改为「BERT ONNX 主 → char-SVC 后备(torch-free) → embedding+关键词」，正式退役 TextCNN 加载路径（「torch 不进 exe」红线收口）
- 授权边界遵守：仅改 `src/agent/nlu_engine.py`、`src/config.py`、`src/core/controller.py`（接线）、`src/ml/svc_predictor.py`（新增）、`tests/`、`README.md`、`docs/`；**未动** `src/ml/generate_nlu_data.py`（A 路改动，本批零接触）、`src/ml/train_intent_svc.py`、`data/models/intent_svc/`（只读）、`data/nlu_eval.json`、`src/agent/router.py`（禁改，门实现分置见 §2）、`eda_ai_assistant.spec`
- 所有数字取自报告 JSON / 日志（stdout+stderr 全量落盘 `logs/engineering_*`）

---

## 0) 关键发现（影响方案的两个实测事实）

1. **a13 前的既存缺陷（本批一并收口）**：`from ..ml.intent_bert import BertIntentPredictor` 经包路径导入会先执行 `src/ml/__init__.py` → `from .intent_classifier import ...` → 顶层 `import torch`。在 torch-less 运行时（exe，spec 不带 torch）里这一导入必然 ImportError——即 **exe 里 BERT 与 TextCNN 两条本地链实际都起不来**（A 路汇总异常-7 只提示了 SVC 侧，实测 BERT 侧同样受累；证明承载于 §测试 的 3 项纯净子进程断言与 `TestTorchIsolation`）。收口方式：运行时加载一律走 `nlu_engine._load_ml_module_by_path`（importlib 按文件路径，不触发父包 `__init__`）。
2. **SVC 原始 softmax 置信完全不可用**：eval112 + 压力四组共 238 句，softmax(decision) **无一句 ≥0.70**（各组 conf 全落 0.21–0.26 区间），直接接线会全部落 `MEDIUM_CONFIDENCE(0.40)` 关键词回退之下、SVC 路径形同虚设——margin 归一是必需项而非优化项。

## 1) 改动清单（git diff --numstat 实测）

| 文件 | 变更 | 内容 |
|---|---|---|
| `src/agent/nlu_engine.py` | +150/−39 | ① 常量块口径改写（`_SVC_MODEL_DIR` 新增，`_LOCAL_MODEL_PATH/_LOCAL_VOCAB_PATH` 删除）；② `_ml_module_dir()` + `_load_ml_module_by_path()` 按文件路径载入 helper（frozen-aware，_MEIPASS/src/ml 同款口径）；③ `SVC_MARGIN_SCALE_TAU=0.4` + `_svc_margin_conf()`（nlu_engine 侧 margin 归一）；④ `confidence_gate_intercept_svc()`（SVC 独立置信门判定，复用 `LLMRouter.keyword_has_evidence` 同源佐证口径）；⑤ `_init_local_model` 重写（BERT by-path → SVC by-path → None，TextCNN 分支整体移除，双检锁语义保留）；⑥ `classify` Step 0 接线（`local_char_svc*` 标签按 margin 归一替换置信，BERT softmax 口径不动） |
| `src/config.py` | +14/−0 | `NLUConfig.intent_confidence_gate_svc`（默认 0.90，env `NLU_CONFIDENCE_GATE_THRESHOLD_SVC`），docstring 附量化依据；`intent_confidence_gate=0.98`（BERT 主路径）不动 |
| `src/core/controller.py` | +26/−4 | `_try_ai` 整句门与 `_classify_compound_input` 分句门两处按 `debug["model"]` 分流：`local_char_svc*` → `confidence_gate_intercept_svc`（0.90），其余 → `LLMRouter.confidence_gate_intercept`（0.98 语义不动）；`warm_up_models` 注释口径更新 |
| `src/ml/svc_predictor.py` | 新增 125 行 | char-SVC 运行时唯一入口（torch-free，仅 numpy/joblib；sklearn 经 joblib 反序列化隐式需要）。`SvcIntentPredictor.from_path` 产物缺失/依赖缺失返回 None（引擎降级，勿抛出）；`classify` 契约与 BertIntentPredictor 对齐，debug 增带 `margin_top`（dec_top1−dec_top2）+ `dec_top_two`。训练侧同类在 `src/ml/train_intent_svc.py`（A 路产物，只读未动），本模块为运行时独立实现 |
| `tests/test_nlu_fallback_chain.py` | 新增 488 行 / 26 例 | 见 §测试 |
| `tests/test_intent_classifier.py` | +6/−5 | 引擎集成测试后备标签 `local_textcnn` → `local_char_svc`，产物守卫同步 |
| `README.md` | +7/−3 | 架构树 nlu_engine / ml 两条模型链口径 + 测试计数 1527→1596+ |
| `docs/意图模型链_a13_2026-11-14.md` | 新增 51 行 | 退役口径（a12 五集判定 + a13 工程落地）、延迟数字、产物留档与回滚说明 |

**TextCNN 产物处置（按调度要求）**：`data/intent_model.pt`、`data/intent_model_calibrated.pt`、`data/vocab.json` 全部保留未删（留档可回滚）；`src/ml/intent_classifier.py` / `train_intent.py` / `calibrate.py` 保留（训练/校准侧，不在运行时加载路径）。运行时哨兵回归证明 `IntentPredictor.from_path` 不再被任何加载路径调用（§测试-4）。

## 2) 降级链行为表

| 场景 | 行为 | 验证（全绿） |
|---|---|---|
| BERT 产物在场（常态） | rbt3 ONNX 主路径，softmax 置信 + 0.98 门语义不动 | 冒烟 [1]（`logs/engineering_chain_smoke.log`：5 句全 local_bert_onnx，画布句 LOCAL_ONLY 0.9312 与 A 路报告一致）；纯净子进程断言整链 sys.modules 无 torch |
| BERT 缺产物/缺依赖 | char-SVC 后备生效，margin 归一置信 ∈[0.5,1.0)，独立门 0.90 | 冒烟 [2]（RULE_CHECK 0.9517 / 画布句 LOCAL_ONLY 0.9285；拼音句 conf 归一 0.6666<0.9 且无佐证 → 引擎 OOD 压回 → TEXT_CHAT 兜底）+ `test_bert_missing_svc_active` |
| SVC 产物缺失（BERT 在场） | BERT 不受影响 | `test_svc_missing_bert_main_active` |
| 两者全缺 | embedding+关键词兜底（无 local_* 标签） | 冒烟 [3] + `test_both_missing_falls_to_embedding_keyword` |
| SVC 生效时 torch | 全程不加载（BERT 主链同样 torch-free） | 3 个纯净子进程断言（svc by-path / BERT 主链 / BERT 缺失→SVC 链） |
| TextCNN | 不在任何加载路径 | `test_textcnn_never_loaded_in_chain`（`IntentPredictor.from_path` 哨兵抛错断言） |

门分流口径：`router.py` 本批禁改，SVC 独立门实现置于 nlu_engine（`confidence_gate_intercept_svc`，与 router 门同构：evidence-only、执行带 0.70、TEXT_CHAT 豁免，仅阈值来源不同），controller 两处调用点按 `debug["model"]` 前缀分流；`+keyword_fallback` 等后缀标签同属 SVC 会话口径。

## 3) SVC 置信量化（eval112 + 压力四组，真实 NLUEngine 管线）

产物：`engineering/svc_margin_explore.json`（predictor 级 margin 分布）、`engineering/svc_gate_curve.json` + `gate_eval_records.json`（引擎级 τ×T 门曲线，a12 build_threshold_curve 同口径），脚本 `engineering/eng_svc_margin_explore.py` / `eng_gate_curve.py`，日志 `logs/engineering_svc_margin_explore.log` / `engineering_gate_curve.log`。

### 3.1 归一口径

`conf = sigmoid(margin / tau)`，margin = decision_function top1−top2 ≥ 0 ⇒ conf ∈ [0.5, 1.0)（空输入 0.0）。尺度 **tau=0.4**（nlu_engine 侧 `SVC_MARGIN_SCALE_TAU`，实现落位在引擎而非加载器，便于与 OOD 门/置信分层同处一地）。margin 对正确/错误分离度好：eval112 正确句 margin p50=0.87/p95=1.77，错误句 p50=0.18/p95=0.41。

### 3.2 τ 扫描（引擎级，T 维度单独扫）

| tau | 引擎 eval acc | stress 带(错误) | conf≥0.9 直通错 | knee T（误拦<3% 最大可行） |
|---|---|---|---|---|
| 0.3 | 0.8750 | 84 (7) | 3 | 0.96 |
| **0.4** | **0.8571** | **70 (4)** | **1** | **0.93** |
| 0.5 | 0.8393 | 64 (4) | 1 | 0.91 |
| 0.7 | 0.8125 | 47 (3) | 0 | 0.99 |
| 1.0 | 0.8036 | 31 (1) | 0 | 0.99 |

选 **tau=0.4**：执行正确句 76（eval，各 τ 次高）、带内错误压制到 4、conf≥0.9 直通错仅 1（tau=0.3 为 7 错/3 直通，风险大；tau≥0.7 大量正确句被 OOD 压回、后备形同虚设）。

### 3.3 门行为曲线（evidence-only，误拦分母=引擎判对句）

**BERT 主（a13 产物，对照基线）**：eval acc 0.9196（103/112），带 97（错 8），conf≥0.9 错 4 条：

| T | eval 误拦 | stress 错拦 | conf≥0.9 拦 | 执行错误 |
|---|---|---|---|---|
| 0.90 | 0 (0.00%) | 0/8 | 0/4 | 8 |
| 0.95 | 1 (0.97%) | 1/8 | 1/4 | 7 |
| **0.98（现行默认）** | **4 (3.88%)** | **1/8** | **1/4** | **7** |
| 0.99 | 5 (4.85%) | 1/8 | 1/4 | 7 |

**SVC 后备（tau=0.4）**：引擎 eval acc 0.8571（96/112），带 70（错 4），conf≥0.9 错 1 条（0.9477）：

| T | eval 误拦 | stress 错拦 | conf≥0.9 拦 | 执行错误 |
|---|---|---|---|---|
| **0.90（选定默认）** | **0 (0.00%)** | **0/4** | **0/1** | **4** |
| 0.93 | 2 (2.08%) | 0/4 | 0/1 | 4 |
| 0.95 | 4 (4.17%) | 0/4 | 0/1 | 4 |
| **0.98** | **7 (7.29%)** | **0/4** | **0/1** | **4** |
| 0.99 | 9 (9.38%) | 0/4 | 0/1 | 4 |

### 3.4 结论与理由

- **0.98 语义在 margin 归一后不可沿用**：tau=0.4 下 T=0.98 误拦 7/96=7.29% 违约 <3% 约束，且压力带错误拦截为 0/4——两个目标同时更差。故给 SVC 路径独立默认 **`intent_confidence_gate_svc = 0.90`**。
- **0.90 = 引擎 OOD 压回边界**：SVC 归一置信 <0.9 且无佐证的句子已被引擎 OOD 门压回关键词路径，控制器层门窗口 [0.9, T) 内**没有任何可拦错误**（5 条带内错误全部带关键词佐证直通，其中 1 条另有 conf≥0.9 直通）——T>0.90 只净增误拦、拦截收益恒为 0，故 0.90（=门不再加拦）支配 a12 knee 规则机械外推的 0.93（0.93 多误拦 2 句、拦截 0 错）。风险控制由引擎 OOD 压回 + 佐证规则承担，与 BERT 主路径同一引擎层语义。
- **执行面**（tau=0.4, T=0.90）：eval 正确句执行 76/112（BERT 主 85/103），eval+stress 带内执行错误合计 5（eval 1 + stress 4，全部带佐证），执行正确/错误 ≈ 142/5；误拦 0。SVC 后备可用性为主路径的 ~89%（eval 正确句执行 76 vs 85，同分母 112），符合「后备」定位。
- **BERT 主路径 0.98 不动（按调度），漂移如实记录**：a13 模型上 0.98 误拦 4/103=3.88%（a12 拍板时为 1/103=0.97%，knee 从 0.98 移至 0.97），属 a13 A 路模型换代效应（eval 回落 2.7pp 同源），非本批工程回归，供主代理验收裁量。
- 高置信错口径备注：a13 A 路报告「SVC conf≥0.9 合计 0」为 softmax 原始口径；margin 归一口径下为 1 条（G1「给我讲讲LDO和DCDC…推荐一颗LDO」→COMPONENT_LOOKUP 0.9477，带佐证直通执行）。

## 4) 测试结果（全绿）

| 范围 | 结果 |
|---|---|
| 新回归 `tests/test_nlu_fallback_chain.py`（26 例：torch 隔离 4 / 降级链行为 4 / margin 归一 4 / SVC 独立门 5 / controller 分流 5 / svc_predictor 契约 4） | **26 passed** |
| 定向 9 文件（fallback_chain/nlu_engine/intent_classifier/intent_gate_compound/controller_nlu/route_semantics/router/confidence_calibration/component_classifier） | **266 passed**（`logs/engineering_pytest_targeted.log`） |
| 全量 `pytest -q` | **1597 passed / 0 failed**（70.54 s，`logs/engineering_pytest_full.log`；批次前基线 1571，净增 26 = 新文件例数） |
| 金样快照 `tests/test_golden_snapshot.py` | **1 passed，无漂移**（NLU 侧改动与规则引擎无交集，未动 `_SNAPSHOT`，未触发 git stash 流程） |
| torch 隔离断言 | 纯净子进程 3 项全过：svc by-path 加载、BERT 主链、BERT 缺失→SVC 后备链，sys.modules 均无 torch |

## 5) 异常与偏差记录（全量如实）

1. **量化脚本双重归一坍缩（本批最重要的过程异常）**：`eng_gate_curve.py` 首跑（引擎接线实现之前）τ 各档数字正常；引擎实现落地后重跑，所有 τ 档数字坍缩为 tau=0.4 一档——原因是生产引擎 `classify` Step 0 的固定 tau=0.4 归一与脚本 wrapper 的可变 tau 归一**叠加**。修正：wrapper 把 `margin_top` 改名 `margin_top_sweep` 让引擎跳过二次归一（脚本注释已注明）；修正后 tau=0.4 档与生产引擎行为逐句等价（交叉验证一致），τ 扫描恢复区分度。**决策表（§3.2/3.3）以修正后数据为准；tau=0.4 行在修正前后完全一致，选型结论未受影响。**
2. `eng_gate_curve.py` 首版 `eval_execute_n` 字段误写 `>=0.99` 占位口径 → 当场修正为「band 内且带佐证或 conf≥0.90（T=0.90 等效）」并重新生成 JSON；一处无效果断言行（`assert ... or True`）改为说明注释。
3. `svc_predictor.py` 首版 softmax 输出维度索引错误（`(1,10)` 数组按 10 索引），margin 探索脚本首跑即暴露，当场修复；`float(max(prob))` 残留笔误同步清理为与 A 路一致的 `top_two[0][1]` 口径。
4. bash heredoc 反斜杠折叠导致测试文件补丁两次注入失败（unterminated string literal），改用补丁脚本文件落盘 + `chr()` 拼接修复；仅工程脚本/测试文件受影响，源码逻辑零波及（补丁脚本留档 `logs/engineering_patch_*.py`）。
5. **BERT 主路径 0.98 漂移**（§3.3）：按调度「不动」，如实记录，见上。
6. **exe 打包侧待办（超出本批授权，spec/requirements 未改）**：SVC 后备在 exe 生效需 (a) `eda_ai_assistant.spec` datas 增加 `data/models/intent_svc/{vectorizer.joblib, model.joblib}`；(b) 运行时栈含 scikit-learn + joblib（`requirements.txt` 现无 sklearn/joblib；numpy 经 chromadb/pandas 传递在场）。缺失时 SVC 段优雅降级 embedding+关键词（`from_path` 返回 None / ImportError 捕获），不致命。建议下批打包验证时一并处理。
7. 冒烟 [3] 显示 embedding 初始化 401（无 API key）→ 关键词兜底正常，属预期环境行为。

## 6) 产物清单（本批新增/改动，均 git 可见）

- 改动：`src/agent/nlu_engine.py`、`src/config.py`、`src/core/controller.py`、`tests/test_intent_classifier.py`、`README.md`
- 新增：`src/ml/svc_predictor.py`、`tests/test_nlu_fallback_chain.py`、`docs/意图模型链_a13_2026-11-14.md`
- 批次自留档（`experiment_results/a13_intent_2026_11_14/`）：`engineering/`（eng_svc_margin_explore.py/.json、eng_gate_curve.py、svc_gate_curve.json、gate_eval_records.json、engineering_subagent_summary.md 本文件）、`logs/engineering_*` 共 10 文件（5 日志：margin_explore / gate_curve / chain_smoke / pytest_targeted / pytest_full；5 脚本：两个量化脚本源 + 冒烟源 + 4 补丁脚本源，自留档）

## 7) 遗留问题（建议下批）

1. exe 打包侧接线（§5-6）：spec datas + sklearn/joblib 运行时依赖 + 打包后真机验证 SVC 后备链。
2. BERT 主路径 0.98 在 a13 模型上的漂移（3.88%>3% 约束）：建议主代理结合 a12 knee 口径裁量是否随模型换代重定基（本批按调度未动）。
3. `confidence_gate_intercept_svc` 与 router 门实现分置两处（router 禁改所致）：若后续批次放开 router.py，可合并为带阈值参数的单一实现。
4. G1 复合句族在 SVC 后备下带内错误 3 条（`打开设置面板…导出报告`→REPORT_GEN 等复合表述）：复合句依赖分句兜底（a12 已上线），SVC margin 归一对复合句第一子句的判别力有限，属 C=0.25 强正则的已知特性（A 路汇总遗留-5）。

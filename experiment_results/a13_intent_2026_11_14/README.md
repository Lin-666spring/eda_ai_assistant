# A-13 意图批 —— F6/F7 模板两族 + TextCNN 退役（A 路训练 / B 路工程，串行）

日期：2026-11-14 ｜ A 路 ml-trainer（模板/重训/SVC 固化）→ 主代理验收 → B 路 ml-trainer（降级链改造/torch 隔离/SVC 门量化）｜ 验收与归档：主代理（全量 1597 passed 复跑确认）

## 结果一览（vs a12）

| 项 | a12 | a13 | Δ |
|---|---|---|---|
| 模板 | 544 | **570** | +26（F6 核查对照 + F7 画布复合名词） |
| eval112 BERT | 0.9464 | 0.9196 | −2.7pp（摆钟反拉，见 ANALYSIS） |
| eval112 char-SVC | 0.9196 | 0.9196 | 持平 |
| G4 边界 BERT | 0.8056 | **0.9167** | +11.1pp；**Pair B 0.67→1.00** |
| 「画布+原理图」句 | 双模型高置信错 | 双模型 **LOCAL_ONLY** | BERT 0.9312 / SVC 0.314→LOCAL_ONLY |
| G1 复合 BERT | 0.7000 | 0.7500 | +5pp |
| 降级链 | BERT→TextCNN(torch)→关键词 | **BERT→char-SVC(torch-free)→关键词** | TextCNN 退役，torch 红线收口 |
| SVC 置信门 | — | **margin tau=0.4 + 门 0.90** | 独立于 BERT 主路径 0.98 |
| 全量测试 | 1571 | **1597** | +26 降级链回归 |
| 金样快照 | 126（重定基） | **零漂移** | ComponentClassifier T=0.5987 精确复现 |

## 双路关键产出

**A 路**（subagent_training_summary.md）：F6 参数核查对照族与 F5 配平（修 G4 Pair B）+ F7「{对象}画布」族（修共现句）；BERT 重训（best ep12/val 0.9591，ONNX parity 1.0）+ ComponentClassifier 重算；SVC 固化 `data/models/intent_svc/`（C=0.25，joblib，torch-free 加载器纯净验证）；泄漏/碰撞预检全零（预检拦截 1 处 stress 逐字碰撞并回滚改措辞）。

**B 路**（engineering_subagent_summary.md）：
- 降级链重写 `nlu_engine.py`：BERT by-path → char-SVC by-path → embedding+关键词；`_load_ml_module_by_path` 绕过 `src/ml/__init__.py` 的 torch 副作用——**顺带修复既存缺陷：此前 torch-less 运行时（exe）下包路径导入会连 BERT 一起拖死，NLU 模型实际全不可用**。
- SVC margin 归一（tau=0.4）为必需项（原始 softmax 全五集无一句 ≥0.70）；独立门 0.90=引擎 OOD 边界（误拦 0/96；0.98 口径在 SVC 上误拦 7.29% 且拦 0 错，不可沿用）；BERT 主路径 0.98 未动。
- 新增 `src/ml/svc_predictor.py`（torch-free 运行时 125 行）、`tests/test_nlu_fallback_chain.py`（26 例：三段降级/纯净子进程无 torch 断言/门行为）、`docs/意图模型链_a13_2026-11-14.md`。
- TextCNN 产物（intent_model.pt 等）留档不删，代码零加载（哨兵断言）。

## 主代理验收记录

- git 核验两路改动均在授权范围（A：data 产物+generate_nlu_data +39；B：nlu_engine/config/controller/svc_predictor/新回归+README/docs）；禁改项（router.py、A 路产物、nlu_eval.json、spec）零接触。
- 全量 pytest -q 主代理复跑：**1597 passed / 0 failed**（69.7s）；金样零漂移，`_SNAPSHOT` 未动。
- 摆钟决策与 eval112 回落归因见 [ANALYSIS_2026-11-14.md](ANALYSIS_2026-11-14.md)：**停止 F5/F6 对摆**，查询↔核查模糊带收敛于 evidence-only 门兜底。

## 遗留问题（a14 输入）

1. **BERT 主路径门 0.98 需重量化**：a13 模型换代后误拦 3.88%（a12 时 0.97%），阈值证据基础已变，建议 a14 跑 BERT gate_curve 后统一重定；
2. **exe 打包收口**：spec 需加 data/models/intent_svc 产物与 sklearn/joblib 运行时依赖（缺失时优雅降级已具备）；
3. 摆钟残余/双意图输出层：见 ANALYSIS 遗留节（推荐接受工程兜底为终态，写入论文口径）。

## 回滚

baseline/（A 路被改产物全套 + generate_nlu_data.py.before）；B 路改动 git 可回退（nlu_engine/config/controller/tests）；TextCNN 产物未删可恢复旧链；SVC 门阈值 env 可覆盖（NLU 配置）。

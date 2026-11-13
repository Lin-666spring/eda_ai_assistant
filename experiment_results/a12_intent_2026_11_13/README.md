# A-12 意图批 —— 模板五族 + 校准改进 + TextCNN 去留 + 工程侧置信门/分句兜底

日期：2026-11-13 ｜ 双路并行：A 路 ml-trainer（模板/重训/校准/SVC 对比）、B 路 ml-trainer（置信门/分句兜底工程侧）｜ 验收与重定基：主代理

## 结果一览

| 项 | a11 基线 | a12 | Δ |
|---|---|---|---|
| 模板 | 457 | **544** | +87（五族纯追加） |
| eval112 TextCNN | 0.8661 | **0.8929** | +2.7pp |
| eval112 BERT | 0.9375 | **0.9464** | +0.9pp |
| G1 复合 BERT | 0.50 | 0.70 | +20pp（分句兜底再至 0.95 主命中） |
| G3 未见表述 BERT | 0.725 | 0.85 | +12.5pp |
| LOCAL_ONLY eval | 8/11 | **11/11** | 补族见效 |
| 高置信错(conf≥0.9) | 17 | 7 | 双模型合计 |
| IntentClassifier ECE | 0.0488(恶化) | **0.0160** | 二次选 T 趋势反转 |
| 复合句主意图命中(系统级) | 0.70 | **0.95** | B 路分句兜底 |
| 全量测试 | 1527 | **1571 passed** | +44 例门/分句回归 |

## 金样重定基记录（主代理执行）

`tests/test_golden_snapshot.py`：去耦电容检查 125→**126**（+1），唯一漂移。
归因：A 路 ComponentClassifier 温度重选 T 0.6687→0.5987（NLL 邻域 ECE 二次选择，ECE→0.0193）→ 元件分类口径微变 → 1 例新增去耦触发。78 板其余规则零漂移，规则异常 0。已同步 `_SNAPSHOT` 并在本文件留档。

## 双路关键产出

**A 路**（subagent_training_summary.md）：五族模板全落地零碰撞；重训双模型；校准二次选 T（IntentClassifier T=0.4965/ECE 0.0160、BERT T=0.96/ECE 0.0380、ComponentClassifier T=0.5987/ECE 0.0193）；**TextCNN vs char-SVC 五集对比 0 胜 1 平 4 负（eval 0.8929 vs 0.9196，SVC 快 2 个数量级）→ 建议淘汰**。

**B 路**（engineering/subagent_summary.md）：
- OOD 置信门默认 **0.98（evidence-only 口径）**：eval 误拦 BERT 0.97%/TextCNN 0%；压力高置信错拦截 1/4+1/7。**负结果如实入档**：纯置信阈值无解（17 条旧高置信错中 16 条带完整关键词佐证，与正确句在 (text,conf,top2) 不可分）——置信门只能拦"无佐证"子集，根治靠模板批（A 路已把高置信错 17→7）。
- 复合句分句兜底：主意图命中 0.70→0.95（G1）/0.833→1.00（自建 12 句），双意图同中 23/32，eval 误触发 0。系统级 4 条压力高置信错=门拦 1+分句恢复 2+残余 1。
- 代码：src/config.py +NLUConfig、router +split_compound_input/confidence_gate_intercept、controller 两处接线；+44 例回归测试。

## 遗留问题（a13 输入）

1. **TextCNN 淘汰落地**：判定已成（五集全败），需工程批改模型加载/降级链（BERT 主 → SVC 后备 → 门+TEXT_CHAT 兜底），含 ONNX/延迟/文档口径；
2. BERT G4 Pair B 回退（参数查询族反向拉走 RULE_CHECK 核查句 1.00→0.67）：需「核查/余量」对照模板；
3. 「画布+原理图」共现句残余高置信错（工程侧 3/4 已覆盖，剩 1 条须模板）；
4. B 路记录的模型 drift（量化期模型被 A 路并发重训 8%/18.75%）——双路并行的时间耦合已入档，后续含工程的批次建议 A 完成后再跑 B。

## 回滚

baseline/（a11 全套意图产物 + generate_nlu_data.py）；工程侧改动见 engineering/logs/ 补丁存档；金样重定基可按本 README 记录回退 126→125。

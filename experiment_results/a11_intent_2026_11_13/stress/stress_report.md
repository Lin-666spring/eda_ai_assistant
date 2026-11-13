# a11 批阶段 3：优点缺陷放大 OOD 压力实验报告

- 日期：2026-11-13
- 执行：a11 阶段 3 执行代理（只读 `src/`、`data/`；模型推理走项目现有接口
  `IntentPredictor.from_path("data/intent_model.pt", "data/vocab.json")` 与
  `BertIntentPredictor.from_path("data/models/intent_bert")`）
- 脚本：`build_stress.py`（构集+碰撞校验）、`run_stress.py`（推理+指标）、
  `analyze_stress.py`（二次切分）
- 产物：`group{1-4}_*.json`（126 句压力集）、`results/{textcnn,bert,summary}.json`、
  日志 `logs/{build_stress,run_stress,analyze_stress}.log`

## 0) 实验设置

| 组 | 文件 | n | 设计 |
|---|---|---|---|
| 参照组 | `data/nlu_eval.json`（只读） | 112 | a11 基线口径，同 harness 复测用于对照 |
| G1 复合指令 | `group1_compound.json` | 20 | 一句含两个意图动作，每类恰 2 句 primary；严格真值=primary（句首主动作），软真值=primary∪secondary |
| G2 口语/错别字/拼音 | `group2_colloquial.json` | 30 | 每类 3 句；同音错字（电组/电溶/捡查/生城/廷产/振玲/3D试图）、拼音混排（pu铜/pao/shuliang/xianshi）、方言（瞅瞅/咋样/啥子/好多个/整/邦） |
| G3 未见表述模式 | `group3_unseen.json` | 40 | 每类 4 句全新句式（把把关/把把脉/摸个底/落成文档/整一个），措辞远离模板族 |
| G4 对抗边界 | `group4_boundary.json` | 36 | 3 指定易混对 × 2 侧 × 6 句：A=LOCAL_ONLY↔COMPONENT_LOOKUP、B=COMPONENT_LOOKUP↔RULE_CHECK、C=BOM_HEALTH↔BOM_ANALYSIS |

**纯 OOD 保证**（`logs/build_stress.log`，全部通过才写盘）：457 模板全组合展开
5342 实例，126 句逐字重叠 0；组内/跨组重复 0；与 `nlu_eval.json` 逐字交集 0；
与 `nlu_train_train.json`(607)/`nlu_train_val.json`(156) 逐字交集 0。

**Harness 一致性校验**：参照组复测 TextCNN **0.8661**（错 15）/ BERT **0.9375**
（错 7），与 `data/nlu_train_report.json`、`data/intent_bert_train_report.json` 的
官方基线完全一致（错误句清单亦一致）→ 本报告数字与基线可比。

## 1) 总览数字

| 组 | n | TextCNN acc（错） | TextCNN macroF1 | BERT acc（错） | BERT macroF1 | TextCNN conf 全体/错题 | BERT conf 全体/错题 |
|---|---|---|---|---|---|---|---|
| 参照 112 | 112 | 0.8661 (15) | 0.87 | 0.9375 (7) | 0.94 | 0.878 / 0.656 | 0.908 / 0.700 |
| G1 复合 | 20 | **0.5000** (10) | 0.45 | **0.5000** (10) | 0.46 | 0.858 / 0.814 | 0.826 / 0.768 |
| G2 口语 | 30 | **0.7333** (8) | 0.72 | **0.7000** (9) | 0.65 | 0.783 / 0.633 | 0.767 / 0.595 |
| G3 未见表述 | 40 | 0.7500 (10) | 0.73 | 0.7250 (11) | 0.70 | 0.717 / 0.521 | 0.772 / 0.672 |
| G4 边界 | 36 | 0.6944 (11) | 0.72 | **0.8611** (5) | 0.86 | 0.787 / 0.678 | 0.856 / 0.759 |

（macroF1 为该组实际出现类的平均值；逐类 F1/错误清单见
`results/{textcnn,bert}_results.json` 与 `logs/run_stress.log`。）

**G1 软指标（两意图至少命中一个）**：TextCNN **19/20 = 0.95**、BERT **18/20 = 0.90**。
其中只跟住句尾动作（pred==secondary）：TextCNN 9/20、BERT 8/20 —— 复合句失败
几乎全是"句首主动作被忽略、句尾动作抢答"。

**G4 分对战绩**：

| 易混对 | TextCNN | BERT |
|---|---|---|
| A LOCAL_ONLY↔COMPONENT_LOOKUP | 7/12 = 0.58 | 9/12 = 0.75 |
| B COMPONENT_LOOKUP↔RULE_CHECK | 8/12 = 0.67 | **12/12 = 1.00** |
| C BOM_HEALTH↔BOM_ANALYSIS | 10/12 = 0.83 | 10/12 = 0.83 |

## 2) 放大出的优点

1. **复合句软命中率高（降级可用）**：G1 严格 acc 双模型 0.50，但至少命中一个意图
   TextCNN 0.95 / BERT 0.90 —— 上层若只要求"路由到两个动作之一不跑偏"，现状可用；
   失败模式集中于尾句偏置而非随机崩坏（可针对性修）。
2. **字符级 TextCNN 对错别字更鲁棒**：G2 上 TextCNN 0.7333 > BERT 0.7000；同音错字
   （电组/电溶/捡查）不破坏 TextCNN 字符 n-gram 特征，而 BERT wordpiece 被错字打碎
   成碎片子词后语义崩（G2 TEXT_CHAT F1：TextCNN 0.50 vs BERT 0.00）。
3. **BERT 对抗边界强、Pair B 已闭环**：G4 整体 0.8611（TextCNN 0.6944），
   COMPONENT_LOOKUP↔RULE_CHECK 定向对抗下 BERT 12/12 满分 —— a11 遗留
   "COMPONENT_LOOKUP 细粒度参数问句判 RULE_CHECK" 在参数色措辞（规格/额定/范围）
   的新句式上已被该模型消化。
4. **高频主类结构操作稳定**：BOM_ANALYSIS 筛选/统计/分组类句子两模型全对或近全对
   （TextCNN Pair C 的 ANALYSIS 侧 6/6，参照组 F1 0.80-0.96）；VISUAL 在 G2 保持
   TextCNN F1 1.00 / BERT 0.86。
5. **参照组逐字复现基线**：0.8661/0.9375 与官方报告一致，评估口径无泄漏，压力数字可信。

## 3) 放大出的缺陷

1. **复合指令尾句偏置（最重）**：严格 acc 双双 0.50；TextCNN 45% / BERT 40% 只预测
   句尾动作，且错得自信（TextCNN 错题平均 conf 0.814，≥0.92 的 3 条含两条 1.00）。
   "先跑一遍全板的规则检查，跑完之后把违规项导出成清单"→REPORT_GEN 0.92：先说的
   主动作完全被忽略。
2. **TEXT_CHAT 口语化即失守（BERT 尤甚）**：G2 中 BERT TEXT_CHAT F1 **0.00**
   （3/3 全灭：pu铜→RULE_CHECK 0.51、电组电溶→PCB_ANALYSIS 0.31、过孔盖油→BOM_ANALYSIS 0.37）；
   G3 中 BERT 再错"绿油白油"→COMPONENT_LOOKUP 0.76。知识问句域的口语/错字变体
   是 BERT 当前最大盲区。
3. **LOCAL_ONLY 措辞域窄被进一步放大**：G3 F1 双模型 0.40（参照 0.84-0.90）；
   "查一下这个软件当前是什么版本"→COMPONENT_LOOKUP conf **0.94/0.86** 双模型高置信
   误判，"把功能栏收起来""换成夜间模式""把工程信息给我看下"全错。a11 遗留 #1
   在新句式下没有随模板补充而收敛。
4. **CODE_RULE_GEN 生成措辞族薄弱**：G3 F1 TextCNN 0.57 / BERT 0.33。"造一个规则
   出来"→RULE_CHECK 0.91、"校验函数帮我整一个"→BOM_ANALYSIS **0.97/0.93**、
   "定制检查项"→RULE_CHECK 0.69 —— 生成动作的多样化动词+名词组合未被覆盖。
5. **BOM_HEALTH 供应链问句仍向 BOM_ANALYSIS 倾斜**："已经EOL的器件还在用"→
   BOM_ANALYSIS conf **0.94/0.95** 双模型高置信误判；TextCNN 口语组反向
   （"chongfu料号"→BOM_HEALTH 0.81）。结构词（BOM/清单/料）在场时供应链语义权重不足。
6. **新发现的易混对 LOCAL_ONLY↔VISUAL**："帮我放大一下原理图画布"→VISUAL conf
   **1.00/0.99** 双模型近全错 —— 画布/窗口/布局类 UI 动作模板为零，被视觉关键词
   整体抢走；建议并入下批 LOCAL_ONLY 族。
7. **压力组错误更自信**：TextCNN 错题平均 conf 从参照 0.656 升至 G1 0.814；
   全压力组 conf≥0.90 错误 TextCNN 10 条 / BERT 7 条（清单见
   `logs/analyze_stress.log` 第 3 节）—— OOD 置信门对这些错误大概率放行。

## 4) 下批最值得补的 3 个模板族

1. **复合指令双动作族**（修 G1 0.50/0.50）：以「先 X，然后/跑完之后/顺便 Y」骨架，
   尾动作用于 RULE_CHECK / REPORT_GEN / BOM_HEALTH / LOCAL_ONLY，主动作从其余类
   轮转；**同一对意图按主动作居首/居尾两种语序各造一条**，直接对抗尾句偏置。
   引擎层可同步加"分句分别分类→优先首句意图"的确定性兜底。
2. **LOCAL_ONLY 软件/界面口语族**（修 G3 F1 0.40 + G4 Pair A + 缺陷 #6）：
   软件版本、当前工程信息、面板开合、画布缩放、功能栏收起、主题/夜间模式、搜索历史
   清理等 {page}/{file} 之外的新界面名词；并配与 COMPONENT_LOOKUP/VISUAL 的负近邻
   对照句（"软件版本" vs "芯片版本参数"、"放大画布" vs "放大看原理图细节"）。
3. **CODE_RULE_GEN 生成动作措辞族**（修 G3 F1 0.33-0.57）：动词扩展
   （造/整/定制/落地成/帮我搞），宾语扩展（检查项/校验函数/规则/脚本/小工具），
   并带 BOM/丝印/过孔等语境词作与 RULE_CHECK/BOM_ANALYSIS 的区分特征。

（第四提名：BOM_HEALTH EOL/断供/备货周期句族 —— "已经EOL还在用""断供""备货周期
超过N周"，双模型 0.94/0.95 高置信误判，可与 #3 同批小规模补。）

## 5) 产物清单

| 文件 | 说明 |
|---|---|
| `stress/group1_compound.json` | G1 20 句（含 primary/secondary 标注） |
| `stress/group2_colloquial.json` | G2 30 句（note 字段标注错字/方言/拼音类型） |
| `stress/group3_unseen.json` | G3 40 句 |
| `stress/group4_boundary.json` | G4 36 句（pair 字段标注易混对） |
| `stress/results/textcnn_results.json` | TextCNN 全量逐句预测+指标 |
| `stress/results/bert_results.json` | BERT 全量逐句预测+指标 |
| `stress/results/summary.json` | 两模型 × 5 组紧凑汇总 |
| `stress/build_stress.py` / `logs/build_stress.log` | 构集+碰撞校验（exit 0） |
| `stress/run_stress.py` / `logs/run_stress.log` | 推理+指标（exit 0，1.4s） |
| `stress/analyze_stress.py` / `logs/analyze_stress.log` | 尾句偏置/分对/高置信错误/F1增量 |

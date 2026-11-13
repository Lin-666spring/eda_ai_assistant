# A-12 意图批执行汇总（subagent）

- 执行日期：2026-11-13（10:20–11:05 +08:00）
- 工作目录：`C:\Users\ASUS\Desktop\eda_ai_assistant`
- Python：`.venv\Scripts\python.exe`；未装新依赖
- 任务：a11 终版调度（§四c）落地 —— 补模板五族 + 两模型重训（best-epoch）+ 重跑四压力组 + 校准 NLL 邻域 ECE 二次选择 + TextCNN vs SVC 去留判定 + 全量测试
- 评估集固定 a11 `data/nlu_eval.json` 112 句，**未重建、未修改**；压力四组复用 a11 stress 126 句原句，**未修改**
- 所有数字取自报告 JSON 与日志（stdout+stderr 全量落盘 `logs/`），未挑 seed（生成/训练均 seed 42）
- 旧产物备份：`baseline/`（225 MB，含被改全部产物原样拷贝 + 3 个脚本 .before 副本，可回滚）

---

## 0) 备份清单（baseline/data/）

intent_model.pt、intent_model_calibrated.pt、vocab.json、nlu_train_train.json(1391)、nlu_train_val.json(156)、nlu_train_report.json、intent_bert_train_report.json、calibration_report.json、component_model_calibrated.pt、models/intent_bert/(4 文件)、models/rbt3_finetuned/(3 文件)；脚本副本 logs/a12_{generate_nlu_data,calibrate,train_intent_bert}.py.before。

## 1) 模板补齐（+87 条，457 → 544；唯一授权改动 `src/ml/generate_nlu_data.py`）

补丁方式：8 个唯一锚点纯追加（`logs/a12_apply_template_augment.py`），逐行子序列核验语义 0 删除，git diff **133 insertions(+), 0 deletions**。

| 族 | 落位 | 条数 | 要点 |
|---|---|---|---|
| F1 复合指令双动作族 | PCB/RULE/BOM×2/COMPONENT/VISUAL | **36** | 6 组合对（PCB+RULE_CHECK、BOM_ANALYSIS+BOM_HEALTH、COMPONENT_LOOKUP+TEXT_CHAT、RULE_CHECK+REPORT_GEN、BOM_HEALTH+REPORT_GEN、VISUAL+REPORT_GEN）× 主动作居首/居尾两种语序成对（各 18/18）× 连接式（然后/接着/顺便/跑完之后/在…之前）。**同一对意图两语序标签同一主动作**，使位置与标签解相关，直接对抗 a11 G1 尾句偏置 |
| F2 LOCAL_ONLY 软件界面口语族 | LOCAL_ONLY | **14** | 软件版本×3、画布缩放×3、功能栏×2、夜间模式×3、搜索历史、元件库面板、工程信息；配 COMPONENT_LOOKUP 负近邻 ×3（芯片/固件/硬件版本）与 VISUAL 负近邻 ×3（放大看图内容） |
| F3 CODE_RULE_GEN 生成动词族 | CODE_RULE_GEN | **12** | 造/整/定制/搞 × 检查项/校验函数/规则/脚本/小工具，带 BOM/丝印/过孔语境区分词；本类补至 38 模板保 n_val=8 |
| F4 BOM_HEALTH EOL/断供族 | BOM_HEALTH | **8** | EOL×2、断供×3、备货周期、生命周期、停产盯料；刻意保留 BOM/清单/料 结构词；配 BOM_ANALYSIS 负近邻 ×2（停产行数统计/料号去重） |
| F5 COMPONENT_LOOKUP 细粒度参数族 | COMPONENT_LOOKUP | **9** | {component}/{mcu} 占位符：耐压/封装尺寸/工作温度/额定电压/供电电压/静态电流/耗散功率/存储温度/漏电流 |
| **合计** | | **+87** | **544**，逐类 TEXT_CHAT 45 / BOM_ANALYSIS 71 / BOM_HEALTH 58 / RULE_CHECK 72 / PCB_ANALYSIS 68 / CODE_RULE_GEN 38 / REPORT_GEN 38 / COMPONENT_LOOKUP 54 / VISUAL 48 / LOCAL_ONLY 52 |

预检（`logs/a12_precheck_collisions.py`，PASS）：544 条模板原文零重复；全库展开 5593 实例与 **eval112 / stress126 逐字碰撞均为 0**（新模板 + 旧模板全库复检）。

## 2) 数据重新生成（命令与 a11 一致：`--count 140 --val-split 0.2 --seed 42`）

- 退出码 0，约 3 s（`logs/a12_gen_data.log`）；产物 train **1398** / val **157**
- eval 碰撞丢弃 **0**；train∩val=0、val 无重复、(train+val)∩eval112=0、**(train+val)∩stress126=0**（`logs/a12_check_leakage.log`）
- `pytest tests/test_ml_split_no_leakage.py` **4 passed**
- val 每类（全部 ≥9 ≥ 8）：BOM 20 / HEALTH 15 / CODE 11 / COMP 22 / LOCAL 10 / PCB 21 / REPORT 9 / RULE 15 / TEXT 16 / VISUAL 18

## 3) 重训（best-epoch 口径）

| 项 | a11 基线 | **a12** |
|---|---|---|
| TextCNN | best ep15 / val 0.9295；**eval 0.8661**(97/112) | best **ep4** / val 0.8599（final 0.8471）；**eval 0.8929（100/112，+2.7pp）**，错 12；延迟 0.484 ms/句 |
| BERT | best ep8 / val 0.9295；**eval 0.9375**(105/112) | best **ep9** / val 0.9108（ep15 早停，patience 6）；**eval 0.9464（106/112，+0.9pp）**，错 6；ONNX parity 1.0 / 0.002002（fp16 门槛过），3.718 ms/句 |

TextCNN 12 错例：PCB_ANALYSIS×2（→TEXT_CHAT/COMPONENT_LOOKUP）、RULE_CHECK×1、BOM_ANALYSIS×2（→COMPONENT_LOOKUP）、BOM_HEALTH×2、COMPONENT_LOOKUP×1（→TEXT_CHAT）、CODE_RULE_GEN×1（→RULE_CHECK）、REPORT_GEN×1（→RULE_CHECK）、TEXT_CHAT×1、VISUAL×1（→COMPONENT_LOOKUP）。
BERT 6 错例：RULE_CHECK×1、BOM_ANALYSIS×2、BOM_HEALTH×1（→TEXT_CHAT）、CODE_RULE_GEN×1（→RULE_CHECK）、TEXT_CHAT×1（→PCB_ANALYSIS conf 0.97）。**LOCAL_ONLY 11/11 满分**（a11 8/11）——软件界面口语族收效最直接；COMPONENT_LOOKUP 11/11、PCB/VISUAL/REPORT 12/12/11/11。

## 4) 压力四组重跑（脚本只读复用 a11 stress/，仅改输出路径；`stress/run_stress.py`→`logs/a12_run_stress.log`）

Harness 一致性：参照组复测 0.8929/0.9464 与官方报告逐字一致。

| 组 | TextCNN a11→a12（Δ） | BERT a11→a12（Δ） |
|---|---|---|
| 参照 112 | 0.8661→0.8929（**+2.68pp**） | 0.9375→0.9464（**+0.89pp**） |
| G1 复合(20) | 0.5000→0.6000（**+10pp**）；软命中 0.95→0.95；**尾句跟随 45%→35%** | 0.5000→0.7000（**+20pp**）；软命中 0.90→0.90；**尾句跟随 40%→20%** |
| G2 口语(30) | 0.7333→0.7667（**+3.3pp**） | 0.7000→0.7667（**+6.7pp**） |
| G3 未见表述(40) | 0.7500→0.7250（**−2.5pp**） | 0.7250→0.8500（**+12.5pp**） |
| G4 边界(36) | 0.6944→0.7500（**+5.6pp**） | 0.8611→0.8056（**−5.6pp**） |
| 高置信错误 conf≥0.9 | 10→**3** 条 | 7→**4** 条 |

G4 分对：A LOCAL_ONLY↔COMPONENT_LOOKUP TextCNN 0.58→0.75 / BERT 0.75→0.83；B COMPONENT_LOOKUP↔RULE_CHECK TextCNN 0.67→0.67 / **BERT 1.00→0.67**；C BOM_HEALTH↔BOM_ANALYSIS TextCNN 0.83→0.83 / BERT 0.83→0.92。

要点：①尾句偏置如预期被双语序模板削弱（BERT 尾句跟随减半，错题 conf 0.768→0.856 但错误数 10→6）；②CODE_RULE_GEN 生成动词族与 LOCAL_ONLY 口语族使 BERT G3 +12.5pp（a11 最大盲区）；③**代价**：BERT Pair B 的 RULE_CHECK 侧被新 COMPONENT_LOOKUP 参数族反向拉走 4 条（「核查一下这颗MOSFET的电流余量是否达标」→COMPONENT_LOOKUP 0.86 等），G4 净 −5.6pp——参数查询 vs 参数核查的措辞边界仍开；④「帮我放大一下原理图画布」仍双模型高置信错（VISUAL 0.95/0.99），画布+原理图共现时 VISUAL 关键词仍压住 UI 语义；⑤TextCNN G3 −2.5pp 为轮内波动（错例集中于 REPORT_GEN 落成文档族与 BOM 构成问句）。

## 5) 校准改进（授权改动 `src/ml/calibrate.py` + `src/ml/train_intent_bert.py`，diff 在 `logs/a12_diff_calibration.txt`）

实现：先按原流程求 NLL 最优 T（LBFGS / LBFGS+网格），再在 **T_nll±0.1、步长 0.01（21 候选）内取 val ECE 最小者**，并列取距 T_nll 最近者；T_nll 自身是候选之一，最坏退化为原解；argmax 不随 T 变，准确率不变。报告 dict 新增 temperature_nll / ece_at_t_nll / ece_at_t_selected 字段（既有字段未动）。

| 模型 | a11（旧口径 T） | **a12（新口径）** | 对比 |
|---|---|---|---|
| IntentClassifier | T=1.0721，ECE 0.0347→**0.0488（+0.0141 恶化）** | T_nll=0.5965/ECE 0.0446 → **T=0.4965/ECE 0.0160（−0.1138）** | ECE 方向由升转降，两批微升趋势终结 |
| ComponentClassifier | T=0.6687，ECE 0.0467→0.0208 | T_nll=**0.6687（精确复现）** → **T=0.5987/ECE 0.0193（−0.0274）** | 同一 NLL 点邻域内 ECE 再降 0.0015 |
| BERT 内置 | T=1.05，ECE 0.0237→**0.0277（+0.0040 恶化）** | T_nll=1.05/ECE 0.0525 → **T=0.96/ECE 0.0380（−0.0058）** | 同上转降（val 集换代，before 值不可直接比） |

（三轮 val 均为本轮新切分，与 a11 的 before-ECE 不可直接比大小；可比的是「校准前后方向」。）

## 6) TextCNN vs SVC 去留判定（`svc/svc_a12.py`，方法只读复用 a11 baseline_tfidf_svc）

同一新数据（1398/157）、同一 eval112 + 四压力组、random_state=42、val 选 C=**2.0**（val 0.8535）、fit 0.05 s：

| 集 | TextCNN | char-SVC | 差 |
|---|---|---|---|
| eval112 | 0.8929 | **0.9196** | SVC +2.7pp |
| G1 复合 | 0.6000 | 0.6000 | 平 |
| G2 口语 | 0.7667 | **0.8333** | SVC +6.7pp |
| G3 未见表述 | 0.7250 | **0.9250** | SVC +20.0pp |
| G4 边界 | 0.7500 | **0.7778** | SVC +2.8pp |
| 单句延迟 | 0.484 ms | 0.002–0.008 ms | ~2 个数量级 |

**判定：建议淘汰 TextCNN（触发 a11 §四c 预设条件「补模板后仍 <SVC 则淘汰」）。** 理由：①五个集合 0 胜 1 平 4 负；②a11 保留 TextCNN 的最后理由（字符级扛错别字优于线性模型）不成立——SVC 同为 char n-gram 且 G2 反超 +6.7pp；③成本差 2 个数量级且 TextCNN 依赖 torch（「torch 不进 exe」红线）；④置信门语义上 SVC 决策值非概率是已知劣势，可由降级路径（关键词回退 + 阈值）吸收，a11 基线报告已如实标注。保守备选：降级为第三后备保留权重。**本批未改 src/ 任何模型加载逻辑**，替换属工程侧。

## 7) 测试

| 范围 | 结果 |
|---|---|
| 定向 6 文件（split/calibration/intent/component/nlu_engine/controller_nlu） | **147 passed**（9.95 s，`a12_pytest_targeted.log`） |
| 全量 `pytest -q` | **1570 passed / 1 failed**（61.9 s，`a12_pytest_full.log`） |

唯一失败 `tests/test_golden_snapshot.py::test_golden_trigger_counts`：金样规则触发数漂移「去耦电容检查 126 != 125」——**与本批无关的既有失败**：已用 `git stash`（src/+data/ 全部还原到 a11 提交态）复测同样失败后原样恢复。该测试走 epro2 解析 + DesignRuleChecker，与本批 NLU/校准改动无交集。全量数较 a11（1527）增加约 44 条：含并行工程侧代理在working tree新增的 `tests/test_intent_gate_compound.py` 等（router/config/controller 的未提交改动亦非本批产物，本批未触碰）。

## 8) 产物清单（本批重写）

`data/nlu_train_train.json`(1398)、`data/nlu_train_val.json`(157)、`data/intent_model.pt`(best ep4)、`data/intent_model_calibrated.pt`(T=0.4965)、`data/vocab.json`、`data/nlu_train_report.json`、`data/intent_bert_train_report.json`、`data/calibration_report.json`、`data/models/intent_bert/{model.onnx,intent_config.json,calibration.json,vocab.txt}`、`data/models/rbt3_finetuned/*`、`data/component_model_calibrated.pt`（--model both 惯例重算）。**`data/nlu_eval.json` 未动。**

代码改动 3 文件（均授权）：`generate_nlu_data.py` +133 行纯追加；`calibrate.py`、`train_intent_bert.py` 校准邻域选择（diff：`logs/a12_diff_calibration.txt`）。

## 异常与如实记录

1. **test_golden_snapshot 失败为既有**（见 §7 证据链），非本批引入；未修（不在授权范围）。
2. 并行工程侧代理同仓在改 `src/agent/router.py`、`src/config.py`、`src/core/controller.py` 并新增 `tests/test_intent_gate_compound.py`——本批全量测试数字包含其未提交改动的影响面；本批三个 src/ml 文件改动与其零交叠。
3. SVC 脚本首跑两处 KeyError/TypeError（per_class 仅含出现过的类）——a12 脚本自身瑕疵，当场修复重跑，不影响结果。
4. BERT 日志行「温度：LBFGS=1.1178 → 网格校正=0.9600」中的 0.96 是**邻域 ECE 二选后的终值**（其上一行「A-12 邻域 ECE 二次选择: T_nll=1.05/ECE=0.0525 → T=0.96/ECE=0.0380」为权威记录），日志措辞未改以免扩 diff。
5. stress 推理走 `IntentPredictor.from_path("data/intent_model.pt")`（与 a11 相同的未校准基础权重口径；acc 对 T 不变，conf 数字与 a11 可比）。

## 遗留问题（建议下批）

1. **COMPONENT_LOOKUP 参数查询 vs RULE_CHECK 参数核查边界**（BERT G4 Pair B 1.00→0.67 的根源）：需在 RULE_CHECK 侧补「核查/余量/是否满足」类对照模板，与参数族配平。
2. 「画布+原理图」共现句双模型仍高置信错 → LOCAL_ONLY 需补「{对象}画布」复合名词模板或引擎侧 UI 动作词典兜底。
3. TextCNN 淘汰的落地（IntentPredictor→SVC 或降级序列调整）属工程侧，含置信门与 OOD 退出策略改造，应与置信门收紧同批做。
4. 金样快照漂移（去耦电容检查 126≠125）需规则引擎侧定位后重算快照。
5. TextCNN G3 −2.5pp、val best ep4 偏早（val 0.8599 vs final 0.8471）：单轮不挑 seed 口径下如实记录，暂不构成行动项。

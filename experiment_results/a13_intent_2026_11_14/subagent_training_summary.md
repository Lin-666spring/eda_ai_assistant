# A-13 意图批执行汇总（subagent · A 路：数据+模型产物换代）

- 执行日期：2026-11-14（09:15–09:35 +08:00）
- 工作目录：`C:\Users\ASUS\Desktop\eda_ai_assistant`；Python `.venv\Scripts\python.exe`；未装新依赖
- 任务：a13 A 路 —— F6/F7 模板追加 → 数据重生成 → BERT 重训 → char-SVC 固化为正式产物 → 双模型校准 → eval112+压力四组两口径评估 → 定向+全量测试
- **TextCNN（train_intent.py / intent_model.pt）本批未重训、未评估、零改动**（a12 淘汰判定已成）；ComponentClassifier 不重训，仅按 `--model both` 惯例重算校准（a12 同口径，本批无新元件数据）
- 评估集固定 a11 `data/nlu_eval.json` 112 句，未重建未修改；压力四组复用 a11 stress 126 句原句原样，未修改
- 所有数字取自报告 JSON 与日志（stdout+stderr 全量落盘 `logs/`），未挑 seed（生成/训练均 seed 42）

---

## 0) 备份（baseline/，14 文件）

`baseline/data/`：nlu_train_train.json(1398)、nlu_train_val.json(157)、intent_bert_train_report.json、intent_model_calibrated.pt、component_model_calibrated.pt、calibration_report.json、models/intent_bert/{model.onnx,intent_config.json,calibration.json,vocab.txt}、models/rbt3_finetuned/{config.json,model.safetensors,vocab.txt}；`baseline/src_ml/generate_nlu_data.py`（a12 提交态原样拷贝）。清单：`logs/a13_baseline_backup.log`。

## 1) 模板追加（+26 条，544 → 570；唯一授权改动的既有文件 `src/ml/generate_nlu_data.py`）

补丁方式：2 个唯一锚点纯追加（`logs/a13_apply_template_augment.py`），逐行子序列核验语义 0 删除，git diff **39 insertions(+), 0 deletions**。

| 族 | 落位 | 条数 | 要点 |
|---|---|---|---|
| F6 RULE_CHECK 参数核查对照族 | RULE_CHECK | **14** | 与 a12 F5 COMPONENT_LOOKUP 细粒度参数族配平：**同参数词**（耐压/电流余量/功耗/工作温度/额定电压/供电电压/静态电流/耗散功率/存储温度/漏电流/封装尺寸）**不同动作**（F5 查参数值 vs F6 核查是否满足/余量够不够/是否超标/是否达标/对不对得上）。修 a12 G4 Pair B 回退（BERT 1.00→0.67，核查句被参数查询族反向拉走） |
| F7 LOCAL_ONLY「{对象}画布」复合名词族 | LOCAL_ONLY | **12** | 原理图/PCB/版图/布线/这张 × 画布 × 放大/缩小/平移/居中/拖动；句式刻意避开 stress 原句「帮我放大一下原理图画布」防逐字碰撞（该句留在压力集考核）。修画布+原理图共现双模型高置信错 |
| **合计** | | **+26** | **570**，逐类 TEXT_CHAT 45 / BOM_ANALYSIS 71 / BOM_HEALTH 58 / RULE_CHECK **86** / PCB_ANALYSIS 68 / CODE_RULE_GEN 38 / REPORT_GEN 38 / COMPONENT_LOOKUP 54 / VISUAL 48 / LOCAL_ONLY **64** |

**预检**（`logs/a13_precheck_collisions.py` → `.log`，PASS）：570 条模板原文零重复；全库展开 5892 实例与 eval112 / stress126 逐字碰撞均为 **0**；新增模板对照 git HEAD 恰为 26 条（明细见日志）。

**异常（如实记录）**：预检首跑 FAIL——F6 第 1 条初稿「核查一下这颗{component}的电流余量是否达标」经 {component}=MOSFET 展开恰好逐字命中 a12 G4 压力原句（assert 拦截，未写盘）。处置：baseline 回滚 generate_nlu_data.py → 该模板改措辞「…电流余量够不够」→ 重放补丁 → 预检 PASS。补丁脚本与最终 diff 为单一干净版本（39 insertions）。

## 2) 数据重生成（与 a12 完全同命令：`PYTHONPATH=. python src/ml/generate_nlu_data.py --count 140 --val-split 0.2 --seed 42`）

- 退出码 0（`logs/a13_gen_data.log`）；产物 train **1368** / val **171**（a12 为 1398/157——模板集变化改变采样与模板级切分布，非异常）
- eval 碰撞丢弃 **0**
- 泄漏四查（`logs/a13_check_leakage.log`）：train∩val=**0**、val 自身重复=**0**、(train+val)∩eval112=**0**、(train+val)∩stress126=**0**
- val 每类（全部 ≥8）：BOM 17 / HEALTH 15 / CODE 16 / COMP 31 / LOCAL 13 / PCB 21 / REPORT 8 / RULE 20 / TEXT 12 / VISUAL 18
- `pytest tests/test_ml_split_no_leakage.py` **4 passed**（1.71 s，`logs/a13_pytest_split.log`）

## 3) 重训

**BERT**（a12 同命令 `PYTHONPATH=. python src/ml/train_intent_bert.py --epochs 20 --patience 6`，best-epoch 口径，exit 0，约 7.5 min，`logs/a13_train_intent_bert.log`）：

| 项 | a12 | **a13** |
|---|---|---|
| best epoch / val_acc | ep9 / 0.9108（val 157） | **ep12 / 0.9591**（val 171，ep18 早停 patience 6） |
| eval112 | 106/112 = 0.9464 | **103/112 = 0.9196（−2.7pp，错 9 条，如实记录回落）** |
| ONNX fp16 parity | 1.0 / 0.002002 | **1.0 / 0.001766**（77.0 MB） |
| 内置温度 | 0.96 | 1.10（val 集换代，NLL 最优即 1.10，邻域无更优） |

**TextCNN 不重训**（data/intent_model.pt、data/vocab.json 保持 a12 提交态，mtime 未变）；**ComponentClassifier 不重训**（data/component_model.pt mtime Oct 24 未变），仅第 5 步校准重算产物。

## 4) char-SVC 固化为正式产物（新增文件 `src/ml/train_intent_svc.py`，授权）

复用 a12 `svc/svc_a12.py` 管道口径逐字一致（char 1-3gram TF-IDF sublinear_tf + LinearSVC，C 网格 0.25–8.0 按 val accuracy 选择、并列取小 C，random_state=42，dual=auto，max_iter=5000）。运行命令 `PYTHONPATH=. python src/ml/train_intent_svc.py`，exit 0（`logs/a13_train_intent_svc.log`）。

- **产物 `data/models/intent_svc/`**：`vectorizer.joblib`(124 KB) + `model.joblib`(481 KB)（joblib）+ `meta.json`（选中的 C=**0.25**、val_acc=0.8596、网格全表、管道参数、类列表 10 类、sklearn 1.9.1 / joblib 1.6.0 / numpy 2.5.4 / Python 3.13.9、各集指标摘要含错例与高置信错清单、6142 特征、fit 0.03 s）
- **加载路径不依赖 torch**：`SvcIntentPredictor.from_path` 仅依赖 joblib+sklearn+numpy，classify 契约与 IntentPredictor/BertIntentPredictor 对齐；纯净子进程验证 `torch` 不在 sys.modules（`logs/a13_svc_torchfree_load.log`，画布句 → LOCAL_ONLY 0.314）。注意：经 `import src.ml.train_intent_svc` 包路径导入会触发 `src/ml/__init__.py` 连带拉起 torch（既有包结构副作用，非本脚本依赖）——**B 路接线时应按文件路径 importlib 载入或调整包导出**（本批评估脚本即按文件路径载入，见 `stress/run_stress.py::load_svc_predictor`）
- 首跑有一处 KeyError（末行 print 误写 `meta['val_acc']`，实际键名 `val_accuracy`）——脚本自身瑕疵，当场修复重跑；训练确定性（seed 42）两次产物指标逐字一致

## 5) 校准（`PYTHONPATH=. python src/ml/calibrate.py --model both`，exit 0，`logs/a13_calibrate.log`）

NLL 最优 T 后 T_nll±0.1/步长 0.01 邻域 ECE 二次选择（a12 新口径，`data/calibration_report.json` 已更新）：

| 模型 | T_nll/ECE@T_nll | **选中 T / ECE** | 校准前 ECE → 校准后 |
|---|---|---|---|
| IntentClassifier（a12 TextCNN 权重 × 新 val 171） | 0.7566 / 0.0405 | **0.7366 / 0.0320** | 0.0684 → 0.0320 |
| ComponentClassifier | 0.6687 / 0.0208 | **0.5987 / 0.0193（对 a12 精确复现）** | 0.0467 → 0.0193 |

说明：IntentClassifier 温度较 a12（0.4965）变化是 **val 集换代**所致（同一 a12 权重在新 171 句 val 上重新学 T）；ComponentClassifier 数据未动，T 精确复现 0.5987。产物重写：`data/intent_model_calibrated.pt`、`data/component_model_calibrated.pt`、`data/calibration_report.json`。

## 6) 评估：eval112 + 压力四组，BERT 与 char-SVC 两口径（`stress/run_stress.py` → `logs/a13_run_stress.log`，产物 `stress/results/{bert,svc}_results.json,summary.json`）

### 两口径五集指标表

| 集 | BERT a12 | **BERT a13**（Δ） | char-SVC a12 | **char-SVC a13**（Δ） |
|---|---|---|---|---|
| 参照 eval112 | 0.9464 | **0.9196**（−2.7pp，错 9） | 0.9196 | **0.9196**（0，错 9） |
| G1 复合(20) | 0.7000 | **0.7500**（+5pp；软命中 0.90→**0.95**） | 0.6000 | **0.5000**（−10pp；软命中 **1.00**（20/20）） |
| G2 口语(30) | 0.7667 | **0.8000**（+3.3pp） | 0.8333 | **0.8667**（+3.3pp） |
| G3 未见表述(40) | 0.8500 | **0.8250**（−2.5pp） | 0.9250 | **0.8250**（−10pp） |
| G4 边界(36) | 0.8056 | **0.9167（+11.1pp）** | 0.7778 | **0.8889（+11.1pp）** |
| 高置信错 conf≥0.9 合计 | 4 | **4**（G1×2/G2×1/G3×1） | —（未测） | **0** |

TextCNN 本批起不再评估（淘汰落地属 B 路）。

### 重点核对（调度书单列项）

**① G4 Pair B（COMPONENT_LOOKUP↔RULE_CHECK，18 句）RULE_CHECK 核查句恢复：**

| 口径 | a12 | **a13** |
|---|---|---|
| BERT Pair B 全对 | 0.67 | **1.00（18/18）；RULE_CHECK 子集 6/6** |
| char-SVC Pair B | —（a12 未分对） | **0.8889（16/18）；RULE_CHECK 子集 5/6** |

a12 的 4 条 RULE_CHECK 侧错句在 BERT 下全部转正，含原句「核查一下这颗MOSFET的电流余量是否达标」：COMPONENT_LOOKUP 0.86 → **RULE_CHECK 0.9932**；「检查一下0402电容的耐压选型是否满足电源轨要求」「排查一下有没有元件的耐压低于所在网络的电压」「核对一下晶振负载电容的取值跟计算值对不对得上」均 RULE_CHECK 正确（SVC 仅「排查…耐压低于…」一条仍错，→BOM_HEALTH conf 0.15）。**F6 收效确认。** 副作用如实记录：eval112 上 COMPONENT_LOOKUP 一句「查查这颗运放的带宽和压摆率」被反向拉向 RULE_CHECK（conf 0.51）——参数查询/核查边界整体左移，净效应 G4 +11.1pp、eval −1 句。

**②「帮我放大一下原理图画布」句：**

| 口径 | a12 | **a13** |
|---|---|---|
| BERT | VISUAL 0.99（高置信错） | **LOCAL_ONLY 0.9312**（top2: VISUAL 0.0508） |
| char-SVC | VISUAL（a12 SVC 对照近全错） | **LOCAL_ONLY 0.314**（top2: VISUAL 0.1126） |

双模型转正。**F7 收效确认。** 附带变化（如实记录）：G4 LOCAL_ONLY 6 句子集两口径均 4/6→BERT 仍 4/6 但错句构成变化（画布句转正，「把元件详情窗口关掉」→BOM_ANALYSIS 0.54 新错）、SVC 5/6（「把元件详情窗口关掉」→BOM_ANALYSIS 0.13）；「打开最近文件列表里的那个工程」两口径仍错。

**③ 各集高置信错（conf≥0.9）条数：**

| 集 | BERT | 句目 | char-SVC |
|---|---|---|---|
| eval112 | 0 | —（a12 为 1：差分等长 conf 0.97 已消失） | 0 |
| G1 | 2 | 「检查一下电源线宽够不够载流…顺便整体评价…」→PCB_ANALYSIS 0.95；「什么是Tg值？另外帮我看一眼这张板材截图…」→VISUAL 0.98 | 0 |
| G2 | 1 | 「现在ruan件开的是哪个wenjian哦」→COMPONENT_LOOKUP 0.92（a12 同句残留） | 0 |
| G3 | 1 | 「帮忙输出一份按违规等级排序的明细表」→CODE_RULE_GEN 0.94 | 0 |
| G4 | 0 | — | 0 |
| **合计** | **4**（a12: 4，构成更替） | | **0** |

SVC 决策值 softmax 置信整体低（各组 conf_all 0.21–0.26），conf≥0.9 自然为 0——非校准口径，属 a11 已知特性，置信门语义由 B 路降级链吸收。

### eval112 错例（各 9 条，交集 2 条）

- BERT 9 条：板框周围的禁布区留够了吗(RULE→PCB 0.72)、帮我数一下板子上用了多少颗电容(BOM→COMP 0.78)、看看这份BOM的构成合不合理(BOM→PCB 0.89)、这颗料最近价格走势怎么样(HEALTH→PCB 0.49)、推荐几个性价比高的替代方案(HEALTH→TEXT 0.49)、查查这颗运放的带宽和压摆率(COMP→RULE 0.51)、做一份违规项的汇总清单(REPORT→CODE 0.62)、当前文件的保存状态是什么(LOCAL→PCB 0.51)、示波器里看到的振铃该怎么分析(VISUAL→TEXT 0.74)。LOCAL_ONLY 由 a12 的 11/11 → **10/11**，COMPONENT_LOOKUP 11→10/11，RULE_CHECK 恢复 10→11 句中 10/11（a11 错例「板框…禁布区」未修复）
- char-SVC 9 条：检查复位电路的设计有没有问题、对比一下这两个版本的BOM有什么区别、看看这份BOM的构成合不合理、BOM里有没有报价异常的元件、检查一下BOM里元件的库存状况、LQFP-48封装的引脚间距是多少、写一段代码导出所有DRC违规的坐标、做一份违规项的汇总清单、0402和0201封装哪个更好焊（明细含 conf 见 `stress/results/svc_results.json`）
- 双模型共同错（2）：看看这份BOM的构成合不合理、做一份违规项的汇总清单

### 单句延迟（eval112 全量均值，`logs/a13_latency.log`）

BERT ONNX **3.988 ms/句** vs char-SVC **0.398 ms/句**（predictor.classify 单句口径）≈ 10×；SVC 批量 0.002–0.007 ms/句（meta.json），与 a12 结论同向（SVC 快 1–2 个数量级）。

## 7) 测试

| 范围 | 结果 |
|---|---|
| 定向 6 文件（split/calibration/intent/component/nlu_engine/controller_nlu） | **147 passed**（9.26 s，`logs/a13_pytest_targeted.log`） |
| 全量 `pytest -q` | **1571 passed / 0 failed**（71.19 s，`logs/a13_pytest_full.log`） |

**test_golden_snapshot 无漂移**（a12 已重定基去耦电容检查 126；本批 ComponentClassifier T 精确复现 0.5987，规则触发计数零变化），未动 git stash 流程，`_SNAPSHOT` 未改。

## 8) 产物清单

**本批改写（git tracked）：**
- `src/ml/generate_nlu_data.py`（+39 行纯追加，唯一授权既有文件改动）
- `data/nlu_train_train.json`（1368）、`data/nlu_train_val.json`（171）
- `data/intent_bert_train_report.json`（best ep12 / val 0.9591 / eval 0.9196）
- `data/models/intent_bert/calibration.json`、`data/models/intent_bert/intent_config.json`（T=1.10、val_acc 0.9591、parity 1.0/0.001766）
- `data/calibration_report.json`（IntentClassifier T=0.7366、ComponentClassifier T=0.5987）

**本批改写（不入库产物，磁盘已更新，baseline/ 有回滚副本）：**
- `data/models/intent_bert/model.onnx`（fp16 77.0 MB）、`data/models/intent_bert/vocab.txt`
- `data/models/rbt3_finetuned/{config.json,model.safetensors,vocab.txt}`
- `data/intent_model_calibrated.pt`（T=0.7366）、`data/component_model_calibrated.pt`（T=0.5987）

**本批新增：**
- `src/ml/train_intent_svc.py`（SVC 正式训练脚本 + SvcIntentPredictor torch-free 加载器，授权）
- `data/models/intent_svc/{vectorizer.joblib, model.joblib, meta.json}`（char-SVC 正式产物）

**本批未动（验证过 mtime/git）：** `data/nlu_eval.json`、`data/intent_model.pt`、`data/vocab.json`、`data/nlu_train_report.json`、`data/component_model.pt`、`data/component_train_*.json`、src/ 其余全部、tests/ 全部。

**批次自留档（experiment_results/a13_intent_2026_11_14/）：** baseline/（14 文件）、logs/（备份/补丁/预检/生成/泄漏/BERT/SVC/校准/压力/延迟/pytest 共 14+ 文件）、stress/{run_stress.py, results/3 JSON}、svc/（空，SVC 实验对照由 a12 svc/ 承载，本批直接升级为正式产物）、subagent_training_summary.md（本文件）。

## 异常与偏差记录（全量如实）

1. **预检首跑拦截 1 处 stress 碰撞**（F6-1 经 MOSFET 展开逐字命中压力原句）→ 回滚重改措辞重放，详见 §1。预检闸门按设计生效，未写任何污染数据。
2. **train_intent_svc.py 首跑 KeyError**（print 键名笔误）→ 修复重跑，确定性产物一致，详见 §4。
3. **stress/run_stress.py 两处脚本缺陷当场修复**：torch 断言口径（BERT 包导入已带 torch，改为「SVC 加载前后新增模块不含 torch」的差集断言 + 纯净子进程单独证明）；G4 Pair B 查找（records 已平铺，改按组内句集过滤）。均不改任何模型/数据。
4. **BERT eval112 回落 2.7pp**（0.9464→0.9196）：val 换代使 best epoch 由 9→12，且 F6/F7 使数据分布偏移；按调度不挑 seed 如实记录。压力侧 G1/G2/G4 均升、G4 +11.1pp、双遗留高置信错清零，属本批目标收益；eval 侧损失集中在 BOM_ANALYSIS/BOM_HEALTH 各 +1 错与 COMPONENT_LOOKUP↔RULE_CHECK 边界左移 1 句。
5. **char-SVC G1 −10pp / G3 −10pp**（0.60→0.50、0.9250→0.8250）：C 选择由 a12 的 2.0 移至 0.25（val 换代后小 C 泛化更优 0.8596），强正则下复合句/未见表述的硬命中受损但软命中 G1 20/20 全中、G4 +11.1pp；工程侧若以 SVC 为主模型，复合句依赖分句兜底（a12 B 路已上线）。
6. BERT 校准日志行「温度：LBFGS=1.1380 → 网格校正=1.1000」中 1.10 为邻域二次选择终值（其上一行「T_nll=1.1000/ECE=0.0240 -> T=1.1000/ECE=0.0240」为权威记录，邻域无更优、退化取 T_nll），日志措辞未改以免扩 diff。
7. 经 `import src.ml...` 包路径导入 train_intent_svc 会连带拉起 torch（`src/ml/__init__.py` 既有副作用）——**B 路降级链接线须按文件路径 importlib 载入**（评估脚本已示范）或调整包导出，属工程侧改动范围。

## 遗留问题（建议下批/B 路）

1. B 路 TextCNN 淘汰落地：IntentPredictor(TextCNN) → 加载链切换（BERT 主 → data/models/intent_svc 后备 → 门+TEXT_CHAT 兜底），注意 §异常-7 的包导入路径问题与 SVC 置信语义（决策值 softmax 非概率、整体偏低，置信门阈值需按 SVC 口径重标定）。
2. BOM_HEALTH 措辞域仍是 BERT 最弱族（eval 9/11、G3「价格走势/替代方案」2 错、「这颗料最近价格走势怎么样」conf 0.49 贴边）。
3. 「做一份违规项的汇总清单」双模型共同错（REPORT_GEN→CODE/RULE），「看看这份BOM的构成合不合理」双错（BOM_ANALYSIS→PCB_ANALYSIS 0.89/0.15）——REPORT_GEN 落成文档族与 BOM 构成问句族可考虑下批补对照模板。
4. eval112 局部回落与压力侧收益并存，建议主代理验收时以「五集加权 + 遗留高置信错清零」综合口径判定，若回滚可按 baseline/ 全套恢复。

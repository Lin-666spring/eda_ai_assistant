# A-11 意图批执行汇总（subagent）

- 执行日期：2026-11-13（09:12–10:05 +08:00）
- 工作目录：`C:\Users\ASUS\Desktop\eda_ai_assistant`
- Python：`.venv\Scripts\python.exe`（torch CPU / onnxruntime / tokenizers 在位，本批未装新依赖）
- 任务：a10 第七节下批建议 #1+#2 一轮做完 —— 重建纯 OOD 评估集 + VISUAL 波形族/BOM 封装核对族补模板 + LOCAL_ONLY/VISUAL 占位符模板（修 val<8 结构性上限）+ 两模型重训 + 重校准 + 全量测试收尾
- 所有数字取自报告 JSON 与日志（stdout+stderr 全量落盘 `logs/`），非终端目测
- 旧产物已备份：`baseline/`（223 MB，含被修改全部产物原样拷贝，可回滚）

---

## 0) 备份清单（baseline/）

| 文件 | 说明 |
|---|---|
| data/intent_model.pt | a10 三轮 TextCNN best-epoch 权重 |
| data/intent_model_calibrated.pt | T=0.9726 |
| data/nlu_train_train.json (1328) / nlu_train_val.json (133) | a10 三轮数据 |
| data/nlu_eval.json | **旧评估集（84 句）** |
| data/calibration_report.json | a10 双条目 |
| data/vocab.json / nlu_train_report.json / intent_bert_train_report.json | a10 训练副产物 |
| data/models/intent_bert/（4 文件含 model.onnx） | a10 三轮 ONNX 产物 |
| data/models/rbt3_finetuned/（3 文件含 model.safetensors） | a10 三轮微调权重 |
| generate_nlu_data.py.orig / train_intent.py.orig | 修改前脚本副本 |

## 1) 模板补强（唯一代码改动 `src/ml/generate_nlu_data.py`）

补丁方式：两次唯一锚点纯追加（脚本 `logs/a11_apply_template_augment.py`、`logs/a11_apply_report_gen_fix.py`），语义 0 行删除（逐行核验），git diff 口径 **61 insertions(+), 0 deletions**。train_intent.py / train_intent_bert.py **零改动**（best-epoch 保存口径为 a10 已对齐的 P1-23 实现；BERT finetune 本身回载 best_state，无需再动）。

| 族 | 新增 | 要点 |
|---|---|---|
| 术语组 | +2 组 | `{signal}` 波形/信号类型 ×10；`{page}` 本地界面页面 ×8 |
| VISUAL 波形疑问族 | +5 | `{signal}` 占位符（『{signal}波形上有振铃是怎么回事』等），修 a10 残留错例『波形怎么有振铃』家族零近邻问题 |
| VISUAL 通用占位符族 | +6 | `{board}`/`{area}` 占位符，VISUAL 28→39 模板 |
| BOM_ANALYSIS 封装核对族 | +5 | 『核对一下BOM里元件的封装』等，修 a10 残留错例『检查一下元件的封装对不对』家族 |
| LOCAL_ONLY 占位符族 | +8 | `{file}`/`{page}` 占位符，30→38 模板 |
| REPORT_GEN 占位符变体 | **+2（指令点名族之外，见异常 #1）** | 『导出{board}的分析报告』『生成{board}的BOM明细报表』，36→38 模板 |
| **合计** | **+26** | **431 → 457 模板**，逐条查重 0 重复 |

模板数分准：TEXT_CHAT 45 / BOM_ANALYSIS 63 / BOM_HEALTH 44 / RULE_CHECK 66 / PCB_ANALYSIS 62 / CODE_RULE_GEN 26 / REPORT_GEN 38 / COMPONENT_LOOKUP 36 / **VISUAL 39 / LOCAL_ONLY 38**。VISUAL 与 LOCAL_ONLY 达到 38+ 后 `n_val=round(N×0.2)≥8`，**每类 val ≥8 由结构保证**（固定文本模板每模板恰贡献 1 条唯一 val 文本）。

新模板碰撞预检（`logs/a11_precheck_collisions.py`）：24+2 条新模板全组合展开 218 实例，对旧评估集（84 句）**0 逐字碰撞**。

## 2) 评估集重建（data/nlu_eval.json：84 → 112 句）

构建脚本 `logs/a11_build_eval.py`，全部检查通过才写盘（PASS，日志 `a11_build_eval.log`）：

- **112 句 ≥100**，覆盖全部 10 类，**每类 ≥8**（最少 CODE_RULE_GEN 10）
- **与模板库零逐字重叠**：457 模板全组合展开 5322 实例（含 `{pin_count}` 值域），112 句逐句反向校验均不在其中 ← 核心校验
- 评估集内部重复 0；与旧评估集逐字交集 0
- **刻意纳入 a10 三条错例条目（两条唯一原句）的同义改写 ×4**：
  - 『波形怎么有振铃』→「示波器里看到的振铃该怎么分析」「为什么我测到的波形上有振铃」
  - 『检查一下元件的封装对不对』→「帮我校对一下BOM中元件的封装是否正确」「核对一下BOM里的封装信息对不对」
  - 另有波形家族第三探针「这个波形截图上的过冲是不是很严重」

**新旧评估集口径对比表**：

| 类别 | 旧 84 句 | 新 112 句 |
|---|---|---|
| PCB_ANALYSIS | 21 | 12 |
| RULE_CHECK | 13 | 11 |
| BOM_ANALYSIS | 14 | 12 |
| BOM_HEALTH | 7 | 11 |
| REPORT_GEN | 6 | 11 |
| TEXT_CHAT | 6 | 11 |
| COMPONENT_LOOKUP | 6 | 11 |
| CODE_RULE_GEN | 5 | 10 |
| VISUAL | 4 | 12 |
| LOCAL_ONLY | 2 | 11 |
| **合计** | **84** | **112** |

口径本质差异：旧 84 句中 **33 句与模板逐字相同**（a10 已证，其数字含记忆成分）；新 112 句与模板库零逐字重叠，是**纯 OOD 泛化口径**。两批 eval 数字不可直接比大小。

## 3) 数据重新生成

| 项 | 值 |
|---|---|
| 命令 | `PYTHONPATH=. .venv/Scripts/python.exe src/ml/generate_nlu_data.py --count 140 --val-split 0.2 --seed 42`（与 a10 三轮口径一致） |
| 退出码 / 耗时 | 0 / 约 3 s；日志 `a11_gen_data.log` |
| 产物 | `data/nlu_train_train.json` **1391 条**、`data/nlu_train_val.json` **156 条** |
| **(train+val)∩新eval 逐字碰撞** | **0 条**；生成器运行时碰撞回避加载 112 句禁用集，**丢弃 0 条**（旧集换代后 33 个逐字=旧评估句的模板全部复活入训，即 a10 建议 #2 的预期效果） |
| train∩val 逐字交集 / val 自身重复 | 0 / 0（`a11_check_leakage.log`）；`pytest tests/test_ml_split_no_leakage.py` **4 passed** |

val 每类（**全部 ≥8，a10 的 LOCAL_ONLY 6 / VISUAL 5 结构性上限已修复**）：

| 类别 | train | val | | 类别 | train | val |
|---|---|---|---|---|---|---|
| BOM_ANALYSIS | 141 | 22 | | REPORT_GEN | 138 | 11 |
| BOM_HEALTH | 128 | **9** | | RULE_CHECK | 135 | 16 |
| CODE_RULE_GEN | 140 | 14 | | TEXT_CHAT | 141 | 17 |
| COMPONENT_LOOKUP | 145 | 23 | | VISUAL | 138 | **14** |
| LOCAL_ONLY | 146 | **9** | | PCB_ANALYSIS | 139 | 21 |

## 4) TextCNN 重训（IntentClassifier）

| 项 | a10 三轮（旧口径） | **a11（新口径）** |
|---|---|---|
| 命令 | 同左 | `train_intent.py --eval-set data/nlu_eval.json`，全默认超参（25 epochs / batch 32 / lr 1e-3 / seed 42），exit 0，约 12 s；日志 `a11_train_intent.log` |
| 数据 | train 1328 / val 133 | train 1391 / val 156 |
| best epoch / best val_acc | 6 / 0.8195 | **15 / 0.9295** |
| final val_acc | 0.8120 | 0.9231（落盘 best 权重，`training.final_val_acc` 单列） |
| **eval** | 0.9881（83/84，旧 84 句含记忆） | **0.8661（97/112，纯 OOD）**，错 15 条 |

val per-class：COMPONENT_LOOKUP 23/23、PCB_ANALYSIS 21/21、RULE_CHECK 16/16 满分；最弱 LOCAL_ONLY 6/9。

新集 15 错例（报告 `data/nlu_train_report.json`，TextCNN `evaluate_eval_set` 无置信度字段，置信度取自 `a11_dual_eval_digest.log` 的 predictor 复测）：COMPONENT_LOOKUP 参数问句 ×3（判 RULE_CHECK）、BOM_HEALTH 供应链问句 ×2、TEXT_CHAT 常识问句 ×2、LOCAL_ONLY 界面问句 ×2、其余为 RULE_CHECK/BOM_ANALYSIS/VISUAL 边界。

## 5) BERT 重训（rbt3，fp16 ONNX）

| 项 | a10 三轮（旧口径） | **a11（新口径）** |
|---|---|---|
| 命令 | 同左 | `train_intent_bert.py --epochs 20 --patience 6`，exit 0，约 6 分钟，一次成功；日志 `a11_train_intent_bert.log` |
| 数据 | 1328/133/84 | 1391/156/**112** |
| best epoch | 14 / 0.9323 | **8 / 0.9295**（ep14 早停，patience 6，stopped_early=true） |
| **eval** | 0.9762（82/84，旧口径） | **0.9375（105/112，纯 OOD）**，错 7 条 |
| T / ECE | 1.20 / 0.0646→0.0665 | **1.0500**（LBFGS 1.0827→网格 1.05）/ 0.0237→0.0277（+0.0040 微升，容差内） |
| ONNX parity | 1.0 / 0.002209 | **1.0 / 0.001699**（n=val+eval=268，fp16 门槛过），`data/models/intent_bert/model.onnx` 77.0 MB |

eval per-class：BOM_HEALTH / CODE_RULE_GEN / PCB_ANALYSIS / REPORT_GEN / VISUAL 满分；最弱 **LOCAL_ONLY 8/11**（3 错，其中『当前文件的保存状态是什么』判 COMPONENT_LOOKUP conf 0.92 风险最高）。

## 6) a10 三条错例条目的闭环判定

| a10 错例条目 | 原句现判定（信息性，旧 84 句口径） | 同义改写（新 112 句口径） |
|---|---|---|
| 『波形怎么有振铃』TextCNN→TEXT_CHAT | TextCNN → **VISUAL conf 1.00** 对；BERT → **VISUAL conf 0.98** 对 | 2 条改写两模型全对 |
| 『波形怎么有振铃』BERT→PCB_ANALYSIS 0.54 | 同上 | 同上 |
| 『检查一下元件的封装对不对』BERT→RULE_CHECK 0.90 | TextCNN → **BOM_ANALYSIS conf 1.00** 对；BERT → **BOM_ANALYSIS conf 0.97** 对 | 2 条改写两模型全对 |

机制说明：原句的逐字模板在新评估集换代后不再被碰撞回避移出训练（「波形怎么有振铃」「检查一下元件的封装对不对」模板复活 + 新增带占位符近邻变体），原句与改写句同时判对，**a10 第四节残留问题 #1 全部闭环**。

4 条改写句两模型显式复测（`logs/a11_rewrite_verdict.log`，8/8 判对）：示波器里看到的振铃该怎么分析（TextCNN 0.82 / BERT 0.54）、为什么我测到的波形上有振铃（0.99/0.91）、帮我校对一下BOM中元件的封装是否正确（1.00/0.99）、核对一下BOM里的封装信息对不对（1.00/0.99）。

## 7) 信息性对照（两模型 × 新旧两评估集，只读复测，不入正式报告）

| 模型 | 旧 84 句（含记忆口径） | 新 112 句（纯 OOD） |
|---|---|---|
| TextCNN a11 | **84/84 = 1.0000**（0 错） | 97/112 = 0.8661 |
| BERT a11 | **83/84 = 0.9881**（1 错：『LDO和DCDC怎么选』→COMPONENT_LOOKUP 0.70） | 105/112 = 0.9375 |

日志：`a11_dual_eval_digest.log`、`a11_bert_old_eval_digest.log`。

## 8) 重校准（`calibrate.py --model both`，exit 0，秒级；日志 `a11_calibrate.log`）

- `data/calibration_report.json` **2 条目**（IntentClassifier + ComponentClassifier）
- **ComponentClassifier：T=0.6687 与 a10 精确一致**（元件数据/模型未动，确定性复现；ECE 0.0467→0.0208）—— 既有条目保持 ✓
- IntentClassifier：n=156，**T=1.0721**，acc 0.9295 不变，ECE **0.0347→0.0488（+0.0141 微升）**。LBFGS 学习目标为 NLL 最优而非 ECE 最小（同 a10 三轮 BERT +0.0019 现象），测试容差 +0.05 内
- BERT 内置校准（训练管线内，`data/models/intent_bert/calibration.json`）：T=1.0500，ECE 0.0237→0.0277，与 calibration_report.json 无关（前者只作用于 rbt3）

## 9) 回归测试

| 范围 | 命令 | 结果 |
|---|---|---|
| 切分无泄漏 | `pytest tests/test_ml_split_no_leakage.py -q` | **4 passed**（1.66 s，`a11_pytest_split.log`） |
| 定向（6 文件） | `test_ml_split_no_leakage / test_confidence_calibration / test_intent_classifier / test_component_classifier / test_nlu_engine / test_controller_nlu` | **147 passed / 0 failed**（7.51 s，`a11_pytest_targeted.log`） |
| **全量** | `PYTHONPATH=. .venv/Scripts/python.exe -m pytest -q` | **1527 passed / 0 failed**（exit 0，59.65 s，`a11_pytest_full.log`） |

关键硬断言核对：`test_calibration_report_exists`（条目 ≥2）过；`TestBertIntentPredictor::test_short_commands`（查重/全板DRC跑一遍）过；`test_typical_queries`（TextCNN 10 条 + BERT 7 条）过；校准 ECE 容差/温度范围/精度不变全过。

## 10) 产物清单（本批重写）

`data/nlu_eval.json`（112 句）、`data/nlu_train_train.json`（1391）、`data/nlu_train_val.json`（156）、`data/intent_model.pt`（best ep15）、`data/intent_model_calibrated.pt`（T=1.0721）、`data/vocab.json`、`data/nlu_train_report.json`、`data/intent_bert_train_report.json`、`data/calibration_report.json`、`data/models/intent_bert/{model.onnx,intent_config.json,calibration.json,vocab.txt}`、`data/models/rbt3_finetuned/*`。均为训练脚本自身产物或指令授权重建的文件。

## 异常与如实记录

1. **REPORT_GEN +2 模板超出指令点名的族清单**：首次生成后 REPORT_GEN val=7 <8（36 模板 → n_val=round(36×0.2)=7 结构性下限；a10 三轮的 val=8 依赖占位符模板随机落位）。为使"每类 val ≥8"全面结构达标，追加 2 条 `{board}` 占位符模板（36→38），此后 10 类 val 全部 ≥8。该文件本批获授权修改、纯追加、单独补丁脚本与日志在案。
2. **生成器行尾 CRLF→LF**：原工作区文件为 CRLF（git autocrlf 检出态），补丁写回为 LF。语义 0 行删除已逐行核验；git diff 口径为干净的 61 insertions(+)/0 deletions，index 本为 LF，无实际影响。
3. **IntentClassifier 校准 ECE 微升 +0.0141**、BERT 内置校准 ECE 微升 +0.0040：均为"LBFGS/网格学 NLL 最优 T ≠ ECE 最优"的已知现象（a10 三轮已出现），在测试容差（+0.05）内，未做额外干预。
4. **新口径数字显著低于旧口径属预期**：0.8661/0.9375 对应的是零记忆红利的纯 OOD 评估集；与旧 84 句口径（含 33 句逐字在训）的 0.9881/0.9762 不可比。新集自本批起为固定评估集，后续批次与它比才有意义。
5. **辅助 digest 脚本改写句列表错字**：`a11_textcnn_report_digest.py` / `a11_dual_eval_digest.py` / `a11_bert_old_eval_digest.log` 的改写句清单第 3 项误写为「帮学校对一下…」（评估集内真实句子为「帮我校对一下…」），使这三个日志对第 3 条的"对"为空验证。权威判定以 `logs/a11_rewrite_verdict.py`（正确句子、两模型显式复测）及其日志为准，结论不受影响（该句在两份官方报告的错例列表中均不存在，显式复测 1.00/0.99 判对）。评估集文件本身无错字。
6. 未挑 seed（生成/训练均 seed 42）、未改任何标签、未改 `src/` 下除 `generate_nlu_data.py` 外的任何文件；`data/` 下元件侧产物未被触碰（`component_model_calibrated.pt` 由 `--model both` 按既有惯例重算且 T 精确复现 0.6687）。

## 遗留问题（建议下批）

1. **LOCAL_ONLY 仍是最弱类**：TextCNN val 6/9 + eval 3 错、BERT eval 8/11（3 错、含 conf 0.92 误判）。{page}/{file} 占位符模板解决的是 val 结构下限，措辞域本身仍窄，可继续扩口语变体（如"现在开的是哪个文件"类）。
2. **COMPONENT_LOOKUP 细粒度参数问句**（"查查这颗运放的带宽和压摆率"类）与 **BOM_HEALTH 供应链口语问句** 是 TextCNN 新集错例最集中的两族（各 2-3 条），模板措辞距离是主因。
3. 校准 ECE 微升趋势连续两批出现，若下批仍升可考虑 T 的 ECE 二次选择（在 NLL 最优 T 附近网格选 ECE 最小者）。
4. 33 个旧评估句逐字模板已全部复活入训 —— 训练覆盖变宽，但下一次评估集换代前新集 112 句仍是唯一干净外推指标，勿用旧 84 句做回归口径。

## 回滚说明

`baseline/`（223 MB）内全部文件按原路径拷回即可完全回滚到 a10 三轮状态；脚本回滚用 `baseline/generate_nlu_data.py.orig` 覆盖 `src/ml/generate_nlu_data.py`（`src/ml/train_intent.py` 本批零改动，无需处理；`train_intent_bert.py` 未被修改）。中间态与 diff 记录：`logs/a11_generate_nlu_data.py.before`、`logs/a11_diff_generate_nlu_data.txt`。

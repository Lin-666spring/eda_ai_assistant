# a14-B 路工程执行摘要（子代理汇报，2026-11-15）

执行依据：`DECISION_gate_2026-11-15.md`（0.98→0.97 重定）+ 调度授权 7 文件清单。
改动统计：7 files changed, 105 insertions(+), 21 deletions(-)。未跑全量 pytest（主代理验收统一跑）。

## 逐文件改动

### 1. src/config.py
- `NLU_CONFIDENCE_GATE_THRESHOLD` 默认 `"0.98"` → `"0.97"`。
- docstring `intent_confidence_gate` 段重写：默认 0.97 依据 a14 重定（引
  DECISION_gate_2026-11-15.md，数据源 a13 engineering/svc_gate_curve.json
  bert_main）——0.98 档误拦 4/103=3.88% 违约、0.97 档 3/103=2.91% 守约且
  拦截保护与 0.98 一致（band 错句 1/8、conf≥0.9 错句 1/4）、0.98 多拦唯一
  正确句 conf=0.9756 无佐证句、band conf 分布 0.9647/[空]/0.9756/[空]/0.9892
  细网格无更优点；a12 叙述压缩为一句沿革。
- SVC 段开头改「a13-B 批 2026-11-14 设置 0.90；BERT 主路径门 a14 起改 0.97」；
  SVC 曲线数字（0.98 误拦 7/96=7.29% 等）未动。

### 2. src/core/controller.py（仅注释）
- `_try_ai` 内 a13-B 注释：「intent_confidence_gate_svc（0.90），BERT 主路径
  0.98 不动；」→「…BERT 主路径门 a14 起 0.97；」。逻辑零改动。

### 3. tests/test_intent_gate_compound.py
- 模块头注释、`gate_on` fixture docstring、`TestNLUConfig.test_defaults`
  断言 0.98→0.97。
- `test_conf_at_gate_passes` 阈值口径 0.98→0.97（at-gate 语义随门重定）。
- `TestFormatCompoundReply` mock conf 0.98→0.97、reply 断言
  `"0.98" in reply` → `"0.97" in reply`。
- **新增参数化回归锚** `TestGate097MarginalAnchor.test_gate_097_marginal_sentence_executes`
  （ids: `gate097_marginal_executes` / `gate098_marginal_intercepts`）：
  句「查一下这颗电容的容值和精度」（已实测 keyword_has_evidence=False，
  a13 gate_eval_records.json bert_main 段 eng_conf=0.9756/evidence=false），
  gate=0.97 断言不拦 + controller 全链 EXECUTED_MARKER；gate=0.98 断言拦 +
  CLARIFY_MARKER，锁住档间差异。
- **连带修绿（授权文件内的语义必须项）**：`TestControllerGateDegradation` 的
  `test_gate_intercept_clarifies` / `test_gate_disabled_executes` mock conf
  0.97→0.95——原 0.97 在新门下 ≥gate 会放行，测试语义是「门下输入」，
  改用文件内既有口径值 0.95，保持 gate-on/gate-off 对照组对称。

### 4. tests/test_nlu_fallback_chain.py
- L12 模块 docstring：「BERT 主路径 0.98 不动」→「BERT 主路径门 a14 起 0.97」。
- `TestSvcGate.test_default_threshold_090` 断言 0.98→0.97。

### 5. eda_ai_assistant.spec
- datas：intent_bert 三行后追加 intent_svc 三产物（model.joblib /
  vectorizer.joblib / meta.json），带 a14 注释块（by-path 载入 +
  joblib 惰性导入 + sklearn 反序列化对静态分析不可见；产物缺失优雅降级）。
- hiddenimports：onnxruntime/tokenizers 之后追加 `joblib`、`sklearn`、
  `sklearn.feature_extraction.text`、`sklearn.svm._classes`，带同样式注释
  （pickle 重建需精确模块路径；其余子模块由 hooks-contrib sklearn hook 收集）。

### 6. requirements.txt
- BERT ONNX 区块（onnxruntime/tokenizers 之后）追加：
  `scikit-learn>=1.3.0`（char-SVC 后备，a14 起随 exe 分发）、
  `joblib>=1.3.0`（SVC/TF-IDF 产物加载，svc_predictor 惰性导入），
  注释列对齐既有风格。

### 7. docs/意图模型链_a13_2026-11-14.md
- 置信门段：「BERT 主路径 0.98（a12 口径，不动）」→ 0.97（a14 重定 +
  违约/守约数字 + 证据文件路径）；SVC 段 0.90 数字未动。
- 文末追加「## a14 批注（2026-11-15）」两行（门重定 + SVC 随 exe 分发）。

## 验证结果

命令（test_config.py 不存在，按调度指示去掉该参数）：

```
.venv/Scripts/python.exe -m pytest tests/test_intent_gate_compound.py tests/test_nlu_fallback_chain.py -x -q
.venv/Scripts/python.exe -m compileall src -q
```

定向测试输出末尾（日志：logs/subagent_b_targeted_tests.log）：

```
........................................................................ [100%]
72 passed in 9.86s
```

- 新锚点测试单独跑：2 passed
  （`test_gate_097_marginal_sentence_executes[gate097_marginal_executes]` /
  `[gate098_marginal_intercepts]`）。
- compileall：exit 0（无输出 = 无编译错误）。
- 中途失败 1 次并已修绿：`test_gate_intercept_clarifies` mock conf=0.97 在
  新门下放行（见上第 3 节连带修绿说明）。

## 发现但未处理（按纪律上报，不自作主张）

1. **执行事故与恢复**：对 src/config.py 首次编辑误用整文件覆写（文件只剩
   47 行）。因该文件在改动前工作树与 HEAD（de505a4，a13 提交）完全一致
   （`git status` 仅见本次误写、且 HEAD 版本与此前读到的 L177-249 逐行
   吻合），用只读 `git show HEAD:src/config.py` 取回原文后重新施加目标
   改动，最终 diff 已逐行核对仅为预期三处。未执行任何 git 写操作
   （无 commit/branch/stash）。
2. **残留 0.98 旧口径注释（未授权行，未动）**：
   - `src/core/controller.py:1487` 「router 门（BERT 主路径 0.98 语义不动）」；
   - `tests/test_nlu_fallback_chain.py:278/348/354/409` 「0.98 门语义不动 /
     0.98 门不动」注释与行内注（测试语义仍成立：0.95 < 0.97 仍拦，仅注释
     陈旧）。若需统一措辞，属授权文件内小改，请主代理定夺。
3. `tests/test_config.py` 不存在，定向命令按指示去参执行。
4. grep 复核：src/ 下无 BERT 门 0.98 硬编码残留（nlu_engine.py 的 0.98 均
   为 SVC 曲线数据注释），门值全部运行时读 `config.nlu.intent_confidence_gate`。
5. 遵调度未跑全量 pytest；金样 126 快照漂移风险（conf∈(0.97,0.98) 无佐证句
   澄清→执行）按 DECISION 文件属主代理验收口径。

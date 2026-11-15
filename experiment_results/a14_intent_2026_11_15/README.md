# a14 批 — BERT 门重定 + exe 打包收口（2026-11-15）

a13 遗留 1/2/3 条处置批。三路串行：A 主代理决策（零新跑）→ B 子代理工程
落地（7 文件）→ C 子代理构建验证（发现并修复 torch 红线既存违规）。

## 结论

1. **BERT 主路径置信门 0.98→0.97**：a13 模型上 0.98 误拦 3.88% 违约 <3%
   约束；0.97 误拦 2.91% 恢复守约且拦截保护零损失（决策与证据：
   DECISION_gate_2026-11-15.md；回归锚 TestGate097MarginalAnchor）。
2. **exe 打包收口**：spec datas 补 data/models/intent_svc 三产物、
   hiddenimports 补 joblib/sklearn 栈；requirements 转正 scikit-learn/joblib。
3. **torch 红线既存违规（本批照出并修复）**：对照探针证明 a14 前 spec 构建
   已含 torch 371MB（根源：src.ml 包 __init__ 顶层 import torch；scipy/
   sklearn vendored array_api_compat 放大）；spec 加 `excludes=['torch']`
   修复重建：torch 与全部卫星出图，_internal 751M→311M（−59%），SVC/BERT
   栈完整。全程见 ANALYSIS 第四节。注意：dist/ 内旧 v0.8.0 zip 仍是带
   torch 旧构建，下次发布须重打包。
4. 全量 1599 passed（基线 1597+锚 2）；金样零漂移。
5. 摆钟终态口径写入 ANALYSIS 第五节（论文用）。

## 目录

- `DECISION_gate_2026-11-15.md` — A 路决策笔记（主代理）
- `pre/` — 批前快照（7 文件 + git 状态/HEAD）
- `subagent_b_summary.md` — B 路子代理汇报
- `subagent_c_summary.md` — C 路首轮构建核验汇报（红线发现）
- `ANALYSIS_2026-11-15.md` — 主代理分析（红线事件全程）
- `logs/` — build_c.log（首轮）、build_c2_fixed.log（修复重建）、
  probe_old_spec_build.log（对照探针）、full_pytest.log、定向测试日志

## 遗留（a15 候选）

1. `src/ml/__init__.py` 顶层 torch 副作用治本（惰性导入）——构建图与
   dev 侧双收益（本批 excludes 只是构建侧截断）；
2. exe 无头冒烟入口（API/--smoke），静态核验升级为运行时核验；
3. 下次发布用新构建重打包（dist/ 旧 v0.8.0 zip 为带 torch 版）；
4. 双意图输出层（G1 天花板 0.50，a13 遗留4 顺延）。

## 回滚

B 路 7 文件 git 可回退；门口径 env 可覆盖（NLU_CONFIDENCE_GATE_THRESHOLD）；
spec excludes 删一行即回到带 torch 状态（不建议）；探针产物在系统临时目录
（a14_probe/，验收后清理），批目录内不含大文件。

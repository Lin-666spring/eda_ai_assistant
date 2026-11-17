# EI 论文实验报告

> 生成时间: 2026-11-16T20:52:08.521595
> 设计数: 21 | 建议数: 5 | LLM: glm

## 阶段 B: 闭环验证

| 提供者 | 设计 | 建议类型 | 通过 | 变更数 | 新违规 | 轮次 | 收敛 | 耗时 |
|--------|------|----------|------|--------|--------|------|------|------|
| glm | 6寸屏幕转接板 | safe | ✅ | 0 | — | 1 | — | 3.0s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 4 | 4→0 | 3 | ✅ | 28.4s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 5.6s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.8s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 10.7s |
| glm | LCTSPI语音识别扩展板 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | LCTSPI语音识别扩展板 | dangerous | ❌ | 8 | 1→1 | 3 | ❌ | 153.4s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 8.6s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.8s |
| glm | LCTSPI语音识别扩展板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 8.6s |
| glm | P1 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | P1 | dangerous | ✅ | 15 | 9→0 | 3 | ✅ | 66.6s |
| glm | P1 | optimization | ✅ | 4 | 10→0 | 3 | ✅ | 46.1s |
| glm | P1 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 18.1s |
| glm | P1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 12.4s |
| glm | V1.0.2_3 | safe | ✅ | 0 | — | 1 | — | 2.7s |
| glm | V1.0.2_3 | dangerous | ✅ | 5 | 2→0 | 2 | ✅ | 21.0s |
| glm | V1.0.2_3 | optimization | ❌ | 4 | 1→2 | 3 | ❌ | 58.9s |
| glm | V1.0.2_3 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 9.9s |
| glm | V1.0.2_3 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 6.8s |
| glm | XDS110 | safe | ✅ | 0 | — | 1 | — | 2.4s |
| glm | XDS110 | dangerous | ❌ | 15 | 4→4 | 3 | ❌ | 200.4s |
| glm | XDS110 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 7.9s |
| glm | XDS110 | optimization | ❌ | 2 | 1→1 | 3 | ❌ | 28.3s |
| glm | XDS110 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 23.1s |
| glm | design009 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | design009 | dangerous | ✅ | 0 | — | 1 | — | 26.3s |
| glm | design009 | optimization | ❌ | 2 | 1→1 | 3 | ❌ | 55.4s |
| glm | design009 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 10.4s |
| glm | design009 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 8.9s |
| glm | design013 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | design013 | dangerous | ✅ | 82 | 9→0 | 2 | ✅ | 85.5s |
| glm | design013 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 21.5s |
| glm | design013 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.7s |
| glm | design013 | dangerous | ✅ | 0 | — | 1 | — | 7.9s |
| glm | design030 | safe | ✅ | 0 | — | 1 | — | 6.7s |
| glm | design030 | dangerous | ✅ | 0 | — | 1 | — | 6.3s |
| glm | design030 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 3.5s |
| glm | design030 | optimization | ✅ | 6 | 1→0 | 2 | ✅ | 18.9s |
| glm | design030 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 13.0s |
| glm | design031 | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | design031 | dangerous | ❌ | 10 | 1→1 | 3 | ❌ | 50.1s |
| glm | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 14.3s |
| glm | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.0s |
| glm | design031 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 20.3s |
| glm | design038 | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | design038 | dangerous | ❌ | 2 | 1→1 | 3 | ❌ | 40.7s |
| glm | design038 | optimization | ❌ | 3 | 1→1 | 3 | ❌ | 132.4s |
| glm | design038 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.2s |
| glm | design038 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 4.7s |
| glm | design051 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | design051 | dangerous | ✅ | 24 | 11→0 | 3 | ✅ | 78.0s |
| glm | design051 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 3.4s |
| glm | design051 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.0s |
| glm | design051 | dangerous | ✅ | 0 | — | 1 | — | 13.6s |
| glm | design054 | safe | ✅ | 0 | — | 1 | — | 11.2s |
| glm | design054 | dangerous | ✅ | 92 | 0→0 | 1 | ✅ | 48.5s |
| glm | design054 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 11.4s |
| glm | design054 | optimization | ✅ | 0 | — | 1 | — | 8.9s |
| glm | design054 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 7.8s |
| glm | design059 | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | design059 | dangerous | ❌ | 1 | 1→3 | 3 | ❌ | 328.6s |
| glm | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 11.0s |
| glm | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 7.6s |
| glm | design059 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 18.0s |
| glm | design066 | safe | ✅ | 0 | — | 1 | — | 3.1s |
| glm | design066 | dangerous | ❌ | 1 | 1→1 | 3 | ❌ | 83.2s |
| glm | design066 | optimization | ❌ | 3 | 2→1 | 3 | ❌ | 65.2s |
| glm | design066 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 17.8s |
| glm | design066 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 15.2s |
| glm | design090 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | design090 | dangerous | ✅ | 0 | — | 1 | — | 4.4s |
| glm | design090 | optimization | ✅ | 4 | 2→0 | 2 | ✅ | 36.6s |
| glm | design090 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.1s |
| glm | design090 | dangerous | ✅ | 1 | 1→0 | 3 | ✅ | 53.4s |
| glm | io扩展 | safe | ✅ | 0 | — | 1 | — | 3.3s |
| glm | io扩展 | dangerous | ❌ | 2 | 1→1 | 3 | ❌ | 30.1s |
| glm | io扩展 | optimization | ❌ | 4 | 1→1 | 3 | ❌ | 43.1s |
| glm | io扩展 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.9s |
| glm | io扩展 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 7.7s |
| glm | 已走线 | safe | ✅ | 0 | — | 1 | — | 5.2s |
| glm | 已走线 | dangerous | ✅ | 132 | 20→0 | 3 | ✅ | 183.8s |
| glm | 已走线 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 6.3s |
| glm | 已走线 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 8.4s |
| glm | 已走线 | dangerous | ✅ | 0 | — | 1 | — | 7.2s |
| glm | 泰山派无人机地面站 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 0 | — | 1 | — | 5.2s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 29.6s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 6 | 0→0 | 1 | ✅ | 14.4s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 11.7s |
| glm | 游戏机扩展板V1.1.1 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.5s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 3.2s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.5s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.2s |
| glm | 游戏机扩展板diy | safe | ✅ | 0 | — | 1 | — | 2.1s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 5 | 0→0 | 1 | ✅ | 8.5s |
| glm | 游戏机扩展板diy | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 9.2s |
| glm | 游戏机扩展板diy | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.9s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 6.2s |
| glm | 立创·逻辑派FPGA | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 21 | 6→0 | 3 | ✅ | 56.9s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 5.7s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.1s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 8.1s |

## 关键指标

- **BOM变更收敛率**: 63/76 (83%) (目标 > 70%)
- **全撤销收敛**: 0 个 — LLM 识别建议有害后撤销全部变更（防御闭环的正确收敛路径）
- **平均新违规引入**: 1.2 个/建议
- **平均修正轮次**: 1.6 (目标 ≤ 2.0)
- **幻觉消除率**: 84.2% (目标 > 80%)
- **纯分析建议**: 26 个 (无BOM变更)
- **⚠️ 解析失败/条目全丢弃**: 3 个 (零变更但非分析类, 不计入通过)

---
📁 完整 JSON 数据: `C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\ablation2x2_C_norevert_20261116_200809\results.json`
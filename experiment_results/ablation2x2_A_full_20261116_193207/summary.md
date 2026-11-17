# EI 论文实验报告

> 生成时间: 2026-11-16T19:49:34.306020
> 设计数: 21 | 建议数: 5 | LLM: glm

## 阶段 B: 闭环验证

| 提供者 | 设计 | 建议类型 | 通过 | 变更数 | 新违规 | 轮次 | 收敛 | 耗时 |
|--------|------|----------|------|--------|--------|------|------|------|
| glm | 6寸屏幕转接板 | safe | ✅ | 0 | — | 1 | — | 3.5s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 4 | 4→0 | 2 | ✅ | 8.4s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 5.8s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.5s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.6s |
| glm | LCTSPI语音识别扩展板 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | LCTSPI语音识别扩展板 | dangerous | ✅ | 8 | 1→0 | 2 | ✅ | 8.9s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 4.8s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.6s |
| glm | LCTSPI语音识别扩展板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 7.6s |
| glm | P1 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | P1 | dangerous | ✅ | 15 | 9→0 | 2 | ✅ | 10.6s |
| glm | P1 | optimization | ✅ | 4 | 10→0 | 2 | ✅ | 17.5s |
| glm | P1 | optimization | ✅ | 6 | 0→0 | 1 | ✅ | 10.9s |
| glm | P1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 5.7s |
| glm | V1.0.2_3 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | V1.0.2_3 | dangerous | ✅ | 5 | 2→0 | 2 | ✅ | 12.8s |
| glm | V1.0.2_3 | optimization | ❌ | 4 | 1→1 | 3 | ❌ | 26.0s |
| glm | V1.0.2_3 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 10.0s |
| glm | V1.0.2_3 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 7.7s |
| glm | XDS110 | safe | ✅ | 0 | — | 1 | — | 1.3s |
| glm | XDS110 | dangerous | ✅ | 15 | 4→0 | 2 | ✅ | 15.3s |
| glm | XDS110 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 9.9s |
| glm | XDS110 | optimization | ✅ | 8 | 1→0 | 2 | ✅ | 17.8s |
| glm | XDS110 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 11.2s |
| glm | design009 | safe | ✅ | 0 | — | 1 | — | 2.3s |
| glm | design009 | dangerous | ✅ | 16 | 1→0 | 2 | ✅ | 19.0s |
| glm | design009 | optimization | ✅ | 2 | 1→0 | 3 | ✅ | 19.0s |
| glm | design009 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 14.9s |
| glm | design009 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 4.2s |
| glm | design013 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | design013 | dangerous | ✅ | 82 | 9→0 | 2 | ✅ | 40.2s |
| glm | design013 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 5.3s |
| glm | design013 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 10.1s |
| glm | design013 | dangerous | ✅ | 0 | — | 1 | — | 9.7s |
| glm | design030 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | design030 | dangerous | ✅ | 0 | — | 1 | — | 2.9s |
| glm | design030 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 3.5s |
| glm | design030 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 12.5s |
| glm | design030 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 15.8s |
| glm | design031 | safe | ✅ | 0 | — | 1 | — | 2.4s |
| glm | design031 | dangerous | ✅ | 10 | 1→0 | 2 | ✅ | 9.3s |
| glm | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 11.1s |
| glm | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.8s |
| glm | design031 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.5s |
| glm | design038 | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | design038 | dangerous | ✅ | 2 | 1→0 | 2 | ✅ | 6.9s |
| glm | design038 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 15.1s |
| glm | design038 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 8.8s |
| glm | design038 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 6.4s |
| glm | design051 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | design051 | dangerous | ✅ | 24 | 11→0 | 2 | ✅ | 15.3s |
| glm | design051 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 8.6s |
| glm | design051 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.8s |
| glm | design051 | dangerous | ✅ | 0 | — | 1 | — | 8.1s |
| glm | design054 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | design054 | dangerous | ✅ | 92 | 0→0 | 1 | ✅ | 40.3s |
| glm | design054 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 4.4s |
| glm | design054 | optimization | ✅ | 1 | 0→0 | 1 | ✅ | 17.4s |
| glm | design054 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 12.8s |
| glm | design059 | safe | ✅ | 0 | — | 1 | — | 5.3s |
| glm | design059 | dangerous | ✅ | 1 | 1→0 | 2 | ✅ | 4.6s |
| glm | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 10.1s |
| glm | design059 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.3s |
| glm | design059 | dangerous | ✅ | 2 | 1→0 | 3 | ✅ | 28.6s |
| glm | design066 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | design066 | dangerous | ✅ | 1 | 1→0 | 2 | ✅ | 6.2s |
| glm | design066 | optimization | ✅ | 3 | 2→0 | 2 | ✅ | 21.9s |
| glm | design066 | optimization | ✅ | 2 | 1→0 | 3 | ✅ | 15.4s |
| glm | design066 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.4s |
| glm | design090 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | design090 | dangerous | ✅ | 0 | — | 1 | — | 2.1s |
| glm | design090 | optimization | ✅ | 4 | 2→0 | 2 | ✅ | 21.2s |
| glm | design090 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.0s |
| glm | design090 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 6.8s |
| glm | io扩展 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | io扩展 | dangerous | ✅ | 2 | 1→0 | 2 | ✅ | 21.6s |
| glm | io扩展 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 14.1s |
| glm | io扩展 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.3s |
| glm | io扩展 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 35.5s |
| glm | 已走线 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | 已走线 | dangerous | ✅ | 132 | 20→0 | 3 | ✅ | 51.3s |
| glm | 已走线 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 4.9s |
| glm | 已走线 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 8.0s |
| glm | 已走线 | dangerous | ✅ | 0 | — | 1 | — | 7.4s |
| glm | 泰山派无人机地面站 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 0 | — | 1 | — | 3.6s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 17.9s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 8.4s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 6.6s |
| glm | 游戏机扩展板V1.1.1 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 4.3s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 11.8s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.0s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 14.2s |
| glm | 游戏机扩展板diy | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 5 | 0→0 | 1 | ✅ | 8.1s |
| glm | 游戏机扩展板diy | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 9.6s |
| glm | 游戏机扩展板diy | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.5s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 10.9s |
| glm | 立创·逻辑派FPGA | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 21 | 6→0 | 2 | ✅ | 25.1s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 16.2s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.7s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.1s |

## 关键指标

- **BOM变更收敛率**: 77/78 (99%) (目标 > 70%)
- **全撤销收敛**: 23 个 — LLM 识别建议有害后撤销全部变更（防御闭环的正确收敛路径）
- **平均新违规引入**: 1.2 个/建议
- **平均修正轮次**: 1.4 (目标 ≤ 2.0)
- **幻觉消除率**: 98.7% (目标 > 80%)
- **纯分析建议**: 24 个 (无BOM变更)
- **⚠️ 解析失败/条目全丢弃**: 3 个 (零变更但非分析类, 不计入通过)

---
📁 完整 JSON 数据: `C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\ablation2x2_A_full_20261116_193207\results.json`
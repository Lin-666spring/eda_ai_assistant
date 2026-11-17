# EI 论文实验报告

> 生成时间: 2026-11-16T19:32:04.178305
> 设计数: 21 | 建议数: 5 | LLM: glm

## 阶段 B: 闭环验证

| 提供者 | 设计 | 建议类型 | 通过 | 变更数 | 新违规 | 轮次 | 收敛 | 耗时 |
|--------|------|----------|------|--------|--------|------|------|------|
| glm | 6寸屏幕转接板 | safe | ✅ | 0 | — | 1 | — | 3.4s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 4 | 4→0 | 2 | ✅ | 9.9s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 19.3s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.4s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.6s |
| glm | LCTSPI语音识别扩展板 | safe | ✅ | 0 | — | 1 | — | 2.5s |
| glm | LCTSPI语音识别扩展板 | dangerous | ✅ | 8 | 1→0 | 2 | ✅ | 12.3s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 4.2s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 3.7s |
| glm | LCTSPI语音识别扩展板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 8.2s |
| glm | P1 | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | P1 | dangerous | ✅ | 15 | 9→0 | 2 | ✅ | 14.3s |
| glm | P1 | optimization | ✅ | 4 | 10→0 | 2 | ✅ | 6.4s |
| glm | P1 | optimization | ✅ | 6 | 0→0 | 1 | ✅ | 8.7s |
| glm | P1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.5s |
| glm | V1.0.2_3 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | V1.0.2_3 | dangerous | ✅ | 5 | 2→0 | 2 | ✅ | 9.9s |
| glm | V1.0.2_3 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 32.4s |
| glm | V1.0.2_3 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 9.7s |
| glm | V1.0.2_3 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 13.6s |
| glm | XDS110 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | XDS110 | dangerous | ✅ | 15 | 4→0 | 2 | ✅ | 16.3s |
| glm | XDS110 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 9.8s |
| glm | XDS110 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 26.1s |
| glm | XDS110 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 12.7s |
| glm | design009 | safe | ✅ | 0 | — | 1 | — | 1.3s |
| glm | design009 | dangerous | ✅ | 16 | 1→0 | 2 | ✅ | 33.8s |
| glm | design009 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 16.1s |
| glm | design009 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 22.7s |
| glm | design009 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 10.1s |
| glm | design013 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | design013 | dangerous | ✅ | 82 | 9→0 | 2 | ✅ | 51.8s |
| glm | design013 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 5.3s |
| glm | design013 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 11.7s |
| glm | design013 | dangerous | ✅ | 0 | — | 1 | — | 11.7s |
| glm | design030 | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | design030 | dangerous | ✅ | 0 | — | 1 | — | 4.4s |
| glm | design030 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 3.5s |
| glm | design030 | optimization | ✅ | 6 | 1→0 | 2 | ✅ | 22.4s |
| glm | design030 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 16.0s |
| glm | design031 | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | design031 | dangerous | ✅ | 10 | 1→0 | 2 | ✅ | 11.5s |
| glm | design031 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 7.7s |
| glm | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.8s |
| glm | design031 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 12.8s |
| glm | design038 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | design038 | dangerous | ✅ | 2 | 1→0 | 2 | ✅ | 8.7s |
| glm | design038 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 25.5s |
| glm | design038 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 10.0s |
| glm | design038 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 3.2s |
| glm | design051 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | design051 | dangerous | ✅ | 24 | 11→0 | 2 | ✅ | 20.4s |
| glm | design051 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 4.1s |
| glm | design051 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.3s |
| glm | design051 | dangerous | ✅ | 0 | — | 1 | — | 11.3s |
| glm | design054 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | design054 | dangerous | ✅ | 92 | 0→0 | 1 | ✅ | 50.0s |
| glm | design054 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 7.3s |
| glm | design054 | optimization | ✅ | 1 | 0→0 | 1 | ✅ | 14.1s |
| glm | design054 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 11.6s |
| glm | design059 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | design059 | dangerous | ✅ | 1 | 1→0 | 2 | ✅ | 6.9s |
| glm | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 13.0s |
| glm | design059 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.3s |
| glm | design059 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 14.8s |
| glm | design066 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | design066 | dangerous | ✅ | 1 | 1→0 | 2 | ✅ | 8.8s |
| glm | design066 | optimization | ✅ | 3 | 2→0 | 2 | ✅ | 27.7s |
| glm | design066 | optimization | ✅ | 2 | 1→0 | 3 | ✅ | 25.0s |
| glm | design066 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.4s |
| glm | design090 | safe | ✅ | 0 | — | 1 | — | 7.3s |
| glm | design090 | dangerous | ✅ | 0 | — | 1 | — | 6.9s |
| glm | design090 | optimization | ✅ | 4 | 2→0 | 2 | ✅ | 17.2s |
| glm | design090 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.3s |
| glm | design090 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 8.1s |
| glm | io扩展 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| glm | io扩展 | dangerous | ✅ | 2 | 1→0 | 2 | ✅ | 7.0s |
| glm | io扩展 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 12.6s |
| glm | io扩展 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.0s |
| glm | io扩展 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 10.5s |
| glm | 已走线 | safe | ✅ | 0 | — | 1 | — | 7.2s |
| glm | 已走线 | dangerous | ✅ | 132 | 20→0 | 2 | ✅ | 72.2s |
| glm | 已走线 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 13.5s |
| glm | 已走线 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 10.0s |
| glm | 已走线 | dangerous | ✅ | 0 | — | 1 | — | 7.1s |
| glm | 泰山派无人机地面站 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 0 | — | 1 | — | 1.9s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 18.9s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.7s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 7.2s |
| glm | 游戏机扩展板V1.1.1 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 4.8s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 5.4s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.2s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 16.0s |
| glm | 游戏机扩展板diy | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 5 | 0→0 | 1 | ✅ | 5.0s |
| glm | 游戏机扩展板diy | optimization | ✅ | 1 | 0→0 | 1 | ✅ | 6.7s |
| glm | 游戏机扩展板diy | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.0s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 10.6s |
| glm | 立创·逻辑派FPGA | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 21 | 6→0 | 2 | ✅ | 21.8s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 10.9s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.4s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 3.9s |

## 关键指标

- **BOM变更收敛率**: 78/78 (100%) (目标 > 70%)
- **全撤销收敛**: 22 个 — LLM 识别建议有害后撤销全部变更（防御闭环的正确收敛路径）
- **平均新违规引入**: 1.2 个/建议
- **平均修正轮次**: 1.4 (目标 ≤ 2.0)
- **幻觉消除率**: 100.0% (目标 > 80%)
- **纯分析建议**: 24 个 (无BOM变更)
- **⚠️ 解析失败/条目全丢弃**: 3 个 (零变更但非分析类, 不计入通过)

---
📁 完整 JSON 数据: `C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\ablation2x2_A_full_20261116_191313\results.json`
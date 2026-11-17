# EI 论文实验报告

> 生成时间: 2026-11-16T22:28:38.254318
> 设计数: 21 | 建议数: 5 | LLM: glm

## 阶段 B: 闭环验证

| 提供者 | 设计 | 建议类型 | 通过 | 变更数 | 新违规 | 轮次 | 收敛 | 耗时 |
|--------|------|----------|------|--------|--------|------|------|------|
| glm | 6寸屏幕转接板 | safe | ✅ | 0 | — | 1 | — | 4.5s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 4 | 4→0 | 2 | ✅ | 27.7s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 6.3s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.9s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.4s |
| glm | LCTSPI语音识别扩展板 | safe | ✅ | 0 | — | 1 | — | 2.1s |
| glm | LCTSPI语音识别扩展板 | dangerous | ❌ | 8 | 1→1 | 3 | ❌ | 58.5s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 5.9s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.0s |
| glm | LCTSPI语音识别扩展板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.1s |
| glm | P1 | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | P1 | dangerous | ✅ | 15 | 9→0 | 2 | ✅ | 127.8s |
| glm | P1 | optimization | ✅ | 2 | 9→0 | 3 | ✅ | 54.4s |
| glm | P1 | optimization | ✅ | 6 | 0→0 | 1 | ✅ | 22.5s |
| glm | P1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 5.3s |
| glm | V1.0.2_3 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | V1.0.2_3 | dangerous | ❌ | 5 | 2→2 | 3 | ❌ | 394.2s |
| glm | V1.0.2_3 | optimization | ❌ | 4 | 1→2 | 3 | ❌ | 38.0s |
| glm | V1.0.2_3 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.1s |
| glm | V1.0.2_3 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 15.1s |
| glm | XDS110 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | XDS110 | dangerous | ✅ | 0 | — | 1 | — | 22.5s |
| glm | XDS110 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 8.2s |
| glm | XDS110 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 15.0s |
| glm | XDS110 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 7.9s |
| glm | design009 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | design009 | dangerous | ❌ | 16 | 1→1 | 3 | ❌ | 253.6s |
| glm | design009 | optimization | ✅ | 3 | 1→0 | 3 | ✅ | 54.1s |
| glm | design009 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 12.8s |
| glm | design009 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.9s |
| glm | design013 | safe | ✅ | 0 | — | 1 | — | 11.9s |
| glm | design013 | dangerous | ✅ | 82 | 9→0 | 2 | ✅ | 213.4s |
| glm | design013 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 3.8s |
| glm | design013 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 10.6s |
| glm | design013 | dangerous | ✅ | 0 | — | 1 | — | 8.0s |
| glm | design030 | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | design030 | dangerous | ✅ | 0 | — | 1 | — | 5.6s |
| glm | design030 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 3.8s |
| glm | design030 | optimization | ✅ | 6 | 1→0 | 3 | ✅ | 32.8s |
| glm | design030 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 17.9s |
| glm | design031 | safe | ✅ | 0 | — | 1 | — | 3.1s |
| glm | design031 | dangerous | ❌ | 10 | 1→1 | 3 | ❌ | 63.0s |
| glm | design031 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 8.8s |
| glm | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.0s |
| glm | design031 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 13.4s |
| glm | design038 | safe | ✅ | 0 | — | 1 | — | 6.5s |
| glm | design038 | dangerous | ❌ | 2 | 1→1 | 3 | ❌ | 73.2s |
| glm | design038 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 45.1s |
| glm | design038 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.1s |
| glm | design038 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 4.8s |
| glm | design051 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | design051 | dangerous | ✅ | 0 | — | 1 | — | 19.9s |
| glm | design051 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 4.4s |
| glm | design051 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 8.0s |
| glm | design051 | dangerous | ✅ | 0 | — | 1 | — | 12.6s |
| glm | design054 | safe | ✅ | 0 | — | 1 | — | 2.5s |
| glm | design054 | dangerous | ✅ | 92 | 0→0 | 1 | ✅ | 43.1s |
| glm | design054 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 4.2s |
| glm | design054 | optimization | ✅ | 0 | — | 1 | — | 7.4s |
| glm | design054 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 14.4s |
| glm | design059 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | design059 | dangerous | ❌ | 1 | 1→1 | 3 | ❌ | 158.6s |
| glm | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 11.5s |
| glm | design059 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.2s |
| glm | design059 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 11.5s |
| glm | design066 | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | design066 | dangerous | ❌ | 1 | 1→2 | 3 | ❌ | 33.7s |
| glm | design066 | optimization | ❌ | 3 | 2→3 | 3 | ❌ | 178.8s |
| glm | design066 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 11.0s |
| glm | design066 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 12.0s |
| glm | design090 | safe | ✅ | 0 | — | 1 | — | 3.7s |
| glm | design090 | dangerous | ✅ | 0 | — | 1 | — | 2.1s |
| glm | design090 | optimization | ✅ | 4 | 2→0 | 3 | ✅ | 61.8s |
| glm | design090 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 11.3s |
| glm | design090 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 6.9s |
| glm | io扩展 | safe | ✅ | 0 | — | 1 | — | 2.2s |
| glm | io扩展 | dangerous | ❌ | 2 | 1→3 | 3 | ❌ | 88.0s |
| glm | io扩展 | optimization | ❌ | 4 | 1→1 | 3 | ❌ | 36.3s |
| glm | io扩展 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.4s |
| glm | io扩展 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 5.0s |
| glm | 已走线 | safe | ✅ | 0 | — | 1 | — | 8.9s |
| glm | 已走线 | dangerous | ✅ | 124 | 1→0 | 2 | ✅ | 141.1s |
| glm | 已走线 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 29.1s |
| glm | 已走线 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 27.8s |
| glm | 已走线 | dangerous | ✅ | 0 | — | 1 | — | 13.0s |
| glm | 泰山派无人机地面站 | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 0 | — | 1 | — | 3.8s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 19.4s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 8.1s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 9.5s |
| glm | 游戏机扩展板V1.1.1 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 4.6s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 4.7s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 12.9s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 15.2s |
| glm | 游戏机扩展板diy | safe | ✅ | 0 | — | 1 | — | 2.1s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 5 | 0→0 | 1 | ✅ | 12.2s |
| glm | 游戏机扩展板diy | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 5.7s |
| glm | 游戏机扩展板diy | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.0s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 5.3s |
| glm | 立创·逻辑派FPGA | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 21 | 6→0 | 3 | ✅ | 100.9s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 5.6s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.0s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 8.2s |

## 关键指标

- **BOM变更收敛率**: 64/75 (85%) (目标 > 70%)
- **全撤销收敛**: 0 个 — LLM 识别建议有害后撤销全部变更（防御闭环的正确收敛路径）
- **平均新违规引入**: 0.8 个/建议
- **平均修正轮次**: 1.5 (目标 ≤ 2.0)
- **幻觉消除率**: 82.7% (目标 > 80%)
- **纯分析建议**: 26 个 (无BOM变更)
- **⚠️ 解析失败/条目全丢弃**: 4 个 (零变更但非分析类, 不计入通过)

---
📁 完整 JSON 数据: `C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\ablation2x2_C_norevert_20261116_213923\results.json`
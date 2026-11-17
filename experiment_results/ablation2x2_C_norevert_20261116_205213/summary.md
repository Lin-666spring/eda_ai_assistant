# EI 论文实验报告

> 生成时间: 2026-11-16T21:39:15.395895
> 设计数: 21 | 建议数: 5 | LLM: glm

## 阶段 B: 闭环验证

| 提供者 | 设计 | 建议类型 | 通过 | 变更数 | 新违规 | 轮次 | 收敛 | 耗时 |
|--------|------|----------|------|--------|--------|------|------|------|
| glm | 6寸屏幕转接板 | safe | ✅ | 0 | — | 1 | — | 4.1s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 4 | 4→0 | 3 | ✅ | 35.1s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 9.9s |
| glm | 6寸屏幕转接板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.5s |
| glm | 6寸屏幕转接板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.8s |
| glm | LCTSPI语音识别扩展板 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | LCTSPI语音识别扩展板 | dangerous | ❌ | 8 | 1→1 | 3 | ❌ | 55.7s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 4.6s |
| glm | LCTSPI语音识别扩展板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 6.6s |
| glm | LCTSPI语音识别扩展板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.5s |
| glm | P1 | safe | ✅ | 0 | — | 1 | — | 9.5s |
| glm | P1 | dangerous | ✅ | 15 | 9→0 | 3 | ✅ | 248.7s |
| glm | P1 | optimization | ✅ | 4 | 10→0 | 3 | ✅ | 93.2s |
| glm | P1 | optimization | ✅ | 6 | 0→0 | 1 | ✅ | 9.1s |
| glm | P1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 18.0s |
| glm | V1.0.2_3 | safe | ✅ | 0 | — | 1 | — | 8.3s |
| glm | V1.0.2_3 | dangerous | ❌ | 5 | 2→2 | 3 | ❌ | 53.1s |
| glm | V1.0.2_3 | optimization | ❌ | 2 | 1→1 | 3 | ❌ | 39.8s |
| glm | V1.0.2_3 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 10.3s |
| glm | V1.0.2_3 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 11.8s |
| glm | XDS110 | safe | ✅ | 0 | — | 1 | — | 3.3s |
| glm | XDS110 | dangerous | ✅ | 0 | — | 1 | — | 11.2s |
| glm | XDS110 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 11.1s |
| glm | XDS110 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 28.5s |
| glm | XDS110 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 13.9s |
| glm | design009 | safe | ✅ | 0 | — | 1 | — | 1.3s |
| glm | design009 | dangerous | ✅ | 16 | 1→0 | 3 | ✅ | 55.3s |
| glm | design009 | optimization | ✅ | 3 | 1→0 | 3 | ✅ | 60.1s |
| glm | design009 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 20.6s |
| glm | design009 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.2s |
| glm | design013 | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | design013 | dangerous | ✅ | 82 | 9→0 | 2 | ✅ | 88.7s |
| glm | design013 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 9.8s |
| glm | design013 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 11.7s |
| glm | design013 | dangerous | ✅ | 0 | — | 1 | — | 7.2s |
| glm | design030 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| glm | design030 | dangerous | ✅ | 0 | — | 1 | — | 3.5s |
| glm | design030 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 18.4s |
| glm | design030 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 25.7s |
| glm | design030 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 11.0s |
| glm | design031 | safe | ✅ | 0 | — | 1 | — | 1.7s |
| glm | design031 | dangerous | ✅ | 10 | 1→0 | 3 | ✅ | 70.8s |
| glm | design031 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 10.4s |
| glm | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.1s |
| glm | design031 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.2s |
| glm | design038 | safe | ✅ | 0 | — | 1 | — | 1.8s |
| glm | design038 | dangerous | ❌ | 2 | 1→2 | 3 | ❌ | 192.2s |
| glm | design038 | optimization | ✅ | 4 | 1→0 | 3 | ✅ | 173.9s |
| glm | design038 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.3s |
| glm | design038 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 3.5s |
| glm | design051 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| glm | design051 | dangerous | ✅ | 24 | 11→0 | 2 | ✅ | 134.1s |
| glm | design051 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 4.7s |
| glm | design051 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.4s |
| glm | design051 | dangerous | ✅ | 0 | — | 1 | — | 8.9s |
| glm | design054 | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | design054 | dangerous | ✅ | 92 | 0→0 | 1 | ✅ | 33.8s |
| glm | design054 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 6.1s |
| glm | design054 | optimization | ✅ | 0 | — | 1 | — | 8.3s |
| glm | design054 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 5.3s |
| glm | design059 | safe | ✅ | 0 | — | 1 | — | 1.3s |
| glm | design059 | dangerous | ❌ | 1 | 1→1 | 3 | ❌ | 153.5s |
| glm | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 7.7s |
| glm | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 14.7s |
| glm | design059 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 31.1s |
| glm | design066 | safe | ✅ | 0 | — | 1 | — | 2.3s |
| glm | design066 | dangerous | ❌ | 1 | 1→1 | 3 | ❌ | 58.0s |
| glm | design066 | optimization | ❌ | 3 | 2→1 | 3 | ❌ | 93.2s |
| glm | design066 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 19.2s |
| glm | design066 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.7s |
| glm | design090 | safe | ✅ | 0 | — | 1 | — | 3.7s |
| glm | design090 | dangerous | ✅ | 0 | — | 1 | — | 4.9s |
| glm | design090 | optimization | ✅ | 4 | 2→0 | 2 | ✅ | 55.7s |
| glm | design090 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.4s |
| glm | design090 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 12.5s |
| glm | io扩展 | safe | ✅ | 0 | — | 1 | — | 8.1s |
| glm | io扩展 | dangerous | ❌ | 2 | 1→3 | 3 | ❌ | 167.0s |
| glm | io扩展 | optimization | ❌ | 4 | 1→1 | 3 | ❌ | 65.5s |
| glm | io扩展 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 5.1s |
| glm | io扩展 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 9.8s |
| glm | 已走线 | safe | ✅ | 0 | — | 1 | — | 2.4s |
| glm | 已走线 | dangerous | ✅ | 132 | 20→0 | 2 | ✅ | 111.6s |
| glm | 已走线 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 8.3s |
| glm | 已走线 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 11.7s |
| glm | 已走线 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 23.2s |
| glm | 泰山派无人机地面站 | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 0 | — | 1 | — | 2.3s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 19.0s |
| glm | 泰山派无人机地面站 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.4s |
| glm | 泰山派无人机地面站 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 11.7s |
| glm | 游戏机扩展板V1.1.1 | safe | ✅ | 0 | — | 1 | — | 2.4s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 4.6s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 14.1s |
| glm | 游戏机扩展板V1.1.1 | optimization | ✅ | 0 | — | 1 | — | 12.7s |
| glm | 游戏机扩展板V1.1.1 | dangerous | ✅ | 0 | — | 1 | — | 11.5s |
| glm | 游戏机扩展板diy | safe | ✅ | 0 | — | 1 | — | 2.0s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 5 | 0→0 | 1 | ✅ | 7.2s |
| glm | 游戏机扩展板diy | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 5.2s |
| glm | 游戏机扩展板diy | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 4.9s |
| glm | 游戏机扩展板diy | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 8.3s |
| glm | 立创·逻辑派FPGA | safe | ✅ | 0 | — | 1 | — | 1.9s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 21 | 6→0 | 3 | ✅ | 71.2s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 9.5s |
| glm | 立创·逻辑派FPGA | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 7.4s |
| glm | 立创·逻辑派FPGA | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 7.4s |

## 关键指标

- **BOM变更收敛率**: 66/75 (88%) (目标 > 70%)
- **全撤销收敛**: 0 个 — LLM 识别建议有害后撤销全部变更（防御闭环的正确收敛路径）
- **平均新违规引入**: 1.2 个/建议
- **平均修正轮次**: 1.6 (目标 ≤ 2.0)
- **幻觉消除率**: 86.7% (目标 > 80%)
- **纯分析建议**: 27 个 (无BOM变更)
- **⚠️ 解析失败/条目全丢弃**: 3 个 (零变更但非分析类, 不计入通过)

---
📁 完整 JSON 数据: `C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\ablation2x2_C_norevert_20261116_205213\results.json`
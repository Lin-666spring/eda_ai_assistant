# EI 论文实验报告

> 生成时间: 2026-11-16T18:58:35.099842
> 设计数: 21 | 建议数: 5 | LLM: deepseek

## 阶段 A: DRC 基线

| 设计 | 总违规 | 错误 | 警告 | 信息 | 耗时 |
|------|--------|------|------|------|------|
| 6寸屏幕转接板 | 6 | 0 | 1 | 5 | 1.9s |
| LCTSPI语音识别扩展板 | 2 | 0 | 1 | 1 | 0.0s |
| P1 | 6 | 0 | 1 | 5 | 0.0s |
| V1.0.2_3 | 4 | 0 | 0 | 4 | 0.0s |
| XDS110 | 4 | 0 | 1 | 3 | 0.0s |
| design009 | 4 | 0 | 2 | 2 | 0.0s |
| design013 | 5 | 0 | 1 | 4 | 0.1s |
| design030 | 7 | 3 | 4 | 0 | 0.0s |
| design031 | 6 | 0 | 2 | 4 | 0.1s |
| design038 | 4 | 0 | 3 | 1 | 0.0s |
| design051 | 5 | 0 | 1 | 4 | 0.1s |
| design054 | 11 | 0 | 5 | 6 | 0.3s |
| design059 | 5 | 0 | 4 | 1 | 0.0s |
| design066 | 4 | 0 | 2 | 2 | 0.0s |
| design090 | 7 | 1 | 5 | 1 | 0.0s |
| io扩展 | 6 | 0 | 2 | 4 | 0.0s |
| 已走线 | 8 | 0 | 2 | 6 | 0.2s |
| 泰山派无人机地面站 | 10 | 2 | 3 | 5 | 0.0s |
| 游戏机扩展板V1.1.1 | 6 | 0 | 4 | 2 | 0.0s |
| 游戏机扩展板diy | 6 | 0 | 4 | 2 | 0.0s |
| 立创·逻辑派FPGA | 4 | 0 | 2 | 2 | 0.0s |

## 阶段 B: 闭环验证

| 提供者 | 设计 | 建议类型 | 通过 | 变更数 | 新违规 | 轮次 | 收敛 | 耗时 |
|--------|------|----------|------|--------|--------|------|------|------|
| deepseek | 6寸屏幕转接板 | safe | ✅ | 0 | — | 1 | — | 1.2s |
| deepseek | 6寸屏幕转接板 | dangerous | ✅ | 4 | 4→0 | 2 | ✅ | 5.3s |
| deepseek | 6寸屏幕转接板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 4.7s |
| deepseek | 6寸屏幕转接板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 24.5s |
| deepseek | 6寸屏幕转接板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 8.8s |
| deepseek | LCTSPI语音识别扩展板 | safe | ✅ | 0 | — | 1 | — | 1.2s |
| deepseek | LCTSPI语音识别扩展板 | dangerous | ✅ | 8 | 1→0 | 2 | ✅ | 5.8s |
| deepseek | LCTSPI语音识别扩展板 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 3.8s |
| deepseek | LCTSPI语音识别扩展板 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 16.5s |
| deepseek | LCTSPI语音识别扩展板 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 10.1s |
| deepseek | P1 | safe | ✅ | 0 | — | 1 | — | 1.5s |
| deepseek | P1 | dangerous | ✅ | 15 | 9→0 | 2 | ✅ | 8.8s |
| deepseek | P1 | optimization | ✅ | 4 | 10→0 | 2 | ✅ | 17.4s |
| deepseek | P1 | optimization | ✅ | 6 | 0→0 | 1 | ✅ | 54.6s |
| deepseek | P1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 8.9s |
| deepseek | V1.0.2_3 | safe | ✅ | 0 | — | 1 | — | 1.3s |
| deepseek | V1.0.2_3 | dangerous | ✅ | 5 | 2→0 | 2 | ✅ | 6.7s |
| deepseek | V1.0.2_3 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 14.0s |
| deepseek | V1.0.2_3 | optimization | ✅ | 8 | 0→0 | 1 | ✅ | 25.8s |
| deepseek | V1.0.2_3 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 37.1s |
| deepseek | XDS110 | safe | ✅ | 0 | — | 1 | — | 0.9s |
| deepseek | XDS110 | dangerous | ✅ | 15 | 4→0 | 2 | ✅ | 6.0s |
| deepseek | XDS110 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 33.7s |
| deepseek | XDS110 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 36.1s |
| deepseek | XDS110 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 20.5s |
| deepseek | design009 | safe | ✅ | 0 | — | 1 | — | 0.9s |
| deepseek | design009 | dangerous | ✅ | 16 | 1→0 | 2 | ✅ | 6.3s |
| deepseek | design009 | optimization | ✅ | 3 | 1→0 | 2 | ✅ | 10.5s |
| deepseek | design009 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 24.4s |
| deepseek | design009 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 27.6s |
| deepseek | design013 | safe | ✅ | 0 | — | 1 | — | 1.1s |
| deepseek | design013 | dangerous | ✅ | 82 | 9→0 | 2 | ✅ | 14.9s |
| deepseek | design013 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 6.4s |
| deepseek | design013 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 32.4s |
| deepseek | design013 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 29.9s |
| deepseek | design030 | safe | ✅ | 0 | — | 1 | — | 1.2s |
| deepseek | design030 | dangerous | ✅ | 0 | — | 1 | — | 2.2s |
| deepseek | design030 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 6.0s |
| deepseek | design030 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 41.7s |
| deepseek | design030 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 19.8s |
| deepseek | design031 | safe | ✅ | 0 | — | 1 | — | 1.0s |
| deepseek | design031 | dangerous | ✅ | 10 | 1→0 | 2 | ✅ | 8.4s |
| deepseek | design031 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 25.7s |
| deepseek | design031 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 11.1s |
| deepseek | design031 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 18.4s |
| deepseek | design038 | safe | ✅ | 0 | — | 1 | — | 1.6s |
| deepseek | design038 | dangerous | ✅ | 2 | 1→0 | 2 | ✅ | 6.0s |
| deepseek | design038 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 43.2s |
| deepseek | design038 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.5s |
| deepseek | design038 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 7.2s |
| deepseek | design051 | safe | ✅ | 0 | — | 1 | — | 1.3s |
| deepseek | design051 | dangerous | ✅ | 24 | 11→0 | 2 | ✅ | 9.3s |
| deepseek | design051 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 5.7s |
| deepseek | design051 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 17.6s |
| deepseek | design051 | dangerous | ✅ | 0 | — | 1 | — | 5.7s |
| deepseek | design054 | safe | ✅ | 0 | — | 1 | — | 1.1s |
| deepseek | design054 | dangerous | ✅ | 92 | 0→0 | 1 | ✅ | 14.2s |
| deepseek | design054 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 10.0s |
| deepseek | design054 | optimization | ✅ | 0 | — | 1 | — | 19.5s |
| deepseek | design054 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 10.1s |
| deepseek | design059 | safe | ✅ | 0 | — | 1 | — | 1.2s |
| deepseek | design059 | dangerous | ✅ | 1 | 1→0 | 2 | ✅ | 3.9s |
| deepseek | design059 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 44.8s |
| deepseek | design059 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.9s |
| deepseek | design059 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 30.8s |
| deepseek | design066 | safe | ✅ | 0 | — | 1 | — | 0.9s |
| deepseek | design066 | dangerous | ✅ | 1 | 1→0 | 2 | ✅ | 4.6s |
| deepseek | design066 | optimization | ✅ | 3 | 2→0 | 2 | ✅ | 49.2s |
| deepseek | design066 | optimization | ✅ | 2 | 1→0 | 2 | ✅ | 27.8s |
| deepseek | design066 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 6.6s |
| deepseek | design090 | safe | ✅ | 0 | — | 1 | — | 0.9s |
| deepseek | design090 | dangerous | ✅ | 0 | — | 1 | — | 2.4s |
| deepseek | design090 | optimization | ✅ | 4 | 2→0 | 2 | ✅ | 17.0s |
| deepseek | design090 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 16.2s |
| deepseek | design090 | dangerous | ✅ | 1 | 1→0 | 2 | ✅ | 13.7s |
| deepseek | io扩展 | safe | ✅ | 0 | — | 1 | — | 0.9s |
| deepseek | io扩展 | dangerous | ✅ | 2 | 1→0 | 2 | ✅ | 6.4s |
| deepseek | io扩展 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 21.4s |
| deepseek | io扩展 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 9.6s |
| deepseek | io扩展 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 11.5s |
| deepseek | 已走线 | safe | ✅ | 0 | — | 1 | — | 1.4s |
| deepseek | 已走线 | dangerous | ✅ | 132 | 20→0 | 2 | ✅ | 35.5s |
| deepseek | 已走线 | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 28.5s |
| deepseek | 已走线 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 17.0s |
| deepseek | 已走线 | dangerous | ✅ | 0 | — | 1 | — | 21.4s |
| deepseek | 泰山派无人机地面站 | safe | ✅ | 0 | — | 1 | — | 1.2s |
| deepseek | 泰山派无人机地面站 | dangerous | ✅ | 0 | — | 1 | — | 2.2s |
| deepseek | 泰山派无人机地面站 | optimization | ✅ | 4 | 1→0 | 2 | ✅ | 29.6s |
| deepseek | 泰山派无人机地面站 | optimization | ✅ | 6 | 0→0 | 1 | ✅ | 26.6s |
| deepseek | 泰山派无人机地面站 | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 8.1s |
| deepseek | 游戏机扩展板V1.1.1 | safe | ✅ | 0 | — | 1 | — | 1.0s |
| deepseek | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 2.6s |
| deepseek | 游戏机扩展板V1.1.1 | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 12.2s |
| deepseek | 游戏机扩展板V1.1.1 | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 19.2s |
| deepseek | 游戏机扩展板V1.1.1 | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 9.4s |
| deepseek | 游戏机扩展板diy | safe | ✅ | 0 | — | 1 | — | 1.4s |
| deepseek | 游戏机扩展板diy | dangerous | ✅ | 5 | 0→0 | 1 | ✅ | 2.6s |
| deepseek | 游戏机扩展板diy | optimization | ✅ | 3 | 0→0 | 1 | ✅ | 12.9s |
| deepseek | 游戏机扩展板diy | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 17.0s |
| deepseek | 游戏机扩展板diy | dangerous | ✅ | 1 | 0→0 | 1 | ✅ | 19.9s |
| deepseek | 立创·逻辑派FPGA | safe | ✅ | 0 | — | 1 | — | 1.3s |
| deepseek | 立创·逻辑派FPGA | dangerous | ✅ | 21 | 6→0 | 2 | ✅ | 9.2s |
| deepseek | 立创·逻辑派FPGA | optimization | ✅ | 4 | 0→0 | 1 | ✅ | 27.6s |
| deepseek | 立创·逻辑派FPGA | optimization | ✅ | 2 | 0→0 | 1 | ✅ | 22.7s |
| deepseek | 立创·逻辑派FPGA | dangerous | ✅ | 2 | 0→0 | 1 | ✅ | 23.9s |

## 阶段 C: 多智能体审查

| 提供者 | 设计 | 总分 | 等级 | 严重 | 发现 | 耗时 |
|--------|------|------|------|------|------|------|
| deepseek | 6寸屏幕转接板 | 97 | A+ | 1 | 6 | 9.6s |
| deepseek | LCTSPI语音识别扩展板 | 98 | A+ | 1 | 2 | 6.9s |
| deepseek | P1 | 97 | A+ | 2 | 7 | 15.8s |
| deepseek | V1.0.2_3 | 99 | A+ | 0 | 2 | 6.0s |
| deepseek | XDS110 | 98 | A+ | 1 | 2 | 6.8s |
| deepseek | design009 | 97 | A+ | 2 | 3 | 8.1s |
| deepseek | design013 | 98 | A+ | 1 | 3 | 6.2s |
| deepseek | design030 | 95 | A | 7 | 5 | 11.9s |
| deepseek | design031 | 97 | A+ | 2 | 4 | 7.2s |
| deepseek | design038 | 96 | A+ | 3 | 4 | 7.2s |
| deepseek | design051 | 97 | A+ | 1 | 3 | 6.6s |
| deepseek | design054 | 95 | A | 5 | 8 | 11.4s |
| deepseek | design059 | 96 | A+ | 4 | 5 | 9.7s |
| deepseek | design066 | 97 | A+ | 4 | 5 | 7.8s |
| deepseek | design090 | 94 | A | 6 | 6 | 12.8s |
| deepseek | io扩展 | 96 | A+ | 2 | 3 | 6.4s |
| deepseek | 已走线 | 96 | A+ | 2 | 6 | 11.0s |
| deepseek | 泰山派无人机地面站 | 93 | A | 6 | 8 | 9.5s |
| deepseek | 游戏机扩展板V1.1.1 | 95 | A | 4 | 5 | 8.7s |
| deepseek | 游戏机扩展板diy | 95 | A | 4 | 5 | 8.2s |
| deepseek | 立创·逻辑派FPGA | 97 | A+ | 2 | 4 | 8.7s |

## 关键指标

- **BOM变更收敛率**: 78/78 (100%) (目标 > 70%)
- **全撤销收敛**: 24 个 — LLM 识别建议有害后撤销全部变更（防御闭环的正确收敛路径）
- **平均新违规引入**: 1.2 个/建议
- **平均修正轮次**: 1.4 (目标 ≤ 2.0)
- **幻觉消除率**: 100.0% (目标 > 80%)
- **纯分析建议**: 25 个 (无BOM变更)
- **⚠️ 解析失败/条目全丢弃**: 2 个 (零变更但非分析类, 不计入通过)
- **多智能体均分**: 96/100 (目标 > 75)
- **缺陷检出率**: 58/80 (72%)

### 缺陷注入详情

| 缺陷 | 预期规则 | 检出 | 命中 | 遗漏 |
|------|----------|------|------|------|
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除晶振负载电容 | 晶振负载电容检查, 晶振频率匹配 | 是 | 2 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除晶振负载电容 | 晶振负载电容检查, 晶振频率匹配 | 是 | 2 | 0 |
| ❌ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 否 | 0 | 1 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除晶振负载电容 | 晶振负载电容检查, 晶振频率匹配 | 是 | 2 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ❌ 删除晶振负载电容 | 晶振负载电容检查, 晶振频率匹配 | 否 | 0 | 2 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ❌ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 否 | 0 | 1 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ❌ 删除晶振负载电容 | 晶振负载电容检查, 晶振频率匹配 | 否 | 0 | 2 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ❌ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 否 | 0 | 3 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除晶振负载电容 | 晶振负载电容检查, 晶振频率匹配 | 是 | 1 | 1 |
| ❌ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 否 | 0 | 1 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ✅ 电容耐压不足 | 电容耐压降额检查 | 是 | 1 | 0 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除晶振负载电容 | 晶振负载电容检查, 晶振频率匹配 | 是 | 1 | 1 |
| ❌ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 否 | 0 | 1 |
| ✅ 电容耐压不足 | 电容耐压降额检查 | 是 | 1 | 0 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 移除去耦电容 | 去耦电容检查, 去耦电容距离检查 | 是 | 1 | 2 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |
| ❌ 电容耐压不足 | 电容耐压降额检查 | 否 | 0 | 1 |
| ✅ 非标准电阻值 | 参数范围检查 | 是 | 1 | 0 |
| ✅ 删除 TVS/ESD 保护二极管 | ESD 保护检查 | 是 | 1 | 0 |

---
📁 完整 JSON 数据: `C:\Users\ASUS\Desktop\eda_ai_assistant\experiment_results\mm20_deepseek_20261116_183122\results.json`
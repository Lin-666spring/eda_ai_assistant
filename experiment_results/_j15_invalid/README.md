# J15 批废轮隔离区（2026-11-16 ~ 11-17）

J15 重复运行批（12 轮 = 4 配置 × 3）中因网络/认证故障作废的轮次，移出
`experiment_results/` 主目录以免被编排器/聚合器计入。数据保留备查，不用于任何统计。

| 目录 | 配置 | 死因（raw_report.parse_error 归因） |
|------|------|-------------------------------------|
| ablation2x2_A_full_20261115_194315 | GLM-A_full | 97/105 parse_error：**401 Unauthorized**（GLM key 昨日失效），calls=10 |
| mm20_qwen_20261115_194600 | Qwen#1 | 69/105 parse_error：dashscope 连接失败，calls=46 |
| mm20_qwen_20261116_091502 | Qwen#2 | 25/105 parse_error：dashscope 连接失败（24%），calls=208，超 5% 门槛 |
| mm20_qwen_20261116_112200 | Qwen#3 | 94/105 parse_error：dashscope 连接失败，calls=15 |
| mm20_deepseek_20261116_113657 | DeepSeek#1 | 105/105 parse_error：**DNS 解析失败**（Failed to resolve api.deepseek.com），calls=0 |
| mm20_deepseek_20261116_113714 | DeepSeek#2 | 92/105 parse_error：DNS 解析失败，calls=17 |
| mm20_deepseek_20261116_113939 | DeepSeek#3 | 干净轮（pe=0）但编排器停止时被截断于 64/105 条 |
| mm20_qwen_20261116_223119 | Qwen#3 | 用户夜间关机截断于 31/105 条（11-17 晨重启后重跑补齐） |
| mm20_deepseek_20261116_185837 | DeepSeek#2 | 48/105 parse_error：**402 额度耗尽**（一次性 key 半途失效），calls=78 |
| mm20_deepseek_20261116_191126 | DeepSeek#3 | 104/105 parse_error：402 额度耗尽，calls=1 |

## 根因与修复

1. **底层无连接重试**：`src/agent/{llm_client,anthropic_client}.py::_post_with_retry`
   只重试 HTTP 429/5xx，`ConnectionError/Timeout`（含 NameResolutionError）直接穿透。
   一次 DNS 抖动 → 该条目永久降级 parse_error。已修复：连接异常与 429/5xx 同等退避
   （_RETRY_DELAYS 1.5s/4s，75 个 client 测试通过）。
2. **编排器 is_valid 过宽**：只查 105 条/21 板结构，被零成本绕过。已修复：加
   `parse_error ≤ 12 且 llm calls ≥ 40` 质量门槛（j15_orchestrate.is_valid；门槛
   从 5 放宽到 12：dashscope 慢响应实测天花板 pe≈9-11，pe 条目按口径不计入
   通过率且逐轮披露；402/401 致命轮 pe≥48 仍被挡住）。

## 教训

- 有效性判定不能只看结构完整，必须有质量下限（调用数/失败率）；
- 间歇网络故障是环境现实，管线必须自带重试，而不是靠作废重跑吸收。

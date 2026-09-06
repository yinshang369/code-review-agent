# DeepSeek 在线审查：20 个真实 PR 评测

简体中文 | [English](real_pr_online_deepseek_20.md)

> 评测日期：2026-08-21。这是工程便利样本基线，不是生产 KPI，也不是独立标注的 benchmark。

## 技术摘要

DeepSeek 在两次重试后完成了选定的 20 个 PR，共生成 31 条 accepted online Finding。严格人工裁决得到 **13 个有用且独立的问题、4 个语义重复但正确的观察和 14 个误报**。因此主要的严格有效 Precision 为 **13/31 = 41.94%**。如果不因重复项扣分，原始正确 Precision 为 **17/31 = 54.84%**；合并重复根因后，Precision 为 **13/27 = 48.15%**。

针对不完整的审查评论弱标签，Agent 在当前行级评论中语义覆盖了 **7/33 = 21.21%**，人工评论覆盖了 **0/14**。这是评论 Recall，不是完整缺陷 Recall。由于 reviewer 不会标注全部缺陷，完整缺陷 Recall 仍为 Undefined。

## 测量内容

- 样本：20 个开放的 Python/TypeScript/JavaScript PR，均有 changes requested、小型 Diff 和至少一条当前行级评论。
- 请求模型：`deepseek-chat`；API 返回模型：`deepseek-v4-flash`。
- 最终成功运行：20；端到端尝试：22；其中 2 个 PR 在重试后成功。
- 标签：33 条当前行级评论，其中 14 条人工评论、19 条机器人评论。
- 裁决：一名评估者针对保存的 patch 和 PR 上下文审查每条 accepted `LLM001` Finding。

每个预测被标记为 `tp`、`duplicate_tp` 或 `fp`。`tp` 必须是由改动代码和 PR 契约共同支持的具体缺陷或实质性测试缺口；`duplicate_tp` 保留正确性，但在主要有效性指标中计为非有效输出。不受支持的边界情况、预期行为、错误因果关系和仅偏好型加固记为 `fp`。评论匹配先使用同文件 ±2 行邻近规则，再要求人工语义一致。

## 质量结果

| 指标 | 结果 | 解释 |
| --- | ---: | --- |
| 严格有效 Precision | 13 / 31 = **41.94%** | 主指标；语义重复计为非有效 |
| 原始正确 Precision | 17 / 31 = **54.84%** | 正确重复也计为正确 |
| 去重根因 Precision | 13 / 27 = **48.15%** | 在评分前合并 4 条重复观察 |
| 语义重复率 | 4 / 31 = **12.90%** | 同一根因在多个位置报告 |
| 语义审查评论 Recall | 7 / 33 = **21.21%** | 不完整人工+机器人弱标签的覆盖 |
| 语义人工评论 Recall | 0 / 14 = **0.00%** | 没有匹配到人工评论 |
| 完整缺陷 Recall | **Undefined** | 没有完整独立缺陷标签 |
| 位置代理 LLM Precision | 8 / 31 = **25.81%** | 语义复核前的同文件 ±2 行 |
| 位置代理评论 Recall | 10 / 33 = **30.30%** | 其中 3 条邻近匹配是语义不一致 |
| 条件定位 ±2 行 | 7 / 7 = **100%** | 仅针对 7 条语义匹配 |

严格 Precision 的 Wilson 95% 区间为 26.42%–59.23%，语义评论 Recall 的区间为 10.68%–37.75%；31 条 Finding 和 33 条弱标签的分母都较小，因此区间较宽。

## 模型捕获与遗漏

有用 Finding 包括：只比较 entity ID/count 的弱 round-trip 测试、未测试 Python 3.10/3.11 的 `abi3` wheel 兼容性、接收发布凭据的可变 GitHub Action、行级 tooltip dwell reset、被滚动裁切的 tooltip、未 await 的 database upsert、跳过 fork PR 的安全 workflow、`limit <= 0` 行为回归、缺少并发上限断言，以及只处理 200/220 条记录的分页测试。

代表性误报暴露了下一步优先级：

- PyTorch：模型反转了 inherited hardware-classification metadata 的过滤逻辑。
- Vexor：模型声称 `cli.run` 传入 `is_tty`，但保存的源代码只有 `args` 和 `config_path`。
- nac-collector：模型把当前 detail endpoint 误读为 summary endpoint，并误解 generator 的输入与生成输出。
- ComfyUI：模型把有意的 real-directory deduplication 报成回归，而 PR 契约明确要求每个真实目录只访问一次。

这些不是行证据失败，而是语义和架构上下文失败。更强的 Verifier 需要调用点解析、配置生成感知和显式 PR 契约检查。

## 延迟、Token 与可靠性

| 运行指标 | 结果 |
| --- | ---: |
| Prompt / completion / total tokens | 117,110 / 332,681 / **449,791** |
| 每个 PR 平均 tokens | **22,489.55** |
| 平均延迟 | **129.40 s** |
| 中位延迟 | **116.51 s** |
| P95 延迟（nearest rank） | **273.12 s** |
| 最小 / 最大延迟 | 4.57 s / **321.55 s** |
| 首次端到端成功 | 20 / 22 = **90.91%** |
| PR 重试率 | 2 / 20 = **10.00%** |
| DeepSeek 调用成功率 | 20 / 21 = **95.24%** |
| 原始 / accepted 模型 Finding | 32 / 31 |

一次 DeepSeek 响应无效，一次 GitHub 收集在模型调用前失败；两个 PR 都在重试后成功。另一次本来成功的模型响应包含一个无法验证位置的 Finding，Verifier/parser 正确拒绝了它。

成本有意保留为 **TODO**。API 返回了 `deepseek-v4-flash`，而本次评测没有该标识符的、经过版本核实的价格记录。JSON 报告保存了 token 数，之后无需重新运行 PR 即可重新计算。

## 与离线单 PR 试点对比

此前离线确定性 reviewer 的单 PR 试点严格 Precision 为 **1/4 = 25.00%**，人工评论 Recall 为 **0/3 = 0%**。本次在线 20-PR 样本将严格有效 Precision 提升到 **41.94%**，但语义人工评论 Recall 仍是 **0%**。样本、模型路径和分母不同，因此这只是方向性证据，不是受控的提升结论。

## 必须说明的限制

- 样本在单日选择，并且偏向已有 change request 的小 PR。
- 弱标签中机器人评论占 57.58%，所以汇总评论 Recall 偏向机器人。
- 审查评论不是完整真值；未匹配预测仍可能有效，未提及的缺陷不在分母中。
- Precision 是单评估者的人工判断，不是维护者采纳或评估者一致性结果。
- 没有声称真实人民币成本或生产采纳率。

## 下一步验证

1. 第二名评估者独立标注这 31 条 Finding，并在协调前报告一致性。
2. 建立完整标注且获得同意的 PR 子集，让完整缺陷 Recall 具有有效分母。
3. 增加语义重复聚类和调用/配置流验证，然后重放这份冻结样本。
4. 记录维护者接受/拒绝，并为确切 API 返回模型增加版本化价格行。

尚待回答的问题是：Precision 能否在更大 PR 上保持；增加跨文件上下文能否改善人工评论 Recall；以及在不损失 13 个有用根因的情况下，能把延迟和 token 降低多少。

完整运行映射、telemetry、每条 Finding 的裁决、原因、公式和重试统计见 `eval_results/real_pr_online_deepseek_20.json`。

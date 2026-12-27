# 评测数据索引

简体中文 | [English](README.md)

> 原始记录保存在本目录。当前验证状态和测试数归口 [证据登记表](../docs/reference/evidence-register.zh-CN.md)；指标定义见 [METRICS.zh-CN.md](../METRICS.zh-CN.md)。不要手工修改这些结果。

## 文件与含义

| 文件 | 类型 | 样本与标签 | 能支持什么 | 不能支持什么 |
| --- | --- | --- | --- | --- |
| [`offline_baseline.json`](offline_baseline.json) | 合成、非执行的离线基线（2026-08-13） | 21 个固定用例，覆盖 Python/TypeScript 规则、维护性、test-gap、重复校验、Prompt Injection、路径穿越、GitHub 失败和 SSE 顺序；标签是字面 `(rule_id, path, line, severity)` 加边界结果。 | 21 个用例全部通过；该固定集合上的字面 precision/recall/F1 为 1.0，边界成功率为 1.0；它是回归与标签一致性检查。 | 真实 PR 质量、在线模型质量、语义正确性或生产泛化。 |
| [`real_pr_pilot_openshift_165.json`](real_pr_pilot_openshift_165.json) | 单 PR、离线确定性弱标签试点（2026-08-20） | `openshift/lightspeed-agentic-sandbox#165` 的一个快照（2 个文件、228 行 Diff；base `8631090`，审查提交 `6ffa199`）；标签是观察到的人工/机器人审查评论，不是完整缺陷标签。 | 4 条预测：1 条严格 TP、3 条被拒绝；人工审查评论 recall 为 0/3，去重人工+机器人评论 recall 为 0/4；暴露启发式规则在真实 PR 上的局限。 | 完整缺陷 recall、总体 precision/recall 或生产 KPI。 |
| [`real_pr_online_deepseek_20.json`](real_pr_online_deepseek_20.json) + [English analysis](real_pr_online_deepseek_20.md) / [中文分析](real_pr_online_deepseek_20.zh-CN.md) | 20-PR 在线便利样本（2026-08-21） | 单日选取的 20 个开放 Python/TypeScript/JavaScript PR，偏向小 diff 且已有 change request；请求模型 `deepseek-chat`，API 返回 `deepseek-v4-flash`；31 条被接受的在线 Finding；33 条行级评论（14 条人工、19 条机器人）；一名评估者裁决 Finding，标签是弱标签/不完整标签。 | 严格有效 precision 13/31（41.94%）、4 条语义重复、14 条误报；语义审查评论 recall 7/33（21.21%），语义人工评论 recall 0/14（0%）；token 449,791；P95 延迟 273.12 秒。 | 代表性生产质量、维护者采纳、独立评估者一致性、完整缺陷 recall 或生产延迟/SLA；人民币成本仍为 **TODO**，因为 API 返回模型缺少经核实的版本化价格。 |

## 合起来怎么读

- 合成基线、单 PR 试点和 20-PR 在线样本使用**不同样本、模型路径、标签定义和分母**；它们不是受控提升实验，不能当成同一个 benchmark 比较。
- 20-PR 样本是单日便利样本，不是随机或代表性总体；precision 标签来自一名评估者，不是维护者或独立复核者；recall 分母是不完整的审查评论，不是完整缺陷。
- 被分析的 20-PR 误报是**语义和架构上下文失败**（误读调用点、配置流或 PR 意图），不是行证据失败。Verifier 能拒绝没有证据支撑的行，但不能证明语义正确。
- 在线样本测量了 token；**人民币成本仍为 TODO**；token 已保留，待有经核实的版本化价格后可重新计算。
- `real_pr_online_deepseek_20.json` 是数据记录，Markdown 报告是面向读者的分析；若两者不一致，应修正分析，保持原始 JSON 不变。

## 复现与更新

离线基线由下面的命令生成：

```powershell
python -m code_review_agent evaluation --output eval_results/offline_baseline.json
```

实验请输出到 `runtime/lab-evaluation.json` 之类的临时路径；除非有意刷新发布证据，不要覆盖已提交基线。更新基线时必须复制 CLI 的真实输出，不能手工改值。

当前测试数和验证状态见 [证据登记表](../docs/reference/evidence-register.zh-CN.md)；指标公式和边界见 [METRICS.zh-CN.md](../METRICS.zh-CN.md)。

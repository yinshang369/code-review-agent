# 指标说明

简体中文 | [English](METRICS.md)

> 验证状态：根据 2026-08-13 固定合成套件生成的 `eval_results/offline_baseline.json`。这些数值不是线上 PR 或生产指标。

本文是[课程](course/README.zh-CN.md)的指标参考。当前验证状态和测试数归口 [证据登记表](docs/reference/evidence-register.zh-CN.md)；本文保留指标定义和三组评测样本。原始记录及其限制见 [eval_results/README.zh-CN.md](eval_results/README.zh-CN.md)。

## 离线基线

`eval_results/offline_baseline.json` 在当前确定性评测套件上本地生成，包含 Python/TypeScript 规则、维护性、test-gap、重复 Finding 校验、Prompt Injection、路径穿越、GitHub 失败和 SSE 顺序等 21 个非执行合成用例。21 个用例全部通过（`case_pass_rate = 1.0`，`boundary_success_rate = 1.0`）。

| 指标 | 新鲜基线值 |
| --- | ---: |
| 字面 precision | 1.0000 |
| 字面 recall | 1.0000 |
| 字面 F1 | 1.0000 |
| 高严重性 recall | 1.0000 |
| ±2 行内定位 | 1.0000 |
| severity accuracy / macro F1 | 1.0000 / 1.0000 |
| test-gap recall | 1.0000 |
| actionable rate | 1.0000 |
| duplicate rate | 0.0000 |
| Verifier rejection rate | 0.052632 |
| 平均 / p95 延迟 | 118.8856 ms / 1096.5386 ms |
| Token 使用 / 人民币估算 | TODO / TODO |

延迟是本地合成运行的 wall-clock 时间，包含 API/SSE 边界夹具；它不是 SLA，并且会随主机变化。小规模确定性夹具获得的完美分数主要证明回归覆盖和标签一致性，不能解读为生产仓库 precision。

## 真实 PR 试点（不是生产基线）

2026-08-20，离线确定性 reviewer 在 [openshift/lightspeed-agentic-sandbox#165](https://github.com/openshift/lightspeed-agentic-sandbox/pull/165) 的精确首轮审查快照上重放，base 为 `8631090`，审查提交为 `6ffa199`。快照包含 2 个改动文件和 228 行 Diff，完整裁决保存在 `eval_results/real_pr_pilot_openshift_165.json`。

| 试点指标 | 结果 |
| --- | ---: |
| 严格 Finding precision | 1 / 4 = 0.2500 |
| 人工审查评论 recall | 0 / 3 = 0.0000 |
| 去重人工+机器人评论 recall | 0 / 4 = 0.0000 |
| 使用人工评论 recall 的 F1 | 0.0000 |
| 完整缺陷 recall | Undefined |

唯一的严格 TP 是 PR 新增的一个 88 行、多职责 sanitizer。三条预测被拒绝：一条边缘性的、变更前已存在的 `build_status` 大小警告，以及两条只凭分隔符的重复代码 Finding（`"""` 和 `)`）。它们都没有匹配审查中提出的结构性正确性问题。若使用宽松的阈值裁决、接受 52 行的 `build_status` 警告，precision 会升至 0.5000，这说明严格决定和敏感性结果都应保留。

“人工审查评论 recall”表示在该审查提交处观察到的、去重后的人工评论覆盖率，不是完整缺陷 recall：PR 评论是不完整的弱标签。最终合并 head 也通过 GitHub Provider 运行过（run 3），但审查驱动的修复使该 head 没有有效评论分母，因此 recall 应记为 undefined，而不是 0。

## DeepSeek 20 个 PR 在线评测

2026-08-21，在线 supplement 使用 DeepSeek OpenAI-compatible endpoint 审查了 20 个开放的 Python/TypeScript/JavaScript PR。请求模型为 `deepseek-chat`，API 返回模型为 `deepseek-v4-flash`。完整样本定义、运行映射、telemetry 和 31 条 Finding 的人工裁决保存在 [eval_results/real_pr_online_deepseek_20.json](eval_results/real_pr_online_deepseek_20.json)，面向读者的分析在 [eval_results/real_pr_online_deepseek_20.md](eval_results/real_pr_online_deepseek_20.md) 和 [中文分析](eval_results/real_pr_online_deepseek_20.zh-CN.md)。

| 在线指标 | 结果 |
| --- | ---: |
| 严格有效 Precision（重复语义观察计为非有效） | 13 / 31 = 0.4194 |
| 原始正确 Precision（接受重复项） | 17 / 31 = 0.5484 |
| 去重根因 Precision | 13 / 27 = 0.4815 |
| 语义重复率 | 4 / 31 = 0.1290 |
| 语义审查评论 Recall | 7 / 33 = 0.2121 |
| 语义人工评论 Recall | 0 / 14 = 0.0000 |
| 完整缺陷 Recall | Undefined |
| Prompt / completion / total tokens | 117,110 / 332,681 / 449,791 |
| 平均 / 中位 / P95 延迟 | 129.40 s / 116.51 s / 273.12 s |
| 首次端到端成功率 | 20 / 22 = 0.9091 |
| PR 重试率 | 2 / 20 = 0.1000 |
| 人民币成本 | TODO |

严格 Precision 把 4 条语义上重复但正确的观察视为非有效输出；原始正确 Precision 展示模型层面的有效性而不扣除产品重复代价；去重根因 Precision 同时从分子和分母移除这 4 条重复项。严格 Precision 的 Wilson 95% 区间为 0.2642–0.5923，反映 31 条 Finding 的分母较小。

33 条行级评论弱标签中有 14 条人工评论、19 条机器人评论。自动的同文件 ±2 行代理得到 8/31 的 LLM Precision 和 10/33 的评论 Recall，但人工语义复核后评论覆盖率降为 7/33；仅靠邻近位置会把无关观察误认为匹配。7 条语义匹配全部位于 ±2 行内（7/7），不能将该条件定位率推广到未匹配 Finding。

20 个 PR 全部完成，但其中两个需要重试：一次 DeepSeek 响应无效，一次 GitHub 收集在模型调用前失败。另有一个原始模型 Finding 因位置无法校验而被拒绝。成本仍为 TODO，因为没有针对 API 返回的 `deepseek-v4-flash` 的经核实版本化价格；报告保留了 token 数，之后可重新计算。

这仍不是生产 KPI。样本在单日选取，偏向有现有 change request 的小 PR；人工 Precision 标签来自一名评估者，而不是维护者或独立复核者。审查评论不完整，所以完整缺陷 Recall 仍为 Undefined。

## 定义

- 字面标签：`(rule_id, path, line)`。Precision = 字面真阳性 / 预测数；Recall = 字面真阳性 / 期望 Finding 数；F1 = `2PR / (P + R)`。
- 高严重性 Recall：在 ±2 行内被预测的、具有相同 rule/path 的期望高严重性 Finding 数 / 期望高严重性 Finding 数。
- 行定位：最近的同 rule/path 匹配中，落在 ±2 行内的比例。
- Severity accuracy：最近的同 rule/path 匹配中 severity 相同的比例；Macro F1 是按观测 severity 分组的 F1 平均。
- Duplicate rate：重复字面预测标签数 / 预测 Finding 数。
- Verifier rejection rate：被拒候选 / 全部候选（accepted + rejected）。
- Actionable rate：同时具有 evidence、非空 impact 和非空 recommendation 的 Finding / 预测 Finding。
- Test-gap recall：匹配期望 `TEST001` Finding 的字面预测数 / 期望 `TEST001` Finding 数。
- Case pass rate：通过用例 / 全部合成用例。Finding 用例要求一对一匹配、rule/path/severity 相同且行号在 ±2 内；额外误报、重复、错误 severity 或距离过远都会使该用例失败。Boundary success rate 使用 traversal、GitHub failure 和 SSE lifecycle 用例。`task_success` 要求 case 全部通过且 precision、recall 至少为 0.8。
- 平均延迟和 p95：记录的每个合成用例毫秒数的算术平均和 nearest-rank 95th percentile。

普通审查没有独立标签，因此 precision、recall、F1、高严重性 recall、定位、severity accuracy/macro-F1 和 test-gap recall 返回 `null`。它们仍保留候选/拒绝比例、延迟、token 使用和成本等运行字段。只有同时提供输入和输出 token 时才计算 `token_use`；只有提供 `CostCalculator` 和两个 token 数时才计算 `cny_estimate`。公式为：
`(input_tokens / 1,000,000 × input_USD_per_million + output_tokens / 1,000,000 × output_USD_per_million) × USD_to_CNY`。

## 测量边界与 TODO

当前仓库有一个离线真实 PR 试点和一个 20-PR 在线便利样本，并保存了 token telemetry；但仍没有具有代表性的独立标注语料、维护者采纳标签、评估者一致性、生产流量或 API 返回 DeepSeek 模型的经核实价格。因此代表性语料 Precision/Recall、完整缺陷 Recall、人工采纳率、生产延迟和实际人民币成本仍为 **TODO**。可信的下一步是对获得同意的 PR 进行脱敏并版本化，至少由两名评估者独立标注每个 PR 的缺陷，协调分歧，并记录维护者接受/拒绝结果。

期望 severity 是独立的评测标签，不是从生产 analyzer 规则复制而来。未来更新基线时必须运行仓库内置 CLI，并从 JSON 复制真实输出，而不是手工修改结果。

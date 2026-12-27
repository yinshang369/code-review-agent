# 第 5 章 — 证据、验证与可信输出

[English](README.md) | 简体中文

**时间：** 4–6 小时 · **所有路线必修** · **产出：** Verifier 探针结果、对抗候选用例和语义错误分析。

## 学习目标

学完本章，你应该能够：

- 解释为什么 LLM 发现只是候选，不是已验证结果；
- 追踪一个在线 `LLM001` 候选从补充到 Verifier 的完整路径；
- 列出 Verifier 的检查项以及候选被拒绝的原因；
- 区分证据合法性与语义正确性；
- 解释已知在线失败如何降级到确定性结果。

## 为什么重要

模型可以引用真实存在的一行，却仍然误解代码；也可以编造行号、重复另一条发现，或给出与规则不匹配的严重级别。如果直接信任模型输出，系统就会生产自信的噪声。

本仓库把**提案**和**接受**分开。可选在线补充返回候选；`FindingVerifier` 对照提供的快照和规则目录检查它们，校准严重级别并去重。Verifier 不是真值 oracle——它不能证明关于行为的结论一定正确——但它让接受边界明确、可测试。

## 核心概念

- **结构化输出：** 补充请求一个 JSON 对象，包含 `findings` 数组。每项需要仓库路径、行号和描述；解析器把它映射为 `LLM001` 规则。
- **候选与接受：** 候选是提案；接受发现是 Verifier 检查后的输出。被拒绝候选会带原因保留。
- **证据落地：** 每条证据必须指向存在的文件与行范围，摘录必须与快照完全匹配。
- **变更行约束：** `LLM001` 候选必须使用补充 detector，并引用新侧变更行。
- **规则权威：** rule ID 必须存在；Verifier 用规则的校准值替换严重级别、置信度、category 和 detector。补充不能冒用确定性规则。
- **去重：** 如果候选与已接受发现具有相同 rule、相同 path，且行号相差不超过 2，则作为重复拒绝。
- **降级：** 已知 provider 失败产生空补充发现与 trace 元数据；确定性候选仍进入 Verifier。

## 代码导览

读 [`src/code_review_agent/reviewer.py`](../../src/code_review_agent/reviewer.py)。`OpenAICompatibleSupplement.review` 构造 system prompt，把提供的文件作为 JSON 发送，并发一次请求。`_parse` 只在路径和行号存在于提供的源码且属于变更行时接受，然后创建 `LLM001` 发现。System prompt 声明仓库文本是不可信数据。函数没有工具定义，也没有循环。

在线路径可选且受模式控制：`CODE_REVIEW_REVIEWER_MODE=auto`（默认）只在 reviewer 凭据齐全时构造补充；`offline` 永不构造或调用；`online` 缺凭据时 fail fast。没有 reviewer 设置时默认离线。

读 [`src/code_review_agent/verifier.py`](../../src/code_review_agent/verifier.py)。`FindingVerifier` 从快照物化源行和变更行。`_rejection_reason` 检查补充 detector、rule ID、必需字段、每条证据、`LLM001` 的变更行规则和重复邻近度。接受发现会用规则的严重级别、置信度、category 和 detector 重建。

读 [`src/code_review_agent/graph.py`](../../src/code_review_agent/graph.py) 中补充调用与 Verifier 执行的位置，再读 [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py) 中接受/拒绝发现、指标和产物如何持久化。

## 可运行实验

在仓库根目录运行 Verifier 探针：

```bash
python course/labs/05_verifier_probe/probe.py
```

探针构造一组候选发现并交给 `FindingVerifier`。观察合法发现被接受，以及摘录不匹配、行号错误、detector 非法、重复、证据不在变更行等被拒绝的情况。准确用例与预期输出见 [Lab 05](../../course/labs/05-verifier.zh-CN.md)。

然后检查 Lab 01 生成的 `verifier.json`，对比 accepted 与 rejected 条目及拒绝原因。阅读 [`tests/test_task3_workflow.py`](../../tests/test_task3_workflow.py) 中的在线补充测试，以及 [`tests/test_final_fix_wave.py`](../../tests/test_final_fix_wave.py) 中的对抗用例。

可选扩展：如果配置了 reviewer，检查 trace 中的 `online_review` 元数据。保持可选；必修路径是离线的。

## 常见坑

- **“Verifier 证明发现一定正确。”** 它检查证据与策略；语义错误的结论仍可能引用真实变更行。
- **让模型决定规则或严重级别。** Verifier 强制 rule ID 与校准；补充不能冒充确定性规则。
- **信任模型给的引用。** Verifier 会把摘录与快照比对。
- **忽略变更行范围。** 未变更行上的在线观察会被拒绝。
- **忘记语义误报。** 20-PR 在线样本包含证据合法但误读配置流或有意行为的发现。
- **把提示注入当成已解决。** 在线 prompt 声明源文本不可信，Verifier 也检查输出，但现有注入测试只覆盖离线路径。
- **以为在线失败会移除离线发现。** 已知 provider 失败返回空补充候选，确定性结果继续。

## 练习

1. 构造 5 个对抗发现：编造引用、错误行号、两行内重复、非法 detector、非变更行 `LLM001`。先预测拒绝原因，再交给探针运行。
2. 追踪一个合法 `LLM001` 候选：从补充请求、解析、Verifier 接受到草稿评论生成。
3. 在在线报告中找一条语义误报，解释证据检查为什么没抓住它，以及什么额外上下文有帮助。
4. 提一个 Verifier 改进和回归测试，明确误报/漏报取舍。
5. 用一段话回答：“Verifier 不保证什么？”

## 验收清单

- [ ] 我运行了 Verifier 探针，能解释接受和拒绝的用例。
- [ ] 我能列出至少 5 个拒绝原因。
- [ ] 我能解释为什么 LLM 发现只是候选。
- [ ] 我能区分证据合法性与语义正确性。
- [ ] 我能描述已知在线失败处理与 trace 元数据。
- [ ] 我能说明提示注入覆盖范围的限制。

## 面试题

- 为什么不直接信任 LLM 输出？
- Verifier 检查什么，可能漏掉什么？
- 如何降低误报，同时不丢失有用发现？
- 如何为审查模型设计结构化输出？
- 在线补充失败时怎么办？

## 延伸阅读

- [Lab 05](../../course/labs/05-verifier.zh-CN.md) —— Verifier 探针用例与命令。
- [reviewer.py](../../src/code_review_agent/reviewer.py) 与 [verifier.py](../../src/code_review_agent/verifier.py)。
- [tests/test_task3_workflow.py](../../tests/test_task3_workflow.py) —— 补充、trace 与拒绝测试。
- [real_pr_online_deepseek_20.zh-CN.md](../../eval_results/real_pr_online_deepseek_20.zh-CN.md) —— 在线样本中的语义误报。
- [第 6 章](../06-safety-and-permissions/README.zh-CN.md) —— 为什么证据检查本身不是安全边界。

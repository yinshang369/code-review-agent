# 术语表

[English](GLOSSARY.md) | 简体中文

本课程的共享词汇。定义说明这些词在本仓库和课程实验中的用法，不是通用行业标准；不同团队可能使用不同名称。

| 术语 | English | 在本课程中的含义 |
|---|---|---|
| **智能体** | Agent | 能观察状态、选择行动、使用工具并决定何时停止的系统。生产审查路径是工作流，不是自主智能体；第 2 章的 lab 是一个循环。 |
| **智能体循环** | Agent loop | 重复执行“观察 → 决策 → 行动 → 观察”的循环，带明确的停止条件、步数/token/时间预算和错误处理。 |
| **工作流** | Workflow | 阶段与控制流由代码固定的流程。`ReviewGraph` 是一个 8 节点串行工作流。 |
| **工具调用** | Tool call | 模型发出的、带参数校验的结构化工具执行请求。生产代码没有 LLM 工具调用循环。 |
| **状态图** | State graph | 由节点读取并更新类型化状态的图。审查图使用 LangGraph `StateGraph` 构建。 |
| **提供方** | Provider | 生成 `RepositorySnapshot` 的只读适配器。仓库中有 `LocalGitProvider` 和 `GitHubProvider`。 |
| **快照** | Snapshot | 一次审查中，对变更文件、patch、hunk 和可选源文本的有界视图。 |
| **发现** | Finding | 一条候选审查问题，包含标题、消息、严重级别、类别、证据、影响、建议、detector 和 rule ID。 |
| **证据** | Evidence | 附在 Finding 上的文件路径、行号范围和精确源码摘录，会与快照核对。 |
| **校验器** | Verifier | 确定性最终权威，检查 rule ID、证据、变更行约束、去重和严重级别校准。 |
| **专家节点** | Specialist | 在本仓库中，是按 category 和 focus 选择候选的过滤节点，不是独立 LLM 调用，也不是多智能体角色。 |
| **轨迹** | Trace | 有序执行事件，包含序号、时间戳、节点、状态、元数据、状态 key 和下一个节点，用于审计与 SSE。 |
| **产物** | Artifact | 写入 `runtime/artifacts/{id}/` 的文件：scope、diff、findings、verifier 结果、草稿、metrics、trace 和 result。 |
| **草稿评论** | Draft comment | 绑定 Finding、路径和行号的、仅复制的 Markdown 建议，不会自动发布。 |
| **仅复制** | Copy-only | 产品边界：系统只生成供人使用的草稿，不应用修改、不发布评论、不 merge、不 publish。 |
| **有界** | Bounded | 对文件数、diff 行数、字节数、预览字符数、步数、输出或时间做明确限制。用覆盖范围换成本和安全性。 |
| **基线** | Baseline | 固定、可复现的参考运行。离线基线包含 21 个合成用例。 |
| **回归基线** | Regression baseline | 用来发现测试与评测行为变化的基线，不是对生产质量的声明。 |
| **在线补充** | Online supplement | 可选的单次 OpenAI 兼容结构化调用。它只能增加 `LLM001` 候选。`CODE_REVIEW_REVIEWER_MODE=auto` 只在 reviewer 凭据齐全时使用；`offline` 永不构造；`online` 缺凭据时 fail fast。 |
| **提示注入** | Prompt injection | 不可信内容试图改变模型指令。现有测试只覆盖离线边界，不能证明在线模型安全。 |
| **密钥脱敏** | Secret sanitizer / redaction | 按上下文移除密钥值，同时保留 schema key、路径、标识符和普通证据。由 `SecretSanitizer` 实现。 |
| **人在回路** | Human-in-the-loop | 人审阅草稿并决定是否行动。项目把仓库与社交副作用留在人工控制下。 |
| **弱标签** | Weak label | 不完整或有噪声的代理标签，例如 PR 评论。它不是穷尽真值。 |
| **真值** | Ground truth | 用于评分的独立、权威标签。模型输出和 PR 评论不会自动成为真值。 |
| **严格有效精确率** | Strict useful Precision | 在线样本的主要精确率：有用且独立的发现数除以全部接受的在线发现数，语义重复会被惩罚。报告为 13/31。 |
| **语义评论召回率** | Semantic comment recall | 在线样本经语义匹配后对已有行评论的覆盖。报告为 7/33；它不是完整缺陷召回率。 |
| **人工评论召回率** | Human-comment recall | 在线样本对人工评论的覆盖。报告为 0/14；它是弱标签指标，不是完整缺陷召回率。 |
| **评测** | Evaluation | 针对显式标签与边界用例的系统化测量。它不同于没有独立标签的普通审查。 |

## 口径说明

- **21 个合成用例**是回归与边界套件。全部通过、且在该固定集合上 literal precision/recall/F1 为 1.00，不代表真实 PR 质量。
- **20-PR 在线样本**是单一评估者的便利样本。其严格有效精确率、语义评论召回率和人工评论召回率只是方向性证据，不是生产 KPI。
- **Token 使用量**在该样本中已记录：449,791 tokens。**人民币成本仍为 TODO**，因为 API 返回的模型标识没有经过核实的版本化价格行。
- **完整缺陷召回率无法定义**，因为评论没有穷尽标注所有缺陷。
- **验证证据**统一维护在 [docs/reference/evidence-register.zh-CN.md](../docs/reference/evidence-register.zh-CN.md)。不要把测试数量复制进术语表或章节。

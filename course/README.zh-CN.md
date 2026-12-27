# Code Review Agent：Agent 工程课程

[English](README.md) | 简体中文

这门课程以 Code Review Agent 仓库为贯穿案例，讲授通用的 Agent 工程。它面向面试与作品集，但内核可以迁移：如何约束 Agent 的工具与上下文、让执行可观测、用证据校验模型输出、诚实评测，并在压力下讲清取舍。仓库是实验室，不是黑盒。

开始前请先看清边界：当前生产路径是**固定串行的 LangGraph 工作流 + 可选的单次在线结构化补充**，不是自主 Agent 循环，也不是多智能体系统。四个 specialist 节点只是按 category 和 focus 过滤候选；在线补充只在 `context_collector` 中调用一次；`FindingVerifier` 始终是最终权威。生产代码没有 LLM 发起的工具调用循环。第 2 章会新增一个独立的教学 loop，它刻意不接入生产路径。理解这个区别本身就是课程的一部分，不是脚注。

## 这门课适合谁

**主要读者**

- 有 1–3 年后端、平台、测试开发、运维或数据工程经验的工程师。
- 基础扎实的计算机/软件工程应届生，准备 AI 应用与 Agent 工程岗位。
- 想要一个能运行、能修改、能评测、能在面试中讲清楚的项目。

**次要读者**

- 已经会调 LLM API，但缺少安全、评测、可观测性等工程训练的工程师。
- 想理解本仓库设计取舍的评审者和维护者。

**不适合谁**

- 没有编程基础的人。这里的“从零到一”指零 Agent/LLM 工程经验，不是零编程基础。
- 只想学提示词技巧、模型训练或论文阅读的人。
- 期待自动改代码、自动发布 PR 评论工具的人。本项目刻意保持只读、只生成草稿。

## 学完能做什么

完成课程后，你应该能够：

1. 区分 workflow、tool loop 与自主 Agent，并说明一个问题适合哪一种。
2. 实现一个带工具 schema、停止条件、预算和失败处理的小型循环。
3. 读懂并小改真实 LangGraph 工作流，包括状态、trace、SSE 和失败语义。
4. 为不可信仓库内容设计只读工具与有界上下文。
5. 搭建“LLM 只提案、确定性校验决定是否接受”的证据与验证链路。
6. 为开发者工具建立威胁模型、运行安全回归，并说清仍未解决的风险。
7. 评测一个审查 Agent，而不把夹具分数混同为生产质量。
8. 完成 3 分钟演示、10 分钟深挖和一份与证据一致的 claims ledger。

## 先修要求与自检

你需要熟悉 Python 3.12（函数、类、dataclass、类型标注基础、异常、虚拟环境、`pip`）、Git 基础（`commit`、`diff`、`branch`、base/head）、HTTP 与 JSON，并能阅读 pytest 测试。不要求事先用过 LangGraph、FastAPI、Vue 或 LLM API；核心路径不要求付费账号。

开始前自检：

- [ ] 能写带类型标注的 dataclass，并说明它与普通 class 的区别。
- [ ] 能用 `git diff` 和 `git show` 解释一次变更。
- [ ] 能读懂 HTTP 请求和 JSON 响应。
- [ ] 能根据 Python traceback 定位错误。
- [ ] 能写一个基本 pytest 用例。
- [ ] 能用自己的话解释 precision 与 recall。

如果两项以上不熟悉，请先补基础。课程不会从零教 Python，实验假设你能在仓库根目录运行命令。

## 三条学习路线

时间估算包含阅读、一个实验和练习，会随基础变化。

| 路线 | 顺序 | 适合 | 预计时间 |
|---|---|---|---|
| **从零到一** | 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 | 有编程基础、Agent 零基础 | 36–45 小时，6–8 周 |
| **从离线到在线** | 1 → 4 → 5 → 2 → 3 → 7 → 8 → 9 | 有后端或 LLM API 经验，想先理解在线路径与评测 | 24–30 小时，4–5 周 |
| **从代码到面试** | 1 → 3 → 5 → 6 → 7 → 9 | 有后端经验的面试冲刺；第 2、4 章读导读，第 8 章用现有演示 | 12–16 小时，2–3 周 |

第三条是冲刺路线，不是完整课程。不要跳过第 5、6、7 章，它们是面试最常被追问的部分。至少阅读第 2 章的 loop 概念和第 4 章的工具边界，即使不运行每个练习。

所有路线都可以在没有 API key 的情况下完成。在线实验是可选扩展，不是毕业条件。

## 九章地图

| # | 章节 | 你会产出 | 时间 |
|---|---|---|---|
| 1 | [从一次离线审查开始：Agent 工程全景](01-orientation/README.zh-CN.md) | 复现的离线基线、标注过的流程地图、对项目边界的准确表述 | 3–4 小时 |
| 2 | [Agent 循环与工具调用](02-agent-loop/README.zh-CN.md) | 一个离线工具循环、trace、失败用例，以及与生产工作流的对比 | 4–6 小时 |
| 3 | [状态图与可观测执行](03-state-graph/README.zh-CN.md) | 标注过的 trace、SSE 契约、失败路径分析 | 3–5 小时 |
| 4 | [受约束的工具与上下文](04-tools-and-context/README.zh-CN.md) | scope/预算检查、跳过文件解释、上下文取舍说明 | 4–5 小时 |
| 5 | [证据、验证与可信输出](05-evidence-and-verification/README.zh-CN.md) | Verifier 探针结果、对抗候选用例、语义错误分析 | 4–6 小时 |
| 6 | [安全边界与权限模型](06-safety-and-permissions/README.zh-CN.md) | 威胁模型、安全回归映射、残余风险清单 | 4–6 小时 |
| 7 | [评测与指标诚实性](07-evaluation-and-metrics/README.zh-CN.md) | 指标分析、误差分析、claims ladder | 4–5 小时 |
| 8 | [部署、运维与产品化](08-deployment-and-operations/README.zh-CN.md) | 本地演示、产物走查、生产缺口清单 | 3–4 小时 |
| 9 | [面试表达与作品集](09-interview/README.zh-CN.md) | 3 分钟演示、10 分钟深挖、claims ledger | 3–5 小时 |

每章使用统一模板：学习目标、为什么重要、核心概念、代码导览、可运行实验、常见坑、练习、验收清单、面试题、延伸阅读。

## 如何运行实验

环境要求：Python 3.12+、Git，以及在仓库根目录运行的终端。Node.js 24+ 与 npm 只在第 8 章的前端部分需要。

如果你使用虚拟环境，请先激活它（例如 PowerShell 中 `.venv\Scripts\Activate.ps1`，POSIX 中 `source .venv/bin/activate`），这样 `python` 才会指向安装了依赖的环境。

```bash
python -m pip install -e .[dev]
python -m pytest
```

先做离线 smoke check，不需要 API key 或外部服务：

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
```

实验总览见 [course/labs/README.zh-CN.md](labs/README.zh-CN.md)。五份指南：

- [Lab 00：离线 smoke](labs/00-offline-smoke.zh-CN.md)
- [Lab 01：基线审查与 trace](labs/01-baseline.zh-CN.md)
- [Lab 02：Agent 循环](labs/02-agent-loop.zh-CN.md)
- [Lab 05：Verifier 探针](labs/05-verifier.zh-CN.md)
- [Lab 07：评测分析](labs/07-evaluation.zh-CN.md)

所有文档命令使用 `python`，不要写成 `python3`。Windows 上启停脚本使用 PowerShell，允许根目录用 `;` 分隔；POSIX 上使用 CLI 命令，允许根目录用 `:` 分隔。实验本身设计为跨平台可运行。Lab 01、Lab 02、Lab 05 使用 `course/labs/` 下的课程专用运行器；Lab 00 和 Lab 07 使用现有 CLI。在线实验是可选路径，由 `CODE_REVIEW_REVIEWER_MODE`（`auto`、`offline`、`online`，见下）控制。不要把密钥提交到仓库。

## 这个项目是什么、不是什么

- **它是工作流，不是自主 Agent。** `ReviewGraph` 有 8 个串行节点和确定性边，没有模型自主选择工具，也没有循环。
- **在线路径是可选、受模式控制的补充。** `CODE_REVIEW_REVIEWER_MODE` 接受 `auto`（默认）、`offline`、`online`。`offline` 永不构造或调用 reviewer，即使凭据存在。`auto` 只在同时配置 `CODE_REVIEW_REVIEWER_BASE_URL` 和 `CODE_REVIEW_REVIEWER_API_KEY` 时构造。`online` 要求两者都存在，缺失时在服务初始化阶段 fail fast。没有 reviewer 设置时默认走离线路径。已知的 provider 失败会被捕获为空补充候选并记录到 trace，不会移除确定性候选；最终仍由 Verifier 决定是否接受。
- **四个 specialist 是过滤器。** 它们按 category 和 focus 选择候选，不是四次独立 LLM 调用，也不是多智能体。
- **生产代码没有 LLM 工具调用循环。** 第 2 章的 lab 是独立教学实现，不要把它描述成已发布功能。
- **Prompt Injection 的覆盖有限。** 现有 `source-prompt` 评测用例走的是未配置 reviewer 的离线路径。它说明仓库文本不会改变离线执行路径，不能证明在线模型对提示注入安全。
- **数字都有适用范围。** 离线基线包含 21 个合成用例并全部通过。20-PR 在线便利样本报告严格有效精确率 13/31、语义评论召回率 7/33、人工评论召回率 0/14、449,791 tokens；人民币成本仍为 TODO。这些都不是生产 KPI，完整缺陷召回率也因评论标签不完整而无法定义。
- **验证口径集中维护。** 不要在课程里写死测试数量，当前验证证据见 [docs/reference/evidence-register.zh-CN.md](../docs/reference/evidence-register.zh-CN.md)。

## 文档地图与单一真源

| 需要什么 | 单一真源 |
|---|---|
| 安装、CLI/API、安全摘要、验证命令 | [README.zh-CN.md](../README.zh-CN.md) |
| 架构、组件、数据契约、安全模型 | [ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md) |
| 指标定义、合成基线、真实 PR 试点、在线样本 | [METRICS.zh-CN.md](../METRICS.zh-CN.md) 与 [eval_results/](../eval_results/) |
| 当前验证证据与测试数量 | [docs/reference/evidence-register.zh-CN.md](../docs/reference/evidence-register.zh-CN.md) |
| 学习目标、章节顺序、练习、验收 | 本课程，从上面的九章开始 |
| 实验命令与预期观察 | [course/labs/README.zh-CN.md](labs/README.zh-CN.md) |
| 项目级面试笔记、演示、简历、案例 | [course/09-interview/README.zh-CN.md](09-interview/README.zh-CN.md) |
| 完整面试题与答题提纲 | [QUESTION_BANK.zh-CN.md](QUESTION_BANK.zh-CN.md) |
| 共享术语 | [GLOSSARY.zh-CN.md](GLOSSARY.zh-CN.md) |

课程页面不复制指标表、测试数量或完整架构说明，而是链接到真源并请你分析。事实变化时，请同时更新源文档、两个语言版本和证据登记表。

## 双语维护

每个课程页面都有英文和简体中文版本，顶部互相切换。英文页的链接指向英文页；中文页在存在对应内容时指向 `.zh-CN.md`。两个版本都是经过审阅的内容，不是机器翻译的附属品。如果你修改了结论、命令、链接或指标，请在同一次变更中修改两个版本。

## 从这里开始

1. 阅读上面的项目边界，打开 [Lab 00](labs/00-offline-smoke.zh-CN.md)。
2. 运行离线 smoke check，确认环境可用。
3. 选择三条路线之一。
4. 阅读第 1 章并运行 [Lab 01](labs/01-baseline.zh-CN.md)。
5. 从第一天开始维护 claims ledger：面试中准备使用的每个数字都要有文件、日期和适用范围。

# 第 1 章 — 从一次离线审查开始：Agent 工程全景

[English](README.md) | 简体中文

**时间：** 3–4 小时 · **所有路线必修** · **产出：** 一份复现的离线基线、一张标注过的流程地图，以及对本项目边界的准确表述。

## 学习目标

学完本章，你应该能够：

- 区分 workflow、tool loop 与自主 Agent，并说明本仓库实现的是哪一种；
- 在没有 API key 的情况下运行一次确定性审查和带标签的离线评测；
- 把主要模块映射到“输入 → 状态 → 工具 → 验证 → 输出”链路；
- 解释项目为什么仅复制、只读，以及为什么这是产品决策而不是缺失功能。

## 为什么重要

关于 Agent 项目的第一个面试问题，往往是“这到底算不算 Agent？”要自信回答，不能只报出 LangGraph。你需要知道控制流在哪里固定、模型被允许影响哪一步、什么是确定性的，以及系统拒绝做什么。

本仓库之所以适合当案例，恰恰因为它是**固定串行的 LangGraph 工作流 + 可选的单次在线结构化补充**，而不是自主循环。四个 specialist 节点按 category 和 focus 过滤候选；在线补充只在 `context_collector` 中调用一次；`FindingVerifier` 始终是最终权威。生产代码没有模型自主选择工具的循环。第 2 章的 lab 是独立教学实现。能在面试中清楚说出这条边界，是优势，不是道歉。

从离线开始还给了你一个参照点。没有固定基线，就无法判断 prompt、模型或规则改动是否真的更好，也无法确认降级路径仍然可用。

## 核心概念

- **工作流（workflow）：** 阶段与控制流由代码固定。审查图始终按 scope → context → 四个 specialist → verifier → reporter 运行。
- **Agent 循环（agent loop）：** 模型反复选择行动、观察工具结果、更新状态并决定是否继续。它需要明确的预算和停止条件。
- **工具（tool）：** 类型化、受权限约束的能力。本仓库的 provider 和分析器由代码直接调用，不是由 LLM 选择的工具。
- **证据（evidence）：** 与快照核对过的路径、行号范围和精确摘录。没有合法证据的 Finding 只是草稿，不是已验证结果。
- **仅复制（copy-only）：** 系统为人生成 Markdown 草稿，不应用修改、不发评论、不 merge、不 publish。
- **基线（baseline）：** 固定、可复现的参考运行。离线基线是 21 个合成用例的套件；通过它是回归信号，不是生产质量。

## 代码导览

从 [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py) 开始。`ReviewService.create_review` 校验 source 契约，向 provider 请求快照，在安全前提下补全本地文本，发现测试路径，运行图，保存校验结果与草稿评论，计算运行指标，写产物，并对结果脱敏。

然后读 [`src/code_review_agent/graph.py`](../../src/code_review_agent/graph.py)。图有 8 个命名节点，由固定边连接。`_specialist` 选择 category 匹配 focus 的候选，不调用模型。`_context_collector` 是唯一调用可选在线补充的地方，而且只调用一次。

[`src/code_review_agent/reviewer.py`](../../src/code_review_agent/reviewer.py) 展示了在线边界：一次 OpenAI 兼容请求、JSON 解析、位置检查与 `LLM001` 候选。它没有工具定义，也没有循环。[`src/code_review_agent/verifier.py`](../../src/code_review_agent/verifier.py) 校验证据、变更行、允许的规则和重复项，再校准严重级别。[`src/code_review_agent/evaluation.py`](../../src/code_review_agent/evaluation.py) 运行合成用例与边界检查。

每次完成的审查都会在 `runtime/artifacts/{id}/` 下写入 scope、diff、findings、verifier 结果、草稿、metrics、trace 和 result。这些文件是审计面，UI 只是其中一个读取者。

## 可运行实验

在仓库根目录运行离线 smoke check，不需要 API key：

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
```

检查 JSON：确认 `case_count` 为 21，`task_success` 为 true。不要修改 `eval_results/offline_baseline.json`；实验写入 `runtime/lab/`。

然后运行 [Lab 01](../../course/labs/01-baseline.zh-CN.md)。它会创建临时本地 Git fixture、运行一次离线审查，并打印 trace 与产物摘要：

```bash
python course/labs/01_baseline/run.py
```

运行时观察 8 个图节点和 verifier 事件。打开打印出的产物目录，对比 `scope.json`、`findings.jsonl`、`verifier.json` 和 `trace.jsonl`。完整说明见 [Lab 01](../../course/labs/01-baseline.zh-CN.md) 和 [Lab 00](../../course/labs/00-offline-smoke.zh-CN.md)。

## 常见坑

- **把它说成自主 Agent。** 一次可选 LLM 调用不构成循环，四个过滤节点也不构成多智能体。
- **把 21/21 当生产质量。** 1.00 的 literal 分数是合成夹具集上的结果。
- **把在线补充和工具调用混为一谈。** 模型只接收提供的文件文本并返回 JSON 发现，不能选择工具。
- **跳过产物。** UI 很方便，但 `runtime/artifacts/` 下的文件才是审计记录。
- **只读 README。** 架构、指标和证据登记表对边界的定义更精确。

## 练习

1. 凭记忆画出 8 节点工作流，标出哪些阶段是确定性的、哪些可能涉及 LLM、哪些在校验证据。
2. 运行离线基线，记录日期、commit 和主机。解释为什么日期重要。
3. 以“这个项目不是什么”为题写 5 句话，至少包含一个产品边界和一个技术边界。
4. 在 `reviewer.py` 中找到在线调用发生的那一行。说明要把它变成工具循环还需要什么。

## 验收清单

- [ ] 我复现了离线评测，看到 21 个用例。
- [ ] 我能解释为什么 1.00 是合成夹具结果，不是生产声明。
- [ ] 我能说出 8 个图节点，并解释四个 specialist 只是过滤器。
- [ ] 我能解释项目为什么只读、仅复制。
- [ ] 我能说明生产没有 LLM 工具调用循环，并指出第 2 章 lab 是独立教学实现。

## 面试题

- 这个项目是 Agent 吗？什么情况下才是？
- 为什么先做离线基线？
- 项目的非目标是什么，为什么重要？
- 为什么四个 specialist 的流水线不是多智能体系统？

## 延伸阅读

- [README.zh-CN.md](../../README.zh-CN.md) —— 快速开始、CLI/API、安全摘要。
- [ARCHITECTURE.zh-CN.md](../../ARCHITECTURE.zh-CN.md) —— 组件、数据契约、安全模型。
- [METRICS.zh-CN.md](../../METRICS.zh-CN.md) —— 指标定义与真实 PR 试点。
- [docs/reference/evidence-register.zh-CN.md](../../docs/reference/evidence-register.zh-CN.md) —— 当前验证证据。
- [Lab 00](../../course/labs/00-offline-smoke.zh-CN.md) 与 [Lab 01](../../course/labs/01-baseline.zh-CN.md)。

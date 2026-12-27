# 第 3 章 — 状态图与可观测执行

[English](README.md) | 简体中文

**时间：** 3–5 小时 · **所有路线必修** · **产出：** 一份标注过的 trace、SSE 契约和失败路径分析。

## 学习目标

学完本章，你应该能够：

- 读懂 `StateGraph` 定义，解释状态、节点、边和执行顺序；
- 解释 trace 事件以及 SSE 的 progress/result 生命周期；
- 说明工作流为什么串行，以及代价是什么；
- 识别失败语义和本地持久化模型的边界。

## 为什么重要

一个说不清自己做了什么的 Agent，很难被信任、调试或展示。审查工作台通过命名节点、trace 事件、SSE 进度和每次审查的产物让执行可见。这种可见性也是面试差异点：很多候选人会调用模型，但更少人能解释一次发现被拒绝时如何审计。

本章讲的是**生产**图，不是第 2 章 lab。生产图有 8 个节点和固定边，不根据模型输出分支，也不并行执行。四个 specialist 节点是 category/focus 过滤器。理解这个结构，才能回答可观测性、失败处理以及“要变得更自主需要改什么”的问题。

## 核心概念

- **状态图：** 节点读取并更新类型化状态的图。`_WorkflowState` 携带快照、测试路径、focus 类别、候选、specialist 发现、校验结果、摘要、草稿评论、trace 和 callback。
- **节点与边：** 节点是返回部分状态更新的函数，边决定下一个节点。生产边是固定串行的。
- **Trace 事件：** 序号、时间戳、节点、状态、元数据、排序后的 state key（排除 callback 和 trace）以及下一个节点。事件追加到 trace 并发送给 callback。
- **SSE 生命周期：** 零个或多个 `progress` 事件，最后恰好一个终结 `result` 事件。客户端在终结事件停止。
- **失败语义：** 失败审查仍产生 `status: "failed"` 的终结结果、错误消息和空 findings 列表。
- **产物持久化：** 每次审查写入 `runtime/artifacts/{id}/`；SQLite 保存元数据、发现、证据、评论、事件和评测。它是本地单进程存储，不是多租户服务。

## 代码导览

从 [`src/code_review_agent/graph.py`](../../src/code_review_agent/graph.py) 开始。`ReviewGraph.__init__` 创建 `StateGraph`、添加 8 个节点、用固定边连接并编译。`run` 构造初始状态、发出 `run` 事件、调用编译后的图，并发出完成事件。

仔细读 `_specialist`：它选择 category 匹配节点 focus 和请求 `focus_categories` 的候选，再追加到 `specialist_findings`。这是确定性过滤，不是 LLM 调用。`_verifier` 对候选运行 `FindingVerifier`；`_reporter` 从接受发现生成摘要和草稿评论。

接着读 [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py)。`create_review` 构建 trace，把 `persist_event` 作为 callback，并写产物。`stream_review` 在 worker 线程运行 `create_review`，把 progress 和 result 项放入队列。然后读 [`src/code_review_agent/api.py`](../../src/code_review_agent/api.py)：`/reviews/stream` 序列化 SSE 帧，并在终结 result 后停止。

前端读取逻辑在 [`frontend/src/api-client.ts`](../../frontend/src/api-client.ts) 和 [`frontend/src/App.vue`](../../frontend/src/App.vue)。客户端消费 SSE 进度并展示 trace，不控制工作流。

## 可运行实验

用 [Lab 01](../../course/labs/01-baseline.zh-CN.md) 生成真实 trace，然后运行工作流测试：

```bash
python course/labs/01_baseline/run.py
python -m pytest tests/test_task3_workflow.py -q
```

在 lab 输出中找出 run 开始事件、8 个节点事件和最终结果；检查 `next_node` 与 state key。在测试中找 SSE 顺序、trace 持久化、失败处理和在线补充元数据用例。可以用 `-k` 一次只跑一个测试。

再检查一次失败审查。失败路径会写入失败的 `result.json` 和 trace，不会假装审查完成。解释为什么“恰好一个终结事件”不等于“永远 completed”。

## 常见坑

- **把四个 specialist 叫多智能体。** 它们是过滤器；在线补充在这些过滤之前只调用一次。
- **假设图是并行的。** 它是串行的；吞吐取舍是刻意的。
- **以为 LangGraph 就等于自主。** 状态图可以是固定工作流。
- **忽略终结契约。** 多个 result 事件，或把 HTTP 关闭当成功，会破坏客户端。
- **假设支持取消。** v0.1 流式路径没有取消协议；客户端断开不是可靠取消。
- **忘记脱敏。** Trace 和产物经过脱敏器；普通字段保留，密钥被移除。

## 练习

1. 画出状态和 8 个节点，标出每个节点读取和写入哪些 state key。
2. 解释为什么 `_specialist` 可以实现为过滤器；如果每个 specialist 是独立模型调用，需要改什么？
3. 为“无候选”或“人工审批”设计一条条件边：需要改哪些状态、trace 和测试？
4. 运行 SSE 测试，解释它如何证明 progress 在终结 result 之前。
5. 为 worker 设计崩溃恢复方案：审查开始前必须先持久化什么？

## 验收清单

- [ ] 我能说出 8 个节点及它们共享的状态。
- [ ] 我能解释四个 specialist 为什么是过滤器，而不是 Agent。
- [ ] 我能描述 trace 字段及其审计价值。
- [ ] 我能解释 SSE 契约，以及为什么恰好一个终结事件很重要。
- [ ] 我能描述失败行为和本地持久化的限制。

## 面试题

- 为什么用状态图而不是简单函数链？
- 为什么图是串行而不是并行？
- 如何让 Agent 工作流可观测？
- SSE 如何保证终结事件？失败时怎么办？
- 如何增加人工审批或条件路由？

## 延伸阅读

- [ARCHITECTURE.zh-CN.md](../../ARCHITECTURE.zh-CN.md) —— 组件、契约、SQLite schema。
- [Lab 01](../../course/labs/01-baseline.zh-CN.md) —— 运行图并检查产物。
- [tests/test_task3_workflow.py](../../tests/test_task3_workflow.py) —— trace、SSE、失败与在线元数据测试。
- [第 1 章](../01-orientation/README.zh-CN.md) —— 为什么这是工作流而不是循环。

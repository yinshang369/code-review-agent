# 第 9 章 — 面试表达与作品集

[English](README.md) | 简体中文

**时间：** 3–5 小时 · **面试与作品集轨道必修** · **产出：** 3 分钟演示、10 分钟深挖和 claims ledger。

## 学习目标

学完本章，你应该能够：

- 把项目讲成“问题 → 约束 → 决策 → 取舍 → 结果”的叙事；
- 完成 3 分钟演示和 10 分钟架构深挖；
- 用证据回答项目题和通用 Agent 工程题；
- 定制简历 bullets，而不编造影响；
- 做一次模拟面试并给出有用反馈；
- 让每个声明都与证据登记表一致。

## 为什么重要

强项目不会自动带来强面试。候选人常常第一分钟都在列框架，声称无法辩护的生产影响，或背出没有说明范围的 1.00。本章让你的表达像系统设计一样有纪律。

本章建立在 `course/09-interview/` 下的项目级材料之上：

- [CASE_STUDY.zh-CN.md](CASE_STUDY.zh-CN.md) —— 问题、约束、架构、取舍、证据、结果、反思和“不要说什么”。
- [INTERVIEW.zh-CN.md](INTERVIEW.zh-CN.md) —— 一分钟说明、取舍、指标含义、限制、review 发现和追问。
- [DEMO_SCRIPT.zh-CN.md](DEMO_SCRIPT.zh-CN.md) —— 带时间轴的三分钟演示。
- [RESUME.zh-CN.md](RESUME.zh-CN.md) —— 有边界的简历 bullets 与口径说明。

把它们当素材；完整题目见 [QUESTION_BANK.zh-CN.md](../QUESTION_BANK.zh-CN.md)。

## 核心概念

- **问题 → 约束 → 决策 → 取舍 → 结果：** 好的项目故事骨架。
- **行为题的 STAR：** Situation、Task、Action、Result。用于冲突、模糊需求、失败和优先级故事，不用于架构深挖。
- **演示弧线：** 说明产品与非目标，展示一次有界审查，看一条发现和一条被拒绝候选，展示 trace/产物，说明限制。
- **深挖：** 在白板上讲清工作流、数据契约、Verifier 和失败边界。
- **失败故事：** 具体失败模式、如何发现、修复、回归测试、残余风险。复制 index 的 stat 缓存问题和 Git containment review 都是好例子。
- **Claims ledger：** 一张表，包含声明、证据、范围、不能证明什么、下一步测量。它防止 1.00 变成“生产精确率”。
- **项目题与通用题：** 前者问你做了什么；后者问你会怎么设计另一个 Agent 系统。两种都要准备。

## 代码导览

按这个顺序读项目级材料：

1. [CASE_STUDY.zh-CN.md](CASE_STUDY.zh-CN.md) —— 完整叙事与证据矩阵。
2. [INTERVIEW.zh-CN.md](INTERVIEW.zh-CN.md) —— 一分钟说明与取舍。
3. [DEMO_SCRIPT.zh-CN.md](DEMO_SCRIPT.zh-CN.md) —— 计时演示。
4. [RESUME.zh-CN.md](RESUME.zh-CN.md) —— 简历 bullet 版本与口径说明。
5. [ARCHITECTURE.zh-CN.md](../../ARCHITECTURE.zh-CN.md)、[METRICS.zh-CN.md](../../METRICS.zh-CN.md) 和 [docs/reference/evidence-register.zh-CN.md](../../docs/reference/evidence-register.zh-CN.md) —— 故事背后的证据。
6. [QUESTION_BANK.zh-CN.md](../QUESTION_BANK.zh-CN.md) —— 完整回答与快速练习。

然后运行你准备展示的 lab。你要知道展示的 trace 来自哪个实验。

## 可运行实验

本章的“实验”是一组录播练习。

**练习 1 — 3 分钟演示。** 按 [DEMO_SCRIPT.zh-CN.md](DEMO_SCRIPT.zh-CN.md) 录一次。检查是否覆盖产品边界、一条发现、一条被拒绝候选、trace/产物和诚实的指标口径。

**练习 2 — 10 分钟深挖。** 在白板或空白纸上画出从 provider 到 verifier 再到产物的流程。解释在线补充、四个过滤器、SSE 契约和一个安全边界。

**练习 3 — 30 分钟模拟面。** 使用 [QUESTION_BANK.zh-CN.md](../QUESTION_BANK.zh-CN.md)。让搭档每章挑两道完整题和一道快速练习，然后对每个回答追问两次“为什么”。

**练习 4 — Claims ledger。** 建一张表，至少包含：

| 声明 | 证据 | 范围 | 不能证明什么 | 下一步测量 |
|---|---|---|---|---|
| 21 个合成用例通过 | 离线基线与证据登记表 | 固定合成套件 | 真实 PR 质量 | 代表性语料 |
| 严格有效精确率 13/31 | 在线样本报告 | 20-PR 便利样本，单一评估者 | 生产 KPI | 独立标签与采纳率 |
| 提示注入测试通过 | 评测边界 | 仅离线路径 | 在线模型安全 | 在线对抗评测 |
| Git 边界有回归测试 | 安全测试套件 | 已列布局与失败模式 | 所有 Git 布局或未来变化 | 依赖升级后重跑 |

## 常见坑

- **背 1.00。** 说“21 个合成用例”和“回归信号”，再给在线样本及其范围。
- **说成自主 Agent。** 它是工作流加可选单次补充；第 2 章是独立教学循环。
- **一开口就列技术栈。** 从问题和约束开始。
- **没有失败故事。** “很难”不是故事。说出失败模式、修复、测试和残余风险。
- **数字不一致。** 使用证据登记表，不要临场编百分比。

## 练习

1. 用五句话写 60 秒开场：问题、约束、决策、取舍、证据。
2. 录 3 分钟演示，回看并删掉不是产品边界、证据或限制的内容。
3. 凭记忆画架构图，标出在线补充、四个过滤器、Verifier、SSE 和产物。
4. 准备两个失败故事：Git containment review 和复制 index 的 stat 缓存修复。各说出对应测试。
5. 从 [RESUME.zh-CN.md](RESUME.zh-CN.md) 定制两条简历 bullet 到具体 JD，保持每个数字有范围。
6. 和搭档做 30 分钟模拟面，按清晰度、证据、深度、诚实和时间控制打分。

## 验收清单

- [ ] 我能不读稿完成 3 分钟演示。
- [ ] 我能白板讲 10 分钟架构，并对每个框回答两次“为什么”。
- [ ] 我能回答题库中的项目题和通用题。
- [ ] 我能讲两个失败故事，含修复、测试和残余风险。
- [ ] 我简历和项目页中的每个数字都在 claims ledger 中有范围和证据。
- [ ] 我至少完成一次录播模拟面，并根据反馈修改。

## 面试题

- 用 60 秒介绍这个项目。
- 最难的 bug 或取舍是什么？
- 为什么不用自主 Agent？
- 你怎么知道评测是诚实的？
- 如果重来会怎么做？
- 换一个领域，你会怎么设计 Agent？

## 延伸阅读

- [CASE_STUDY.zh-CN.md](CASE_STUDY.zh-CN.md) —— 完整叙事与证据矩阵。
- [INTERVIEW.zh-CN.md](INTERVIEW.zh-CN.md) —— 一分钟说明与追问。
- [DEMO_SCRIPT.zh-CN.md](DEMO_SCRIPT.zh-CN.md) —— 计时演示。
- [RESUME.zh-CN.md](RESUME.zh-CN.md) —— 简历 bullets 与口径说明。
- [QUESTION_BANK.zh-CN.md](../QUESTION_BANK.zh-CN.md) —— 完整面试回答。
- [第 7 章](../07-evaluation-and-metrics/README.zh-CN.md) —— 指标诚实性。

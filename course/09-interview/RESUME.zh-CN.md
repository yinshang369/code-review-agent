# 简历项目描述

简体中文 | [English](RESUME.md)

> 面试与作品集材料的一部分：[案例研究](CASE_STUDY.zh-CN.md) · [面试讲解](INTERVIEW.zh-CN.md) · [三分钟演示](DEMO_SCRIPT.zh-CN.md)。

**Code Review Agent —— Python、FastAPI、LangGraph、Vue、TypeScript、SQLite**

## AI 应用开发版

- 构建只生成草稿的代码审查工作台，采集受限的本地 Git 改动或只读 GitHub Pull Request 快照，输出有证据支撑的评论草稿，并持久化 Trace/产物供审计。
- 设计显式串行 LangGraph 审查工作流：确定性 analyzer、可选的受模式控制的单次 OpenAI-compatible 候选补充，以及最终负责证据校验与去重的 Verifier。四个专责节点过滤候选，不是独立 Agent。
- 交付 FastAPI/SSE 接口与 Vue 3 工作台，支持源选择、节点级进度、证据筛选、Verifier 审计、只复制 PR 草稿，以及独立触发的评测。

## 代码智能 / 平台版

- 针对仓库控制的 `core.fsmonitor`、hooks、external diff 和外置 metadata 加固 Local Git ingestion：解析可信可执行文件、隔离配置、临时 index、受限 subprocess I/O/timeout、进程树终止和命令白名单。
- 实现逐路径的 preflight-first 采集，限制 80 个文件、6000 行和每文件 1 MB；包含 deleted blob 的 base-side 检查，并在读取第 81 个文件前提前停止。
- 构建 21-case 合成离线评测，严格进行 severity/location 一对一匹配：固定套件 100% case/boundary 通过，字面 precision/recall/F1 为 1.00，duplicate rate 为 0。

## 口径边界

不要把合成基线描述为 live-PR performance。20-PR DeepSeek 便利样本测得严格有效 Precision 13/31（41.94%）、语义审查评论 Recall 7/33（21.21%）、语义人工评论 Recall 0/14（0%）；样本记录了 449,791 tokens 和 P95 延迟 273.12 秒；人民币成本仍为 **TODO**。这是单日、弱标签、单评估者的便利样本，不是有代表性的生产 KPI。维护者采纳率、独立语料标签和实际人民币成本仍为 TODO。

## 验证说明

当前测试数和验证状态归口 [证据登记表](../../docs/reference/evidence-register.zh-CN.md)。不要在简历 bullet 中写死测试数；应引用证据登记表或带日期的验证记录。

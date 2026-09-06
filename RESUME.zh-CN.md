# 简历项目描述

简体中文 | [English](RESUME.md)

**Code Review Agent —— Python、FastAPI、LangGraph、Vue、TypeScript、SQLite**

## AI 应用开发版

- 构建只生成草稿的代码审查工作台，采集受限的本地 Git 改动或只读 GitHub Pull Request 快照，输出有证据支撑的评论草稿，并持久化 trace/产物供审计。
- 设计显式 LangGraph 审查流程，由确定性 analyzer、可选 OpenAI-compatible candidate supplement 和最终负责证据校验与去重的 Verifier 组成。
- 交付 FastAPI/SSE 接口与 Vue 3 工作台，支持源选择、Agent 实时进度、证据筛选、Verifier 审计、只复制 PR 草稿，以及独立触发的评测。

## 代码智能 / 平台版

- 针对仓库控制的 `core.fsmonitor`、hooks、external diff 和外置 metadata 加固 Local Git ingestion：解析可信可执行文件、隔离配置、临时 index、受限 subprocess I/O/timeout、进程树终止和命令白名单。
- 实现逐路径的 preflight-first 采集，限制 80 个文件、6000 行和每文件 1 MB；包含 deleted blob 的 base-side 检查，并在读取第 81 个文件前提前停止。
- 构建 21-case 合成离线评测，严格进行 severity/location 一对一匹配：固定套件 100% case/boundary 通过，字面 precision/recall/F1 为 1.00，duplicate rate 为 0。

## 口径边界

不要把合成基线描述为 live-PR performance。20-PR DeepSeek 便利样本测得严格有效 Precision 41.94%、语义评论 Recall 21.21% 和 449,791 tokens，但它不是有代表性的生产 KPI。维护者采纳率、独立语料标签和实际人民币成本仍为 TODO。

## 验证说明

这不是生产 KPI：当前 Windows checkout 通过 132 个 Python 测试（1 个 POSIX-only skip）、9 个前端测试、Vue 生产构建和 npm 高严重性审计（零漏洞）。

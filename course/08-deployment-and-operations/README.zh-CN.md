# 第 8 章 — 部署、运维与产品化

[English](README.md) | 简体中文

**时间：** 3–4 小时 · **所有路线建议学习，作品集轨道必修** · **产出：** 本地演示、产物走查和生产缺口清单。

## 学习目标

学完本章，你应该能够：

- 运行本地工作台，通过 CLI 或 UI 完成一次离线审查；
- 解释 API、SSE、持久化和产物布局；
- 识别配置、健康和进程生命周期问题；
- 列出本地工作台与生产服务之间的差距；
- 完成一个简短、诚实的演示。

## 为什么重要

作品集项目必须能运行，而不只是能读。面试官可能让你打开 UI、解释 trace，或描述进程挂掉时会发生什么。部署问题也能暴露你是否理解本地原型与服务的区别。

本项目刻意定位为**本地单进程工作台**，不是生产平台。它用 FastAPI 提供 API、SSE 推送进度、Vue/Vite 提供 UI、SQLite 保存本地记录、文件保存每次审查的产物。它没有认证、租户隔离、队列或生产部署。清楚说出这一点，本身就是答案的一部分。

## 核心概念

- **API 契约：** `POST /reviews` 和 `POST /reviews/stream` 共享经过校验的请求结构，额外字段会被拒绝。Source 是带判别字段的 local/GitHub 对象；本地工作区与历史模式互斥。
- **SSE：** 零个或多个 `progress` 事件，最后恰好一个终结 `result`。失败的审查仍返回终结的 failed 结果。
- **持久化：** SQLite 保存审查元数据、发现、证据、评论、事件和评测。每次审查还在 `runtime/artifacts/{id}/` 下写入 `scope.json`、`diff.patch`、`findings.jsonl`、`verifier.json`、`draft_review.md`、`metrics.json`、`trace.jsonl` 和 `result.json`。
- **配置：** 允许根目录、runtime root、GitHub token、reviewer 设置和实例身份来自环境。`CODE_REVIEW_REVIEWER_MODE=auto`（默认）只在凭据齐全时使用在线补充；`offline` 永不构造；`online` 缺凭据时 fail fast。离线运行请留空 reviewer 设置。
- **进程生命周期：** PowerShell 启动脚本检查端口、依赖、健康和实例身份后再记录 PID；停止脚本只终止身份匹配的进程。脚本是 Windows-first；CLI 跨平台。
- **生产缺口：** 认证、租户隔离、队列/worker 生命周期、限流、保留/加密、可观测性、取消、共享存储和经核实成本表都尚未实现。

## 代码导览

读 [`src/code_review_agent/api.py`](../../src/code_review_agent/api.py)。它定义带 `extra="forbid"` 的 Pydantic 请求模型、local/GitHub 校验规则、审查端点和 SSE 生成器；流在终结 result 后停止。

读 [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py) 的 `create_review`、`stream_review` 和产物写入。`stream_review` 在 daemon worker 线程中运行审查，并把事件放入队列。v0.1 没有取消协议。

读 [`src/code_review_agent/store.py`](../../src/code_review_agent/store.py) 的 SQLite schema 与单连接锁。它是本地持久化，不是多租户数据库。读 [`src/code_review_agent/settings.py`](../../src/code_review_agent/settings.py) 了解环境配置。

然后检查 UI 边界：[`frontend/src/api-client.ts`](../../frontend/src/api-client.ts)、[`frontend/src/App.vue`](../../frontend/src/App.vue) 和 [`frontend/src/review-utils.ts`](../../frontend/src/review-utils.ts)。工作台提供 summary、diff preview、findings、rejected candidates、maintenance debt、draft comments、trace 和 evaluation。它没有 apply、post、merge 或 publish 动作。

## 可运行实验

先在仓库根目录运行离线 smoke 和基线：

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
python course/labs/01_baseline/run.py
```

然后在 Windows/PowerShell 启动本地栈：

```powershell
.\scripts\Start-CodeReviewAgent.ps1
```

打开 `http://127.0.0.1:5173`，对配置允许根目录下的一个本地仓库运行审查，检查各 tab。停止：

```powershell
.\scripts\Stop-CodeReviewAgent.ps1
```

POSIX 上使用 CLI 和 API；仓库里的生命周期脚本是 PowerShell，核心 CLI 跨平台。

最后运行项目检查：

```bash
python -m pytest
npm --prefix frontend test
npm --prefix frontend run build
```

离线命令见 [Lab 00](../../course/labs/00-offline-smoke.zh-CN.md) 和 [Lab 01](../../course/labs/01-baseline.zh-CN.md)。不要提交 `.env` 或真实 token。

## 常见坑

- **把本地工作台说成生产就绪。** 它没有认证、多租户、队列或生产级可观测性。
- **以为多开 Uvicorn worker 能解决 SQLite。** 每个进程会有自己的连接与协调模型；这是重新设计，不是一个参数。
- **忘记 runtime root。** CLI 和 API 应共享配置的 runtime root；产物和 SQLite 都在那里。
- **把启动脚本当跨平台。** 它是 PowerShell/Windows-first；应记录限制。
- **在日志或产物中泄漏密钥。** 脱敏器是缓解措施，不是把密钥放进被审查代码的许可。
- **跳过停止路径。** 演示后留下进程或 PID 文件，不是完整演示。
- **混淆 SSE 和 WebSocket。** 本产品是单向进度加终结结果，没有运行中客户端控制。

## 练习

1. 通过 UI 和 CLI 各跑一次审查，对比产物目录和结果字段。
2. 写生产 readiness 清单：身份、授权、租户、队列、存储、限流、保留、可观测性、取消、成本、备份。
3. 设计 100 并发审查架构：你会先替换 SQLite、worker 模型还是 SSE 传输？为什么？
4. 模拟失败路径并检查 trace 与 failed 结果：客户端应展示什么？
5. 写一个 3 分钟演示脚本：说明项目边界，展示一条发现和一条被拒绝候选，最后给出诚实的指标口径。

## 验收清单

- [ ] 我能启动和停止本地栈，或运行等价的 CLI/API 路径。
- [ ] 我能完成离线审查并找到产物。
- [ ] 我能解释 API 契约、SSE 生命周期和 SQLite 限制。
- [ ] 我能列出至少 5 个生产缺口。
- [ ] 我能不夸大事实地完成 3 分钟演示。
- [ ] 我知道哪些脚本是 Windows-first、哪些命令跨平台。

## 面试题

- 如何把本地工作台扩展成服务？
- 为什么用 SSE，为什么恰好一个终结事件很重要？
- 100 并发审查最先坏在哪里？
- 如何做认证和租户隔离？
- 为什么启动脚本是 PowerShell/Windows-first？

## 延伸阅读

- [README.zh-CN.md](../../README.zh-CN.md) —— 快速开始、API、脚本与验证命令。
- [ARCHITECTURE.zh-CN.md](../../ARCHITECTURE.zh-CN.md) —— 组件、持久化与安全模型。
- [DEMO_SCRIPT.zh-CN.md](../09-interview/DEMO_SCRIPT.zh-CN.md) —— 3 分钟演示。
- [Lab 00](../../course/labs/00-offline-smoke.zh-CN.md) 与 [Lab 01](../../course/labs/01-baseline.zh-CN.md)。
- [第 7 章](../07-evaluation-and-metrics/README.zh-CN.md) —— 演示中的诚实测量。

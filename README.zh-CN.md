# Code Review Agent

简体中文 | [English](README.md)

[![CI](https://github.com/yinshang369/code-review-agent/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yinshang369/code-review-agent/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/downloads/) [![Node 24](https://img.shields.io/badge/Node-24-3c873a.svg)](https://nodejs.org/)

**一个有边界的、只生成草稿的代码审查工作台，也是一门动手型 Agent 工程课程。** 它读取有界的本地 Git 改动或 GitHub Pull Request，运行显式审查工作流，输出有证据支撑的草稿评论和可审计的 Trace。它绝不执行被审查代码、修改仓库、发布评论或提交 PR Review。

[开始课程](course/README.zh-CN.md) · [三分钟演示](course/09-interview/DEMO_SCRIPT.zh-CN.md) · [架构说明](ARCHITECTURE.zh-CN.md) · [证据登记表](docs/reference/evidence-register.zh-CN.md)

## 它是什么 / 不是什么

| 它是 | 它不是 |
| --- | --- |
| 面向本地 Git 改动和 GitHub PR 的有界、只读审查工作台 | 自主编码 Agent 或多 Agent 系统 |
| 确定性规则和可选在线 LLM 提出候选的显式工作流 | 允许 LLM 绕过校验、直接发布 Finding 的系统 |
| 只生成草稿：Finding、Markdown 草稿、Trace、SQLite 记录和产物 | 自动修复、自动评论、merge 或发布机器人 |
| 可复现的离线基线 + 小规模真实 PR 在线便利样本 | 生产 KPI、benchmark 排行榜或生产级服务 |
| 关于 Agent 工程、证据和诚实评测的教学项目 | “启发式审查器能抓住所有缺陷”的承诺 |

## 证据速览

| 结果 | 测量的是什么 | 不能证明什么 |
| ---: | --- | --- |
| **21 / 21** | 固定合成规则与边界用例；该集合上的字面 precision、recall、F1 为 1.0 | 真实 PR 质量、语义正确性或泛化 |
| **13 / 31** | 20-PR DeepSeek 在线便利样本上的严格有效 precision（语义重复计为无效） | 有代表性的样本、维护者采纳或生产 KPI |
| **0 / 14** | 同一便利样本中，对观察到的人工审查评论的语义 recall | 完整缺陷 recall；审查评论是不完整的弱标签 |

同一 20-PR 样本还报告：语义审查评论 recall **7/33**、token **449,791**、P95 延迟 **273.12 秒**。**人民币成本仍为 TODO**，因为 API 返回的模型没有经核实的版本化价格。这些是单日便利样本结果，不是生产 KPI。详见 [METRICS.zh-CN.md](METRICS.zh-CN.md) 和 [证据登记表](docs/reference/evidence-register.zh-CN.md)。

## 当前实现状态

- **当前是 workflow-first（工作流优先），不是自主循环。** `ReviewGraph` 是串行命名工作流；生产代码没有自主 loop。
- **四个 specialist（专责节点）是过滤节点。** `correctness`、`security`、`maintainability`、`testing` 按 category 和 focus 过滤候选，不是四个独立 LLM Agent。
- **在线 LLM 是可选的单次补充，并受模式控制。** `CODE_REVIEW_REVIEWER_MODE` 默认为 `auto`：只有同时设置 reviewer base URL 和 API key 才构造 `OpenAICompatibleSupplement`。显式 `offline` 永不构造或调用 reviewer；显式 `online` 要求两者齐全，缺失任一配置会在 `ReviewService` 初始化时失败。启用后，它在 `context_collector` 中调用一次，只增加 `LLM001` 候选，不能绕过确定性 Verifier。
- **默认 `auto`：无 reviewer 设置时离线。** 没有 reviewer 设置时运行确定性 analyzer；同时设置 reviewer base URL 和 API key 时启用在线补充；在线调用失败时，确定性路径继续完成审查。
- **第 2 章 lab 是教学参考。** [Lab 02：agent loop](course/labs/02-agent-loop.zh-CN.md) 是学习 loop 形态 Agent 的参考，不是生产审查路径的自主循环。
- **本地原型。** SQLite 和每次审查的产物是本地单进程持久化，不是多租户生产数据库；UI 和服务端都不提供应用修复或发布评论的动作。

## 架构

```mermaid
flowchart LR
  R[本地 Git / GitHub PR] --> P[只读 Provider]
  P --> S[有界快照]
  S --> W[ReviewGraph：串行工作流]
  W --> V[FindingVerifier：最终裁决]
  V --> A[(SQLite + 产物)]
  V --> API[FastAPI / SSE]
  API --> UI[Vue 工作台]
  W -. 可选单次调用 .-> O[在线 LLM 补充]
  O -. 仅 LLM001 候选 .-> W
```

在线补充是可选的，并受模式控制；Verifier 校验路径、行范围、精确 excerpt、`LLM001` 的变更行来源、规则支持以及重复候选。架构、数据契约和安全模型见 [ARCHITECTURE.zh-CN.md](ARCHITECTURE.zh-CN.md)。教学路径从 [课程入口](course/README.zh-CN.md) 开始。

## 开始课程

- [课程入口](course/README.zh-CN.md) —— 学习路线、章节和实验。
- [案例研究](course/09-interview/CASE_STUDY.zh-CN.md) —— 问题、约束、架构、取舍、证据、结果和反思。
- [三分钟演示](course/09-interview/DEMO_SCRIPT.zh-CN.md) —— 可运行的演示脚本。
- [面试讲解](course/09-interview/INTERVIEW.zh-CN.md) 和 [简历描述](course/09-interview/RESUME.zh-CN.md) —— 如何在不夸大的前提下讲清这项工作。
- [Lab 02：agent loop](course/labs/02-agent-loop.zh-CN.md) —— loop 形态 Agent 的教学参考。

## 快速开始

需要 Python 3.12+、Git、Node.js 24 和 npm。

```powershell
python -m pip install -e .[dev]
npm --prefix frontend ci
Copy-Item .env.example .env
```

在 `.env` 中把 `CODE_REVIEW_ALLOWED_ROOTS` 设为准备检查的仓库的父目录。`CODE_REVIEW_RUNTIME_ROOT` 控制 CLI 和 API 共用的 SQLite/产物目录。默认 `CODE_REVIEW_REVIEWER_MODE=auto` 只在 reviewer base URL 和 API key 都设置时启用在线补充；设为 `offline` 可禁用，设为 `online` 则要求两者齐全并在缺失时 fail fast。读取 GitHub PR 还需要最小权限的 `GITHUB_TOKEN`。不要把密钥提交到仓库。然后启动本地服务：

```powershell
.\scripts\Start-CodeReviewAgent.ps1
```

打开 `http://127.0.0.1:5173`；FastAPI Schema 位于 `http://127.0.0.1:8000/docs`。停止使用 `.\scripts\Stop-CodeReviewAgent.ps1`。启动脚本会校验 PID 身份、拒绝外部占用的端口、用新的 instance ID 验证后端和 Vite 代理健康状态并记录进程元数据；停止脚本只终止身份匹配的进程树。详见 [Lab 00](course/labs/00-offline-smoke.zh-CN.md) 和 [ARCHITECTURE.zh-CN.md](ARCHITECTURE.zh-CN.md)。

## 仓库地图

| 路径 | 内容 |
| --- | --- |
| `course/` | 学习路线、章节、实验、面试和作品集材料 |
| `src/code_review_agent/` | Python 服务：Provider、analyzer、工作流、Verifier、持久化、API、评测 |
| `frontend/` | Vue 3 / TypeScript 审查工作台 |
| `tests/` | Python 回归、安全、边界和工作流测试 |
| `eval_results/` | 合成基线、单 PR 试点和 20-PR 在线样本；见 [数据索引](eval_results/README.zh-CN.md) |
| `docs/reference/` | 当前证据登记表和参考页 |
| `docs/archive/` | 历史报告和计划，明确不是当前证据 |
| `scripts/` | PowerShell 启停脚本 |
| `ARCHITECTURE.zh-CN.md`、`METRICS.zh-CN.md` | 系统设计与指标定义 |
| `LICENSE` | MIT 许可证 |

## 运行方式

### CLI

本地 changeset（默认包含未提交改动）：

```powershell
$env:CODE_REVIEW_ALLOWED_ROOTS = '<allowed-root>'
python -m code_review_agent review local <repo> --mode changeset
```

比较两个本地提交：

```powershell
python -m code_review_agent review local <repo> --base main --head HEAD --no-uncommitted --mode combined
```

只读审查 GitHub PR：

```powershell
$env:GITHUB_TOKEN = '<least-privilege-token>'
python -m code_review_agent review github https://github.com/owner/repository/pull/42 --mode changeset
```

`maintenance` 和 `combined` 只支持本地仓库；GitHub v0.1 只接受 `changeset`，并且只发起经过认证的 `GET` 请求。

### HTTP 与 SSE

`POST /reviews` 和 `POST /reviews/stream` 接受同一份 JSON 请求。`source` 是带判别字段的对象，额外字段会被拒绝。本地工作区审查使用 `uncommitted=true` 且不带 refs；历史比较使用 `uncommitted=false` 并同时提供 base/head refs。GitHub 请求省略本地 Git 选项，且要求 `mode="changeset"`。

```json
{
  "source": {"kind": "local", "path": "<repo>"},
  "mode": "changeset",
  "focus_categories": ["correctness", "security", "maintainability", "testing"],
  "base_ref": null,
  "head_ref": null,
  "uncommitted": true
}
```

`/reviews/stream` 发送零个或多个 `progress` 事件，最后恰好发送一个终结 `result` 事件。完成的结果包含 Finding、被拒候选、草稿评论、运行指标、Trace、审查文件数、diff 行数、风险数据、维护性债务和有界 diff 预览。失败的审查返回 `status: "failed"`、错误信息和空的 findings 列表。

其他接口：`GET /health`、`GET /reviews/{review_id}`、`GET /reviews/{review_id}/draft-comments`、`GET /reviews/{review_id}/trace`、`POST /repositories/local/validate`、`POST /evaluations`。完整请求契约、错误行为和安全模型见 [ARCHITECTURE.zh-CN.md](ARCHITECTURE.zh-CN.md)。

## 产物与安全边界

被审查源码只被当作数据，绝不执行。Local Git 边界在 Provider 创建时解析一个绝对 Git 可执行文件，清理继承的 `GIT_*` 环境变量，禁用 system/global config，强制 `core.fsmonitor=false`、空的可信 hooks 目录和空外部 diff，断开 stdin，限制合并输出，强制超时，终止进程树，并使用临时 index 副本，因此不会刷新仓库真实 index。采集前还会刷新该隔离副本，避免 Git 的 stat cache 掩盖时间戳粒度内的同尺寸改写。

每次审查写入 `runtime/artifacts/{id}/`，包含 `scope.json`、`diff.patch`、`findings.jsonl`、`verifier.json`、`draft_review.md`、`metrics.json`、`trace.jsonl` 和 `result.json`；SQLite 元数据位于 `runtime/reviews.sqlite`。运行时数据可能包含仓库片段，已被 Git 忽略。

采集是有界的：80 个候选路径、6,000 行 Diff、累计 1,000,000 字节 Diff、每个相关 blob/file 1,000,000 字节、120,000 个预览字符。候选预算耗尽后不会读取后续 blob。二进制、生成物、vendor、分发包、压缩、minified 和 sourcemap 文件会被跳过。GitHub 只读取元数据、树和 patch，不 clone、不写入、不评论、不应用修改、不 merge、不发布。

为了证明 v0.1 的边界，本地源必须使用仓库内部的物理 `.git` 目录。Gitfile（包括 linked worktree 和 submodule）、Git metadata symlink/reparse point、`commondir`、`config.worktree`、object alternates、config include、可执行 filter、partial-clone/promisor 或外部 helper 设置，以及重定向 worktree/attributes/excludes 的配置都会被拒绝。每次 Git 调用都设置 `GIT_NO_LAZY_FETCH=1`。这些是有意保留的兼容性限制，不是隐含支持。

统一的 `SecretSanitizer` 保留 schema key、路径、标识符和普通证据，同时对 SQLite、API 返回值和产物中的 Authorization 值、上下文 secret 赋值、已知 Provider 前缀和配置的 GitHub/OpenAI secret 做脱敏。规则主要是 AST/regex/heuristic 检测，存在语言和上下文限制；Finding 应视为供人工复核的草稿。

## 评测与验证

```powershell
python -m code_review_agent evaluation --output runtime/lab-evaluation.json
python -m pytest
python -m compileall -q src tests
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit --audit-level=high
```

仓库保留的离线基线由 CLI 生成，保存在 `eval_results/offline_baseline.json`，是 21 个合成、非执行用例。普通审查没有独立标签，因此 precision、recall、F1、severity、定位和 test-gap quality 返回 `null`。Evaluation 页面显式调用 `POST /evaluations`。

当前测试数、验证结果和证据归口 [证据登记表](docs/reference/evidence-register.zh-CN.md)，不要在多处手写。带日期的验证记录见 [VERIFICATION.zh-CN.md](VERIFICATION.zh-CN.md)。评测数据集及其限制见 [eval_results/README.zh-CN.md](eval_results/README.zh-CN.md)；指标公式和边界见 [METRICS.zh-CN.md](METRICS.zh-CN.md)。

## License

[MIT](LICENSE) © 2026 Keyu Wang。

# Code Review Agent 实施方案

简体中文 | [English](implementation.md)

## 全局约束

- 在 E:\\秋招\\code-review-agent 新建独立项目，使用 Python 3.12、FastAPI、LangGraph、SQLite、Vue 3 和 TypeScript。
- 支持本地 Git 与只读 GitHub PR 输入；不执行被审查仓库代码或任意 shell 命令，也不发布 GitHub 评论。
- 每个公开 Finding 都必须带真实文件路径、有效行范围、精确证据、影响和建议；Verifier 拒绝无证据和重复 Finding。
- 生产行为必须采用 TDD。无 API key 时离线模式可运行，真实在线指标在测量前保持 TODO。
- 本地仓库必须位于配置的允许根目录下。GitHub token 只在服务端使用，不能进入请求、日志、trace 或 UI。
- 限制：80 个变更文件、6000 行 Diff、每文件 1 MB；跳过二进制、生成物和 vendor 目录。

## 任务 1：项目基础和安全源 Provider

创建 Python 和前端脚手架、领域模型、配置、统一仓库快照类型、路径受限的 LocalGitProvider、只读 GitHubProvider、Diff 解析、文件限制和 Provider 测试。Local Provider 只允许调用显式的只读 Git 参数数组。GitHub Provider 接受 GitHub PR URL，返回元数据/文件/Diff，不暴露 token。

## 任务 2：确定性 analyzer、Verifier、持久化和指标

实现 Python AST、TypeScript/JavaScript 和通用维护性/test-gap detector；实现 evidence validation、行校验、变更行标记、重复抑制和 severity 校准。增加 reviews、findings、evidence、draft_comments、events 和 evaluations SQLite 表。实现 precision/recall/F1、高严重性 recall、行定位、severity accuracy/macro-F1、duplicate rate、Verifier rejection、actionable rate、test-gap recall、延迟/token/CNY 成本指标及单元测试。

## 任务 3：LangGraph workflow、service、API、CLI 和评测

将 Scope Planner -> Context Collector -> Specialist Reviewers -> Verifier -> Reporter 实现为显式 LangGraph workflow，支持确定性的离线行为和可选的结构化 OpenAI-compatible review。增加产物、trace、SSE、同步接口、本地校验、draft-comment/trace 接口、local/GitHub CLI 选项，以及至少 20 个有标签的离线评测用例和集成/API/安全测试。

## 任务 4：Vue review workbench

实现响应式 Vue 3 + TypeScript + Vite UI，包含 local/GitHub source toggle、实时 SSE 进度、风险摘要、Diff preview、Finding severity/category/confidence 过滤、evidence/impact/recommendation/fix preview、Verifier rejection、maintenance debt、trace、evaluation metrics 和只复制 Markdown 草稿。增加 TypeScript 检查和生产构建。

## 任务 5：运维脚本、基线和文档

增加 .env.example、安全的 PowerShell 启停脚本、README/API 示例、METRICS.md、ARCHITECTURE.md、INTERVIEW.md、RESUME.md、DEMO_SCRIPT.md；运行完整离线评测，只记录真实基线，并明确合成数据和在线 TODO 边界。

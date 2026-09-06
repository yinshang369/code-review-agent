# Code Review Agent implementation

English | [简体中文](implementation.zh-CN.md)

## Global Constraints

- New standalone project at `E:\秋招\code-review-agent` on Python 3.12, FastAPI, LangGraph, SQLite, Vue 3 and TypeScript.
- Support local Git and read-only GitHub PR inputs. Never execute reviewed repository code or arbitrary shell commands and never publish GitHub comments.
- Every public finding must carry a real file path, valid line range, exact evidence, impact and recommendation; verifier rejects unsupported and duplicate findings.
- TDD is mandatory for production behavior. Offline mode must work without API keys and real online metrics must remain TODO until measured.
- Local repositories must resolve under configured allowed roots. GitHub tokens stay server-side and out of requests, logs, trace and UI.
- Limits: 80 changed files, 6000 diff lines and 1 MB per file; skip binaries, generated files and vendor directories.

## Task 1: Project foundation and secure source providers

Create Python and frontend scaffolding, domain models, configuration, unified repository snapshot types, a path-contained `LocalGitProvider`, a read-only `GitHubProvider`, diff parsing, file limits and provider tests. Local provider may invoke only explicit read-only Git argument arrays. GitHub provider accepts GitHub PR URLs and returns metadata/files/diff without exposing the token.

## Task 2: Deterministic analyzers, verifier, persistence and metrics

Implement Python AST, TypeScript/JavaScript and general maintenance/test-gap detectors; implement evidence validation, line validation, changed-line marking, duplicate suppression and severity calibration. Add SQLite tables for reviews, findings, evidence, draft comments, events and evaluations. Implement precision/recall/F1, high-severity recall, line localization, severity accuracy/macro-F1, duplicate rate, verifier rejection, actionable rate, test-gap recall, latency/token/CNY cost metrics with unit tests.

## Task 3: LangGraph workflow, service, API, CLI and evaluation

Implement `Scope Planner -> Context Collector -> Specialist Reviewers -> Verifier -> Reporter` as an explicit LangGraph workflow with offline deterministic behavior and optional structured OpenAI-compatible review. Add artifacts, trace, SSE, synchronous endpoints, local validation, draft-comment/trace endpoints, CLI local/GitHub options, at least 20 labeled offline evaluation cases and integration/API/security tests.

## Task 4: Vue review workbench

Implement a responsive Vue 3 + TypeScript + Vite UI with local/GitHub source toggle, review modes, SSE progress, risk summary, diff preview, finding severity/category/confidence filters, evidence/impact/recommendation/fix preview, verifier rejections, maintenance debt, trace, evaluation metrics and copy-only Markdown draft review. Add TypeScript checks and production build.

## Task 5: Operational scripts, baseline and documentation

Add `.env.example`, safe start/stop PowerShell scripts, README/API examples, `METRICS.md`, `ARCHITECTURE.md`, `INTERVIEW.md`, `RESUME.md`, `DEMO_SCRIPT.md`; run the full offline evaluation and record only the actual baseline with explicit synthetic-data and online TODO statements.

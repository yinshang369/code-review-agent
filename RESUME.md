# Resume-ready project description

English | [简体中文](RESUME.zh-CN.md)

**Code Review Agent — Python, FastAPI, LangGraph, Vue, TypeScript, SQLite**

## AI application development version

- Built a copy-only code-review workbench that collects bounded local-Git changes or read-only GitHub pull-request snapshots, produces evidence-backed draft comments, and persists traces/artifacts for audit.
- Designed an explicit LangGraph review flow with deterministic analyzers, optional OpenAI-compatible candidate supplementation, and a verifier that remains the final authority for evidence and deduplication.
- Delivered FastAPI/SSE APIs and a Vue 3 workbench for source selection, live Agent progress, evidence filtering, Verifier audit, copy-only PR drafts and independently triggered evaluation.

## Code intelligence / platform version

- Hardened local Git ingestion against repository-controlled `core.fsmonitor`, hooks, external diff and escaped metadata using a resolved executable, isolated configuration, temporary index, bounded subprocess I/O/timeouts, process-tree termination and an allowlisted command surface.
- Implemented preflight-first per-path collection with 80-file, 6,000-line and 1-MB budgets, including base-side checks for deleted blobs and early stop before reading the 81st file.
- Built a 21-case synthetic offline evaluation with strict one-to-one severity/location matching: 100% case/boundary pass, 1.00 literal precision/recall/F1 and 0 duplicate rate on the fixed suite.

Scope note for either version: do not describe the synthetic baseline as live-PR performance. A 20-PR DeepSeek convenience sample measured strict useful Precision 41.94%, semantic comment Recall 21.21%, and 449,791 tokens, but it is not a representative production KPI. Maintainer acceptance, independent corpus labels, and actual CNY cost remain TODO.

Verification note (not a production KPI): the current Windows checkout passed 132 Python tests (1 POSIX-only skip), 9 frontend tests, the Vue production build, and an npm high-severity audit reporting zero vulnerabilities.

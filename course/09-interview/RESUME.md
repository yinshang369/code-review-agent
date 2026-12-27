# Resume-ready project description

English | [简体中文](RESUME.zh-CN.md)

> Part of the interview and portfolio track: [case study](CASE_STUDY.md) · [interview guide](INTERVIEW.md) · [demo](DEMO_SCRIPT.md).

**Code Review Agent — Python, FastAPI, LangGraph, Vue, TypeScript, SQLite**

## AI application development version

- Built a copy-only code-review workbench that collects bounded local-Git changes or read-only GitHub pull-request snapshots, produces evidence-backed draft comments, and persists traces/artifacts for audit.
- Designed an explicit serial LangGraph review workflow with deterministic analyzers, an optional single-shot, mode-gated OpenAI-compatible candidate supplement, and a verifier that remains the final authority for evidence and deduplication. The four specialist nodes filter candidates; they are not independent agents.
- Delivered FastAPI/SSE APIs and a Vue 3 workbench for source selection, node-level progress, evidence filtering, Verifier audit, copy-only PR drafts, and independently triggered evaluation.

## Code intelligence / platform version

- Hardened local Git ingestion against repository-controlled `core.fsmonitor`, hooks, external diff, and escaped metadata using a resolved executable, isolated configuration, temporary index, bounded subprocess I/O/timeouts, process-tree termination, and an allowlisted command surface.
- Implemented preflight-first per-path collection with 80-file, 6,000-line and 1-MB budgets, including base-side checks for deleted blobs and early stop before reading the 81st file.
- Built a 21-case synthetic offline evaluation with strict one-to-one severity/location matching: 100% case/boundary pass, 1.00 literal precision/recall/F1, and 0 duplicate rate on the fixed suite.

## Scope note

Do not describe the synthetic baseline as live-PR performance. A 20-PR DeepSeek convenience sample measured strict useful Precision 13/31 (41.94%), semantic review-comment Recall 7/33 (21.21%), and semantic human-comment Recall 0/14 (0%). It recorded 449,791 tokens and P95 latency 273.12 s; CNY cost remains **TODO**. It is a single-date convenience sample with weak labels and one evaluator, not a representative production KPI. Maintainer acceptance, independent corpus labels, and actual CNY cost remain TODO.

## Verification note

Current test counts and verification status are maintained in the [evidence register](../../docs/reference/evidence-register.md). Do not hard-code a test count in a résumé bullet; cite the register or a dated verification record instead.

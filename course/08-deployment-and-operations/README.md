# Chapter 8 — Deployment, Operations, and Productization

English | [简体中文](README.zh-CN.md)

**Time:** 3–4 hours · **Recommended on all routes; required for the portfolio track** · **Output:** a local demo, an artifact walkthrough, and a production-gap checklist.

## Learning objectives

By the end of this chapter you can:

- run the local workbench and complete an offline review through the CLI or UI;
- explain the API, SSE, persistence, and artifact layout;
- identify configuration, health, and process-lifecycle concerns;
- list the gaps between this local workbench and a production service;
- deliver a short, honest demo.

## Why it matters

A portfolio project needs to be runnable, not just readable. Interviewers may ask you to show the UI, explain a trace, or describe what happens when the process dies. Deployment questions also expose whether you understand the difference between a local prototype and a service.

This project is deliberately a **local single-process workbench**, not a production platform. It uses FastAPI for the API, SSE for progress, Vue/Vite for the UI, SQLite for local records, and files for per-review artifacts. It has no authentication, no tenant isolation, no queue, and no production deployment. Saying that clearly is part of the answer.

## Core concepts

- **API contract:** `POST /reviews` and `POST /reviews/stream` share a validated request shape. Extra fields are rejected. The source is a discriminated local/GitHub object; local working-tree and historical modes are exclusive.
- **SSE:** zero or more `progress` events followed by exactly one terminal `result`. A failed review still returns a terminal failed result.
- **Persistence:** SQLite stores review metadata, findings, evidence, comments, events, and evaluations. Each review also writes `scope.json`, `diff.patch`, `findings.jsonl`, `verifier.json`, `draft_review.md`, `metrics.json`, `trace.jsonl`, and `result.json` under `runtime/artifacts/{id}/`.
- **Configuration:** allowed roots, runtime root, GitHub token, reviewer settings, and instance identity come from environment settings. `CODE_REVIEW_REVIEWER_MODE=auto` (default) uses the online supplement only with both credentials; `offline` never constructs it; `online` fails fast without credentials. Leave reviewer settings blank for offline operation.
- **Process lifecycle:** the PowerShell start script checks ports, dependencies, health, and instance identity before recording PIDs; the stop script terminates only identity-checked processes. The scripts are Windows-first; the CLI works cross-platform.
- **Production gaps:** authentication, tenant isolation, queue/worker lifecycle, rate limiting, retention/encryption, observability, cancellation, shared storage, and a verified cost table are not implemented.

## Code tour

Read [`src/code_review_agent/api.py`](../../src/code_review_agent/api.py). It defines the Pydantic request models with `extra="forbid"`, the local/GitHub validation rules, the review endpoints, and the SSE generator. The stream stops after the terminal result.

Read [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py) for `create_review`, `stream_review`, and artifact writing. `stream_review` runs the review in a daemon worker thread and puts events on a queue. There is no cancellation protocol in v0.1.

Read [`src/code_review_agent/store.py`](../../src/code_review_agent/store.py) for the SQLite schema and the single-connection lock. It is local persistence, not a multi-tenant database. Read [`src/code_review_agent/settings.py`](../../src/code_review_agent/settings.py) for environment configuration.

Then inspect the UI boundary: [`frontend/src/api-client.ts`](../../frontend/src/api-client.ts), [`frontend/src/App.vue`](../../frontend/src/App.vue), and [`frontend/src/review-utils.ts`](../../frontend/src/review-utils.ts). The workbench exposes summary, diff preview, findings, rejected candidates, maintenance debt, draft comments, trace, and evaluation. It has no apply, post, merge, or publish action.

## Runnable experiment

First run the offline smoke and baseline from the repository root:

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
python course/labs/01_baseline/run.py
```

Then start the local stack on Windows/PowerShell:

```powershell
.\scripts\Start-CodeReviewAgent.ps1
```

Open `http://127.0.0.1:5173`, run a review against a prepared local repository under your configured allowed root, and inspect the tabs. Stop the stack:

```powershell
.\scripts\Stop-CodeReviewAgent.ps1
```

On POSIX, use the CLI and the API directly; the checked-in lifecycle scripts are PowerShell. The core CLI is cross-platform.

Finally run the project checks:

```bash
python -m pytest
npm --prefix frontend test
npm --prefix frontend run build
```

Follow [Lab 00](../../course/labs/00-offline-smoke.md) and [Lab 01](../../course/labs/01-baseline.md) for the offline commands. Do not commit `.env` or real tokens.

## Common pitfalls

- **Calling the local workbench production-ready.** It has no authentication, multi-tenancy, queue, or production observability.
- **Assuming multiple Uvicorn workers fix SQLite.** Each process would have its own connection and coordination model; that is a redesign, not a flag.
- **Forgetting the runtime root.** CLI and API should share the configured runtime root; artifacts and SQLite live there.
- **Treating the start script as cross-platform.** It is PowerShell/Windows-first; document the limitation.
- **Leaking secrets in logs or artifacts.** The sanitizer is a mitigation, not permission to put secrets in reviewed code.
- **Skipping the stop path.** A demo that leaves processes or PID files behind is not a complete demo.
- **Confusing SSE with WebSocket.** This product is one-way progress plus a terminal result; there is no mid-run client control.

## Exercises

1. Run one review through the UI and one through the CLI. Compare the artifact directories and result fields.
2. Write a production readiness checklist: identity, authorization, tenants, queue, storage, rate limits, retention, observability, cancellation, cost, backups.
3. Design a 100-concurrent-review architecture. What would you replace first: SQLite, the worker model, or the SSE transport? Why?
4. Simulate a failure path and inspect the trace and failed result. What would a client show?
5. Write a three-minute demo script that states the project boundary, shows one finding and one rejected candidate, and ends with the honest metric caveat.

## Acceptance checklist

- [ ] I can start and stop the local stack, or run the equivalent CLI/API path.
- [ ] I can complete an offline review and find the artifacts.
- [ ] I can explain the API contract, SSE lifecycle, and SQLite limits.
- [ ] I can list at least five production gaps.
- [ ] I can give a three-minute demo without overclaiming.
- [ ] I know which scripts are Windows-first and which commands are cross-platform.

## Interview questions

- How would you scale this from a local workbench to a service?
- Why SSE, and why is one terminal event important?
- What breaks first at 100 concurrent reviews?
- How would you authenticate and isolate tenants?
- Why is the start script PowerShell/Windows-first?

## Further reading

- [README.md](../../README.md) — quick start, API, scripts, and verification commands.
- [ARCHITECTURE.md](../../ARCHITECTURE.md) — components, persistence, and security model.
- [DEMO_SCRIPT.md](../09-interview/DEMO_SCRIPT.md) — three-minute demo.
- [Lab 00](../../course/labs/00-offline-smoke.md) and [Lab 01](../../course/labs/01-baseline.md).
- [Chapter 7](../07-evaluation-and-metrics/README.md) — honest measurement for the demo.

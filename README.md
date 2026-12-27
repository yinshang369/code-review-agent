# Code Review Agent

English | [简体中文](README.zh-CN.md)

[![CI](https://github.com/yinshang369/code-review-agent/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yinshang369/code-review-agent/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/downloads/) [![Node 24](https://img.shields.io/badge/Node-24-3c873a.svg)](https://nodejs.org/)

**A bounded, copy-only code-review workbench and a hands-on Agent engineering course.** It reads bounded local Git changes or a GitHub pull request, runs an explicit review workflow, and returns evidence-backed draft comments with an auditable trace. It never executes reviewed code, edits repositories, posts comments, or publishes a review.

[Start the course](course/README.md) · [3-minute demo](course/09-interview/DEMO_SCRIPT.md) · [Architecture](ARCHITECTURE.md) · [Evidence register](docs/reference/evidence-register.md)

## What it is / is not

| It is | It is not |
| --- | --- |
| A bounded, read-only review workbench for local Git changes and GitHub PRs | An autonomous coding agent or a multi-agent system |
| An explicit workflow where deterministic rules and an optional online LLM propose candidates | A system that lets an LLM publish findings without verification |
| Copy-only: findings, Markdown drafts, traces, SQLite records, and artifacts | An auto-fix, auto-comment, merge, or publish bot |
| A reproducible offline baseline plus a small real-PR online convenience sample | A production KPI, benchmark leaderboard entry, or production-ready service |
| A teaching project about Agent engineering, evidence, and honest measurement | A promise that a heuristic reviewer catches every defect |

## Evidence at a glance

| Result | What it measures | What it does not prove |
| ---: | --- | --- |
| **21 / 21** | Fixed synthetic rule and boundary cases; literal precision, recall, and F1 are 1.0 on that set | Real-PR quality, semantic correctness, or generalization |
| **13 / 31** | Strict useful precision on a 20-PR DeepSeek online convenience sample (semantic duplicates count against usefulness) | A representative sample, maintainer acceptance, or production KPI |
| **0 / 14** | Semantic recall against observed human review comments in that same convenience sample | Full-defect recall; review comments are incomplete weak labels |

The same 20-PR sample reports **7/33** semantic review-comment recall, **449,791** tokens, and **P95 273.12 s**. **CNY cost remains TODO** because no verified, versioned price was available for the API-returned model. These are single-date convenience-sample results, not a production KPI. See [METRICS.md](METRICS.md) and the [evidence register](docs/reference/evidence-register.md).

## Current implementation status

- **Workflow-first, not autonomous.** `ReviewGraph` is a serial named workflow. Production code has no autonomous loop.
- **The four specialist nodes are filters.** `correctness`, `security`, `maintainability`, and `testing` filter candidates by category and focus; they are not four independent LLM agents.
- **The online LLM is optional, single-shot, and mode-gated.** `CODE_REVIEW_REVIEWER_MODE` defaults to `auto`: `OpenAICompatibleSupplement` is constructed only when both the reviewer base URL and API key are set. Explicit `offline` never constructs or calls a reviewer; explicit `online` requires both and fails at `ReviewService` initialization when either is missing. When enabled, it is called once in `context_collector`, adds `LLM001` candidates, and cannot bypass the deterministic verifier.
- **Default `auto` runs offline unless reviewer settings are present.** Deterministic analyzers run when reviewer settings are absent; when both reviewer base URL and API key are set, the online supplement is enabled. If an online call fails, the deterministic path continues.
- **Lab 02 is a teaching reference.** [Lab 02: agent loop](course/labs/02-agent-loop.md) is a learning reference for loop-shaped agents; the production review path is not an autonomous agent loop.
- **Local prototype.** SQLite and per-review artifacts are local single-process persistence, not a multi-tenant production database. No UI or server action applies fixes or publishes comments.

## Architecture

```mermaid
flowchart LR
  R[Local Git / GitHub PR] --> P[Read-only providers]
  P --> S[Bounded snapshot]
  S --> W[ReviewGraph: serial workflow]
  W --> V[FindingVerifier: final authority]
  V --> A[(SQLite + artifacts)]
  V --> API[FastAPI / SSE]
  API --> UI[Vue workbench]
  W -. optional single call .-> O[Online LLM supplement]
  O -. LLM001 candidates only .-> W
```

The online supplement is optional and mode-gated; the verifier checks path, line range, exact excerpt, changed-line provenance for `LLM001`, rule support, and duplicate candidates. The architecture, data contracts, and security model are documented in [ARCHITECTURE.md](ARCHITECTURE.md). For the teaching walkthrough, start at the [course map](course/README.md).

## Start the course

- [Course map](course/README.md) — learning paths, chapters, and labs.
- [Case study](course/09-interview/CASE_STUDY.md) — problem, constraints, architecture, trade-offs, evidence, results, and reflection.
- [3-minute demo](course/09-interview/DEMO_SCRIPT.md) — a runnable walkthrough.
- [Interview guide](course/09-interview/INTERVIEW.md) and [résumé bullets](course/09-interview/RESUME.md) — how to discuss the work without overclaiming.
- [Lab 02: agent loop](course/labs/02-agent-loop.md) — the teaching reference for a loop-shaped agent.

## Quick start

Requires Python 3.12+, Git, Node.js 24, and npm.

```powershell
python -m pip install -e .[dev]
npm --prefix frontend ci
Copy-Item .env.example .env
```

Set `CODE_REVIEW_ALLOWED_ROOTS` in `.env` to the parent directory of repositories you intend to inspect. `CODE_REVIEW_RUNTIME_ROOT` controls the shared SQLite/artifact directory for the CLI and API. The default `CODE_REVIEW_REVIEWER_MODE=auto` enables the online supplement only when both reviewer base URL and API key are set; set `offline` to disable it, or `online` to require both and fail fast when either is missing. GitHub PR reading additionally needs a least-privilege `GITHUB_TOKEN`. Never commit secrets. Then start the local servers:

```powershell
.\scripts\Start-CodeReviewAgent.ps1
```

Open `http://127.0.0.1:5173`. The FastAPI schema is at `http://127.0.0.1:8000/docs`. Stop with `.\scripts\Stop-CodeReviewAgent.ps1`. The start script checks PID identity, rejects externally occupied ports, verifies backend and Vite-proxied health with a fresh instance ID, and records process metadata; the stop script terminates only identity-matched process trees. See [Lab 00](course/labs/00-offline-smoke.md) and [ARCHITECTURE.md](ARCHITECTURE.md) for details.

## Repository map

| Path | What it contains |
| --- | --- |
| `course/` | Learning path, chapters, labs, interview and portfolio material |
| `src/code_review_agent/` | Python service: providers, analyzers, workflow, verifier, persistence, API, evaluation |
| `frontend/` | Vue 3 / TypeScript review workbench |
| `tests/` | Python regression, security, boundary, and workflow tests |
| `eval_results/` | Synthetic baseline, one-PR pilot, and 20-PR online sample; see the [data index](eval_results/README.md) |
| `docs/reference/` | Current evidence register and reference pages |
| `docs/archive/` | Historical reports and plans, explicitly not current evidence |
| `scripts/` | PowerShell start/stop helpers |
| `ARCHITECTURE.md`, `METRICS.md` | System design and measurement definitions |
| `LICENSE` | MIT license |

## Run it

### CLI

Local changeset, including uncommitted work by default:

```powershell
$env:CODE_REVIEW_ALLOWED_ROOTS = '<allowed-root>'
python -m code_review_agent review local <repo> --mode changeset
```

Historical comparison between two commits:

```powershell
python -m code_review_agent review local <repo> --base main --head HEAD --no-uncommitted --mode combined
```

Read-only GitHub PR review:

```powershell
$env:GITHUB_TOKEN = '<least-privilege-token>'
python -m code_review_agent review github https://github.com/owner/repository/pull/42 --mode changeset
```

`maintenance` and `combined` are local-only. GitHub v0.1 accepts `changeset` only and makes authenticated `GET` requests only.

### HTTP and SSE

`POST /reviews` and `POST /reviews/stream` accept the same JSON request. `source` is a discriminated object and extra fields are rejected. Local working-tree reviews use `uncommitted=true` with no refs; historical reviews use `uncommitted=false` with both refs. GitHub requests omit local Git options and require `mode="changeset"`.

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

`/reviews/stream` sends zero or more `progress` events and then exactly one terminal `result` event. A completed result includes findings, rejected candidates, draft comments, operational metrics, trace, reviewed-file and diff counts, risk data, maintenance debt, and a bounded diff preview. Failed reviews return `status: "failed"`, an error, and an empty findings list.

Other endpoints: `GET /health`, `GET /reviews/{review_id}`, `GET /reviews/{review_id}/draft-comments`, `GET /reviews/{review_id}/trace`, `POST /repositories/local/validate`, and `POST /evaluations`. The full request contract, error behavior, and security model are in [ARCHITECTURE.md](ARCHITECTURE.md).

## Artifacts and safety boundaries

Reviewed source is data and is never executed. The local Git boundary resolves one absolute Git executable at provider construction, strips inherited `GIT_*` variables, disables system/global config, forces `core.fsmonitor=false`, an empty trusted hooks directory and no external diff, disconnects stdin, caps combined output, enforces timeouts, terminates the process tree, and uses a temporary index copy so the repository index is not refreshed. It refreshes that isolated copy before collection so Git's stat cache does not hide a same-size edit made within timestamp granularity.

Each review writes `runtime/artifacts/{id}/` with `scope.json`, `diff.patch`, `findings.jsonl`, `verifier.json`, `draft_review.md`, `metrics.json`, `trace.jsonl`, and `result.json`; SQLite metadata is in `runtime/reviews.sqlite`. Runtime data may contain repository snippets and is ignored by Git.

Collection is bounded: 80 candidate paths, 6,000 diff lines, 1,000,000 cumulative diff bytes, 1,000,000 bytes per relevant blob/file, and 120,000 preview characters. Later blobs are not read after the candidate budget is consumed. Binary, generated, vendor, distribution, compressed, minified, and sourcemap files are skipped. GitHub reads metadata, trees, and patches but does not clone, write, comment, apply, merge, or publish.

For a provable v0.1 boundary, local sources must use a physical `.git` directory inside the repository. Gitfiles (including linked worktrees and submodules), Git metadata symlinks/reparse points, `commondir`, `config.worktree`, object alternates, config includes, executable filters, partial-clone/promisor or external-helper settings, and redirects of worktree/attributes/excludes are rejected. `GIT_NO_LAZY_FETCH=1` is set for every Git invocation. These are deliberate compatibility limits, not implicit support.

A single configured `SecretSanitizer` preserves schema keys, paths, identifiers, and ordinary evidence while redacting Authorization values, contextual secret assignments, known provider prefixes, and configured GitHub/OpenAI secrets in SQLite, API results, and artifacts. Rules are AST/regex/heuristic oriented and have language and context limits; treat findings as drafts for human review.

## Evaluate and verify

```powershell
python -m code_review_agent evaluation --output runtime/lab-evaluation.json
python -m pytest
python -m compileall -q src tests
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit --audit-level=high
```

The checked-in offline baseline is generated with the CLI and preserved at `eval_results/offline_baseline.json`; it is a 21-case synthetic, non-executing suite. Ordinary reviews return `null` for precision, recall, F1, severity, localization, and test-gap quality because they have no independent labels. The Evaluation tab explicitly calls `POST /evaluations`.

Current test counts, verification results, and evidence belong in the [evidence register](docs/reference/evidence-register.md), not in multiple hand-edited sentences. Dated verification runs are recorded in [VERIFICATION.md](VERIFICATION.md). Evaluation datasets and their limits are indexed in [eval_results/README.md](eval_results/README.md); metric formulas and boundaries are in [METRICS.md](METRICS.md).

## License

[MIT](LICENSE) © 2026 Keyu Wang.

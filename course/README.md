# Code Review Agent: An Agent Engineering Course

English | [简体中文](README.zh-CN.md)

This course uses the Code Review Agent repository as a running case study for general Agent engineering. It is built for interviews and portfolios, but its core is transferable: how to bound an agent's tools and context, keep execution observable, verify model output against evidence, evaluate honestly, and explain trade-offs under pressure. The repository is the lab, not a black box.

Before you start, read this boundary carefully. The current production path is a **fixed serial LangGraph workflow with an optional single online structured supplement**. It is not an autonomous agent loop and not a multi-agent system. The four specialist nodes filter candidates by category and focus; the online supplement is called once in `context_collector`; `FindingVerifier` remains the final authority. Production code contains no LLM tool-calling loop. Chapter 2 adds a separate teaching loop that is intentionally not wired into the production path. Understanding this distinction is part of the curriculum, not a footnote.

## Who this course is for

**Primary readers**

- Engineers with 1–3 years of experience in backend, platform, test development, operations, or data engineering.
- Strong computer-science or software-engineering graduates preparing for AI application and Agent engineering roles.
- Learners who want a project they can run, modify, evaluate, and defend in an interview.

**Secondary readers**

- Engineers who already call LLM APIs but lack production discipline around safety, evaluation, and observability.
- Reviewers and maintainers who want to understand the design choices behind this repository.

**Not for**

- People with no programming experience. "From zero to one" here means zero Agent and LLM engineering experience, not zero programming.
- People looking only for prompt tricks, model training, or paper reading.
- People expecting an automatic code-fixing or pull-request-publishing tool. This project is deliberately copy-only and read-only.

## What you will be able to do

By the end of the course you should be able to:

1. Explain the difference between a workflow, a tool loop, and an autonomous agent, and justify which one a problem needs.
2. Implement a small loop with tool schemas, stop conditions, budgets, and failure handling.
3. Read and modify a real LangGraph workflow, including state, trace, SSE, and failure semantics.
4. Design read-only tools and bounded context for untrusted repository content.
5. Build an evidence-and-verifier path in which an LLM proposes candidates but deterministic checks decide what is accepted.
6. Threat-model a developer tool, run its security regressions, and state what remains unsolved.
7. Evaluate a review agent without confusing fixture scores with production quality.
8. Deliver a three-minute demo, a ten-minute deep dive, and a claims ledger that matches the evidence.

## Prerequisites and self-check

You should be comfortable with Python 3.12 (functions, classes, dataclasses, typing basics, exceptions, virtual environments, `pip`), Git basics (`commit`, `diff`, `branch`, base/head), HTTP and JSON, and reading pytest tests. No prior LangGraph, FastAPI, Vue, or LLM API experience is required. No paid account is required for the core path.

Before starting, check whether you can:

- [ ] Write a typed dataclass and explain how it differs from a plain class.
- [ ] Explain a change using `git diff` and `git show`.
- [ ] Read an HTTP request and a JSON response.
- [ ] Use a Python traceback to locate an error.
- [ ] Write a basic pytest test.
- [ ] Explain precision and recall in your own words.

If two or more items are unfamiliar, strengthen those basics first. The course will not teach Python from scratch, and the labs assume you can run commands from the repository root.

## Three learning routes

Times are estimates that include reading, one lab, and exercises. They depend on your background.

| Route | Sequence | Best for | Estimated time |
|---|---|---|---|
| **From zero to one** | 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 | Some programming experience, new to Agent engineering | 36–45 hours over 6–8 weeks |
| **From offline to online** | 1 → 4 → 5 → 2 → 3 → 7 → 8 → 9 | Backend or LLM API experience; wants the online path and evaluation first | 24–30 hours over 4–5 weeks |
| **From code to interview** | 1 → 3 → 5 → 6 → 7 → 9 | Interview sprint with backend experience; read chapters 2 and 4 as guided reading and use the existing demo for chapter 8 | 12–16 hours over 2–3 weeks |

The third route is a sprint, not the full course. Do not skip chapters 5, 6, and 7: they are the parts interviewers probe most. At minimum, read the chapter 2 loop concepts and the chapter 4 tool boundary, even if you do not run every exercise.

All routes can be completed without an API key. Online experiments are optional extensions, never a graduation requirement.

## Nine chapters at a glance

| # | Chapter | What you produce | Time |
|---|---|---|---|
| 1 | [Agent Engineering from One Offline Review](01-orientation/README.md) | A reproduced offline baseline, an annotated workflow map, and a clear statement of what the project is not | 3–4 hours |
| 2 | [The Agent Loop and Tool Calling](02-agent-loop/README.md) | An offline tool-using loop with a trace, failure cases, and a comparison with the production workflow | 4–6 hours |
| 3 | [State Graphs and Observable Execution](03-state-graph/README.md) | An annotated trace, an SSE contract, and a failure-path analysis | 3–5 hours |
| 4 | [Bounded Tools and Context](04-tools-and-context/README.md) | A scope and budget inspection, a skipped-file explanation, and a context trade-off note | 4–5 hours |
| 5 | [Evidence, Verification, and Trustworthy Output](05-evidence-and-verification/README.md) | Verifier probe results, adversarial candidate cases, and a semantic-error analysis | 4–6 hours |
| 6 | [Security Boundaries and Permissions](06-safety-and-permissions/README.md) | A threat model, a security regression map, and a residual-risk list | 4–6 hours |
| 7 | [Evaluation and Metric Honesty](07-evaluation-and-metrics/README.md) | A metric analysis, an error analysis, and a claims ladder | 4–5 hours |
| 8 | [Deployment, Operations, and Productization](08-deployment-and-operations/README.md) | A local demo, an artifact walkthrough, and a production-gap checklist | 3–4 hours |
| 9 | [Interview Storytelling and Portfolio](09-interview/README.md) | A three-minute demo, a ten-minute deep dive, and a claims ledger | 3–5 hours |

Each chapter uses the same template: learning objectives, why it matters, core concepts, code tour, runnable experiment, common pitfalls, exercises, acceptance checklist, interview questions, and further reading.

## How to run the labs

Requirements: Python 3.12+, Git, and a terminal at the repository root. Node.js 24+ and npm are needed only for the frontend parts of chapter 8.

If you use a virtual environment, activate it first (for example `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on POSIX) so `python` resolves to the environment where dependencies are installed.

```bash
python -m pip install -e .[dev]
python -m pytest
```

Start with the offline smoke check. It needs no API key and no external service:

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
```

The labs are indexed in [course/labs/README.md](labs/README.md). The five guides are:

- [Lab 00: Offline smoke](labs/00-offline-smoke.md)
- [Lab 01: Baseline review and trace](labs/01-baseline.md)
- [Lab 02: Agent loop](labs/02-agent-loop.md)
- [Lab 05: Verifier probe](labs/05-verifier.md)
- [Lab 07: Evaluation analysis](labs/07-evaluation.md)

Use `python`, not `python3`, in all documented commands. On Windows, PowerShell is the native shell for the start/stop scripts and `;` separates allowed roots; on POSIX, use the CLI commands and `:` as the allowed-roots separator. The labs themselves are written to run on both platforms. Lab 01, Lab 02, and Lab 05 use the course-specific runners under `course/labs/`; Lab 00 and Lab 07 use the existing CLI. Online experiments are optional and controlled by `CODE_REVIEW_REVIEWER_MODE` (`auto`, `offline`, or `online`; see below). Do not commit secrets.

## What this project is and is not

- **It is a workflow, not an autonomous agent.** `ReviewGraph` has eight serial nodes and deterministic edges. It has no model-selected tools and no loop.
- **The online path is an optional, mode-gated supplement.** `CODE_REVIEW_REVIEWER_MODE` accepts `auto` (default), `offline`, or `online`. `offline` never constructs or calls a reviewer, even when credentials exist. `auto` constructs it only when both `CODE_REVIEW_REVIEWER_BASE_URL` and `CODE_REVIEW_REVIEWER_API_KEY` are set. `online` requires both and fails fast at service initialization when either is missing. With no reviewer settings, the default is offline. Known provider failures are captured as empty supplemental findings and recorded in the trace; they do not remove the deterministic candidates. The verifier still decides what is accepted.
- **The four specialists are filters.** They select candidates by category and focus. They are not four independent LLM calls and not a multi-agent system.
- **Production has no LLM tool-calling loop.** The chapter 2 lab is a separate teaching implementation. Do not describe it as a shipped feature.
- **Prompt-injection coverage is limited.** The existing `source-prompt` evaluation case runs through the offline path without a configured reviewer. It shows that repository text does not change the offline execution path. It does not prove that an online model is safe from prompt injection.
- **The numbers have scopes.** The offline baseline contains 21 synthetic cases and passes them. The 20-PR online convenience sample reports strict useful precision 13/31, semantic comment recall 7/33, human-comment recall 0/14, and 449,791 tokens. CNY cost remains TODO. These are not production KPIs, and full-defect recall is undefined because review comments are incomplete weak labels.
- **Verification claims belong in one place.** Do not hard-code test counts in this course. See [docs/reference/evidence-register.md](../docs/reference/evidence-register.md) for the current verification record.

## Document map and single source of truth

| Need | Source of truth |
|---|---|
| Install, CLI/API, safety summary, verification commands | [README.md](../README.md) |
| Architecture, components, data contracts, security model | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Metric definitions, synthetic baseline, real-PR pilot, online sample | [METRICS.md](../METRICS.md) and [eval_results/](../eval_results/) |
| Current verification evidence and test counts | [docs/reference/evidence-register.md](../docs/reference/evidence-register.md) |
| Learning objectives, chapter sequence, exercises, acceptance | This course, starting with the nine chapters above |
| Lab commands and expected observations | [course/labs/README.md](labs/README.md) |
| Project-specific interview notes, demo, resume, case study | [course/09-interview/README.md](09-interview/README.md) |
| Full interview questions and answer outlines | [QUESTION_BANK.md](QUESTION_BANK.md) |
| Shared vocabulary | [GLOSSARY.md](GLOSSARY.md) |

Course pages do not copy the metric tables, test counts, or full architecture description. They link to the source of truth and ask you to analyze it. When a fact changes, update the source document, both language versions, and the evidence register together.

## Bilingual maintenance

Every course page has an English and a Simplified Chinese version, linked at the top. Links on an English page point to English pages; links on a Chinese page point to `.zh-CN.md` counterparts where they exist. Both versions are reviewed content, not a machine-translated afterthought. If you change a claim, command, link, or metric, change both versions in the same change.

## Start here

1. Read the project boundary above and open [Lab 00](labs/00-offline-smoke.md).
2. Run the offline smoke check and confirm your environment works.
3. Choose one of the three routes.
4. Read chapter 1 and run [Lab 01](labs/01-baseline.md).
5. Keep a claims ledger from day one: every number you plan to use in an interview needs a file, a date, and a scope.

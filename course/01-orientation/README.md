# Chapter 1 — Agent Engineering from One Offline Review

English | [简体中文](README.zh-CN.md)

**Time:** 3–4 hours · **Required on all routes** · **Output:** a reproduced offline baseline, an annotated workflow map, and a precise statement of what this project is and is not.

## Learning objectives

By the end of this chapter you can:

- distinguish a workflow, a tool loop, and an autonomous agent, and explain which one this repository implements;
- run a deterministic review and the labeled offline evaluation without an API key;
- map the main modules to the stages “input → state → tools → verification → output”;
- explain why the project is copy-only and read-only, and why that is a product decision rather than a missing feature.

## Why it matters

The first interview question about an Agent project is often some version of “Is this actually an agent?” A confident answer requires more than naming LangGraph. You need to know where control flow is fixed, where a model is allowed to influence output, what is deterministic, and what the system refuses to do.

This repository is a useful case precisely because it is **not** an autonomous loop. The production path is a fixed serial LangGraph workflow with an optional single online structured supplement. The four specialist nodes filter candidates by category and focus; the online supplement is called once in `context_collector`; `FindingVerifier` remains the final authority. Production code contains no model-selected tool loop. The chapter 2 lab is a separate teaching implementation. Being able to state this boundary is a strength in an interview, not an apology.

Starting offline also gives you a reference point. Without a fixed baseline, you cannot tell whether a prompt, model, or rule change improved anything, and you cannot verify that the fallback path still works.

## Core concepts

- **Workflow:** stages and control flow are fixed in code. The review graph always runs scope → context → four specialists → verifier → reporter.
- **Agent loop:** a model repeatedly chooses actions, observes tool results, updates state, and decides whether to continue. It needs explicit budgets and stop conditions.
- **Tool:** a typed, permissioned capability. In this repository, providers and analyzers are called directly by code; they are not tools selected by an LLM.
- **Evidence:** a path, line range, and exact excerpt checked against the snapshot. A finding without valid evidence is a draft, not a verified result.
- **Copy-only:** the system writes Markdown drafts for a human. It does not apply changes, post comments, merge, or publish.
- **Baseline:** a fixed, reproducible reference run. The offline baseline is a 21-case synthetic suite; passing it is a regression signal, not production quality.

## Code tour

Start at [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py). `ReviewService.create_review` validates the source contract, asks a provider for a snapshot, hydrates local text where safe, discovers test paths, runs the graph, saves verification results and draft comments, computes operational metrics, writes artifacts, and sanitizes the result.

Then read [`src/code_review_agent/graph.py`](../../src/code_review_agent/graph.py). The graph has eight named nodes connected by fixed edges. `_specialist` selects candidates whose category matches a focus; it does not call a model. `_context_collector` is the only place where an optional online supplement is invoked, and it is invoked once.

[`src/code_review_agent/reviewer.py`](../../src/code_review_agent/reviewer.py) shows the online boundary: one OpenAI-compatible request, JSON parsing, location checks, and `LLM001` candidates. It has no tool definitions and no loop. [`src/code_review_agent/verifier.py`](../../src/code_review_agent/verifier.py) checks evidence, changed lines, allowed rules, and duplicates, then calibrates severity. [`src/code_review_agent/evaluation.py`](../../src/code_review_agent/evaluation.py) runs the synthetic cases and boundary checks.

Each completed review writes artifacts under `runtime/artifacts/{id}/`: scope, diff, findings, verifier result, draft review, metrics, trace, and result. These files are the audit surface; the UI is one reader of them.

## Runnable experiment

Run the offline smoke check from the repository root. It needs no API key:

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
```

Inspect the JSON. Confirm the case count is 21 and the `task_success` field is true. Do not edit `eval_results/offline_baseline.json`; the lab writes to `runtime/lab/`.

Then run [Lab 01](../../course/labs/01-baseline.md), which creates a temporary local Git fixture, runs an offline review, and prints the trace and artifact summary:

```bash
python course/labs/01_baseline/run.py
```

While it runs, look for the eight graph nodes and the verifier event. Open the printed artifact directory and compare `scope.json`, `findings.jsonl`, `verifier.json`, and `trace.jsonl`. The full instructions are in [Lab 01](../../course/labs/01-baseline.md) and [Lab 00](../../course/labs/00-offline-smoke.md).

## Common pitfalls

- **Calling it autonomous.** One optional LLM call does not make a loop, and four filter nodes do not make a multi-agent system.
- **Treating 21/21 as production quality.** The 1.00 literal scores are fixture results on a synthetic set.
- **Confusing the online supplement with tool calling.** The model receives supplied file text and returns JSON findings; it cannot choose tools.
- **Skipping the artifacts.** The UI is convenient, but the files under `runtime/artifacts/` are the audit record.
- **Reading only the README.** The architecture, metrics, and evidence register define the boundaries more precisely.

## Exercises

1. Draw the eight-node workflow from memory and mark which stages are deterministic, which can involve an LLM, and which check evidence.
2. Run the offline baseline and record the date, commit, and host. Explain why the date matters.
3. Write five sentences under the heading “What this project is not.” Include at least one product boundary and one technical boundary.
4. Find the line in `reviewer.py` where the online call happens. Explain what would be needed to turn that call into a tool loop.

## Acceptance checklist

- [ ] I reproduced the offline evaluation and saw 21 cases.
- [ ] I can explain why 1.00 is a synthetic-fixture result, not a production claim.
- [ ] I can name the eight graph nodes and explain that the four specialists are filters.
- [ ] I can explain why the project is read-only and copy-only.
- [ ] I can state that production has no LLM tool-calling loop, and point to the chapter 2 lab as a separate teaching implementation.

## Interview questions

- Is this project an agent? What would make it one?
- Why start with an offline baseline?
- What are the non-goals, and why do they matter?
- Why is the four-specialist pipeline not a multi-agent system?

## Further reading

- [README.md](../../README.md) — quick start, CLI/API, safety summary.
- [ARCHITECTURE.md](../../ARCHITECTURE.md) — components, data contracts, security model.
- [METRICS.md](../../METRICS.md) — metric definitions and the real-PR pilot.
- [docs/reference/evidence-register.md](../../docs/reference/evidence-register.md) — current verification evidence.
- [Lab 00](../../course/labs/00-offline-smoke.md) and [Lab 01](../../course/labs/01-baseline.md).

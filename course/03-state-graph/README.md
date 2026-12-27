# Chapter 3 — State Graphs and Observable Execution

English | [简体中文](README.zh-CN.md)

**Time:** 3–5 hours · **Required on all routes** · **Output:** an annotated trace, an SSE contract, and a failure-path analysis.

## Learning objectives

By the end of this chapter you can:

- read a `StateGraph` definition and explain its state, nodes, edges, and execution order;
- interpret trace events and the SSE progress/result lifecycle;
- explain why the workflow is serial and what that costs;
- identify failure semantics and the boundaries of the local persistence model.

## Why it matters

An agent that cannot explain what it did is hard to trust, debug, or sell. The review workbench makes execution visible through named nodes, trace events, SSE progress, and per-review artifacts. That visibility is also an interview differentiator: many candidates can call a model, fewer can explain how a run is audited when a finding is rejected.

This chapter is about the **production** graph, not the chapter 2 lab. The production graph has eight nodes and fixed edges. It does not branch on model output and does not run in parallel. The four specialist nodes are category/focus filters. Understanding that structure lets you answer questions about observability, failure handling, and what would have to change for a more autonomous design.

## Core concepts

- **State graph:** a graph whose nodes read and update a typed state. `_WorkflowState` carries the snapshot, test paths, focus categories, candidates, specialist findings, verification result, summary, draft comments, trace, and callback.
- **Node and edge:** each node is a function that returns a partial state update. Edges decide the next node. The production edges are fixed and serial.
- **Trace event:** sequence, timestamp, node, status, metadata, sorted state keys (excluding callback and trace), and next node. Events are appended to the trace and sent to the callback.
- **SSE lifecycle:** zero or more `progress` events followed by exactly one terminal `result` event. The client stops at the terminal event.
- **Failure semantics:** a failed review still produces a terminal result with `status: "failed"`, an error message, and an empty findings list.
- **Artifact persistence:** each review writes files under `runtime/artifacts/{id}/`; SQLite stores metadata, findings, evidence, comments, events, and evaluations. This is local single-process storage, not a multi-tenant service.

## Code tour

Start with [`src/code_review_agent/graph.py`](../../src/code_review_agent/graph.py). `ReviewGraph.__init__` creates the `StateGraph`, adds the eight nodes, connects them with fixed edges, and compiles it. `run` builds the initial state, emits a `run` event, invokes the compiled graph, and emits a completion event.

Read `_specialist` carefully. It selects candidates whose category matches the node's focus and the requested `focus_categories`, then appends them to `specialist_findings`. It is deterministic filtering, not an LLM call. `_verifier` runs `FindingVerifier` over those candidates. `_reporter` creates the summary and draft comments from accepted findings.

Next read [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py). `create_review` builds the trace, passes `persist_event` as the callback, and writes artifacts. `stream_review` runs `create_review` in a worker thread and puts progress and result items on a queue. Then read [`src/code_review_agent/api.py`](../../src/code_review_agent/api.py): `/reviews/stream` serializes SSE frames and stops after the terminal result.

The frontend reader is in [`frontend/src/api-client.ts`](../../frontend/src/api-client.ts) and [`frontend/src/App.vue`](../../frontend/src/App.vue). The client consumes SSE progress and displays the trace; it does not control the workflow.

## Runnable experiment

Use [Lab 01](../../course/labs/01-baseline.md) to produce a real trace, then run the workflow tests:

```bash
python course/labs/01_baseline/run.py
python -m pytest tests/test_task3_workflow.py -q
```

In the lab output, identify the run start event, the eight node events, and the final result. Check the `next_node` field and the state keys. In the tests, find the cases for SSE ordering, trace persistence, failure handling, and online supplement metadata. Run one test at a time with `-k` if you want a narrower view.

Then inspect a failed review. A failure path writes a failed `result.json` and a trace; it does not pretend the review completed. Explain why “exactly one terminal event” is different from “always completed.”

## Common pitfalls

- **Calling the four specialists a multi-agent system.** They are filters. The online supplement is called once, before them.
- **Assuming the graph is parallel.** It is serial; the throughput trade-off is deliberate.
- **Thinking LangGraph means autonomy.** A state graph can be a fixed workflow.
- **Ignoring the terminal contract.** Multiple result events, or treating HTTP close as success, break clients.
- **Assuming cancellation.** The v0.1 streaming path has no cancellation protocol; a client disconnect is not a reliable cancel.
- **Forgetting sanitization.** Trace and artifacts pass through the sanitizer; ordinary fields are preserved, secrets are redacted.

## Exercises

1. Draw the state and the eight nodes. Mark which state keys each node reads and writes.
2. Explain why `_specialist` can be implemented as a filter and what would change if each specialist were an independent model call.
3. Design a conditional edge for “no candidates” or “human approval.” What state, trace, and test changes would it require?
4. Run the SSE test and explain how it proves progress precedes the terminal result.
5. Propose a crash-recovery design for a worker. What would have to be persisted before the review starts?

## Acceptance checklist

- [ ] I can name the eight nodes and the state they share.
- [ ] I can explain why the four specialists are filters, not agents.
- [ ] I can describe the trace fields and their audit value.
- [ ] I can explain the SSE contract and why one terminal event matters.
- [ ] I can describe failure behavior and the limits of local persistence.

## Interview questions

- Why use a state graph instead of a simple function chain?
- Why is the graph serial rather than parallel?
- How do you make an agent workflow observable?
- How does SSE guarantee a terminal event, and what happens on failure?
- How would you add human approval or conditional routing?

## Further reading

- [ARCHITECTURE.md](../../ARCHITECTURE.md) — components, contracts, SQLite schema.
- [Lab 01](../../course/labs/01-baseline.md) — run the graph and inspect artifacts.
- [tests/test_task3_workflow.py](../../tests/test_task3_workflow.py) — trace, SSE, failure, and online metadata tests.
- [Chapter 1](../01-orientation/README.md) — why this is a workflow, not a loop.

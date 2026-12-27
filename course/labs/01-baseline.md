# Lab 01 — Baseline Review and Trace

English | [简体中文](01-baseline.zh-CN.md)

**Goal:** run the deterministic baseline, perform one offline review on a tiny local Git fixture, and inspect the trace and artifacts. This is the concrete reference for chapters 1, 3, and 4.

## Run it

From the repository root:

```bash
python course/labs/01_baseline/run.py
```

The runner does two things:

1. Runs the labeled evaluation and writes `runtime/lab/evaluation.json`.
2. Creates a temporary Git repository under `runtime/lab/`, changes `src/app.py` from `value = 1` to `value = eval(user_input)`, and runs `ReviewService` with reviewer mode set to `offline`.

It does not call an API, does not use a GitHub token, and does not overwrite `eval_results/offline_baseline.json`.

## Expected observations

The evaluation section should print `cases: 21` and `task_success: True`. The metrics should match the checked-in offline baseline within timing noise. The review section should print:

- `status: completed`;
- two findings, including `PY001` for `eval` and `TEST001` for the changed production code without a corresponding test;
- `rejected candidates: 0`;
- a trace event count (the run event, eight node events, and the completion event);
- an artifact directory under `runtime/lab/runtime/artifacts/{id}`.

The exact timing values will vary. If the temporary review fixture cannot be created, the review demo may be skipped; the evaluation output printed above is still valid if it completed. Install Git and rerun to complete the review demo.

## Inspect the artifacts

Open the printed artifact directory. You should find:

- `scope.json` — repository, mode, reviewed files, skipped files, test-index completeness;
- `diff.patch` — the changed patch;
- `findings.jsonl` — accepted findings;
- `verifier.json` — accepted and rejected candidates with reasons;
- `draft_review.md` — copy-only Markdown;
- `metrics.json` — operational and quality fields;
- `trace.jsonl` — ordered events;
- `result.json` — the complete API-shaped result.

Open `trace.jsonl` and identify `run`, `scope_planner`, `context_collector`, `correctness`, `security`, `maintainability`, `testing`, `verifier`, `reporter`, and the final `run` event. Explain why the four specialist events are filter stages, not four model calls.

## Questions to answer

1. Why does the evaluation report 21 cases and `task_success: True`, and why is that not a production quality claim?
2. Which findings are produced, and which rule IDs explain them?
3. Why is the test-gap finding valid for this fixture? What would change if the test index were incomplete?
4. Why is there no online call, even if your shell happens to contain reviewer variables?
5. Which artifact would you open first in an audit, and why?

## Windows and POSIX

The command is identical on both platforms from the repository root. The runner resolves paths from its own location and uses the local `git` executable. If your shell has reviewer environment variables, the lab still constructs offline settings; the review demo is deterministic. Do not commit files from `runtime/lab/`.

## If it fails

- Run from the repository root; the runner needs the local `src/` and `git`.
- Install the project with `python -m pip install -e .[dev]`.
- If `git` is missing, install it and rerun; the review demo needs it.
- If the review demo is skipped, the output says so. Do not treat a skipped demo as a completed trace exercise.

## Next

Read [chapter 1](../01-orientation/README.md), then [chapter 3](../03-state-graph/README.md) for trace and SSE, and [chapter 4](../04-tools-and-context/README.md) for snapshot limits. [Lab 02](02-agent-loop.md) contrasts this fixed workflow with a tool-using loop.

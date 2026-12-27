# Labs

English | [简体中文](README.zh-CN.md)

These five guides are the runnable spine of the course. Every required lab works offline, without an API key, without a GitHub token, and without a paid account. Online experiments are optional extensions.

## Before you begin

- Use Python 3.12+ and Git. Node.js 24+ and npm are needed only for the frontend parts of chapter 8.
- Run commands from the repository root.
- Use `python`, not `python3`, in every documented command.
- If you use a virtual environment, activate it first so `python` points at the environment with the installed dependencies.
- Install the project once:

```bash
python -m pip install -e .[dev]
```

- Lab output goes under `runtime/lab/`. Do not overwrite the checked-in `eval_results/offline_baseline.json`.
- Do not put real secrets in reviewed repositories or commit `.env`.
- The lab runners add `src/` to `sys.path` themselves, so they work from a clean checkout after installation. If you run tests manually, run them from the repository root.

## Lab map

| Lab | Guide | Command | What you observe |
|---|---|---|---|
| 00 | [Offline smoke](00-offline-smoke.md) | `python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json` | 21 synthetic cases, `task_success: true`, environment ready |
| 01 | [Baseline review and trace](01-baseline.md) | `python course/labs/01_baseline/run.py` | Evaluation metrics, an offline review, findings, rejected count, trace events, artifact directory |
| 02 | [Agent loop](02-agent-loop.md) | `python course/labs/02_agent_loop/run_offline.py` | A bounded mock loop: list → read → submit → verify, one accepted and one rejected candidate |
| 05 | [Verifier probe](05-verifier.md) | `python course/labs/05_verifier_probe/probe.py` | Six verifier cases, including valid, wrong quote, wrong line, wrong detector, unchanged line, duplicate |
| 07 | [Evaluation analysis](07-evaluation.md) | `python -m code_review_agent evaluation --output runtime/lab/evaluation.json` | The 21-case report and a metric-honesty worksheet |

Lab 02 also has a test command:

```bash
python -m pytest course/labs/02_agent_loop/test_agent_loop.py -q
```

## Code layout

- `01_baseline/run.py` — creates a temporary Git fixture, runs the offline review, and runs the evaluation into `runtime/lab/`.
- `02_agent_loop/agent_loop.py` — the teaching loop, `MockModel`, three allowed tools, budgets, duplicate cache, and verifier call.
- `02_agent_loop/run_offline.py` — a scripted offline run.
- `02_agent_loop/test_agent_loop.py` — offline tests for success and failure paths.
- `05_verifier_probe/probe.py` — six candidate cases against `FindingVerifier`.

The lab code is outside the production package. It reuses production domain types and the verifier where practical. It is not wired into the API, CLI, or review service, and production code does not import it.

## Windows and POSIX

The lab commands are the same on both platforms when you run them from the repository root with `python`. Differences appear in shell syntax and environment variables:

- On Windows/PowerShell, allowed roots are separated by `;`; on POSIX, by `:`. The start/stop scripts in `scripts/` are PowerShell and Windows-first.
- Use the same repository-relative paths; the runners resolve paths from their own location.
- If a command fails with a missing package, re-run `python -m pip install -e .[dev]` from the repository root.
- If `git` is missing, Lab 01's review demo may be skipped; its evaluation result can still be valid. Install Git to complete the review demo.

## Online experiments

The required labs are offline. The production reviewer is controlled by `CODE_REVIEW_REVIEWER_MODE`: `auto` (default) constructs it only when both reviewer credentials are set; `offline` never constructs or calls it; `online` requires both and fails fast without them. If you later set the mode and credentials, the supplement can be exercised online, but that is not required for any acceptance checklist. Known provider failures are captured as empty supplemental findings and recorded in the trace; deterministic results continue. The existing prompt-injection evaluation runs on the offline path and does not prove online model safety.

Do not use a real repository you do not trust, and do not paste secrets into a prompt or a reviewed file. The labs use synthetic fixtures for a reason.

## After each lab

Record three things in your notes: the command you ran, the output you observed, and one claim you can defend with that output. That note becomes raw material for the chapter 9 claims ledger.

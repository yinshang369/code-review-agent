# Lab 00 — Offline Smoke

English | [简体中文](00-offline-smoke.zh-CN.md)

**Goal:** confirm that your environment, installation, and offline evaluation work before you start the chapters. No API key, GitHub token, or network service is needed.

## Run it

From the repository root:

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
```

The CLI creates the parent directory, runs the 21 synthetic cases and the boundary checks, and writes the report. It does not modify `eval_results/offline_baseline.json`.

Check the two fields that matter for a smoke test:

```bash
python -c "import json; r=json.load(open('runtime/lab/smoke-evaluation.json', encoding='utf-8')); print(r['case_count'], r['task_success'])"
```

Expected:

```text
21 True
```

You can also run the project tests:

```bash
python -m pytest -q
```

The Python test count is intentionally not hard-coded here; current verification evidence lives in [docs/reference/evidence-register.md](../../docs/reference/evidence-register.md).

## What this proves

- Python can import the local package.
- The evaluation path can create temporary Git fixtures and run the deterministic cases.
- The 21-case synthetic suite passes on this checkout.
- The CLI writes to `runtime/lab/` without touching the checked-in baseline.

It does **not** prove real-PR quality, online model quality, or that the prompt-injection test protects an online model. The evaluation is synthetic and non-executing.

## If it fails

- `No module named code_review_agent` or another missing dependency: activate your virtual environment, then run `python -m pip install -e .[dev]` from the repository root.
- `git` not found: install Git and ensure it is on `PATH`. The evaluation boundary fixtures need Git.
- Wrong Python version: check `python --version`; this project requires Python 3.12+.
- Permission or path errors on Windows: use the repository root and a relative `runtime/lab/...` output path. The runner creates the directory.
- `task_success` is false: inspect `runtime/lab/smoke-evaluation.json` and run the Python tests to find the failing case. Do not edit the baseline to make it pass.

## Windows and POSIX

The commands are identical on both platforms when run from the repository root. Use `python`, not `python3`. Shell differences (PowerShell vs POSIX) only matter when you set environment variables or use the start/stop scripts in chapter 8.

## Next

Run [Lab 01](01-baseline.md) to review a small fixture and inspect the trace. If you want the full setup path, see [course/README.md](../README.md).

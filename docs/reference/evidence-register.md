# Evidence Register

English | [简体中文](evidence-register.zh-CN.md)

> Current verification record for the `feature/agent-tutorial` working tree, captured on 2026-12-27 on Windows (Asia/Shanghai). This page is the single source of truth for current test counts and local verification results. Historical reports are in the [archive](../archive/README.md) and are superseded.

## Scope and status

The current full Python suite is **143 passed, 1 skipped, 1 warning**. The offline evaluation is **21/21 cases, task_success=true**, and both full and production frontend audits report **0 vulnerabilities** at the time of capture. Frontend tests are **9 passed** and the production build succeeds. No live LLM or GitHub API calls were made for this verification.

The GitHub Actions workflow is checked in at [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), including a Windows start/stop smoke job. At capture time it had not yet run on GitHub; check the repository Actions page for the current run. The local Windows start/stop smoke **passed** after the stop-script fix (see [Smoke](#smoke)).

An initial full test run during this verification exposed one timing-sensitive failure; it was diagnosed and fixed in the provider, and the final rerun is recorded below. The earlier failure and counts are retained in [Initial baseline incident](#initial-baseline-incident).

## Environment

| Item | Value |
| --- | --- |
| OS | Windows, working tree under `C:\Users\WANG KEYU\Documents\deepseek-harness\default-workspace\code-review-agent` |
| Date | 2026-12-27 (Asia/Shanghai) |
| Python | 3.12.10 (`.venv`) |
| Node | 24.14.1 |
| npm | 11.11.0 |
| Git | 2.56.1.windows.1 |
| Backend test stack | pytest 8.4.2, langgraph 0.6.11 |

## Frontend

Commands run from the repository root:

```powershell
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit --audit-level=high
npm --prefix frontend audit --omit=dev --audit-level=high
```

| Audit stage | Full audit | Production-only audit |
| --- | --- | --- |
| Before changes | 13 (4 moderate, 6 high, 3 critical) | 5 high, 0 critical |
| After non-force `npm audit fix` | 8 (4 moderate, 2 high, 2 critical) | Not separately measured |
| After explicit upgrades | 0 | 0 |
| Final verification | 0 | 0 |

Final installed versions: Vite 6.4.6, Vue 3.5.48, Vitest 4.1.12, vue-tsc 3.4.5, TypeScript 5.9.3, nanoid 3.3.20. `frontend/package.json` declares Node `>=24.0.0`; the lockfile was regenerated and `npm ci` was used for the final run.

The initial audit count varied by one high finding between same-day runs (13 here; 12 reported by another verifier). Advisory databases change over time; the final local result is 0, but this is a snapshot, not a permanent guarantee.

## Python and offline evaluation

Commands run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\python.exe -m code_review_agent evaluation --output runtime\lab\offline_baseline_2026-12-27.json
.\.venv\Scripts\python.exe scripts\compare_offline_baseline.py runtime\lab\offline_baseline_2026-12-27.json
```

| Check | Result |
| --- | --- |
| Full pytest | 143 passed, 1 skipped, 1 warning in 142.34 s; exit 0 |
| `compileall -q src tests` | exit 0 |
| Offline evaluation | 21/21 cases; `task_success=true`; literal precision/recall/F1 = 1.0; boundary success = 1.0 |
| Deterministic baseline comparison | PASS; labels, expected/predicted findings, pass flags, boundaries, task_success and non-latency metrics match; latency ignored |

The skipped test is the POSIX-only process-group regression on Windows. The remaining warning is a LangGraph dependency deprecation warning, not a test failure.

## Course labs

Commands run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest course\labs\02_agent_loop\test_agent_loop.py -q
.\.venv\Scripts\python.exe course\labs\01_baseline\run.py
.\.venv\Scripts\python.exe course\labs\02_agent_loop\run_offline.py
.\.venv\Scripts\python.exe course\labs\05_verifier_probe\probe.py
```

Lab 02 tests: **7 passed**. Lab 01: exit 0, evaluation `task_success=true`, offline review completed with 2 findings and 10 trace events. Lab 02: exit 0, 3 steps and 3 tool calls, accepted 1 / rejected 1. Lab 05: exit 0, 6/6 verifier probes passed.

## Documentation and repository checks

The local documentation scripts are `scripts/check_docs.py` and `scripts/check_bilingual.py` (standard library only). Final local run results:

- `check_docs.py`: 0 errors (relative links, images and paired code fences; archive and old `docs/superpowers` excluded).
- `check_bilingual.py --require-course`: 0 errors (required root pairs, course pairs, language switches, heading levels, fence sequences, table/image counts).
- `git diff --check`: clean.

These checks validate structure and links only; they do not prove prose quality, Mermaid rendering, or external URL availability.

## Smoke

The local Windows start/stop smoke was exercised with ports 18080/15173 and an offline environment. Start exited 0; backend `/health`, Vite-proxied `/health`, and frontend `/` returned HTTP 200; both health payloads shared the same fresh instance ID; the PID file was written. Stop exited 0, both recorded processes were terminated, the PID file was removed, and no listener remained on 18080 or 15173. No smoke server was left running.

An earlier attempt exposed a PowerShell 7 identity bug in the stop script: `ConvertFrom-Json` converted the ISO UTC timestamp to a local `DateTime`, and the string cast lost the `Z` and fractional seconds. The maintainer fixed the timestamp handling and made Windows termination cover the process tree (the recorded backend PID is a venv launcher whose child listens). The rerun above passed after that fix. The CI workflow now includes a Windows smoke job; its first GitHub run is still pending at capture time.

## Initial baseline incident

Before the provider fix, the full suite failed one test: `tests/test_final_fix_wave.py::test_combined_maintenance_excludes_changed_paths_before_its_budget`. One full run in this working tree recorded 141 passed, 1 skipped, 1 failed; an earlier run by the lead recorded 131 passed, 1 skipped, 1 failed. A standalone rerun was timing-sensitive (the lead saw it pass once; this verifier saw it fail three times).

Diagnosis: the test commits 40 same-size files and immediately rewrites them to the same size. The local provider copied `.git/index` into an isolated file and ran `git diff HEAD`; the copied index could carry stale stat data, so Git sometimes returned 0 changed entries instead of 40. An isolated experiment reproduced 40 changes with the real index and 0 with the copied index. The backend owner added an isolated-index refresh (`update-index --really-refresh`, treating exit 1 as the normal "needs update" result) and a regression test. An intermediate version of that fix treated the normal exit 1 as an error, which made two boundary cases fail in an evaluation run (19/21, `task_success=false`); after correcting the exit handling, the targeted test, evaluation (21/21) and final full suite passed. This page records the final result; the failures are not hidden or reclassified as product-quality passes.

## Online evaluation boundary

No live DeepSeek/OpenAI-compatible call was made for this register. The 20-PR convenience sample in [eval_results/real_pr_online_deepseek_20.md](../../eval_results/real_pr_online_deepseek_20.md) is a historical engineering sample, not a rerun of this commit. Its strict useful precision (13/31), semantic comment recall (7/33), token total (449,791), latency and single-evaluator caveats are defined in [METRICS.md](../../METRICS.md). Full-defect recall and verified CNY cost remain undefined/TODO; do not read synthetic 1.00 metrics as production quality.

## Superseded records

The old `task-4-report`, `task-5-report` and old implementation plans are archived under [`docs/archive/`](../archive/README.md). They contain old test counts (82/83/84, 128, etc.), old baseline values (precision 0.5625) and old "zero vulnerabilities" claims that do not describe the current tree. Do not cite them as current evidence. [TODO.md](../../TODO.md) is now a short pointer, not a second verification log.

## Remaining risks and TODO

- The CI workflow (including the Windows smoke job) has not executed on GitHub at capture time; the first run may reveal environment or path differences.
- Audit results and external links can change after capture; rerun them rather than quoting this page as permanent.
- The online report still lacks an in-repo runner, raw model responses, pinned PR commit SHAs and a second independent adjudicator.
- Course and other documentation are being edited concurrently; rerun the documentation checks before merging.
- The test count can grow as new tests are added; the latest full run recorded on this page is authoritative for this verification.

## Reproduce

Use the commands above from the repository root with Python 3.12 and Node 24. For setup and scope, see [README.md](../../README.md); for the course labs, see [course/README.md](../../course/README.md); for security boundaries, see [SECURITY.md](../../SECURITY.md). The CI workflow runs the same Python, frontend and documentation checks on Ubuntu, plus Python and the start/stop smoke on Windows.

# Task 3 delivery report

- Implemented deterministic named LangGraph flow: `scope_planner`, `context_collector`,
  `correctness`, `security`, `maintainability`, `testing`, `verifier`, `reporter`, and `run`.
- Added a source-only service with local/GitHub source selection, safe local text hydration,
  complete local test-path indexing, SQLite audit persistence, copy-only draft comments, and
  `scope.json`, `diff.patch`, `findings.jsonl`, `verifier.json`, `draft_review.md`,
  `metrics.json`, `trace.jsonl`, and `result.json` artifacts.
- Added FastAPI endpoints, SSE progress, CLI review/evaluation commands, and 20 explicit
  deterministic evaluation cases. The optional OpenAI-compatible structured supplement is
  server-configured only and remains subject to deterministic verification.
- Verification: `E:\秋招\mot-insight-agent\.venv\Scripts\python.exe -m pytest -q`
  reported 60 passed; `python -m compileall -q src` and `git diff --check` exited 0.
- Known non-blocking note: installed LangGraph emits four upstream deprecation warnings during
  test startup; application behavior and all tests remain green.

## Fix round 1

- Applied the same secret sanitizer to text artifacts, added comment location metadata, route/state trace fields,
  custom `LLM001` supplemental-only findings, changed-line restriction, head-tree test-path metadata, and queue-based SSE.
- Verification: 63 tests passed; compileall and diff check passed. The evaluation fixture work remains deterministic.

## Fix round 2

- Replaced derived evaluation truth with explicit literal rule/path/line labels for all 20 cases.
- Added service/API injection and traversal coverage, historical head isolation coverage, and queue-stream timing coverage.
- Verification: 67 tests passed; the 20-case evaluation wrote actual JSON (literal precision 0.559, recall 0.950).

## Fix round 3

- Added injectable HTTPX transport for GitHub-provider integration testing. A mocked 503 now travels through provider, service, and API as a persisted failed review without leaking the server token into response, artifacts, or SQLite.
- Verification: 68 tests passed; compileall and diff check passed.

## Fix round 4

- Reworked the 20-case evaluation so prompt injection executes a real service review, traversal executes API-to-local-provider validation, and GitHub failure executes API-to-service-to-GitHub-provider. Each case persists literal expected truth, actual predictions, and boundary execution outcome.
- Added an explicit recursive-tree completeness flag. Truncated GitHub paths remain usable for known blob sizes but are never treated as a complete test index; the graph conservatively suppresses `TEST001` when the index is incomplete.
- Historical local reviews now read requested-ref bytes before size, binary, and UTF-8 checks for both changed and maintenance files. Current worktree stats no longer influence requested-head inclusion or hydration.
- Routed `LLM001` through the correctness specialist into deterministic verification. The verifier accepts only the dedicated supplement detector/rule on an actual changed line and rejects deterministic-rule impersonation or unchanged evidence.
- Corrected the terminal trace contract so the final `run/completed` event has `next_node: end`.
- TDD evidence: all new regressions failed against round 3 for the intended reason before the minimal fixes; focused red/green runs then passed.
- Verification: 77 tests passed; the actual 20-case evaluation recorded service/API/provider boundary outcomes and literal precision 0.53125, recall 0.94444; `compileall` and `git diff --check` exited 0.

## Fix round 5 (final)

- Evaluation boundary cases now carry explicit expected and actual outcome/status records,
  per-case pass state, `boundary_success_rate`, `case_pass_rate`, and aggregate
  `task_success`. A mismatched traversal or GitHub failure outcome therefore fails both
  its case and the task instead of being hidden by an empty prediction.
- Added a 21st real-boundary case through `/reviews/stream`. It verifies ordered,
  contiguous progress events, a single terminal `result` event, and completed review
  status; its measured latency and pass state are included in the evaluation output.
- Historical Git content now passes fixed-shape read-only command validation and checks
  blob type/size with `git cat-file -t/-s` before any `git show`. Oversized requested-head
  blobs are rejected from metadata and are never loaded by `show`; eligible small blobs
  retain binary and UTF-8 checks after the metadata gate.
- TDD evidence: the focused round-5 suite first failed on all four intended regressions,
  then passed 4/4 after the minimal implementation. Related local-Git/workflow coverage
  passed 36 tests.
- Final verification: 81 tests passed; the actual 21-case evaluation recorded
  `boundary_success_rate: 1.0`, `case_pass_rate: 1.0`, `task_success: true`, literal
  precision 0.5625, and recall 1.0. `compileall` and `git diff --check` exited 0.

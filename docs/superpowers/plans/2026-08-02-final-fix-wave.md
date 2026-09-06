# Final Fix Wave Implementation Plan

English | [简体中文](2026-08-02-final-fix-wave.zh-CN.md)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close every Critical, Important, and Minor finding from the final review with observable regression tests, truthful metrics, bounded source collection, and synchronized evidence.

**Architecture:** Keep source collection, sanitization, evaluation, and request validation as separate boundaries. `LocalGitProvider` owns a hardened Git process runner and preflight-first per-path collection; `ReviewStore` owns a configured exact-secret sanitizer; request models and UI utilities encode source-specific contracts; evaluation labels remain independent of production rules.

**Tech Stack:** Python 3.12, subprocess/Git, Pydantic 2/FastAPI, SQLite, pytest, Vue 3/TypeScript/Vitest/Vite.

## Global Constraints

- Local Git commands use a resolved trusted executable, fixed command allowlist, trusted empty hooks directory, isolated Git configuration, disabled optional locks/prompts, DEVNULL stdin, timeout, process termination, and capped stdout/stderr.
- Collection admits at most 80 files, 6,000 diff lines, 1,000,000 bytes per relevant blob/file, and a bounded Git output; a deleted file is checked at the base side.
- Schema keys, paths, identifiers, evidence, and metric names remain byte-for-byte intact; only contextual assignments, Authorization values, known provider prefixes, and exact configured GitHub/OpenAI secrets are redacted.
- Ordinary review quality metrics without independent truth are `null`; only operational counts/latency/token/cost values may be populated.
- Local requests choose exactly one input mode: `uncommitted=true` with no refs, or `uncommitted=false` with both base and head refs.
- GitHub v0.1 accepts changeset mode only at API, service, CLI, provider, UI, and documentation boundaries.

---

### Task 1: Harden the Git process boundary

**Files:**
- Modify: `src/code_review_agent/providers/local_git.py`
- Test: `tests/test_final_fix_wave.py`

**Interfaces:**
- Consumes: `Settings.allowed_roots`, allowlisted subcommand/arguments.
- Produces: `_run(repo, command, *arguments, text=False, allow_failure=False, max_output_bytes=...)` with deterministic safe environment and bounded execution.

- [ ] **Step 1: Write failing integration tests**

```python
def test_repo_fsmonitor_config_is_not_executed_and_status_does_not_touch_index(...):
    # Configure a real repository-local core.fsmonitor marker script, snapshot it,
    # and assert the marker is absent and index st_mtime_ns is unchanged.

def test_git_runner_uses_resolved_executable_safe_config_env_devnull_timeout_and_cap(...):
    # Capture subprocess boundary arguments and assert the fixed -c options,
    # isolated environment, DEVNULL stdin, timeout, and output cap behavior.
```

- [ ] **Step 2: Run tests and verify they fail because repo config executes / process options are absent**

Run: `E:\秋招\mot-insight-agent\.venv\Scripts\python.exe -m pytest tests/test_final_fix_wave.py -k "fsmonitor or git_runner" -vv`

- [ ] **Step 3: Resolve Git and add defense-in-depth process isolation**

```python
argv = [git_executable, "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={hooks_dir}", "-c", "diff.external=", command, *arguments]
env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
           GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
```

- [ ] **Step 4: Run the focused tests and existing local provider suite**

Run: `E:\秋招\mot-insight-agent\.venv\Scripts\python.exe -m pytest tests/test_final_fix_wave.py tests/test_local_git_provider.py -vv`

### Task 2: Preserve schema while redacting only secrets

**Files:**
- Modify: `src/code_review_agent/store.py`
- Modify: `src/code_review_agent/service.py`
- Test: `tests/test_final_fix_wave.py`

**Interfaces:**
- Produces: `SecretSanitizer(configured_secrets=()).sanitize(value)`; `ReviewStore(..., sanitizer=...)`; `sanitize_value(value, configured_secrets=...)` compatibility helper.

- [ ] **Step 1: Write failing tests for intact keys/paths/identifiers and exact configured secrets**

```python
def test_sanitizer_preserves_schema_paths_long_identifiers_and_token_use():
    assert sanitizer.sanitize(payload) == payload

def test_configured_github_and_openai_secrets_never_reach_db_or_artifacts(...):
    assert github_secret.encode() not in database.read_bytes()
    assert openai_secret not in artifact_text
```

- [ ] **Step 2: Verify RED against generic token/key rewriting**
- [ ] **Step 3: Replace generic entropy/key deletion with contextual and exact-value redaction; inject one sanitizer into service/store/artifact writers**
- [ ] **Step 4: Verify focused sanitizer, service, and store tests**

### Task 3: Make ordinary metrics truthful and evaluation strict

**Files:**
- Modify: `src/code_review_agent/service.py`
- Modify: `src/code_review_agent/evaluation.py`
- Modify: `frontend/src/api-client.ts`
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/review-utils.ts`
- Test: `tests/test_final_fix_wave.py`
- Test: `frontend/src/review-utils.test.ts`

**Interfaces:**
- Produces: ordinary review metrics with null quality fields plus operational counts; evaluation report from literal labels including severity and line tolerance; `reviewApi.runEvaluation()` and separate UI evaluation state.

- [ ] **Step 1: Write RED tests asserting null review quality, literal expected severities, exact case failure on FP/duplicate/severity error, and UI request separation**
- [ ] **Step 2: Run focused Python/Vitest tests and observe the false 1.0/subset behavior**
- [ ] **Step 3: Build operational review metrics without fabricated truth; hard-code evaluation severities; compare exact multisets with ±2 line tolerance and severity; bind `task_success` to case/precision thresholds**
- [ ] **Step 4: Add an explicit Run evaluation button and render only `/evaluations` output in the Evaluation tab**
- [ ] **Step 5: Re-run focused Python and frontend tests**

### Task 4: Enforce source-specific input contracts

**Files:**
- Modify: `src/code_review_agent/api.py`
- Modify: `src/code_review_agent/service.py`
- Modify: `src/code_review_agent/__main__.py`
- Modify: `src/code_review_agent/providers/github.py`
- Modify: `frontend/src/api-client.ts`
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/review-utils.ts`
- Test: `tests/test_final_fix_wave.py`
- Test: `frontend/src/review-utils.test.ts`

**Interfaces:**
- Produces: Pydantic model-level 422 validation; CLI parser errors; `buildReviewRequest(...)` utility that omits refs for working-tree input and omits local fields for GitHub.

- [ ] **Step 1: Add RED API/service/CLI/UI utility tests for invalid mixed refs and GitHub non-changeset modes**
- [ ] **Step 2: Verify failures show silent ambiguity and unsupported UI/CLI modes**
- [ ] **Step 3: Add model validator and defense-in-depth service/provider checks; narrow GitHub CLI/UI modes; disable and omit refs when uncommitted**
- [ ] **Step 4: Re-run focused backend and frontend tests**

### Task 5: Collect bounded diffs per path

**Files:**
- Modify: `src/code_review_agent/providers/local_git.py`
- Modify: `src/code_review_agent/service.py`
- Test: `tests/test_final_fix_wave.py`

**Interfaces:**
- Produces: path/status preflight capped at 81 entries; target/base `cat-file -s` checks; one allowlisted `git diff ... -- <path>` per admitted path; early stop at file, line, and byte budgets; maintenance metadata/read stops at capacity.

- [ ] **Step 1: Add RED real-repository tests for oversized deletion, overlong diff, and 81+ historical files with spies proving skipped paths are never shown/read**
- [ ] **Step 2: Verify current implementation captures the complete diff and reads beyond capacity**
- [ ] **Step 3: Replace whole-repository diff parsing with bounded name/status preflight and per-file reads; enforce base-side deletion size and cumulative byte/line budgets**
- [ ] **Step 4: Re-run local provider and workflow suites**

### Task 6: Refresh measured evidence and handoff

**Files:**
- Modify: `eval_results/offline_baseline.json`
- Modify: `README.md`
- Modify: `METRICS.md`
- Modify: `INTERVIEW.md`
- Modify: `RESUME.md`
- Modify: `DEMO_SCRIPT.md`
- Create: `.superpowers/sdd/implementation/final-fix-report.md`

- [ ] **Step 1: Run a fresh offline evaluation and copy only actual output metrics**
- [ ] **Step 2: Synchronize every numeric/documented contract and remove GitHub maintenance/combined claims**
- [ ] **Step 3: Run full verification**

```powershell
& 'E:\秋招\mot-insight-agent\.venv\Scripts\python.exe' -m pytest -q
npm test
npm run build
npm audit --audit-level=high
& 'E:\秋招\mot-insight-agent\.venv\Scripts\python.exe' -m compileall -q src tests
powershell -ExecutionPolicy Bypass -File scripts/Start-CodeReviewAgent.ps1
powershell -ExecutionPolicy Bypass -File scripts/Stop-CodeReviewAgent.ps1
git diff --check
```

- [ ] **Step 4: Write the ignored evidence report, review the complete diff, and commit the final wave**

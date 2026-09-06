# Code Review Agent — Final verification record

English | [简体中文](TODO.zh-CN.md)

> Resumed and verified on 2026-09-06. The implementation and online evaluation were committed as `13705b0` on `feature/code-review-agent`; the translation pass is a follow-up documentation change.

## Completed implementation

### P0 — local Git security boundary

- [x] Resolve and retain a trusted absolute Git executable.
- [x] Disable repository fsmonitor, hooks, external diff, inherited/system/global config, prompts and optional index locks.
- [x] Disconnect stdin, bound combined output/time, isolate the index, and terminate the complete process tree.
- [x] Reject `.git` gitfiles, Git metadata symlinks/reparse points, `commondir`, `config.worktree`, object alternates, config includes, modern/legacy executable filters, partial-clone/promisor/helpers and external worktree/attribute/exclude redirects; disable lazy fetch.
- [x] Prove malicious fsmonitor cannot create a marker, working-tree review does not refresh `.git/index`, and later PATH replacement cannot replace Git.

### P0 — schema-preserving secret redaction

- [x] Use contextual secret patterns plus exact configured GitHub/OpenAI-compatible secret values.
- [x] Preserve schema keys including `token_use`, `severity_macro_f1` and `line_localization_within_2`.
- [x] Preserve normal paths, identifiers and exact evidence excerpts.
- [x] Prove configured secrets are absent from SQLite and review artifacts.

### P1 — truthful metrics and evaluation

- [x] Return `null` for unlabeled per-review precision, recall, F1, severity, localization and test-gap quality.
- [x] Keep operational/actionability fields and nullable token/cost fields on ordinary reviews.
- [x] Make the Vue Evaluation tab explicitly call `POST /evaluations`.
- [x] Keep expected evaluation severities independent of production rules.
- [x] Fail cases for false positives, duplicates, wrong severity or locations outside ±2 lines; score Verifier output.
- [x] Regenerate the checked-in 21-case baseline from the CLI.

### P1 — source contracts and bounded collection

- [x] Local working tree: `uncommitted=true` and no refs.
- [x] Local history: `uncommitted=false` and both base/head refs.
- [x] Reject mixed local options in API, service, CLI and UI.
- [x] Restrict GitHub v0.1 to changeset mode and omit local Git options.
- [x] Use bounded name/status preflight and per-path diff reads.
- [x] Let only the first 80 candidate paths consume collection capacity before any later blob read.
- [x] Check target/base blob size, including deleted files, before reads.
- [x] Enforce 6,000 diff lines and cumulative/per-file byte limits; cover oversized, overlong and 81-file regressions.

## Fresh verification evidence

Executed in `E:\秋招\code-review-agent` on 2026-08-13:

- [x] Python: `128 passed, 1 skipped, 41 warnings` in 188.58 s. The skip is a POSIX-only process-group regression on Windows; warnings are LangGraph `config_type` deprecation notices.
- [x] Python bytecode compilation: exit 0 for `src` and `tests`.
- [x] Frontend: 2 Vitest files, 9 tests passed.
- [x] Vue production build: exit 0; Vite built 13 modules.
- [x] Dependency audit: `found 0 vulnerabilities` at `--audit-level=high`.
- [x] Offline evaluation: 21/21 cases, `task_success=true`, precision/recall/F1 1.0, duplicate rate 0.0; synthetic fixture result only.
- [x] Smoke start: backend `:18080/health` returned `ok`; frontend `:15173` returned HTTP 200.
- [x] Smoke stop: both recorded processes terminated and `runtime/processes.json` was removed.
- [x] `git diff --check`: exit 0 after documentation edits (Git for Windows emitted line-ending conversion notices only).
- [x] Final scoped review — three review rounds completed; every reported Critical/Important item was resolved and covered by regression tests.

## Remaining real-world measurement TODOs

- [x] Run and preserve a one-PR weak-label pilot at the exact reviewed commit (`eval_results/real_pr_pilot_openshift_165.json`); strict Precision 0.25, human review-comment Recall 0.0. This is not a corpus KPI.
- [x] Run DeepSeek online review on 20 real PRs, retry transient failures, preserve all final run telemetry, and manually adjudicate all 31 accepted LLM findings (`eval_results/real_pr_online_deepseek_20.json`).
- [x] Report strict useful Precision (0.4194), raw correctness Precision (0.5484), semantic comment Recall (0.2121), latency and tokens with weak-label and single-evaluator caveats.
- [ ] Build a consented, redacted and independently labeled real-GitHub PR corpus.
- [ ] Add a second independent adjudicator, measure inter-rater agreement, and reconcile the 20-PR labels.
- [ ] Measure maintainer acceptance; full-defect Recall remains unavailable until PRs receive exhaustive labels.
- [x] Capture DeepSeek input/output token telemetry for the 20-PR online sample.
- [ ] Configure a versioned price table for the API-returned model identifier before reporting CNY cost.
- [ ] Decide whether safe linked-worktree/submodule support is worth a broader Git metadata containment design.

## Documentation handoff

- [README.md](README.md) — setup, API/CLI, safety and verification.
- [METRICS.md](METRICS.md) — metric formulas, actual synthetic baseline and TODO boundaries.
- [ARCHITECTURE.md](ARCHITECTURE.md) — graph, providers, persistence and security model.
- [INTERVIEW.md](INTERVIEW.md) — trade-offs and common interview follow-ups.
- [RESUME.md](RESUME.md) — honest résumé variants without fabricated production KPIs.
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — three-minute demo script.

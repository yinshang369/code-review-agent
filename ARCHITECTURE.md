# Architecture

## Outcome

The system turns a bounded repository snapshot into evidence-backed draft comments. It is intentionally a review assistant, not an autonomous code-change or publishing agent.

```text
Local Git or GitHub PR (GET only)
  -> safe snapshot + limits
  -> LangGraph: scope -> context -> four specialists -> verifier -> reporter
  -> SQLite + filesystem artifacts + HTTP/SSE result
  -> Vue workbench (through Vite's local development proxy)
```

## Components and contracts

- `LocalGitProvider` checks the path is inside `CODE_REVIEW_ALLOWED_ROOTS`, verifies a Git worktree, and invokes only allowlisted Git subcommands with `shell=False`. It supports uncommitted changes or a validated base/head pair.
- `GitHubProvider` accepts only standard `https://github.com/{owner}/{repo}/pull/{number}` URLs, requires `GITHUB_TOKEN`, and calls GitHub REST with `GET` only. It supports changeset/combined, not maintenance.
- `ReviewGraph` is a named serial LangGraph workflow: `scope_planner`, `context_collector`, `correctness`, `security`, `maintainability`, `testing`, `verifier`, and `reporter`. Events contain sequence, timestamp, node, status, metadata, state keys, and next node.
- Deterministic analyzers generate candidates. `OpenAICompatibleSupplement` is optional and best effort; its candidates are constrained to known rule IDs and changed supplied evidence. The verifier deduplicates and checks evidence, so it remains authoritative.
- `ReviewService` persists review metadata/events/comments in SQLite and writes per-review files under `runtime/artifacts/{id}`. It produces the `ReviewResult` fields exposed by `/reviews` and `/reviews/stream`.
- `api.py` exposes FastAPI endpoints. `/reviews/stream` is SSE: progress events precede one terminal result. The Vue client uses those endpoints and fetches persisted comments/trace after completion.

## Data and limits

The source snapshot contains `RepositoryFile` values with path, unified patch, hunks, optional text, byte size, and binary flag. A finding has title/message/severity/category/confidence/impact/recommendation/detector/rule ID, primary evidence, and an optional patch preview. The API serializes evidence as `path`, `line_start`, `line_end`, and `excerpt`.

Hard-coded collection limits are 80 files, 6,000 diff lines, 1,000,000 bytes per file, and 120,000 preview characters. Binary, generated, vendor, distribution, compressed, minified, and sourcemap files are excluded or skipped. Skipped paths are recorded in `scope.json`.

## Security model

Reviewed source is data only. The service does not execute it; it does not call a shell for Git; and API validation forbids extra request fields. Local paths and historical selectors are validated, Git refs reject leading dashes and range syntax, and runtime storage sanitizes sensitive-looking values. GitHub operation is read-only. Neither UI nor server offers apply, post-comment, merge, or publish actions; Markdown is copy-only.

The historical-blob handling is deliberately conservative: it calls `cat-file` for a blob type/size and reads it only when within the byte bound. That sequence is a parked performance/capacity debt for very large or changing object stores; a future version needs streaming/cache semantics and end-to-end resource budgets.

## Compatibility note

This project uses `langgraph>=0.2,<1` and currently constructs a `StateGraph` with `START`, `END`, and `compile()`. If an installed LangGraph version emits deprecation warnings, capture the exact version/warning in CI and migrate according to that version's release notes; no warning is suppressed or claimed fixed here.

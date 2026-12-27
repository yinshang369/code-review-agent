# Architecture

English | [简体中文](ARCHITECTURE.zh-CN.md)

> **Current implementation boundary:** this is a workflow-first system. The four specialist nodes (`correctness`, `security`, `maintainability`, `testing`) are filter/routing nodes over candidates; they are not four independent LLM agents. The online LLM is an optional, single-shot supplement (`OpenAICompatibleSupplement`) gated by `CODE_REVIEW_REVIEWER_MODE`: the default `auto` enables it only when both reviewer base URL and API key are set; explicit `offline` never constructs or calls it; explicit `online` requires both and fails at `ReviewService` initialization when either is missing. The deterministic verifier remains authoritative, and production code has no autonomous loop. [Lab 02](course/labs/02-agent-loop.md) is a teaching reference, not the production loop.
>
> Current verification status and test counts live in the [evidence register](docs/reference/evidence-register.md).

## Outcome

The system turns a bounded repository snapshot into evidence-backed draft comments. It is intentionally a review assistant, not an autonomous code-change or publishing agent. The production workflow is workflow-first and has no autonomous loop.

```text
Local Git or GitHub PR (GET only)
  -> safe snapshot + limits
  -> LangGraph: scope -> context -> four specialist filter nodes -> verifier -> reporter
  -> SQLite + filesystem artifacts + HTTP/SSE result
  -> Vue workbench (through Vite's local development proxy)
```

## Course reading map

This document is the system reference for the course. Start at [course/README.md](course/README.md) for the learning path, chapters, and labs. [Lab 02](course/labs/02-agent-loop.md) is the teaching reference for a loop-shaped agent; the production path described below is workflow-first and has no autonomous loop.

The course walks through problem framing, the offline baseline, the explicit workflow, safe ingestion, the optional online supplement, the verifier, audit/API/workbench, evaluation, and production readiness.

## Components and contracts

- `LocalGitProvider` checks the path is inside `CODE_REVIEW_ALLOWED_ROOTS`, verifies a Git worktree, and invokes only allowlisted Git subcommands with `shell=False`. It supports either uncommitted changes with no refs or a validated base/head pair.
- `GitHubProvider` accepts only standard `https://github.com/{owner}/{repo}/pull/{number}` URLs, requires `GITHUB_TOKEN`, calls GitHub REST with `GET` only, and supports changeset mode only in v0.1.
- `ReviewGraph` is a named serial LangGraph workflow: `scope_planner`, `context_collector`, `correctness`, `security`, `maintainability`, `testing`, `verifier`, and `reporter`. Events contain sequence, timestamp, node, status, metadata, state keys, and next node. The four specialist nodes filter candidates by category and focus; they do not make separate model calls.
- Deterministic analyzers generate candidates. `OpenAICompatibleSupplement` is optional, single-shot, best effort, and mode-gated: `auto` (default) constructs it only when both reviewer base URL and API key are set, `offline` never constructs or calls it, and `online` requires both and fails at `ReviewService` initialization when either is missing. It is called once from `context_collector`, and its candidates are constrained to `LLM001` and changed supplied evidence. The verifier deduplicates and checks evidence, so it remains authoritative.
- `ReviewService` persists review metadata/events/comments in SQLite and writes per-review files under `runtime/artifacts/{id}`. It produces the `ReviewResult` fields exposed by `/reviews` and `/reviews/stream`.
- `api.py` exposes FastAPI endpoints. `/reviews/stream` is SSE: progress events precede one terminal result. The Vue client uses those endpoints and fetches persisted comments/trace after completion.

## Data and limits

The source snapshot contains `RepositoryFile` values with path, unified patch, hunks, optional text, byte size, and binary flag. A finding has title/message/severity/category/confidence/impact/recommendation/detector/rule ID, primary evidence, and an optional patch preview. The API serializes evidence as `path`, `line_start`, `line_end`, and `excerpt`.

Hard-coded collection limits are 80 candidate paths, 6,000 diff lines, 1,000,000 cumulative diff bytes, 1,000,000 bytes per relevant blob/file, and 120,000 preview characters. Git NUL-delimited preflights stop and terminate the producer after the 81st record (162 fields for name-status), then per-path reads use only the first 80. Later blobs are never queried even when an earlier candidate is skipped. Test-path discovery uses the same 81-record cap and sets `test_index_complete=false` when truncated, suppressing unsupported test-gap conclusions. Deleted files are sized at the base revision. Binary, generated, vendor, distribution, compressed, minified, and sourcemap files are excluded or skipped. Skipped paths are recorded in `scope.json` only when observed within the bounded preflight.

## Security model

Reviewed source is data only. The service does not execute it; it does not call a shell for Git; and API validation forbids extra request fields. Local paths and historical selectors are validated, Git refs reject leading dashes and range syntax, and runtime storage sanitizes sensitive-looking values. GitHub operation is read-only. Neither UI nor server offers apply, post-comment, merge, or publish actions; Markdown is copy-only.

`shell=False` is insufficient by itself because repository-local Git configuration can execute `core.fsmonitor` or diff helpers. The provider therefore resolves the Git executable once, forces `core.fsmonitor=false`, an empty hooks directory and `diff.external=`, ignores inherited/system/global Git configuration, disables prompts/optional locks, connects stdin to `DEVNULL`, caps combined stdout/stderr, terminates timed-out process trees through a Windows Job Object or POSIX process group, and points `GIT_INDEX_FILE` at a temporary copy. It refreshes that isolated index with `git update-index --really-refresh` before collection so the copied stat cache does not hide a same-size edit made within timestamp granularity. Repository tests prove a malicious fsmonitor cannot create its marker, later `PATH` changes cannot replace Git, the real index timestamp does not change, and a timeout cannot leave a descendant alive.

The v0.1 trust proof deliberately accepts only a physical `.git` directory contained by the repository. It rejects `.git` gitfiles (so linked worktrees and submodules are unsupported), symlinks or Windows reparse points anywhere in Git metadata, `commondir`, `config.worktree`, object alternates, config includes, modern and legacy dotted executable filter sections, partial-clone/promisor/external-helper settings, and config keys that redirect the worktree, attributes, or excludes. `GIT_NO_LAZY_FETCH=1` prevents missing objects from starting an implicit fetch. This conservative compatibility boundary prevents Git metadata, objects, network helpers, or executable configuration from escaping the allowed repository; relaxing it requires a new containment design and regression suite.

```text
Untrusted repository
  -> trusted absolute git executable
  -> forced safe config + isolated environment + bounded process
  -> bounded path/status preflight
  -> per-path blob size check and diff read
  -> snapshot
```

The sanitizer is contextual rather than entropy-based. Mapping keys and normal data remain exact; secret-valued fields, Authorization strings, known provider prefixes, contextual assignments and exact configured provider secrets are redacted through the same instance before SQLite/API/artifact serialization.

## SQLite schema

- `reviews`: source identity, mode and lifecycle metadata.
- `findings`: normalized finding fields and Verifier status/rejection reason.
- `evidence`: file, line range and exact excerpt linked to a finding.
- `draft_comments`: copy-only Markdown body plus GitHub-compatible path/line metadata.
- `events`: node-level route and state summaries used by SSE/Trace.
- `evaluations`: serialized metric snapshots.

SQLite is intentionally single-process local persistence, not a multi-tenant production database.

## Compatibility note

This project uses `langgraph>=0.2,<1` and currently constructs a `StateGraph` with `START`, `END`, and `compile()`. If an installed LangGraph version emits deprecation warnings, capture the exact version/warning in CI and migrate according to that version's release notes; no warning is suppressed or claimed fixed here.

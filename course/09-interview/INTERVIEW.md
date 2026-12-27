# Interview discussion guide

English | [简体中文](INTERVIEW.zh-CN.md)

> Part of the interview and portfolio track: [case study](CASE_STUDY.md) · [demo](DEMO_SCRIPT.md) · [résumé bullets](RESUME.md).

## One-minute explanation

I built a bounded, copy-only code-review workbench with two read-only source adapters: an allowlisted local-Git reader and a read-only GitHub PR reader. Both feed an explicit serial workflow. Deterministic analyzers and an optional, single-shot online LLM supplement propose candidates; a deterministic verifier checks evidence and keeps final authority. The four specialist nodes are filters, not independent agents, and the production path has no autonomous loop. The product presents traceable draft comments rather than publishing anything, which keeps a human reviewer in control.

## Why these trade-offs

- **Offline baseline first, optional online supplement second:** predictable offline behavior and reproducible tests were more important than broad semantic coverage. `CODE_REVIEW_REVIEWER_MODE` defaults to `auto`, enabling the online supplement only when both reviewer base URL and API key are set; explicit `offline` disables it, and explicit `online` fails at `ReviewService` initialization when either is missing. When enabled, the online supplement is called once and can only add `LLM001` candidates; it cannot bypass evidence or rule checks. Trade-off: regex/heuristic rules miss deeper cross-file and language-aware defects.
- **Workflow-first, not autonomous:** named stages make SSE progress and audit traces easy to explain. The workflow is serial rather than parallel, trading throughput for determinism and simple failure boundaries. There is no autonomous production loop.
- **Read-only source access:** local Git commands are allowlisted, non-shell, and configuration-isolated; GitHub uses GET and changeset mode only. This deliberately excludes cloning, code execution, applying fixes, comments, merges, and publishing.
- **Conservative Git layout support:** v0.1 accepts only an in-repository physical `.git` directory; it also disables lazy fetch and rejects gitfiles, metadata links/reparse points, `commondir`, alternates, config includes, filters, partial-clone/promisor helpers, and external worktree/attribute/exclude redirects. This gives a boundary that can be tested, at the cost of linked-worktree, submodule, partial-clone, and custom-filter compatibility.
- **Resource limits:** 80 files, 6,000 diff lines, 1 MB/file, and 120k preview characters bound exposure and UI cost. The trade-off is incomplete coverage, represented through skipped paths and scope artifacts.
- **SQLite plus artifact files:** database records make lookup easy; JSON/JSONL/Markdown artifacts make a review inspectable without a UI. This is local runtime state, not multi-user production storage.

## What the evaluation results mean

The fixed 21-case synthetic suite passes all cases, with 1.0 literal precision/recall/F1, 1.0 severity accuracy and ±2-line localization, and zero duplicate rate; see [METRICS.md](../../METRICS.md). It validates deterministic fixtures and boundary behavior, not production GitHub PR quality.

The 20-PR DeepSeek online convenience sample reports strict useful Precision 13/31 (41.94%), semantic review-comment Recall 7/33 (21.21%), and semantic human-comment Recall 0/14 (0%). It also records 449,791 tokens and P95 latency 273.12 s; CNY cost remains **TODO** because no verified versioned price was available for the API-returned model. This is a single-date convenience sample with weak labels and one evaluator, not a production KPI. Ordinary reviews show `null` quality fields because they have no independent labels. See the [evidence register](../../docs/reference/evidence-register.md) for current verification status.

## Known limitations and next work

1. Add a consented/redacted real-PR corpus and independent labels, then report precision/recall by language and severity.
2. Add AST/data-flow analyzers and repository-aware context rather than relying chiefly on textual rules.
3. Add semantic duplicate clustering and call-site/config-flow checks; the analyzed 20-PR false positives were semantic/architecture-context failures, not line-evidence failures.
4. Add rename-aware preflight and streamed/cached object reads for very large repositories while preserving the current budgets.
5. Add opt-in telemetry for token/cost and human acceptance, with redaction and retention controls; add a versioned price row before claiming CNY cost.
6. Pin and periodically test LangGraph updates; handle real deprecation warnings rather than hiding them.

## Findings from the review pass

The most important lesson was that `shell=False` and an argument allowlist do not by themselves prevent code execution: Git may invoke a repository-configured fsmonitor hook, and Git metadata can redirect object/config access outside the repository. The implemented boundary resolves the Git binary once, overrides executable Git configuration, uses a temporary index, disables optional locks/prompts, disconnects stdin, bounds time/output, terminates the whole process tree, and rejects externalized Git metadata. In an interview I would show the malicious-repository, descendant-process, and unchanged-index regression tests rather than merely claim safety.

The same review found that aggressive secret masking can damage metric keys, paths, and exact evidence, and that using accepted findings as both prediction and truth creates meaningless 1.0 quality metrics. The final design separates schema serialization from contextual secret redaction, injects configured secrets into one sanitizer, returns `null` for unlabeled review quality, and makes evaluation fail on false positives, duplicates, bad severity, or poor localization.

A later boundary test added a fourth lesson: copying `.git/index` to a temporary file also copies Git's stat cache, so a same-size file rewritten within timestamp granularity could be treated as unchanged and missed. The fix refreshes the copied index with `git update-index --really-refresh` before collection, and a regression test asserts that call. This is a targeted fix for a real missed-review bug, not a universal filesystem guarantee.

## Common follow-ups

- **Why a Verifier instead of trusting reviewers?** Multiple detectors can overlap, and an LLM can hallucinate. The verifier checks path, line range, exact excerpt, changed-line evidence for supplemental findings, rule support, and duplicates before reporting.
- **Why not call it multi-agent?** The four specialist nodes are filters over candidates, not independent agents; the online supplement is one optional call. Calling it multi-agent would overstate the implementation.
- **What does `CODE_REVIEW_REVIEWER_MODE` do?** `auto` (default) enables the supplement only when both reviewer URL and key are set; `offline` never constructs or calls it; `online` requires both and fails fast at service initialization when either is missing. It never turns the workflow into an autonomous loop.
- **How do you reduce false positives?** Restrict the scope, prefer AST rules where possible, require actionable evidence, suppress test-gap when the repository tree is incomplete, and measure precision on independently labeled data rather than self-labeling.
- **Why not auto-fix or post comments?** A safe first version optimizes decision support. Copy-only drafts keep repository and social side effects under human control while evidence quality is still being measured.
- **How would you scale it?** Queue reviews, separate immutable snapshot storage from workers, cache object metadata, parallelize independent specialists with deterministic merge order, and add a consented versioned real-PR evaluation corpus.
- **What would you do differently?** Build the independent labeled sample before model upgrades, make the online/offline path explicit in results and UI, and separate schema serialization from secret redaction from the start.

# Interview discussion guide

English | [简体中文](INTERVIEW.zh-CN.md)

## One-minute explanation

I built a bounded code-review assistant with two source adapters: an allowlisted local-Git reader and a read-only GitHub PR reader. Both feed a visible LangGraph pipeline, but deterministic rules and an evidence verifier decide the final findings. The product presents traceable draft comments rather than publishing anything, which keeps a human reviewer in control.

## Why these trade-offs

- **Rules first, optional LLM second:** predictable offline behavior and reproducible tests were more important than broad semantic coverage. The online supplement can add a candidate only; it cannot bypass evidence/rule checks. Trade-off: regex/heuristic rules miss deeper cross-file and language-aware defects.
- **Small, explicit graph:** named stages make SSE progress and audit traces easy to explain. It is serial rather than parallel, trading throughput for determinism and simple failure boundaries.
- **Read-only source access:** local Git commands are allowlisted, non-shell and configuration-isolated; GitHub uses GET and changeset mode only. This deliberately excludes cloning, code execution, applying fixes, comments, merges, and publishing.
- **Conservative Git layout support:** v0.1 accepts only an in-repository physical `.git` directory; it also disables lazy fetch and rejects gitfiles, metadata links/reparse points, `commondir`, alternates, config includes, filters, partial-clone/promisor helpers and external worktree/attribute/exclude redirects. This gives a boundary that can be tested, at the cost of linked-worktree, submodule, partial-clone and custom-filter compatibility.
- **Resource limits:** 80 files, 6,000 diff lines, 1 MB/file, and 120k preview characters bound exposure and UI cost. The trade-off is incomplete coverage, represented through skipped paths and scope artifacts.
- **SQLite plus artifact files:** database records make lookup easy; immutable-ish JSON/JSONL/Markdown artifacts make a review inspectable without a UI. This is local runtime state, not multi-user production storage.

## What the offline result means

The fixed synthetic 21-case suite passes all cases, with 1.0 literal precision/recall/F1, 1.0 severity accuracy and ±2-line localization, and zero duplicate rate; see `METRICS.md`. It validates deterministic fixtures and boundary behavior, not production GitHub PR quality. The 20-PR DeepSeek online convenience sample reports strict useful Precision 41.94% and semantic comment Recall 21.21%, but it is not a production KPI; representative labels, maintainer acceptance, and verified CNY cost remain TODO. Ordinary reviews show `null` quality fields because they have no independent labels.

## Known limitations and next work

1. Add a consented/redacted real-PR corpus and independent labels, then report precision/recall by language and severity.
2. Add AST/data-flow analyzers and repository-aware context rather than relying chiefly on textual rules.
3. Add rename-aware preflight and streamed/cached object reads for very large repositories while preserving the current budgets.
4. Add opt-in telemetry for token/cost and human acceptance, with redaction and retention controls.
5. Pin and periodically test LangGraph updates; handle any real deprecation warnings rather than hiding them.

## Findings from the final review

The most important lesson was that `shell=False` and an argument allowlist do not by themselves prevent code execution: Git may invoke a repository-configured fsmonitor hook, and Git metadata can redirect object/config access outside the repository. The implemented boundary resolves the Git binary once, overrides executable Git configuration, uses a temporary index, disables optional locks/prompts, disconnects stdin, bounds time/output, terminates the whole process tree, and rejects externalized Git metadata. In an interview I would show the malicious-repository, descendant-process and unchanged-index regression tests rather than merely claim safety.

The same review found that aggressive secret masking can damage metric keys, paths and exact evidence, and that using accepted findings as both prediction and truth creates meaningless 1.0 quality metrics. The final design separates schema serialization from contextual secret redaction, injects configured secrets into one sanitizer, returns `null` for unlabeled review quality, and makes Eval fail on false positives, duplicates, bad severity or poor localization.

## Common follow-ups

- **Why Verifier instead of trusting reviewers?** Multiple detectors can overlap, and an LLM can hallucinate. Verifier checks path/line/evidence against supplied source, requires changed-line evidence for supplemental findings, calibrates severity and deduplicates before reporting.
- **How do you reduce false positives?** Restrict the scope, prefer AST rules where possible, require actionable evidence, suppress test-gap when the repository tree is incomplete, and measure precision on independently labeled data rather than self-labeling.
- **Why not auto-fix or post comments?** A safe first version optimizes decision support. Copy-only drafts keep repository and social side effects under human control while evidence quality is still being measured.
- **How would you scale it?** Queue reviews, separate immutable snapshot storage from workers, cache object metadata, parallelize independent specialists with deterministic merge order, and add a consented versioned real-PR evaluation corpus.

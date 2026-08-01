# Interview discussion guide

## One-minute explanation

I built a bounded code-review assistant with two source adapters: an allowlisted local-Git reader and a read-only GitHub PR reader. Both feed a visible LangGraph pipeline, but deterministic rules and an evidence verifier decide the final findings. The product presents traceable draft comments rather than publishing anything, which keeps a human reviewer in control.

## Why these trade-offs

- **Rules first, optional LLM second:** predictable offline behavior and reproducible tests were more important than broad semantic coverage. The online supplement can add a candidate only; it cannot bypass evidence/rule checks. Trade-off: regex/heuristic rules miss deeper cross-file and language-aware defects.
- **Small, explicit graph:** named stages make SSE progress and audit traces easy to explain. It is serial rather than parallel, trading throughput for determinism and simple failure boundaries.
- **Read-only source access:** local Git commands are allowlisted and non-shell; GitHub uses GET. This deliberately excludes cloning, code execution, applying fixes, comments, merges, and publishing.
- **Resource limits:** 80 files, 6,000 diff lines, 1 MB/file, and 120k preview characters bound exposure and UI cost. The trade-off is incomplete coverage, represented through skipped paths and scope artifacts.
- **SQLite plus artifact files:** database records make lookup easy; immutable-ish JSON/JSONL/Markdown artifacts make a review inspectable without a UI. This is local runtime state, not multi-user production storage.

## What the offline result means

The current synthetic 21-case suite passes all cases. Literal precision is 0.5625, recall 1.0, and F1 0.72; see `METRICS.md`. It validates the labeled fixtures and boundary behavior, not production GitHub PR quality. Real PR precision/recall, online quality, human acceptance, token use, and CNY cost are TODO.

## Known limitations and next work

1. Add a consented/redacted real-PR corpus and independent labels, then report precision/recall by language and severity.
2. Add AST/data-flow analyzers and repository-aware context rather than relying chiefly on textual rules.
3. Replace the historical blob size/read sequence with a streamed, cached, fully budgeted implementation for large repositories.
4. Add opt-in telemetry for token/cost and human acceptance, with redaction and retention controls.
5. Pin and periodically test LangGraph updates; handle any real deprecation warnings rather than hiding them.

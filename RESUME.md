# Resume-ready project description

**Code Review Agent — Python, FastAPI, LangGraph, Vue, TypeScript, SQLite**

- Built a copy-only code-review workbench that collects bounded local-Git changes or read-only GitHub pull-request snapshots, produces evidence-backed draft comments, and persists traces/artifacts for audit.
- Designed an explicit LangGraph review flow with deterministic analyzers, optional OpenAI-compatible candidate supplementation, and a verifier that remains the final authority for evidence and deduplication.
- Added local path/ref allowlists, non-shell Git invocation, 80-file/6,000-diff-line/1-MB-file limits, SSE progress, and a Vue review UI; the workflow has no code execution, apply, comment-posting, merge, or publishing path.
- Created a 21-case synthetic offline evaluation: 100% case and boundary pass rate, 1.00 literal recall, and 0.72 literal F1. Scope note: these are synthetic fixtures, not live-PR or human-acceptance metrics.

Do not claim measured live GitHub precision/recall, online model quality, reviewer acceptance, token usage, or CNY cost until that data exists.

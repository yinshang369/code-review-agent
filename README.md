# Code Review Agent

An evidence-led, copy-only code-review workbench for bounded local Git changes and GitHub pull requests. It produces verified findings, Markdown draft comments, an auditable workflow trace, SQLite records, and review artifacts; it never executes reviewed code, modifies repositories, posts comments, or publishes a pull-request review.

The checked-in offline baseline contains 21 synthetic cases and passed every case. Its literal precision is 56.25%, recall is 100%, and F1 is 72.00%; see [METRICS.md](METRICS.md) and [`eval_results/offline_baseline.json`](eval_results/offline_baseline.json). These are synthetic rule-fixture results, not a claim about live GitHub or human-review performance.

## Quick start

Requires Python 3.12+, Git, Node.js, and npm.

```powershell
python -m pip install -e .[dev]
npm --prefix frontend ci
Copy-Item .env.example .env
```

Set `CODE_REVIEW_ALLOWED_ROOTS` in `.env` to the parent directory of repositories you intend to inspect. Separate multiple roots with `;` on Windows or `:` on POSIX; do not use an overly broad directory. `CODE_REVIEW_RUNTIME_ROOT` controls the shared SQLite/artifact directory for both CLI and API. Leave reviewer settings blank for deterministic offline operation. GitHub PR reading additionally needs a least-privilege `GITHUB_TOKEN` with access to the target repository.

Start both local servers (when a PID file exists, the script first runs its strict identity-checked stop and refuses to continue if that file cannot be safely cleared; it then rejects externally occupied TCP ports, checks dependencies and imports the local `src` package, and waits for matching backend and Vite-proxied `/health` responses from a fresh random `CODE_REVIEW_INSTANCE_ID` before recording their PID, executable path, UTC start time, fixed role, port, and instance ID):

```powershell
.\scripts\Start-CodeReviewAgent.ps1
```

Open `http://127.0.0.1:5173`. Vite proxies `/health`, `/reviews`, `/repositories`, and `/evaluations` to the `VITE_API_TARGET` supplied by the start script (default `http://127.0.0.1:8000`; it follows `-BackendPort`). Stop only processes whose current executable path and UTC start time exactly match the PID record; a mismatch is warned about and retained rather than terminated:

```powershell
.\scripts\Stop-CodeReviewAgent.ps1
```

The FastAPI schema is also available at `http://127.0.0.1:8000/docs`.

## Use it

CLI local changeset, including uncommitted work (the default):

```powershell
$env:CODE_REVIEW_ALLOWED_ROOTS = 'E:\projects'
python -m code_review_agent review local E:\projects\my-repo --mode changeset
```

CLI comparison between two local commits:

```powershell
python -m code_review_agent review local E:\projects\my-repo --base main --head HEAD --no-uncommitted --mode combined
```

CLI GitHub PR (read-only):

```powershell
$env:GITHUB_TOKEN = 'set-this-in-your-shell-not-in-source-control'
python -m code_review_agent review github https://github.com/owner/repository/pull/42 --mode changeset
```

`maintenance` is supported for local repositories only. GitHub sources accept `changeset` or `combined`; they make authenticated GET requests only.

### HTTP and SSE

`POST /reviews` and `POST /reviews/stream` accept the same JSON request. `source` is a discriminated object and extra fields are rejected.

```json
{
  "source": {"kind": "local", "path": "E:\\projects\\my-repo"},
  "mode": "changeset",
  "focus_categories": ["correctness", "security", "maintainability", "testing"],
  "base_ref": null,
  "head_ref": null,
  "uncommitted": true
}
```

For GitHub use `{"kind":"github","url":"https://github.com/owner/repository/pull/42"}` and omit local revisions. The stream sends zero or more `progress` events, then exactly one terminal `result` event. A completed result includes `id`, `status`, `repository`, `mode`, `findings`, `rejected`, `draft_comments`, `metrics`, `trace`, `reviewed_file_count`, `diff_line_count`, `risk_counts`, `risk_files`, `maintenance_debt`, and bounded `diff_preview`. Failed reviews return `status: "failed"` plus `error` and an empty `findings` list.

Other endpoints:

- `GET /health`
- `GET /reviews/{review_id}`
- `GET /reviews/{review_id}/draft-comments`
- `GET /reviews/{review_id}/trace` (returns `{"events": [...]}`)
- `POST /repositories/local/validate` with `{"path":"..."}`
- `POST /evaluations` (no request body; writes `runtime/evaluation.json`)

## Artifacts and safety boundaries

Each review creates `runtime/artifacts/{id}/` containing `scope.json`, `diff.patch`, `findings.jsonl`, `verifier.json`, `draft_review.md`, `metrics.json`, `trace.jsonl`, and `result.json`; SQLite metadata is in `runtime/reviews.sqlite`. Runtime data may contain repository snippets and is ignored by Git.

The local provider resolves paths beneath configured roots, uses an allowlisted non-shell Git command subset, rejects unsafe refs/path traversal, skips binaries/generated/vendor paths, and enforces 80 files, 6,000 diff lines, and 1,000,000 bytes per file. The UI preview is capped at 120,000 characters. GitHub reads metadata, trees, and file patches but does not clone, write, comment, apply, merge, or publish. The optional online reviewer can only add candidates; the deterministic verifier keeps final authority.

Historical blob reads are guarded by a size check before `git show`. This avoids reading oversized historical blobs but remains a capacity/performance debt: metadata and blob availability can change between the checks, and large repositories need stronger streaming/caching design. Rules are deliberately regex/heuristic oriented, so they have language and context limitations; treat findings as drafts for human review.

## Evaluate and verify

The evaluation dataset is synthetic and non-executing. It covers rule labels plus prompt-injection, local traversal, GitHub upstream failure, and SSE ordering boundaries.

```powershell
python -m code_review_agent evaluation --output eval_results/offline_baseline.json
python -m pytest
python -m compileall -q src tests
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit
```

`offline_baseline.json` is a preserved fresh run for this revision; timing varies by machine. Real GitHub PR precision/recall, online LLM quality, human acceptance, token use, and actual CNY cost are TODO because they have not been measured.

## Project notes

See [ARCHITECTURE.md](ARCHITECTURE.md) for system design, [INTERVIEW.md](INTERVIEW.md) for trade-offs, [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for a three-minute walkthrough, and [RESUME.md](RESUME.md) for constrained, honest résumé bullets.

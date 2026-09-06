# Code Review Agent

English | [简体中文](README.zh-CN.md)

An evidence-led, copy-only code-review workbench for bounded local Git changes and GitHub pull requests. It produces verified findings, Markdown draft comments, an auditable workflow trace, SQLite records, and review artifacts; it never executes reviewed code, modifies repositories, posts comments, or publishes a pull-request review.

The checked-in offline baseline contains 21 synthetic rule and boundary cases. All cases pass; literal precision, recall, and F1 are 1.00 on that fixed set. See [METRICS.md](METRICS.md) and [`eval_results/offline_baseline.json`](eval_results/offline_baseline.json). These are synthetic fixture results, not claims about live GitHub PRs, online-model quality, or human adoption.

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

`maintenance` and `combined` are supported for local repositories only. GitHub v0.1 accepts `changeset` only and makes authenticated GET requests only.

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

Local input modes are exclusive: a working-tree request uses `uncommitted=true` with no refs; a historical request uses `uncommitted=false` with both refs. For GitHub use `{"kind":"github","url":"https://github.com/owner/repository/pull/42"}` with `mode="changeset"` and omit all local options. The stream sends zero or more `progress` events, then exactly one terminal `result` event. A completed result includes `id`, `status`, `repository`, `mode`, `findings`, `rejected`, `draft_comments`, operational `metrics`, `trace`, `reviewed_file_count`, `diff_line_count`, `risk_counts`, `risk_files`, `maintenance_debt`, and bounded `diff_preview`. Failed reviews return `status: "failed"` plus `error` and an empty `findings` list.

Other endpoints:

- `GET /health`
- `GET /reviews/{review_id}`
- `GET /reviews/{review_id}/draft-comments`
- `GET /reviews/{review_id}/trace` (returns `{"events": [...]}`)
- `POST /repositories/local/validate` with `{"path":"..."}`
- `POST /evaluations` (no request body; writes `runtime/evaluation.json`)

## Artifacts and safety boundaries

Reviewed code is data and is never executed. The local Git boundary resolves one absolute Git executable at provider construction, strips inherited `GIT_*` variables, disables system/global config, forces `core.fsmonitor=false`, an empty trusted hooks directory and no external diff, disconnects stdin, caps combined output, enforces timeouts, terminates the process tree (Windows Job Object or POSIX process group), and performs all commands against a temporary index copy so the repository index is not refreshed.

Each review creates `runtime/artifacts/{id}/` containing `scope.json`, `diff.patch`, `findings.jsonl`, `verifier.json`, `draft_review.md`, `metrics.json`, `trace.jsonl`, and `result.json`; SQLite metadata is in `runtime/reviews.sqlite`. Runtime data may contain repository snippets and is ignored by Git.

The local provider resolves paths beneath configured roots, uses an allowlisted non-shell Git command subset, rejects unsafe refs/path traversal, preflights changed paths, and reads diffs one path at a time. The first 80 candidate paths consume the file budget even when later skipped, so no 81st candidate triggers blob metadata or content reads. It checks target and base-side deletion blobs, enforces 6,000 diff lines, a cumulative diff-byte budget, and 1,000,000 bytes per file, and skips binaries/generated/vendor paths. The UI preview is capped at 120,000 characters. GitHub reads metadata, trees, and file patches but does not clone, write, comment, apply, merge, or publish. The optional online reviewer can only add candidates; the deterministic verifier keeps final authority.

For a provable v0.1 boundary, a local source must use a physical `.git` directory inside the repository. Gitfiles (including linked worktrees and submodules), Git metadata symlinks/reparse points, `commondir`, `config.worktree`, object alternates, `include`/`includeIf`, modern or legacy dotted executable filters, partial-clone/promisor or external-helper configuration, and config that redirects worktree/attributes/excludes are rejected. Every Git invocation also sets `GIT_NO_LAZY_FETCH=1`. Supporting those layouts safely is future work, not an implicit compatibility claim.

Persistence uses one configured `SecretSanitizer`: schema keys, paths, identifiers and ordinary evidence remain exact, while Authorization values, contextual assignments, known provider prefixes and configured GitHub/OpenAI secrets are redacted in SQLite, API results and artifacts. Rules remain deliberately AST/regex/heuristic oriented, so they have language and context limitations; treat findings as drafts for human review.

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

The latest Windows verification completed 132 Python tests with 1 POSIX-only skip, 9 frontend tests, the production build, and an npm high-severity audit with zero reported vulnerabilities. Start/stop smoke verification also checked backend health, frontend HTTP 200, process termination, and PID-file cleanup.

`offline_baseline.json` is a preserved fresh run for this revision; timing varies by machine. Ordinary reviews deliberately return `null` for precision/recall/F1, severity, localization and test-gap quality because they have no independent truth. The Evaluation tab explicitly runs `POST /evaluations`. A 20-PR DeepSeek online convenience-sample evaluation is recorded in [`eval_results/real_pr_online_deepseek_20.md`](eval_results/real_pr_online_deepseek_20.md); it reports strict useful Precision 41.94%, semantic comment Recall 21.21%, 449,791 tokens, and P95 latency 273.12 s. Those are not production KPIs: representative labels, maintainer acceptance, and verified CNY pricing remain TODO.

## Project notes

See [ARCHITECTURE.md](ARCHITECTURE.md) for system design, [INTERVIEW.md](INTERVIEW.md) for trade-offs, [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for a three-minute walkthrough, and [RESUME.md](RESUME.md) for constrained, honest résumé bullets. Chinese translations are available as `*.zh-CN.md` beside each document.

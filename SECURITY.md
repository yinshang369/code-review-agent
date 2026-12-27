# Security Policy

Code Review Agent is a local, single-user, copy-only review workbench. It is a
teaching and portfolio project, not a hardened multi-tenant service. This page
describes the security boundary, how to report a problem, and what is
explicitly out of scope.

## Reporting a vulnerability

Please report suspected vulnerabilities privately through GitHub's **Security
Advisories / private vulnerability reporting** for this repository. Do not open
a public issue containing a token, a real repository path or source snippet,
or step-by-step exploitation details.

Include the affected commit or version, the component (local Git provider,
GitHub provider, HTTP/SSE API, frontend, scripts, optional online reviewer),
the impact, and a minimal reproduction using synthetic data. Redact API keys,
GitHub tokens, private code, and personal paths. If you believe a credential
has been exposed, revoke it first and say so in the report; do not paste it.

This is a volunteer project with no bug-bounty program and no guaranteed
response SLA. Reports are handled on a best-effort basis. Current verification
evidence and known limitations are in
[`docs/reference/evidence-register.md`](docs/reference/evidence-register.md);
measurement boundaries are in [`METRICS.md`](METRICS.md).

## Supported scope

Security fixes target the current `main` branch and the current v0.1
implementation. There is no supported production deployment, no long-term
support branch, and no claim that older snapshots remain patched.

The review path is intentionally read-only and copy-only:

- Reviewed code is treated as untrusted data. It is not executed by the
  service, analyzers, verifier, or frontend.
- The local provider resolves one trusted absolute Git executable, strips
  inherited `GIT_*` variables, disables system/global config, hooks,
  fsmonitor and external diff, uses a temporary index copy, bounds output and
  time, and terminates the process tree on timeout.
- GitHub support performs authenticated `GET` requests only; it does not
  clone, write, comment, apply, merge, or publish.
- The UI and API expose no auto-fix, auto-comment, merge, or publish action.
  Draft comments are copy-only.
- The optional online reviewer can only add `LLM001` candidates. The
  deterministic verifier remains the final authority for evidence, location,
  rule support and deduplication.

## Online reviewer data flow

The default is offline. When the optional reviewer is enabled with an
OpenAI-compatible base URL and API key (or an explicit online mode), bounded
source snippets and patches from the review snapshot are sent to that
provider to request candidate findings. The provider's own retention,
logging, training and data-processing terms apply.

Do not enable online review for confidential repositories, customer data, or
secrets unless you are authorized to send that material to the selected
provider. Keep API keys in environment variables or a secret manager; never
commit `.env`, paste a key into an issue, or put a key in a URL. The service
redacts configured secrets from persisted artifacts, SQLite and API results
on a best-effort basis, but this is not a general data-loss-prevention
system. Run offline when in doubt.

## Git layout limitations

For the v0.1 containment proof, a local source must contain a physical `.git`
directory inside the repository. Linked worktrees, submodules, `.git`
gitfiles, Git metadata symlinks/reparse points, `commondir`, object
alternates, `config.worktree`, config includes, executable filters,
partial-clone/promisor settings and external helpers are rejected rather than
silently supported. This is a deliberate compatibility boundary; supporting
those layouts safely requires a broader containment design and regression
suite.

## Known non-goals and residual risk

- No authentication, authorization, TLS or multi-tenant isolation is built in.
  The provided start scripts bind localhost and are intended for a single
  local user; do not expose the backend or Vite dev server to an untrusted
  network.
- The start/stop scripts are Windows PowerShell helpers. Linux/macOS smoke
  coverage is not provided by those scripts.
- Findings are heuristic drafts. The deterministic analyzer and optional
  model can miss defects and can produce false positives; prompt injection
  and semantically wrong model descriptions remain possible. Human review is
  required before using a draft.
- The secret sanitizer is contextual and pattern-based, not a guarantee
  against every secret format.
- Dependency advisories change over time. CI runs `npm audit` for high and
  critical findings, but no static "zero vulnerabilities" claim should be
  treated as permanent. Report a dependency concern privately if it could
  affect users.
- The 20-PR online evaluation is a convenience sample, not a security or
  quality certification. See [`METRICS.md`](METRICS.md).

If you find a gap in these boundaries, please report it privately rather than
assuming the current behavior is intentional.

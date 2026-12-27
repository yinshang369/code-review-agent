# Verification

English | [简体中文](VERIFICATION.zh-CN.md)

This page orients readers to the current verification record. It does not
duplicate test counts or claim a release status on its own. The authoritative
commands, environment, results, failures and residual risks are in the
[evidence register](docs/reference/evidence-register.md).

## Current status

The offline deterministic path, frontend tests/build/audit, course labs,
documentation checks and the local Windows start/stop smoke have been run on
Windows. The CI workflow is checked in at
[`.github/workflows/ci.yml`](.github/workflows/ci.yml), including a Windows
smoke job; at capture time it had not run on GitHub yet. Check the repository
Actions page for the current run. No live LLM or GitHub API calls were made
for the current evidence.

## What is verified

- The full Python test suite, Python bytecode compilation and the fixed
  21-case offline evaluation on the current working tree; the deterministic
  evaluation fields match the checked-in baseline with latency ignored.
- The frontend test suite, production build, and both full and production-only
  npm audits at high/critical severity.
- The offline course labs (01, 02 and 05) and the Lab 02 test suite.
- Relative Markdown links/images, code-fence pairing, bilingual structure and
  required chapter pairs through the repository check scripts.
- The local Windows start/stop smoke: health checks, matching instance ID, PID
  cleanup and port release (the CI smoke job has not run on GitHub yet).
- The security model described in [SECURITY.md](SECURITY.md): reviewed code
  is treated as data, the review path is read-only/copy-only, and the
  deterministic verifier remains authoritative.

Exact counts and command output belong in the evidence register; they are not
copied here so this page does not become a second, stale source of numbers.

## What is not verified

- A successful GitHub Actions run. The workflow (including the Windows smoke
  job) has been added, but at capture time it had not run on GitHub.
- Linux start/stop smoke. The provided scripts are Windows PowerShell; Linux
  smoke is not provided by them.
- A fresh live-provider run. The 20-PR DeepSeek report is a historical
  convenience sample; its runner, raw responses and pinned PR commit SHAs are
  not in this repository.
- Production quality, representative precision/recall, full-defect recall,
  maintainer acceptance, production latency or actual CNY cost.
- Rendering of Mermaid diagrams and availability of external URLs. The local
  documentation scripts check structure and relative targets only.

## Measurement boundaries

Read [METRICS.md](METRICS.md) before quoting any number. The 21-case synthetic
baseline is a regression fixture, not evidence about real repositories. The
20-PR online sample is a single-date convenience sample with weak labels,
bot-authored comments and a single adjudicator. Its semantic comment recall
is not full-defect recall, and full-defect recall remains undefined. Verified
CNY cost remains TODO until a versioned price is available.

## Security

See [SECURITY.md](SECURITY.md) for reporting, the read-only/copy-only boundary,
the online-provider data flow, the supported physical-`.git` layout and known
non-goals. The project does not claim to be absolutely secure or suitable as
a multi-tenant service. When the optional online reviewer is configured,
bounded source snippets are sent to the provider; do not enable it for
confidential material without authorization.

## Historical records

Old delivery reports and implementation plans are archived under
[`docs/archive/`](docs/archive/README.md). They preserve old test counts,
old baseline values and old "zero vulnerabilities" claims that are superseded
and must not be cited as current evidence. [TODO.md](TODO.md) is intentionally
a short pointer, not a second verification log.

## Reproduce

Use the commands in the evidence register from the repository root with Python
3.12 and Node 24. Setup and scope are in [README.md](README.md); the course and
labs start at [course/README.md](course/README.md). The CI workflow runs the
same Python, frontend and documentation checks on Ubuntu, plus Python on
Windows.

## Open items

- Commit and run the CI workflow, including the Windows smoke job; address any
  first-run environment issues.
- Re-run the documentation checks after concurrent course edits before merge.
- Keep audit snapshots dated; do not treat a zero-vulnerability snapshot as a
  permanent claim.
- Improve online-evaluation reproducibility (runner, raw redacted outputs,
  pinned commits, second adjudicator) before making stronger quality claims.

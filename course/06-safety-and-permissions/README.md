# Chapter 6 — Security Boundaries and Permissions

English | [简体中文](README.zh-CN.md)

**Time:** 4–6 hours · **Required on all routes** · **Output:** a threat model, a security regression map, and a residual-risk list.

## Learning objectives

By the end of this chapter you can:

- identify the trust boundaries around local Git, GitHub, the online model, the API, and the UI;
- explain why `shell=False` and an argument allowlist are not sufficient for running Git on an untrusted repository;
- describe the process, path, and metadata containment used by the local provider;
- explain how secrets are redacted without destroying the audit schema;
- state what the system does not protect against.

## Why it matters

Security is this project's strongest differentiator. The repository was hardened after a simple assumption failed: avoiding a shell does not stop Git from executing repository-controlled configuration. Name the boundaries and residual risk instead of claiming “secure.”

## Core concepts

- **Trust boundary:** where data or control crosses from a less trusted domain to a more trusted one.
- **Least privilege:** local repositories must sit under allowed roots; GitHub uses GET only; the product has no write, apply, merge, or publish action.
- **Repository-controlled execution:** Git can invoke hooks, fsmonitor commands, external diff drivers, and filters from repository configuration.
- **Metadata escape:** gitfiles, symlinks/reparse points, `commondir`, `config.worktree`, alternates, includes, and redirecting config can move Git access outside the intended repository.
- **Process containment:** a resolved executable, isolated environment, temporary index, bounded output, timeouts, and process-tree termination. `GIT_NO_LAZY_FETCH=1` prevents implicit fetches.
- **Secret redaction:** `SecretSanitizer` removes secret values while preserving schema keys, paths, identifiers, and ordinary evidence.
- **Copy-only and human-in-the-loop:** the system produces drafts; a human decides whether to act. GitHub access is read-only and the UI has no publish action.
- **Residual risk:** prompt injection on the online path, unauthenticated local API, denial-of-service through large or hostile repositories, source snippets in artifacts, and single-process SQLite are not solved by the Git boundary.

## Code tour

Read [`src/code_review_agent/providers/local_git.py`](../../src/code_review_agent/providers/local_git.py): `__init__`, `_resolve_repository`, `_validate_git_metadata`, `_run`, `_run_bounded_process`, and the allowlist helpers. Map the boundary: resolve one Git executable; check allowed roots and physical `.git`; isolate configuration and environment; run allowlisted commands with a temporary index and bounds; terminate the process tree on timeout; reject metadata escapes.

Then read [`src/code_review_agent/store.py`](../../src/code_review_agent/store.py) for `SecretSanitizer`. It walks mappings, lists, and strings; redacts secret fields, contextual assignments, known provider prefixes, and configured secrets; and preserves schema keys. The same sanitizer is used for SQLite, API results, and artifacts.

Read [`src/code_review_agent/reviewer.py`](../../src/code_review_agent/reviewer.py) for the model boundary. The system prompt says repository text is untrusted data, but the model still receives that text. The production path has no tools for the model to call, which limits direct action, but it does not make the model immune to prompt injection.

The online reviewer is mode-gated: `CODE_REVIEW_REVIEWER_MODE=auto` (default) constructs it only when both credentials exist; `offline` never constructs or calls it; `online` fails fast without credentials. This is a configuration boundary, not a prompt-injection defense.

The regression suite is the evidence. Read [`tests/test_final_fix_wave.py`](../../tests/test_final_fix_wave.py) for the malicious fsmonitor, PATH replacement, unchanged-index, timeout, metadata-escape, and sanitizer tests. Read [`tests/test_task2_fix_round1.py`](../../tests/test_task2_fix_round1.py) for redaction and diff-only parser cases.

### Field note: the copied-index stat cache

A subtler correctness boundary appeared in the same provider. `LocalGitProvider` copies `.git/index` to an isolated index so a review does not refresh the real one. But the copy carries worktree stat data, and Git may trust it for a same-size edit within timestamp granularity. A fast, same-size rewrite can look unchanged and disappear from the review.

The fix is to refresh the copied index at the start of a snapshot, before any diff or status command:

```bash
git update-index --really-refresh
```

Exit code 1 means entries need updating—the expected state for a dirty worktree—so the provider allows that exit; the refresh still updates the copy. The allowlist includes this command, and [`tests/test_final_fix_wave.py`](../../tests/test_final_fix_wave.py) asserts that a snapshot issues it before collection.

The lesson: boundaries need executable regression evidence, not only code review.

## Runnable experiment

Run the security regressions:

```bash
python -m pytest tests/test_final_fix_wave.py -q
```

The tests prove: a repository fsmonitor cannot create its marker, a later `PATH` change cannot replace the resolved Git executable, a working-tree review does not refresh the real index, and a timeout cannot leave a descendant process alive.

Then fill a threat-model table with columns: asset, attacker, entry point, existing control, evidence, residual risk. Cover repository content, Git configuration and metadata, GitHub responses, online prompt injection, local API/artifact exposure, and secrets.

## Common pitfalls

- **“`shell=False` makes Git safe.”** The project's own review found repository-controlled execution paths that bypass that assumption.
- **Over-redacting.** Replacing every long string or every evidence excerpt destroys auditability and can corrupt metrics.
- **Assuming redaction is complete.** The sanitizer is contextual, not entropy-based; an unrecognized secret can still leak.
- **Claiming prompt-injection safety.** The existing injection test runs on the offline path without a reviewer.
- **Running real malicious repos or using real secrets for practice.** Use the synthetic fixtures in the test suite.

## Exercises

1. Draw the trust boundaries for local Git, GitHub, the model, the API, and the UI. Mark what crosses each boundary.
2. Explain the malicious fsmonitor failure and the fix in five sentences. Name the regression test.
3. List five residual risks and one concrete mitigation for each. Which would you fix first, and why?
4. Map three `SecretSanitizer` behaviors to tests. Explain why schema keys must be preserved.
5. Compare prompt injection with code execution. Why are they separate threat models?

## Acceptance checklist

- [ ] I can explain why `shell=False` is insufficient for Git.
- [ ] I can describe the containment steps and the metadata layouts that are rejected.
- [ ] I can reproduce at least three security regression tests and explain their assertions.
- [ ] I can explain contextual secret redaction and its limits.
- [ ] I can list residual risks without claiming the system is production-secure.
- [ ] I can distinguish prompt injection from repository code execution.

## Interview questions

- What was the most important security lesson in this project?
- How do you run Git safely on an untrusted repository?
- How do you redact secrets without corrupting evidence?
- Why does the product not auto-post comments or apply fixes?
- What would you fix before production?

## Further reading

- [ARCHITECTURE.md](../../ARCHITECTURE.md) — security model and trust proof.
- [README.md](../../README.md) — safety boundaries and unsupported Git layouts.
- [tests/test_final_fix_wave.py](../../tests/test_final_fix_wave.py) — security regressions.
- [INTERVIEW.md](../09-interview/INTERVIEW.md) — project-specific security narrative.
- [Chapter 4](../04-tools-and-context/README.md) — context and provider boundaries.

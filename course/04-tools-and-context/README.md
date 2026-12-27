# Chapter 4 — Bounded Tools and Context

English | [简体中文](README.zh-CN.md)

**Time:** 4–5 hours · **Required on all routes** · **Output:** a scope and budget inspection, a skipped-file explanation, and a context trade-off note.

## Learning objectives

By the end of this chapter you can:

- explain how local Git and GitHub sources become a bounded `RepositorySnapshot`;
- describe path, ref, and Git-layout boundaries and why they exist;
- read unified diffs and reason about changed lines, hunks, and test indexes;
- explain the 80-file, 6,000-line, 1 MB, and 120k-preview limits and their trade-offs;
- treat repository content as untrusted data and state the limits of the prompt-injection tests.

## Why it matters

Context is where most LLM demos quietly fail. A model cannot review code it never sees, but sending an entire repository is slow, expensive, and unsafe. A real agent needs tools that return enough evidence while respecting permissions, size limits, and untrusted input.

The review workbench makes this concrete. `LocalGitProvider` and `GitHubProvider` produce a snapshot; the snapshot is bounded; skipped paths are recorded; an incomplete test index suppresses unsupported test-gap conclusions. Those details are exactly what separates a demo from an engineering system.

## Core concepts

- **Tool contract:** a read-only adapter with explicit inputs, outputs, and failure modes. The providers return a `RepositorySnapshot`, not arbitrary file access.
- **Least privilege:** local paths must sit under configured allowed roots; GitHub access uses GET only and supports changeset mode only.
- **Path and ref boundaries:** paths are resolved and checked; refs reject unsafe syntax; local Git layout must be a physical `.git` directory inside the repository.
- **Diff and hunk:** a changed file carries a unified patch and hunk metadata. Analyzers need changed lines to place findings on the new side.
- **Budget:** 80 candidate files, 6,000 diff lines, 1,000,000 cumulative diff bytes, 1,000,000 bytes per file, and a 120,000-character UI preview. Binary, generated, vendor, distribution, compressed, minified, and sourcemap files are skipped.
- **Test index completeness:** test-path discovery is capped at 81 records. If the index is incomplete, `TEST001` conclusions are suppressed.
- **Untrusted content:** repository text is data. It can contain instructions aimed at a model; the system must not follow them.

## Code tour

Start with [`src/code_review_agent/providers/local_git.py`](../../src/code_review_agent/providers/local_git.py). Read the constants, `snapshot`, `_resolve_repository`, `_validate_git_metadata`, and `_collect_changeset` before going deeper. The provider resolves the repository, checks allowed roots and metadata, resolves refs, preflights changed paths, reads diffs one path at a time, and records skipped paths. The security details are chapter 6's focus; here, focus on what enters the snapshot and what is left out.

Read [`src/code_review_agent/providers/github.py`](../../src/code_review_agent/providers/github.py). It validates a standard PR URL, fetches metadata and a tree, paginates files, applies size and path filters, and supports only `changeset` mode. It does not clone, write, comment, or merge.

[`src/code_review_agent/diff_parser.py`](../../src/code_review_agent/diff_parser.py) shows how patches and hunks are parsed. In [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py), `_snapshot`, `_hydrate_local_text`, `_available_test_paths`, and `_bounded_diff_preview` show how providers are composed and where additional limits apply.

The optional online reviewer is mode-gated: `CODE_REVIEW_REVIEWER_MODE=auto` (default) uses it only with both credentials; `offline` never constructs it; `online` fails fast without credentials. It reads the bounded snapshot, adds only `LLM001` candidates, and cannot bypass the verifier.

## Runnable experiment

Run [Lab 01](../../course/labs/01-baseline.md) and inspect `scope.json`, `diff.patch`, and the printed trace. Identify the changed paths and the test paths. Then run the provider tests:

```bash
python -m pytest tests/test_local_git_provider.py tests/test_github_provider.py -q
```

Look for tests that cover working-tree and historical snapshots, untracked files, maintenance mode, size and line limits, path traversal, GitHub tree truncation, and deleted-file sizes. Read the assertions, not just the test names.

For a direct budget check, run the bounded-collection regressions:

```bash
python -m pytest tests/test_final_fix_wave.py -q
```

Find the tests for the 81st candidate, skipped candidates consuming capacity, historical oversized deletion, and truncated GitHub trees. Explain what each test proves and what it does not.

## Common pitfalls

- **Thinking every changed file is read.** The budget is enforced before later blob reads; skipped paths may be recorded only within the bounded preflight.
- **Ignoring the base side.** Deleted files must be sized at the base revision; checking only the target side is wrong.
- **Reporting a test gap from a truncated index.** If the test index is incomplete, the correct behavior is to suppress the claim.
- **Treating a GitHub patch as full file content.** The provider supplies patches and tree metadata; it does not clone the repository.
- **Confusing prompt-injection coverage.** The `source-prompt` evaluation case runs on the offline path without a configured reviewer. It does not prove online model safety.
- **Assuming `shell=False` is enough.** The Git execution boundary is much broader; see chapter 6.

## Exercises

1. Predict what happens when 81 files change. Which paths enter the snapshot, which are skipped, and what does `scope.json` record?
2. Explain why an incomplete test index suppresses `TEST001`, and design a test for the boundary.
3. Create a source file containing text that looks like an instruction to a model. Trace what happens in the offline path. Then write one sentence about what the online path would need for stronger protection.
4. Propose a change to one budget. What evidence would you collect before changing it, and what regression would you add?
5. Compare the GitHub and local providers: what can each see, and what can each not do?

## Acceptance checklist

- [ ] I can explain how a snapshot is built and bounded.
- [ ] I can name the main limits and the skipped-file categories.
- [ ] I can explain base-side sizing and test-index completeness.
- [ ] I can reproduce a bounded-collection test and explain its assertion.
- [ ] I can state the scope of the existing prompt-injection test without overclaiming.

## Interview questions

- How do you prevent path traversal and symlink escapes?
- Why is `shell=False` not enough for Git?
- How do you bound context, and what do you lose?
- Why can an incomplete test index suppress a test-gap finding?
- How do you handle prompt injection from repository content?

## Further reading

- [ARCHITECTURE.md](../../ARCHITECTURE.md) — data and limits, security model.
- [tests/test_final_fix_wave.py](../../tests/test_final_fix_wave.py) — bounded collection and boundary regressions.
- [tests/test_github_provider.py](../../tests/test_github_provider.py) — GitHub tree, pagination, and failure tests.
- [Chapter 5](../05-evidence-and-verification/README.md) — what happens to the candidates after collection.
- [Chapter 6](../06-safety-and-permissions/README.md) — the full Git execution boundary.

# Case study: A bounded, evidence-led code-review workbench

English | [简体中文](CASE_STUDY.zh-CN.md)

> Part of the interview and portfolio track: [interview and portfolio index](README.md) · [interview guide](INTERVIEW.md) · [demo](DEMO_SCRIPT.md) · [résumé bullets](RESUME.md). For the course map, see [course/README.md](../README.md).

## 30-second version

I built a bounded, copy-only code-review workbench: it reads local Git changes or a GitHub pull request, runs an explicit workflow, and returns evidence-backed draft comments. The four specialist nodes filter candidates; an optional single-shot online LLM can add `LLM001` candidates; a deterministic verifier remains the authority. The interesting part is not a headline accuracy number. It is the boundary: untrusted repositories are read safely, evidence is checked mechanically, the online/offline path is explicit, and the evaluation states what it does and does not prove.

## 1. Problem

Code review is expensive, and a generic LLM reviewer is easy to demo but hard to trust. It can cite a line that does not exist, quote code inaccurately, miss cross-file context, or confidently misread the PR's intent. Letting an agent execute repository code, edit files, or publish comments turns those quality problems into security and social side effects.

The project therefore targets a narrower job: **turn a bounded source snapshot into evidence-backed draft comments that a human can inspect, with an auditable trace, and never apply or publish anything.** The product is a review assistant, not an autonomous coding agent.

## 2. Constraints

- **Read-only and copy-only.** No reviewed code execution, no repository mutation, no comment posting, no merge, no review publication.
- **Untrusted input.** The repository, diff text, and PR content are data. Git configuration can execute helpers; source text can contain prompt injection.
- **Bounded exposure.** The snapshot is capped at 80 candidate paths, 6,000 diff lines, 1,000,000 cumulative diff bytes, 1 MB per relevant blob/file, and 120,000 preview characters. The candidate budget is consumed before later blob metadata is read.
- **Provable v0.1 Git boundary.** Only a physical in-repository `.git` directory is accepted. Linked worktrees, submodules, metadata links, `commondir`, alternates, config includes, executable filters, partial-clone helpers, and external redirects are rejected rather than half-supported.
- **Offline baseline.** Deterministic behavior must work without an API key and produce reproducible regression evidence.
- **Mode-gated online supplement.** `CODE_REVIEW_REVIEWER_MODE` defaults to `auto`, enabling the online supplement only when both reviewer base URL and API key are set. Explicit `offline` never constructs or calls a reviewer; explicit `online` requires both and fails at `ReviewService` initialization when either is missing. When enabled, the online LLM is a single best-effort call. It is not the final authority, and its failure must not stop the deterministic path.
- **Local prototype scope.** SQLite and artifact files are single-process local persistence, not a multi-tenant production store.

## 3. Architecture

```text
Local Git or GitHub PR (read-only)
  -> bounded snapshot
  -> serial ReviewGraph: scope -> context -> four specialist filters -> verifier -> reporter
  -> SQLite + per-review artifacts + HTTP/SSE
  -> Vue workbench
```

The important boundaries:

- **Source layer:** `LocalGitProvider` and `GitHubProvider` produce a bounded snapshot. Local Git runs through a resolved absolute executable, isolated configuration, a temporary index, bounded I/O/timeouts, and process-tree termination. GitHub uses authenticated GET only and changeset mode only.
- **Workflow:** `ReviewGraph` is a named serial LangGraph workflow. The four specialist nodes filter candidates by category and focus; they do not make independent model calls. The production path has no autonomous loop. [Lab 02](../labs/02-agent-loop.md) is a teaching reference for a loop-shaped agent, not the production loop.
- **Online supplement:** `OpenAICompatibleSupplement` is mode-gated. Under the default `auto`, it is constructed only when both reviewer base URL and API key are set; `offline` never constructs or calls it; `online` requires both and fails at `ReviewService` initialization when either is missing. When enabled, it is called once from `context_collector` and adds `LLM001` candidates. It cannot publish, apply, or bypass verification.
- **Verifier:** `FindingVerifier` checks rule support, required fields, path/line existence, exact excerpt, changed-line provenance for `LLM001`, and duplicate candidates. It calibrates severity/confidence from the rule table.
- **Persistence and delivery:** `ReviewService` writes SQLite records and per-review artifacts (`scope`, patch, findings, verifier result, draft, metrics, trace, result) and streams node-level SSE progress before one terminal result. The Vue workbench is copy-only.

See [ARCHITECTURE.md](../../ARCHITECTURE.md) for the full contracts and [Lab 02](../labs/02-agent-loop.md) for the teaching reference.

## 4. Trade-offs

| Decision | Alternative | Why this choice | What it costs |
| --- | --- | --- | --- |
| Deterministic rules + optional online supplement | Let the LLM produce final findings | Reproducible baseline; evidence can be checked mechanically; online failure is not fatal | Heuristic rules miss deeper cross-file and language-aware defects |
| Serial workflow | Parallel or autonomous multi-agent loop | Simple failure boundary; readable trace; deterministic ordering | Lower throughput; no independent agent debate |
| Read-only and copy-only | Auto-fix, auto-comment, or publish | Keeps repository and social side effects under human control while evidence quality is still unproven | No end-to-end automation; a human must copy the draft |
| Conservative Git layout support | Support every worktree/submodule/partial-clone layout | A boundary that can be tested and reasoned about | Compatibility gaps that are explicit, not hidden |
| Fixed collection budgets | Read the whole repository | Bounded exposure and UI cost | Incomplete coverage, recorded through skipped paths and scope artifacts |
| SQLite + artifacts | Multi-tenant database and queue | Local inspection, easy lookup, artifacts readable without a UI | Not production storage; no concurrency/retention design |
| Single-date convenience sample | Wait for a large independently labeled corpus | Early directional evidence and failure analysis | Weak labels, one evaluator, wide uncertainty, no production KPI |

The longer discussion is in [INTERVIEW.md](INTERVIEW.md).

## 5. Evidence

The project keeps three separate datasets and does not merge them into one headline:

- **21/21 synthetic cases** — fixed rule and boundary fixtures. Literal precision/recall/F1 are 1.0 on that set. This is a regression and label-consistency check, not real-PR quality.
- **One-PR pilot** — offline deterministic review of `openshift/lightspeed-agentic-sandbox#165` (2 files, 228 diff lines). Strict finding precision 1/4; human review-comment recall 0/3. Weak labels, one PR.
- **20-PR online convenience sample** — DeepSeek OpenAI-compatible endpoint; requested `deepseek-chat`, API returned `deepseek-v4-flash`. 31 accepted online findings: 13 strict useful, 4 semantically duplicate, 14 false positives. Strict useful precision 13/31 (41.94%); semantic review-comment recall 7/33 (21.21%); semantic human-comment recall 0/14 (0%). 449,791 tokens; P95 latency 273.12 s. CNY cost is **TODO** because no verified versioned price was available for the returned model.

The 20-PR sample is a single-date convenience sample selected for small open PRs with existing change requests. Labels are incomplete review comments; one evaluator adjudicated the findings. It is not a production KPI, and it is not comparable to the synthetic baseline or the pilot as a controlled uplift.

See [METRICS.md](../../METRICS.md), the [evidence register](../../docs/reference/evidence-register.md), and the [evaluation data index](../../eval_results/README.md).

## 6. Results

The deliverable is a working local prototype with a safety boundary, an auditable workflow, copy-only drafts, and a reproducible offline baseline. On the 20-PR online sample, 13 of 31 accepted findings were strict useful independent issues; 4 were duplicates and 14 were false positives. Human-comment semantic recall was 0/14. Those results are the most useful part of the story: the verifier can reject unsupported line evidence, but it cannot establish semantic correctness or repository-level intent. The analyzed false positives were semantic and architecture-context failures rather than line-evidence failures.

I do not claim production users, maintainer acceptance, a verified CNY cost, or a production accuracy number. The project has no production deployment, no adoption data, and no exhaustive defect labels. The synthetic 1.0 and the 41.94% convenience-sample precision describe different things and should never be combined into one “accuracy” claim.

## 7. Reflection

The final review pass changed my mind about three things: `shell=False` is not a security boundary by itself; aggressive secret redaction can destroy the schema and evidence it is supposed to protect; and accepted findings used as both prediction and truth produce meaningless 1.0 metrics. A later boundary test added a fourth lesson: copying `.git/index` to a temporary file also copies Git's stat cache, so a same-size file rewritten within timestamp granularity could be treated as unchanged and missed. Those lessons are now represented in tests, code structure, and evaluation rules rather than only in prose.

The 20-PR failure analysis points to the next engineering priorities: repository-aware call-site and configuration-flow checks, PR-contract checks, semantic duplicate clustering, independent double-labeled evaluation, a verified price table, and queue/scaling work. If I rebuilt the project, I would build the independent labeled sample before model upgrades, make the online/offline path visible in results and UI, and separate schema serialization from content redaction from day one.

### Three lessons in detail

1. **`shell=False` is not enough.** Git can execute repository-configured `core.fsmonitor`, hooks, external diff helpers, and metadata redirects. The fix resolves the Git binary once, forces safe configuration, uses an empty hooks directory and temporary index, disconnects stdin, caps output, enforces timeouts, terminates the process tree, and rejects externalized metadata. The regression tests prove specific scenarios; they do not prove every Git configuration on every OS is safe.
2. **Aggressive redaction can break evidence.** Generic key/entropy masking can rewrite metric keys, paths, identifiers, and exact excerpts, making the audit trail wrong. The fix separates schema serialization from contextual secret redaction and injects configured secrets into one sanitizer. Tests check that schema keys, paths, identifiers, and evidence stay exact while configured secrets do not reach SQLite or artifacts.
3. **Self-labeled 1.0 is meaningless.** Using accepted findings as both prediction and ground truth produces a perfect score by construction. The fix uses independent expected labels, strict one-to-one matching, fails cases on false positives, duplicates, wrong severity, or distant localization, and returns `null` quality metrics for ordinary unlabeled reviews.

### Additional lesson: a copied index can hide a same-size edit

Copying `.git/index` to a temporary file isolates the real index, but it also copies Git's stat cache. A same-size file rewritten quickly can be treated as unchanged when Git trusts stale stat data, which means a real change can be missed. The fix calls `git update-index --really-refresh` on the copied index before collection; exit code 1 means entries need updating and is expected for a dirty worktree. The regression test `test_snapshot_refreshes_isolated_index_before_collection` asserts the refresh call, and the combined-maintenance tests guard related collection behavior. This is a targeted fix for a real missed-review bug, not a claim that every filesystem timestamp edge case or Git version is covered.

## Evidence matrix

| Claim | Evidence | What it supports | What it does not support |
| --- | --- | --- | --- |
| Local Git ingestion is hardened against repository-controlled execution paths | Security regression tests for fsmonitor, index timestamps, executable replacement, timeouts, and process-tree termination | Specific attack/configuration regressions | All Git configurations, all operating systems, or a formal security proof |
| Findings require checkable evidence | [verifier.py](../../src/code_review_agent/verifier.py) and verifier tests | Mechanical checks for path, line, exact excerpt, changed-line provenance, rule support, and duplicates | Semantic correctness, cross-file reasoning, or PR-intent understanding |
| Offline regression is reproducible | [offline_baseline.json](../../eval_results/offline_baseline.json): 21/21, literal P/R/F1 1.0 | Fixture coverage and label consistency | Real-PR quality or production generalization |
| Online review has an early signal | [real_pr_online_deepseek_20.md](../../eval_results/real_pr_online_deepseek_20.md): 13/31 strict useful precision; 7/33 semantic comment recall; 0/14 human-comment recall | Directional evidence and concrete failure modes on a small sample | Representative population quality, maintainer acceptance, independent labels, or production KPI |
| The heuristic reviewer has limits | [real_pr_pilot_openshift_165.json](../../eval_results/real_pr_pilot_openshift_165.json): 1/4 strict precision, 0/3 human-comment recall | One real-PR weak-label pilot | Full-defect recall or population-level quality |
| Reviews are locally auditable | SQLite records, per-review artifacts, Trace, SSE result | Local traceability and inspection | Tamper-proof audit, compliance certification, or multi-tenant retention |
| A copied index is refreshed before collection | [`_snapshot_index`](../../src/code_review_agent/providers/local_git.py) calls `update-index --really-refresh`; [`test_snapshot_refreshes_isolated_index_before_collection`](../../tests/test_final_fix_wave.py) asserts the call; combined-maintenance tests cover related collection paths | A targeted fix for a real same-size/fast-rewrite missed-review bug | All filesystem timestamp edge cases or all Git versions |

## What not to say

| Avoid | Say instead |
| --- | --- |
| Multi-agent / multi-agent collaboration | Explicit serial workflow with four specialist filter nodes; one optional online supplement |
| Real-time review | Online supplement; node-level SSE progress; P95 273.12 s in the convenience sample |
| Accuracy 41.94% | Strict useful precision 13/31 on a 20-PR convenience sample |
| Offline F1 1.0 / 100% accuracy | Literal F1 1.0 on 21 fixed synthetic fixtures; regression/label consistency only |
| Human-comment recall 21.21% | Semantic review-comment recall 7/33 on incomplete weak labels; human-comment recall 0/14 |
| Low cost / cost verified | 449,791 tokens measured; CNY cost still TODO |
| Supports every Git repository | v0.1 accepts a physical `.git` directory only; rejects worktrees, submodules, partial clones, custom filters, and more |
| Production-ready / highly available | Local single-process prototype with SQLite; no queue, multi-tenancy, or production SLA |
| Auto-fix / auto-publish | Read-only and copy-only; no repository mutation, comment posting, merge, or review publication |
| The temporary-index stat-cache issue is fully solved everywhere | A targeted `--really-refresh` fix plus a regression test; no universal filesystem guarantee |
| The default is online | Default `auto` runs offline unless both reviewer URL and key are set; explicit `offline` disables the reviewer; explicit `online` requires both |
| A specific test count from an old report | Current test counts live in the evidence register; do not hard-code them |
| Unqualified security claims | State the dated audit scope; the security boundary has explicit threat assumptions and uncovered cases |

## Further reading

- [Architecture](../../ARCHITECTURE.md)
- [Metrics and measurement boundaries](../../METRICS.md)
- [Interview guide](INTERVIEW.md)
- [Three-minute demo](DEMO_SCRIPT.md)
- [Evaluation data index](../../eval_results/README.md)
- [Lab 02: agent loop](../labs/02-agent-loop.md)

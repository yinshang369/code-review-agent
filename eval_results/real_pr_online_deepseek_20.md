# DeepSeek online review: 20-real-PR evaluation

English | [简体中文](real_pr_online_deepseek_20.zh-CN.md)

> Evaluated 2026-08-21. This is a convenience-sample engineering baseline, not a production KPI or independently labeled benchmark.

## Technical summary

DeepSeek completed all 20 selected PRs after two retries and produced 31 accepted online findings. Manual strict adjudication found **13 useful independent issues, 4 semantically redundant correct observations, and 14 false positives**. The primary strict useful Precision is therefore **13/31 = 41.94%**. If duplicates are not penalized, raw correctness Precision is **17/31 = 54.84%**; after collapsing duplicate root causes, Precision is **13/27 = 48.15%**.

Against the incomplete review-comment weak labels, the Agent semantically covered **7/33 = 21.21%** of current line comments and **0/14 human comments**. This is comment Recall, not full-defect Recall. Full-defect Recall remains undefined because reviewers do not label every defect.

## What was measured

- Population: 20 open Python/TypeScript/JavaScript PRs with changes requested, small diffs, and at least one current line-level comment.
- Model requested: `deepseek-chat`; API response model: `deepseek-v4-flash`.
- Final successful runs: 20; end-to-end attempts: 22; two PRs succeeded on retry.
- Labels: 33 current line comments, of which 14 were human and 19 bot-generated.
- Adjudication: one evaluator reviewed every accepted `LLM001` finding against saved patches and PR context.

Each prediction was labeled `tp`, `duplicate_tp`, or `fp`. A `tp` required a concrete defect or material test gap supported by both the changed code and PR contract. `duplicate_tp` preserved correctness but counted against the primary usefulness metric. Unsupported edge cases, intended behavior, incorrect causal claims and preference-only hardening were labeled `fp`. Review-comment matching first used same-file ±2-line proximity and then required manual semantic agreement.

## Quality results

| Metric | Result | Interpretation |
| --- | ---: | --- |
| Strict useful Precision | 13 / 31 = **41.94%** | Primary metric; semantic duplicates count against usefulness |
| Raw correctness Precision | 17 / 31 = **54.84%** | Counts a correct duplicate as correct |
| Root-cause Precision after dedup | 13 / 27 = **48.15%** | Collapses four redundant findings before scoring |
| Semantic duplicate rate | 4 / 31 = **12.90%** | Same root cause reported at multiple locations |
| Semantic review-comment Recall | 7 / 33 = **21.21%** | Coverage of incomplete human+bot weak labels |
| Semantic human-comment Recall | 0 / 14 = **0.00%** | No human comment was semantically matched |
| Full-defect Recall | **Undefined** | No exhaustive independent defect labels |
| Position-proxy LLM Precision | 8 / 31 = **25.81%** | Same file and ±2 lines, before semantic review |
| Position-proxy comment Recall | 10 / 33 = **30.30%** | Three proximity matches were semantic mismatches |
| Conditional localization within ±2 | 7 / 7 = **100%** | Only among semantically matched comments |

The Wilson 95% interval is 26.42%-59.23% for strict Precision and 10.68%-37.75% for semantic comment Recall. The intervals are wide because 31 findings and 33 weak labels are small denominators.

## What the model caught and missed

Useful findings included weak round-trip tests that compared only entity IDs/counts, untested Python 3.10/3.11 compatibility for an `abi3` wheel, a mutable GitHub Action receiving publish credentials, row-level tooltip dwell reset, scroll-clipped tooltips, an unawaited database upsert, fork PRs skipped by a security workflow, a `limit <= 0` behavior regression, a missing concurrency upper-bound assertion, and a pagination test that stopped at 200 of 220 records.

Representative false positives exposed the next engineering priorities:

- PyTorch: the model reversed how inherited hardware-classification metadata is filtered.
- Vexor: it claimed `cli.run` passes `is_tty`, but the saved source shows only `args` and `config_path`.
- nac-collector: it misread the current detail endpoint as the summary endpoint and misunderstood generator input versus generated output.
- ComfyUI: it reported intentional real-directory deduplication as a regression, despite the PR contract explicitly requiring one visit per real directory.

These are not line-evidence failures; they are semantic and architecture-context failures. A stronger Verifier needs call-site resolution, configuration-generation awareness, and explicit PR-contract checks.

## Latency, tokens, and reliability

| Operational metric | Result |
| --- | ---: |
| Prompt / completion / total tokens | 117,110 / 332,681 / **449,791** |
| Mean tokens per PR | **22,489.55** |
| Mean latency | **129.40 s** |
| Median latency | **116.51 s** |
| P95 latency (nearest rank) | **273.12 s** |
| Min / max latency | 4.57 s / **321.55 s** |
| First-attempt end-to-end success | 20 / 22 = **90.91%** |
| PR retry rate | 2 / 20 = **10.00%** |
| DeepSeek call success | 20 / 21 = **95.24%** |
| Raw / accepted model findings | 32 / 31 |

One DeepSeek response was invalid and one GitHub collection failed before the model call; both PRs succeeded on retry. One otherwise successful model response returned a finding with an invalid location, and the Verifier/parser correctly rejected it.

Cost is intentionally **TODO**. The API returned `deepseek-v4-flash`, and this evaluation does not have a versioned, verified price row for that identifier. Token telemetry is preserved in the JSON report so cost can be recomputed later without rerunning the PRs.

## Comparison with the offline one-PR pilot

The previous offline deterministic pilot reported strict Precision **1/4 = 25.00%** and human-comment Recall **0/3 = 0%** on one PR. This online 20-PR sample raises strict useful Precision to **41.94%**, while semantic human-comment Recall remains **0%**. The samples, model paths, and denominators differ, so this is directional evidence rather than a controlled uplift claim.

## Required caveats

- The sample was selected on one date and overrepresents small PRs with existing change requests.
- Bot comments are 57.58% of weak labels, so aggregate comment Recall is bot-biased.
- Review comments are not exhaustive ground truth; unmatched predictions may still be valid, and unmentioned defects are absent from the denominator.
- Manual Precision is a single-evaluator judgment, not maintainer acceptance or inter-rater consensus.
- No real CNY cost or production adoption rate is claimed.

## Next validation steps

1. Have a second reviewer independently label the same 31 findings and report agreement before reconciliation.
2. Build an exhaustively labeled, consented PR subset so full-defect Recall has a valid denominator.
3. Add semantic duplicate clustering and call/configuration-flow verification, then replay this frozen sample.
4. Record maintainer accept/reject decisions and add a versioned price row for the exact API-returned model.

The main open questions are whether Precision holds on larger PRs, whether human-comment Recall improves with cross-file context, and how much latency/token use can be reduced without losing the 13 useful root causes.

The complete run mapping, telemetry, per-finding verdicts, reasons, formulas, and retry accounting are in `eval_results/real_pr_online_deepseek_20.json`.

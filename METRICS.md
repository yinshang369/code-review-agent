# Metrics

English | [简体中文](METRICS.zh-CN.md)

> Validation status: generated from the fixed synthetic suite in `eval_results/offline_baseline.json` on 2026-08-13. These values are not live-PR or production claims.

This page is the measurement reference for the [course](course/README.md). Current verification status and test counts live in the [evidence register](docs/reference/evidence-register.md); this page keeps metric definitions and the three preserved evaluation samples. The raw records and their limits are indexed in [eval_results/README.md](eval_results/README.md).

## Offline baseline

[`eval_results/offline_baseline.json`](eval_results/offline_baseline.json) was generated locally from the current deterministic evaluation suite. It has 21 synthetic, non-executing cases across Python/TypeScript rules, maintenance, test-gap, duplicate verification, prompt injection, path traversal, GitHub failure, and SSE ordering. All 21 passed (`case_pass_rate = 1.0`, `boundary_success_rate = 1.0`).

| Metric | Fresh baseline value |
| --- | ---: |
| Literal precision | 1.0000 |
| Literal recall | 1.0000 |
| Literal F1 | 1.0000 |
| High-severity recall | 1.0000 |
| Line localization within 2 | 1.0000 |
| Severity accuracy / macro F1 | 1.0000 / 1.0000 |
| Test-gap recall | 1.0000 |
| Actionable rate | 1.0000 |
| Duplicate rate | 0.0000 |
| Verifier rejection rate | 0.052632 |
| Mean / p95 latency | 118.8856 ms / 1096.5386 ms |
| Token use / CNY estimate | TODO / TODO |

Latency is wall-clock timing for this local synthetic run, including API/SSE boundary fixtures; it is not an SLA and will vary by host. Perfect scores on a small deterministic fixture set chiefly demonstrate regression coverage and label consistency. They should not be read as precision on production repositories.

## Real-PR pilot (not a production baseline)

On 2026-08-20, the offline deterministic reviewer was replayed against the exact first-review snapshot of [openshift/lightspeed-agentic-sandbox#165](https://github.com/openshift/lightspeed-agentic-sandbox/pull/165), base `8631090` through reviewed commit `6ffa199`. The snapshot contained 2 changed files and 228 diff lines. The full adjudication is checked in at `eval_results/real_pr_pilot_openshift_165.json`.

| Pilot metric | Result |
| --- | ---: |
| Strict finding precision | 1 / 4 = 0.2500 |
| Human review-comment recall | 0 / 3 = 0.0000 |
| Deduplicated human+bot review-comment recall | 0 / 4 = 0.0000 |
| F1 using human review-comment recall | 0.0000 |
| Full-defect recall | Undefined |

The one strict TP was an 88-line, multi-responsibility sanitizer added by the PR. Three predictions were rejected: a marginal pre-existing `build_status` size warning and two delimiter-only duplicate-code findings (`\"\"\"` and `)`). None matched the structural correctness issues raised in review. A permissive threshold-only adjudication that accepts the 52-line `build_status` warning would raise precision to 0.5000, which shows why the strict decision and sensitivity value are both preserved.

“Human review-comment recall” measures coverage of observed, deduplicated human comments at the reviewed commit. It is not full defect recall: PR comments are incomplete weak labels. The merged final head was also exercised through the GitHub provider (run 3), but review-driven fixes left no valid observed-comment denominator at that head, so recall there is undefined rather than zero.

## DeepSeek online 20-PR evaluation

On 2026-08-21, the online supplement reviewed 20 open Python/TypeScript/JavaScript PRs using the DeepSeek OpenAI-compatible endpoint. The requested model was `deepseek-chat`; the API reported `deepseek-v4-flash`. The full sample definition, run mapping, telemetry and all 31 manual finding verdicts are preserved in [`eval_results/real_pr_online_deepseek_20.json`](eval_results/real_pr_online_deepseek_20.json), with a reader-facing analysis in [`eval_results/real_pr_online_deepseek_20.md`](eval_results/real_pr_online_deepseek_20.md).

| Online metric | Result |
| --- | ---: |
| Strict useful Precision (semantic duplicates penalized) | 13 / 31 = 0.4194 |
| Raw correctness Precision (duplicates accepted) | 17 / 31 = 0.5484 |
| Root-cause Precision after deduplication | 13 / 27 = 0.4815 |
| Semantic duplicate rate | 4 / 31 = 0.1290 |
| Semantic review-comment Recall | 7 / 33 = 0.2121 |
| Semantic human-comment Recall | 0 / 14 = 0.0000 |
| Full-defect Recall | Undefined |
| Prompt / completion / total tokens | 117,110 / 332,681 / 449,791 |
| Mean / median / P95 latency | 129.40 s / 116.51 s / 273.12 s |
| First-attempt end-to-end success | 20 / 22 = 0.9091 |
| PR retry rate | 2 / 20 = 0.1000 |
| CNY cost | TODO |

The primary strict Precision treats four semantically redundant correct observations as non-useful output. Raw correctness shows model-level validity without that product penalty. “Root-cause Precision after deduplication” removes those four duplicates from both numerator and denominator. The strict Precision Wilson 95% interval is 0.2642-0.5923, reflecting the small 31-finding denominator.

The 33 line-comment weak labels consist of 14 human and 19 bot comments. An automatic same-file ±2-line proxy produced 8/31 LLM Precision and 10/33 comment Recall, but manual semantic review reduced comment coverage to 7/33; proximity alone matched unrelated observations. Conditional localization for the seven semantic matches was 7/7 within ±2 lines, which must not be generalized to unmatched findings.

All 20 PRs completed, but two required retries: one invalid DeepSeek response and one GitHub collection failure. One additional raw model finding was rejected because its location could not be validated. Cost remains TODO because no verified, versioned price was available for the returned `deepseek-v4-flash` identifier; the report retains token counts for later recomputation.

This is still not a production KPI. It is a single-date convenience sample selected for small open PRs with existing change requests, and the manual Precision labels came from one evaluator rather than maintainers or independent raters. Review comments are incomplete, so full-defect Recall remains undefined.

## Definitions

- Literal label: `(rule_id, path, line)`. Precision is literal true positives divided by predictions; recall is literal true positives divided by expected findings; F1 is `2PR / (P + R)`.
- High-severity recall: expected high findings with the same rule/path predicted within two lines, divided by expected high findings.
- Line localization: among nearest same-rule/path matches, the fraction within two lines.
- Severity accuracy: nearest same-rule/path matches with equal severity, divided by those matches. Macro F1 averages per-severity F1 over observed severity labels.
- Duplicate rate: repeated literal predicted labels divided by predicted findings.
- Verifier rejection rate: rejected candidates divided by all candidates (`accepted + rejected`).
- Actionable rate: findings with evidence, non-empty impact, and non-empty recommendation divided by predicted findings.
- Test-gap recall: literal matches for expected `TEST001` findings divided by expected `TEST001` findings.
- Case pass rate: passed cases divided by all synthetic cases. A finding case requires a one-to-one match with identical rule/path/severity and line within ±2; extra false positives, duplicates, bad severity, or distant locations fail the case. Boundary success rate uses traversal, GitHub failure, and SSE lifecycle cases. `task_success` requires 100% case pass plus precision and recall of at least 0.8.
- Mean latency and p95: arithmetic mean and nearest-rank 95th percentile of recorded per-case milliseconds.

Ordinary review runs have no independent labels, so their precision, recall, F1, high-severity recall, localization, severity accuracy/macro-F1, and test-gap recall are `null`. They retain operational/actionability fields such as candidate/rejection-derived rates, latency, token use and cost when measured. `token_use` remains null unless both input and output token counts are supplied; `cny_estimate` remains null unless a `CostCalculator` and both token counts are supplied. The formula is `(input_tokens / 1,000,000 × input_USD_per_million + output_tokens / 1,000,000 × output_USD_per_million) × USD_to_CNY`.

## Measurement boundaries and TODOs

This repository now has one offline real-PR pilot and one 20-PR online convenience sample with token telemetry. It still does not have a representative independently labeled corpus, maintainer acceptance labels, inter-rater agreement, production traffic, or a verified price row for the returned DeepSeek model. Therefore representative corpus Precision/Recall, full-defect Recall, human acceptance rate, production latency and actual CNY cost remain **TODO**. A credible next measurement would version a consented, redacted corpus, obtain at least two independent defect labels per PR, reconcile disagreements, and record maintainer accept/reject decisions.

Expected severities are literal evaluation labels and are not copied from production analyzer rules. Any future baseline update must run the checked-in CLI and copy values from its JSON rather than hand-editing results.

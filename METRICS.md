# Metrics

## Offline baseline

[`eval_results/offline_baseline.json`](eval_results/offline_baseline.json) was generated locally from the current deterministic evaluation suite. It has 21 synthetic, non-executing cases across Python/TypeScript rules, maintenance, test-gap, duplicate verification, prompt injection, path traversal, GitHub failure, and SSE ordering. All 21 passed (`case_pass_rate = 1.0`, `boundary_success_rate = 1.0`).

| Metric | Fresh baseline value |
| --- | ---: |
| Literal precision | 0.5625 |
| Literal recall | 1.0000 |
| Literal F1 | 0.7200 |
| High-severity recall | 1.0000 |
| Line localization within 2 | 1.0000 |
| Severity accuracy / macro F1 | 1.0000 / 1.0000 |
| Test-gap recall | 1.0000 |
| Actionable rate | 1.0000 |
| Duplicate rate | 0.0000 |
| Verifier rejection rate | 0.030303 |
| Mean / p95 latency | 224.9909 ms / 2029.8635 ms |
| Token use / CNY estimate | TODO / TODO |

Latency is wall-clock timing for this local synthetic run, including the boundary fixtures; it is not an SLA and will vary by host. The lower literal precision reflects extra findings emitted by broad test-gap rules against intentionally tiny fixtures. It should not be read as precision on production repositories.

## Definitions

- Literal label: `(rule_id, path, line)`. Precision is literal true positives divided by predictions; recall is literal true positives divided by expected findings; F1 is `2PR / (P + R)`.
- High-severity recall: expected high findings with the same rule/path predicted within two lines, divided by expected high findings.
- Line localization: among nearest same-rule/path matches, the fraction within two lines.
- Severity accuracy: nearest same-rule/path matches with equal severity, divided by those matches. Macro F1 averages per-severity F1 over observed severity labels.
- Duplicate rate: repeated literal predicted labels divided by predicted findings.
- Verifier rejection rate: rejected candidates divided by all candidates (`accepted + rejected`).
- Actionable rate: findings with evidence, non-empty impact, and non-empty recommendation divided by predicted findings.
- Test-gap recall: literal matches for expected `TEST001` findings divided by expected `TEST001` findings.
- Case pass rate: passed cases divided by all synthetic cases. Boundary success rate uses only traversal, GitHub failure, and SSE lifecycle cases.
- Mean latency and p95: arithmetic mean and nearest-rank 95th percentile of recorded per-case milliseconds.

`token_use` remains null unless both input and output token counts are explicitly supplied to `calculate_metrics`. `cny_estimate` remains null unless a `CostCalculator` and both token counts are supplied. The manual formula is `(input_tokens / 1,000,000 × input_USD_per_million + output_tokens / 1,000,000 × output_USD_per_million) × USD_to_CNY`.

## Measurement boundaries and TODOs

This repository does not yet have a labeled real-GitHub corpus, an online-model evaluation, reviewer acceptance labels, or billing telemetry. Therefore real GitHub PR precision/recall, online LLM quality, human acceptance rate, token usage, and actual CNY cost are **TODO**, not zero and not inferred from this baseline. A credible next measurement would version a consented, redacted PR corpus; independently label findings; log model tokens; and record human accept/reject decisions.

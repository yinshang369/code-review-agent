# Chapter 7 — Evaluation and Metric Honesty

English | [简体中文](README.zh-CN.md)

**Time:** 4–5 hours · **Required on all routes** · **Output:** a metric analysis, an error analysis, and a claims ladder.

## Learning objectives

By the end of this chapter you can:

- distinguish a synthetic regression suite from an online convenience sample;
- compute and interpret precision, recall, F1, duplicate rate, localization, and operational metrics;
- explain why ordinary reviews return `null` for quality metrics;
- explain why 13/31, 7/33, 0/14, and 449,791 tokens are not production KPIs;
- write a claims ladder that separates what the evidence supports from what it does not.

## Why it matters

Evaluation is where impressive demos usually become vague. A test suite can pass 21/21 and still say nothing about real pull requests. Interviewers probe the denominator, labels, sample, and the gap between “useful” and “correct.”

Two kinds of evidence are kept separate:

1. **The offline baseline:** 21 synthetic rule and boundary cases. All 21 pass; literal precision, recall, and F1 are 1.00 on that fixed set. This is a regression signal, not real-PR quality.
2. **The online 20-PR convenience sample:** strict useful precision 13/31, semantic comment recall 7/33, human-comment recall 0/14, 449,791 tokens, and CNY cost still TODO. It is directional evidence from a single-date, single-evaluator sample, not a production KPI.

## Core concepts

- **Ground truth vs weak labels:** ground truth is independent and authoritative. PR review comments are incomplete weak labels; they do not list every defect.
- **Precision and recall:** precision is true positives divided by predictions; recall is true positives divided by expected findings.
- **Strict useful precision:** the online primary metric counts useful, independent findings in the numerator and penalizes semantic duplicates, giving 13/31.
- **Semantic comment recall:** after semantic matching, 7 of 33 observed line comments are covered. Human-comment recall is 0/14. Neither is full-defect recall.
- **Full-defect recall is undefined:** review comments are not exhaustive labels, so the true denominator is unknown.
- **Null quality metrics:** an ordinary review has no independent labels, so precision, recall, F1, severity accuracy, localization, and test-gap quality are `null`.
- **Cost:** token use is known (449,791 for the sample), but CNY cost remains TODO because no verified, versioned price row exists for the API-returned model identifier.

## Code tour

Read [`src/code_review_agent/evaluation.py`](../../src/code_review_agent/evaluation.py). The 21 cases cover rules, maintenance, test gaps, duplicate verification, prompt injection on the offline path, path traversal, GitHub failure, and SSE ordering. Finding cases require an exact one-to-one match with rule, path, severity, and a line within two. Boundary cases check status codes, failure results, and event ordering.

Read [`src/code_review_agent/metrics.py`](../../src/code_review_agent/metrics.py). It computes literal precision/recall/F1, high-severity recall, line localization, severity accuracy and macro F1, duplicate rate, verifier rejection rate, actionable rate, test-gap recall, latency, tokens, and optional cost. It returns `None` when a denominator is undefined.

Read [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py) for how ordinary reviews compute operational metrics and explicitly null the quality fields. The labeled evaluation is a separate action: `POST /evaluations` or the CLI.

Then read [`METRICS.md`](../../METRICS.md), [`eval_results/offline_baseline.json`](../../eval_results/offline_baseline.json), and [`eval_results/real_pr_online_deepseek_20.md`](../../eval_results/real_pr_online_deepseek_20.md). The [evidence register](../../docs/reference/evidence-register.md) is the canonical place for current verification evidence; do not hard-code test counts in this chapter.

## Runnable experiment

Run [Lab 07](../../course/labs/07-evaluation.md):

```bash
python -m code_review_agent evaluation --output runtime/lab/evaluation.json
```

Inspect the output without overwriting the checked-in baseline. A quick check:

```bash
python -c "import json; r=json.load(open('runtime/lab/evaluation.json', encoding='utf-8')); print(r['case_count'], r['task_success'], r['metrics']['literal_precision'])"
```

Then answer these questions in writing:

1. Why are 21/21 and 1.00 a regression result rather than a production claim?
2. Why does the online sample use 13/31 for strict useful precision rather than a raw correctness count?
3. What does 7/33 measure, and what does it not measure?
4. Why is 0/14 human-comment recall not proof that the model found no human concerns?
5. What would have to be true before CNY cost could be reported?

Read [Lab 07](../../course/labs/07-evaluation.md) for the full worksheet.

## Common pitfalls

- **Quoting 1.00 as production precision.** It is a fixed synthetic suite.
- **Treating 13/31 as a KPI.** It is a 20-PR convenience sample, not a representative benchmark.
- **Treating comment recall as full-defect recall.** Comments are incomplete weak labels.
- **Mixing denominators.** Strict useful precision (13/31) answers a different question from raw correctness.
- **Ignoring duplicates.** Four semantically redundant correct findings are penalized in the primary metric.
- **Ignoring evaluator bias.** Precision labels came from one evaluator; inter-rater agreement and maintainer acceptance are missing.
- **Claiming cost.** Token counts are recorded; a verified price row is not.

## Exercises

1. Compute precision, recall, and F1 for a small toy example. Then compute what happens to 13/31 if one accepted finding becomes a false positive.
2. Write a five-row claims ladder: claim, evidence, scope, what it does not prove, and the next measurement.
3. Analyze one semantic false positive from the online report. Was the evidence invalid, or was the evidence valid but the interpretation wrong?
4. Design a better evaluation corpus: consent, redaction, versioning, label rubric, two independent raters, disagreement resolution, maintainer acceptance, and cost row.
5. Explain why ordinary reviews should not display a 1.00 precision score.

## Acceptance checklist

- [ ] I can compute the core metrics and identify their denominators.
- [ ] I can explain the difference between synthetic and convenience-sample evidence.
- [ ] I can explain why ordinary reviews return `null` quality fields.
- [ ] I can state why 13/31, 7/33, 0/14, and 449,791 tokens are not production KPIs.
- [ ] I can state that full-defect recall is undefined and CNY cost is TODO.
- [ ] I have a claims ladder with evidence links.

## Interview questions

- What do your metrics actually show?
- Why do ordinary reviews return null quality metrics?
- Why is 13/31 called strict useful precision?
- Why is CNY cost still TODO when token counts are available?
- How would you build a representative evaluation corpus?

## Further reading

- [METRICS.md](../../METRICS.md) — definitions, baselines, and caveats.
- [eval_results/real_pr_online_deepseek_20.md](../../eval_results/real_pr_online_deepseek_20.md) — the online sample and its false positives.
- [docs/reference/evidence-register.md](../../docs/reference/evidence-register.md) — current verification evidence.
- [Lab 07](../../course/labs/07-evaluation.md) — evaluation worksheet.
- [Chapter 5](../05-evidence-and-verification/README.md) — evidence checks versus semantic truth.

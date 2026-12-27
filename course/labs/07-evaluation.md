# Lab 07 — Evaluation Analysis

English | [简体中文](07-evaluation.zh-CN.md)

**Goal:** run the labeled evaluation into a lab directory, inspect its metrics, and practice explaining what the evidence does and does not support. This is the concrete reference for chapter 7.

## Run it

From the repository root:

```bash
python -m code_review_agent evaluation --output runtime/lab/evaluation.json
```

This writes a fresh report to `runtime/lab/evaluation.json`; it does not overwrite `eval_results/offline_baseline.json`. The evaluation is synthetic and non-executing. It makes no online model call and needs no API key.

A quick summary:

```bash
python -c "import json; r=json.load(open('runtime/lab/evaluation.json', encoding='utf-8')); print(r['case_count'], r['task_success']); print({k: r['metrics'][k] for k in ('case_pass_rate','boundary_success_rate','literal_precision','literal_recall','literal_f1','duplicate_rate','verifier_rejection_rate')})"
```

Expected core values: 21 cases, `task_success: True`, case pass rate 1.0, boundary success rate 1.0, literal precision/recall/F1 1.0, duplicate rate 0.0. Latency varies by machine. Do not hand-edit the checked-in baseline; regenerate it with the CLI if a baseline update is intended.

## Read the evidence

Open:

- [`METRICS.md`](../../METRICS.md) — definitions, synthetic baseline, real-PR pilot, online sample, caveats.
- [`eval_results/offline_baseline.json`](../../eval_results/offline_baseline.json) — the checked-in baseline report.
- [`eval_results/real_pr_online_deepseek_20.md`](../../eval_results/real_pr_online_deepseek_20.md) — the online sample analysis.
- [`docs/reference/evidence-register.md`](../../docs/reference/evidence-register.md) — current verification evidence; do not hard-code test counts.

Keep the two evidence types separate:

1. **21 synthetic cases:** all pass; 1.00 literal scores on that fixed set; a regression and boundary signal.
2. **Online 20-PR convenience sample:** strict useful precision 13/31, semantic comment recall 7/33, human-comment recall 0/14, 449,791 tokens, CNY cost TODO; directional, not a production KPI.

## Worksheet

Write short answers before checking the report.

1. **Denominators.** What is the numerator and denominator of strict useful precision? Why is it 13/31 rather than a raw correctness count?
2. **Recall.** What does 7/33 measure? Why is 0/14 human-comment recall not evidence that no human concern was found? Why is full-defect recall undefined?
3. **Baseline.** What does 21/21 prove? What does it not prove? Why is 1.00 a regression result?
4. **Null metrics.** Why do ordinary reviews return `null` for precision, recall, F1, severity, localization, and test-gap quality?
5. **Cost.** The sample records 449,791 tokens. Why is CNY cost still TODO? What would you need before reporting a number?
6. **Sensitivity.** If one of the 13 strict useful findings became a false positive, what would strict useful precision become? If one extra false positive were added, what would it become?

You can check the ratios with:

```bash
python -c "print(round(13/31, 4), round(7/33, 4), round(0/14, 4)); print(round(12/31, 4), round(13/32, 4))"
```

## Build a claims ladder

Create a table with five columns:

| Claim | Evidence | Scope | What it does not prove | Next measurement |
|---|---|---|---|---|
| 21 synthetic cases pass | offline baseline | Fixed synthetic suite | Real-PR quality | Representative corpus |
| Strict useful precision 13/31 | online report | 20-PR convenience sample, one evaluator | Production KPI | Independent labels and acceptance |
| Semantic comment recall 7/33 | online report | Weak line-comment labels | Full-defect recall | Exhaustive labels |
| 449,791 tokens | online report | That sample and model response | CNY cost | Verified price row |
| Prompt-injection test passes | evaluation boundary | Offline path only | Online model safety | Online adversarial evaluation |

Add at least two rows of your own, such as security regression coverage or latency.

## Error analysis

Read one semantic false positive in the online report. Was the finding rejected by evidence checks? If not, why did evidence-valid output still mislead? What additional context (call site, configuration flow, PR intent) would have helped? What would you change in the verifier or evaluation, and what false-negative risk would that introduce?

## Questions to answer

1. Why are ordinary reviews not scored with precision/recall?
2. Why is 21/21 not a production claim?
3. What is a weak label, and how does it limit recall?
4. Why does strict useful precision penalize duplicates?
5. Why is CNY cost TODO despite token telemetry?
6. What would a representative evaluation corpus require?

## Windows and POSIX

The commands are identical on both platforms from the repository root. The evaluation uses local temporary Git fixtures. Use `python`, not `python3`. Timing varies, so do not compare latency numbers across machines as if they were an SLA.

## Next

Read [chapter 7](../07-evaluation-and-metrics/README.md), then [chapter 9](../09-interview/README.md) for turning the claims ladder into interview answers.

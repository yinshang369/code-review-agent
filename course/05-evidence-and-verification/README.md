# Chapter 5 — Evidence, Verification, and Trustworthy Output

English | [简体中文](README.zh-CN.md)

**Time:** 4–6 hours · **Required on all routes** · **Output:** verifier probe results, adversarial candidate cases, and a semantic-error analysis.

## Learning objectives

By the end of this chapter you can:

- explain why an LLM finding is a candidate, not a verified result;
- trace an online `LLM001` candidate from the supplement through the verifier;
- list the verifier's checks and the reasons a candidate can be rejected;
- distinguish evidence validity from semantic truth;
- explain how known online failures fall back to deterministic results.

## Why it matters

A model can quote a real line and still misunderstand the code. It can also invent a line, duplicate a finding, or assign a mismatched severity. If the model's output is trusted directly, the system produces confident noise.

This repository separates **proposal** from **acceptance**. The optional online supplement returns candidates. `FindingVerifier` checks them against the supplied snapshot and the rule catalog, calibrates severity, and deduplicates. The verifier is not a truth oracle—it cannot prove that a claim about behavior is correct—but it makes the acceptance boundary explicit and testable.

## Core concepts

- **Structured output:** the supplement requests one JSON object with a `findings` array. Each item needs a repository path, a line, and a description; the parser maps it to the `LLM001` rule.
- **Candidate vs accepted:** candidates are proposals. Accepted findings are the verifier's output after checks. Rejected candidates are retained with a reason.
- **Evidence grounding:** every evidence item must refer to an existing file and line range, and its excerpt must match the snapshot exactly.
- **Changed-line constraint:** an `LLM001` candidate must use the supplemental detector and cite a new-side changed line.
- **Rule authority:** the rule ID must exist; the verifier replaces severity, confidence, category, and detector with the rule's calibrated values. A supplement cannot claim a deterministic rule.
- **Deduplication:** a candidate with the same rule, path, and a line within two of an already accepted finding is rejected as a duplicate.
- **Fallback:** known provider failures produce empty supplemental findings and trace metadata; the deterministic candidates still reach the verifier.

## Code tour

Read [`src/code_review_agent/reviewer.py`](../../src/code_review_agent/reviewer.py). `OpenAICompatibleSupplement.review` builds a system prompt, sends the supplied files as JSON, and makes one request. `_parse` accepts a path and line only when the line exists in the supplied source and is a changed line, then creates an `LLM001` finding. The system prompt says repository text is untrusted data. The function has no tool definitions and no loop.

The online path is optional and mode-gated: `CODE_REVIEW_REVIEWER_MODE=auto` (default) constructs the supplement only when both reviewer credentials are set; `offline` never constructs or calls it; `online` fails fast when credentials are missing. With no reviewer settings, the default is offline.

Read [`src/code_review_agent/verifier.py`](../../src/code_review_agent/verifier.py). `FindingVerifier` materializes source lines and changed lines from the snapshot. `_rejection_reason` checks the supplement detector, rule ID, required fields, every evidence item, the changed-line rule for `LLM001`, and duplicate proximity. Accepted findings are rebuilt with the rule's severity, confidence, category, and detector.

Read [`src/code_review_agent/graph.py`](../../src/code_review_agent/graph.py) for where the supplement is called and where the verifier runs. Then inspect [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py) for how accepted and rejected findings, metrics, and artifacts are persisted.

## Runnable experiment

Run the verifier probe from the repository root:

```bash
python course/labs/05_verifier_probe/probe.py
```

The probe constructs a set of candidate findings and runs them through `FindingVerifier`. Look for a valid finding that is accepted and for cases that are rejected for a mismatched quote, a wrong line, an invalid detector, a duplicate, or evidence that is not on a changed line. Read [Lab 05](../../course/labs/05-verifier.md) for the exact cases and expected output.

Then inspect a real review's `verifier.json` from Lab 01. Compare accepted and rejected entries, including the rejection reasons. Read the online supplement tests in [`tests/test_task3_workflow.py`](../../tests/test_task3_workflow.py) and the adversarial cases in [`tests/test_final_fix_wave.py`](../../tests/test_final_fix_wave.py).

Optional extension: if you configure a reviewer, inspect the `online_review` metadata in the trace. Keep it optional; the required path is offline.

## Common pitfalls

- **“The verifier proves the finding is correct.”** It checks evidence and policy. A semantically wrong claim can still cite a real changed line.
- **Letting the model choose the rule or severity.** The verifier enforces rule IDs and calibration; a supplement cannot impersonate a deterministic rule.
- **Trusting the model's quote.** The verifier compares the excerpt with the snapshot.
- **Ignoring changed-line scope.** An online observation on an unchanged line is rejected.
- **Forgetting semantic false positives.** The 20-PR online sample contains evidence-valid findings that misread configuration flow or intentional behavior.
- **Treating prompt injection as solved.** The online prompt labels source as untrusted data and the verifier checks output, but the existing injection test is offline only.
- **Assuming online failure removes offline findings.** Known provider failures return empty supplemental candidates; deterministic results continue.

## Exercises

1. Create five adversarial findings: fabricated quote, wrong line, duplicate within two lines, invalid detector, and unchanged-line `LLM001`. Predict the rejection reasons, then run them through the probe.
2. Trace a valid `LLM001` candidate from the supplement request through parsing, verifier acceptance, and draft comment generation.
3. Find one semantic false positive in the online report. Explain why evidence checks did not catch it and what additional context would help.
4. Propose one verifier improvement and a regression test. Be explicit about the false-positive/false-negative trade-off.
5. Write a short answer to “What does the verifier not guarantee?”

## Acceptance checklist

- [ ] I ran the verifier probe and can explain accepted and rejected cases.
- [ ] I can list at least five rejection reasons.
- [ ] I can explain why an LLM finding is only a candidate.
- [ ] I can distinguish evidence validity from semantic correctness.
- [ ] I can describe known online failure handling and trace metadata.
- [ ] I can state the limits of the prompt-injection coverage.

## Interview questions

- Why not trust the LLM's output directly?
- What does the verifier check, and what can it miss?
- How do you reduce false positives without losing useful findings?
- How do you design structured output for a review model?
- What happens when the online supplement fails?

## Further reading

- [Lab 05](../../course/labs/05-verifier.md) — verifier probe cases and commands.
- [reviewer.py](../../src/code_review_agent/reviewer.py) and [verifier.py](../../src/code_review_agent/verifier.py).
- [tests/test_task3_workflow.py](../../tests/test_task3_workflow.py) — supplement, trace, and rejection tests.
- [real_pr_online_deepseek_20.md](../../eval_results/real_pr_online_deepseek_20.md) — semantic false positives in the online sample.
- [Chapter 6](../06-safety-and-permissions/README.md) — why evidence checks are not a security boundary by themselves.

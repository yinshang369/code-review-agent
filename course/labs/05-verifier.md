# Lab 05 — Verifier Probe

English | [简体中文](05-verifier.zh-CN.md)

**Goal:** see exactly what the deterministic `FindingVerifier` accepts and rejects. This is the concrete reference for chapter 5.

## Run it

From the repository root:

```bash
python course/labs/05_verifier_probe/probe.py
```

The probe is offline. It constructs a small `src/app.py` patch and six candidate cases, runs each through `FindingVerifier`, and prints `PASS` or `FAIL`. It exits with code 0 only if every case matches its expected counts and reason.

## Expected observations

```text
== Lab 05: FindingVerifier probe ==
[PASS] legal: accepted=1, rejected=0
[PASS] wrong_quote: accepted=0, rejected=1
  rejected reason: evidence quote does not match source
[PASS] wrong_line_number: accepted=0, rejected=1
  rejected reason: evidence line does not exist
[PASS] wrong_detector: accepted=0, rejected=1
  rejected reason: unsupported supplement detector
[PASS] unchanged_line: accepted=0, rejected=1
  rejected reason: supplement evidence is not on a changed line
[PASS] duplicate_candidate: accepted=1, rejected=1
  rejected reason: duplicate finding
```

## What each case shows

- **legal:** an `LLM001` candidate with the supplemental detector, a real changed line, and an exact excerpt is accepted and calibrated by the rule.
- **wrong_quote:** the excerpt differs from the snapshot; the verifier rejects it.
- **wrong_line_number:** the line does not exist; the verifier rejects it.
- **wrong_detector:** a candidate with `LLM001` but a deterministic detector is rejected; a supplement cannot impersonate a deterministic rule.
- **unchanged_line:** the line exists, but it is not on a changed line; the verifier rejects it.
- **duplicate_candidate:** the first candidate is accepted; the second has the same rule, path, and a line within two, so it is rejected as a duplicate.

## Read the code

Open `probe.py` and then `src/code_review_agent/verifier.py`. In `FindingVerifier._rejection_reason`, follow the checks in order: supplement detector, rule ID, required fields, each evidence item, changed-line rule for `LLM001`, and duplicate proximity. Then look at how accepted findings are rebuilt with the rule's severity, confidence, category, and detector.

The verifier checks evidence and policy. It does not prove that the claim about behavior is semantically correct. A candidate can cite a real changed line and still misread the code.

## Extension exercises

1. Add a case for a missing required field, such as an empty recommendation.
2. Add a case for a valid deterministic rule ID with the wrong detector; explain which check should reject it.
3. Inspect `verifier.json` from [Lab 01](01-baseline.md) and compare accepted and rejected entries.
4. Read the online supplement tests in `tests/test_task3_workflow.py`. Identify how a successful zero-finding response is distinguished from a provider failure.
5. Optional: set `CODE_REVIEW_REVIEWER_MODE` to `online` (or `auto`) with both reviewer credentials and inspect the trace metadata for an online call. Keep the required path offline.

## Questions to answer

1. Why is the legal candidate accepted, and which fields does the verifier calibrate?
2. What is the difference between a wrong quote and a wrong line?
3. Why can a supplement not use a deterministic rule?
4. Why is a duplicate within two lines rejected?
5. What can the verifier not catch? Give an example from the online report.
6. Does this lab prove that prompt injection is safe? Explain.

## Windows and POSIX

The command is identical on both platforms from the repository root. The probe does not use the network or a real API key. Use `python`, not `python3`.

## If it fails

- Run from the repository root; the probe adds `src/` to `sys.path`.
- Install the project with `python -m pip install -e .[dev]`.
- If a case prints `FAIL`, read the actual accepted/rejected counts and reasons; do not change expectations without checking `verifier.py`.
- If a new case is added, make sure it uses a real changed line from the fixture.

## Next

Read [chapter 5](../05-evidence-and-verification/README.md) and [chapter 6](../06-safety-and-permissions/README.md). [Lab 02](02-agent-loop.md) shows the verifier receiving candidates from a teaching loop.

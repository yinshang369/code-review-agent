# Chapter 9 — Interview Storytelling and Portfolio

English | [简体中文](README.zh-CN.md)

**Time:** 3–5 hours · **Required for the interview and portfolio track** · **Output:** a three-minute demo, a ten-minute deep dive, and a claims ledger.

## Learning objectives

By the end of this chapter you can:

- turn the project into a problem → constraint → decision → trade-off → result narrative;
- deliver a three-minute demo and a ten-minute architecture deep dive;
- answer project-specific and general Agent engineering questions with evidence;
- tailor résumé bullets without inventing impact;
- run a mock interview and give useful feedback;
- keep every claim aligned with the evidence register.

## Why it matters

A strong project does not automatically produce a strong interview. Candidates often spend the first minute listing frameworks, claim production impact they cannot defend, or recite a 1.00 score without its scope. This chapter makes your explanations as disciplined as the system.

This chapter builds on the project-specific material under `course/09-interview/`:

- [CASE_STUDY.md](CASE_STUDY.md) — problem, constraints, architecture, trade-offs, evidence, results, reflection, and “what not to say.”
- [INTERVIEW.md](INTERVIEW.md) — one-minute explanation, trade-offs, evaluation meaning, limitations, review findings, and follow-ups.
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — a timed three-minute walkthrough.
- [RESUME.md](RESUME.md) — constrained résumé bullets and scope notes.

Use them as source material; the full question set is in [QUESTION_BANK.md](../QUESTION_BANK.md).

## Core concepts

- **Problem → constraint → decision → trade-off → result:** the spine of a good project story.
- **STAR for behavioral questions:** Situation, Task, Action, Result. Use it for conflict, ambiguity, failure, and prioritization stories, not for architecture deep dives.
- **Demo arc:** frame the product and non-goals, show one bounded review, inspect one finding and one rejected candidate, show trace/artifacts, state limits.
- **Deep dive:** a whiteboard explanation of the workflow, data contracts, verifier, and failure boundaries.
- **Failure story:** a specific failure mode, how it was found, the fix, the regression test, and the residual risk. The copied-index stat-cache issue and the Git containment review are strong examples.
- **Claims ledger:** a table with claim, evidence, scope, what it does not prove, and next measurement. It prevents 1.00 from becoming “production precision.”
- **Project-specific vs general questions:** the first asks what you built; the second asks how you would design a different Agent system. Prepare both.

## Code tour

Read the project-specific sources in this order:

1. [CASE_STUDY.md](CASE_STUDY.md) — the full narrative and evidence matrix.
2. [INTERVIEW.md](INTERVIEW.md) — the one-minute explanation and trade-offs.
3. [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — the timed demo.
4. [RESUME.md](RESUME.md) — the bullet variants and scope note.
5. [ARCHITECTURE.md](../../ARCHITECTURE.md), [METRICS.md](../../METRICS.md), and [docs/reference/evidence-register.md](../../docs/reference/evidence-register.md) — the evidence behind the story.
6. [QUESTION_BANK.md](../QUESTION_BANK.md) — full answers and rapid drills.

Then run the labs whose artifacts you plan to show. Know which lab produced any trace you show.

## Runnable experiment

This chapter's “lab” is a set of recorded drills.

**Drill 1 — three-minute demo.** Follow [DEMO_SCRIPT.md](DEMO_SCRIPT.md). Record yourself. Check that you cover the product boundary, one finding, one rejected candidate, trace/artifacts, and the honest metric caveat.

**Drill 2 — ten-minute deep dive.** On a whiteboard or blank page, draw the workflow from provider to verifier to artifacts. Explain the online supplement, the four filters, the SSE contract, and one security boundary.

**Drill 3 — thirty-minute mock.** Use [QUESTION_BANK.md](../QUESTION_BANK.md). Have a partner pick two full questions per chapter and one rapid drill, then ask “why” twice for each answer.

**Drill 4 — claims ledger.** Build a table with at least these rows:

| Claim | Evidence | Scope | What it does not prove | Next measurement |
|---|---|---|---|---|
| 21 synthetic cases pass | offline baseline and evidence register | Fixed synthetic suite | Real-PR quality | Representative corpus |
| Strict useful precision 13/31 | online sample report | 20-PR convenience sample, one evaluator | Production KPI | Independent labels and acceptance |
| Prompt-injection test passes | evaluation boundary | Offline path only | Online model safety | Online adversarial evaluation |
| Git boundary has regression tests | security test suite | Listed layouts and failure modes | All Git layouts or future changes | Re-run on dependency updates |

## Common pitfalls

- **Reciting 1.00.** Say “21 synthetic cases” and “regression signal,” then give the online sample with its scope.
- **Calling it an autonomous agent.** It is a workflow with an optional single supplement; chapter 2 is a separate teaching loop.
- **Starting with the tech stack.** Start with the problem and constraint.
- **No failure story.** “It was hard” is not a story. Name the failure mode, fix, test, and residual risk.
- **Inconsistent numbers.** Use the evidence register; do not improvise percentages.

## Exercises

1. Write your 60-second introduction in five sentences: problem, constraint, decision, trade-off, evidence.
2. Record the three-minute demo. Watch it and cut anything that is not product boundary, evidence, or limitation.
3. Draw the architecture from memory. Mark the online supplement, the four filters, the verifier, SSE, and artifacts.
4. Prepare two failure stories: the Git containment review and the copied-index stat-cache fix. For each, name the test.
5. Tailor two résumé bullets from [RESUME.md](RESUME.md) to a specific job description. Keep every number scoped.
6. Run a 30-minute mock with a partner and score: clarity, evidence, depth, honesty, and time control.

## Acceptance checklist

- [ ] I can give the three-minute demo without reading a script.
- [ ] I can whiteboard the architecture for ten minutes and answer two “why” follow-ups per box.
- [ ] I can answer project-specific and general questions from the question bank.
- [ ] I can tell two failure stories with fixes, tests, and residual risks.
- [ ] Every number in my résumé and project page appears in my claims ledger with a scope.
- [ ] I have completed at least one recorded mock interview and acted on feedback.

## Interview questions

- Tell me about this project in 60 seconds.
- What was the hardest bug or trade-off?
- Why not an autonomous agent?
- How do you know your evaluation is honest?
- What would you do differently if you started again?
- How would you design an Agent for a different domain?

## Further reading

- [CASE_STUDY.md](CASE_STUDY.md) — full narrative and evidence matrix.
- [INTERVIEW.md](INTERVIEW.md) — one-minute explanation and follow-ups.
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) — timed demo.
- [RESUME.md](RESUME.md) — résumé bullets and scope notes.
- [QUESTION_BANK.md](../QUESTION_BANK.md) — full interview answers.
- [Chapter 7](../07-evaluation-and-metrics/README.md) — metric honesty.

# Question Bank

English | [简体中文](QUESTION_BANK.zh-CN.md)

Four questions per chapter: two full interview answers and two rapid drills. A **full answer** gives a 30-second response, an expansion, a likely follow-up, evidence links, and a common mistake. A **rapid drill** is a short prompt to answer aloud in 60–90 seconds; an answer pointer and evidence link are provided for self-check.

Use the bank after reading a chapter, not instead of running its lab. Answers should be adapted to your own project experience; do not recite them as a script. Evidence links point to the source of truth, not to a second copy of the claims.

## Chapter 1 — Agent Engineering from One Offline Review

### Q1.1 Is this project an autonomous agent?

**Full answer**

- **30-second answer:** No. The production path is a fixed serial LangGraph workflow with an optional single structured LLM supplement. The four specialist nodes filter candidates by category and focus; the online supplement is called once; `FindingVerifier` is the final authority. There is no model-selected tool loop. The chapter 2 lab is a separate teaching implementation.
- **Expand:** `ReviewService.create_review` collects a snapshot, runs the graph, persists artifacts, and returns a result. The graph has deterministic edges from scope to reporter. The online supplement can add `LLM001` candidates only. `CODE_REVIEW_REVIEWER_MODE` is `auto` (default), `offline`, or `online`: `offline` never constructs it, `auto` uses it only with both credentials, and `online` fails fast without them. This is a workflow chosen for auditability and bounded behavior.
- **Likely follow-up:** What would make it an agent? A loop where the model chooses tools, observes results, updates state, and decides when to stop, with budgets and approval boundaries. Adding one LLM call does not create that loop.
- **Evidence:** [graph.py](../src/code_review_agent/graph.py), [reviewer.py](../src/code_review_agent/reviewer.py), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 1](01-orientation/README.md).
- **Common mistake:** Calling it multi-agent because there are four specialist nodes. They are filters, not independent model calls.

### Q1.2 What does the 21/21 offline baseline prove?

**Full answer**

- **30-second answer:** It proves regression and boundary coverage for the deterministic analyzer, verifier, and service contracts on a fixed synthetic suite. It does not prove real-PR quality. The 1.00 literal precision, recall, and F1 are fixture results on 21 synthetic cases, not production metrics.
- **Expand:** The suite covers Python and TypeScript rules, maintenance findings, test gaps, duplicate verification, prompt injection on the offline path, path traversal, GitHub upstream failure, and SSE ordering. Cases fail on extra false positives, duplicates, wrong severity, or locations outside a two-line tolerance. Passing all 21 shows the fixed labels and boundaries still behave as specified.
- **Likely follow-up:** What does it not prove? Online model quality, representative PR coverage, human acceptance, cost, or full-defect recall. Those require separate evidence.
- **Evidence:** [evaluation.py](../src/code_review_agent/evaluation.py), [offline_baseline.json](../eval_results/offline_baseline.json), [METRICS.md](../METRICS.md), [evidence register](../docs/reference/evidence-register.md).
- **Common mistake:** Quoting 1.00 as "the agent's precision" without saying "on 21 synthetic cases."

### Q1.3 Why start with an offline baseline instead of the online path?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** Determinism, no API key, fast feedback, and a stable regression reference. Without a fixed baseline you cannot tell whether a model or prompt change helped, or whether the deterministic fallback still works. Online is an optional supplement in this repository, not a prerequisite for understanding the system.

**Evidence:** [README.md](../README.md), [chapter 1](01-orientation/README.md), [Lab 00](labs/00-offline-smoke.md).

### Q1.4 What are the project's non-goals?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** It does not execute reviewed code, modify repositories, post comments, apply fixes, merge, or publish PR reviews. It produces evidence-backed drafts for human review. GitHub access is GET-only; local review is read-only. Those boundaries are product choices, not missing features to hand-wave away.

**Evidence:** [README.md](../README.md), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 1](01-orientation/README.md).

## Chapter 2 — The Agent Loop and Tool Calling

### Q2.1 How do you prevent an agent loop from running forever?

**Full answer**

- **30-second answer:** Put explicit limits around the loop: a maximum number of steps, a token/time budget, a stop condition, duplicate-tool detection, and error handling. The model proposes; the loop validates the action, runs the tool, records the observation, and checks whether it can stop. Do not rely on the model to remember to stop.
- **Expand:** A minimal loop has state, a model decision, a tool schema, an observation, and a termination check. Unknown tools and malformed arguments should produce a structured error the model can recover from or the loop can stop on. Repeated calls with the same arguments should trigger a no-progress guard. Tests should cover the happy path, a bad argument, a timeout, an unknown tool, and reaching the step limit.
- **Likely follow-up:** What if the model keeps calling the same tool with different arguments? Hash the action and arguments, limit consecutive repeated tools, and cap total steps. Return a partial result or ask for human review instead of looping indefinitely.
- **Evidence:** [Lab 02 guide](labs/02-agent-loop.md), [chapter 2](02-agent-loop/README.md), [reviewer.py](../src/code_review_agent/reviewer.py).
- **Common mistake:** Adding "please stop when done" to the prompt and calling that a stop condition.

### Q2.2 How do you test a tool-calling agent without an API key?

**Full answer**

- **30-second answer:** Separate the model interface from the tools, inject a scripted mock model, and assert the full loop behavior: tool selection, argument validation, observations, state transitions, final output, and failure paths. Use deterministic fixtures and a verifier for the result. The network is not part of the test.
- **Expand:** The mock model can return a planned sequence of actions. The tools can run against a synthetic repository snapshot. Tests cover a successful submission, an unknown tool, malformed arguments, a tool timeout, a duplicate call, and the maximum-step limit. For the real HTTP parser, an optional `MockTransport` can exercise request and response handling without a key.
- **Likely follow-up:** How do you test the real model? Use a small, versioned online evaluation with recorded prompts, model IDs, token counts, and failures. Do not make a live model call a required CI gate.
- **Evidence:** [Lab 02 guide](labs/02-agent-loop.md), [test_agent_loop.py](../course/labs/02_agent_loop/test_agent_loop.py), [chapter 2](02-agent-loop/README.md).
- **Common mistake:** Only testing prompt strings or only testing the final answer; the interesting behavior is the loop.

### Q2.3 When would you not use an agent loop?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** When the steps are known, the output must be deterministic, latency and cost are tight, or the action space is dangerous. A fixed workflow is easier to audit, test, and bound. This repository uses a workflow for review and keeps the loop as a teaching experiment. Use a loop when the next step genuinely depends on what the model observes and you can afford the variability.

**Evidence:** [chapter 2](02-agent-loop/README.md), [graph.py](../src/code_review_agent/graph.py), [Lab 02](labs/02-agent-loop.md).

### Q2.4 What is the difference between a tool call and an ordinary function call?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** An ordinary function call is code invoking code. A tool call is a model-emitted structured request, routed through a schema, with argument validation, authorization, execution, and an observation returned to the model. In this repository, production code calls providers and analyzers directly; there is no model tool-calling loop. The loop lab adds that layer.

**Evidence:** [reviewer.py](../src/code_review_agent/reviewer.py), [Lab 02](labs/02-agent-loop.md), [chapter 2](02-agent-loop/README.md).

## Chapter 3 — State Graphs and Observable Execution

### Q3.1 Why are there four specialist nodes if they are not four LLM agents?

**Full answer**

- **30-second answer:** They are deterministic filter stages. Each one selects candidates whose category matches its focus, and the graph records a trace event for that stage. They make responsibilities and progress visible without adding four model calls. The online supplement is called once, before these filters, and its `LLM001` findings flow through the correctness branch.
- **Expand:** `_specialist(name, categories)` reads the shared candidates, filters by `name in focus_categories` and `item.category in categories`, and appends selected findings. If a focus category is excluded, its candidates are not carried forward. This is routing and filtering, not independent reasoning, tool use, or debate.
- **Likely follow-up:** When would separate agents help? When each role needs a different context, tool set, or parallel investigation, and the coordination cost is justified. Review tasks often benefit more from deterministic filtering and a single verifier.
- **Evidence:** [graph.py](../src/code_review_agent/graph.py), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 3](03-state-graph/README.md).
- **Common mistake:** Describing the pipeline as "multi-agent" to make it sound more advanced.

### Q3.2 How does the streaming API guarantee one terminal result?

**Full answer**

- **30-second answer:** The service emits progress events from the worker, then exactly one `result` event. The API stops iterating after `result`, and the evaluation boundary checks that progress precedes the terminal result and that there is exactly one result. A failed review still returns a terminal result with `status: failed`.
- **Expand:** `stream_review` runs `create_review` in a worker thread and puts `("progress", event)` or `("result", result)` on a queue. The endpoint serializes SSE frames and returns after the result. The frontend parser stops at the terminal frame. There is no cancellation protocol in v0.1; a client disconnect is not a reliable cancel.
- **Likely follow-up:** What if the worker raises? `create_review` has a failure path that writes a failed result and trace; the worker still enqueues a result. The important contract is "one terminal event," not "always completed."
- **Evidence:** [api.py](../src/code_review_agent/api.py), [service.py](../src/code_review_agent/service.py), [tests/test_task3_workflow.py](../tests/test_task3_workflow.py), [chapter 3](03-state-graph/README.md).
- **Common mistake:** Claiming WebSocket, multiple result events, or reliable client-disconnect cancellation.

### Q3.3 Why is the graph serial rather than parallel?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** Serial execution gives deterministic ordering, simple failure boundaries, and an easy-to-audit trace. The cost is throughput and latency. Independent specialists could be parallelized later with deterministic merge order, but the current v0.1 prioritizes explainability over speed. Do not claim parallelism that does not exist.

**Evidence:** [graph.py](../src/code_review_agent/graph.py), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 3](03-state-graph/README.md).

### Q3.4 What is in a trace event?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** Sequence, timestamp, node, status, metadata, sorted state keys (excluding callback/trace), and next node. The service sanitizes and persists events. Trace supports audit and SSE progress; it is not a full state dump. Adding nodes also means updating the next-node mapping, which is a maintenance trap worth noticing.

**Evidence:** [graph.py](../src/code_review_agent/graph.py), [service.py](../src/code_review_agent/service.py), [chapter 3](03-state-graph/README.md).

## Chapter 4 — Bounded Tools and Context

### Q4.1 Why is `shell=False` not enough to run Git safely on an untrusted repository?

**Full answer**

- **30-second answer:** Git can execute repository-configured hooks, fsmonitor commands, external diff drivers, and filters. Repository metadata can also redirect config or object access outside the repository. Avoiding a shell does not stop those features. The provider resolves one Git executable, isolates configuration and environment, forces safe settings, uses a temporary index, bounds time/output, kills the process tree, and rejects dangerous metadata layouts.
- **Expand:** The boundary disables inherited/system/global config, fsmonitor, hooks, external diff, prompts, and optional index locks; it sets `GIT_NO_LAZY_FETCH=1`. It rejects `.git` gitfiles, metadata symlinks/reparse points, `commondir`, `config.worktree`, alternates, includes, executable filters, partial-clone helpers, and redirecting config. Each of these has a regression test.
- **Likely follow-up:** What is still unsupported? Linked worktrees, submodules, partial clones, and custom filters require a broader containment design and are explicitly rejected in v0.1. That is a compatibility trade-off, not a hidden bug.
- **Evidence:** [local_git.py](../src/code_review_agent/providers/local_git.py), [tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 6](06-safety-and-permissions/README.md).
- **Common mistake:** "We use `shell=False` and an argument allowlist, so it is safe." The repository's own review found that this is insufficient.

### Q4.2 How do you bound context, and why those limits?

**Full answer**

- **30-second answer:** The local provider caps candidate files at 80, diff lines at 6,000, cumulative diff bytes at 1 MB, and per-file bytes at 1 MB; the UI preview is capped at 120,000 characters. It skips binary, generated, vendor, and similar files. Test-path discovery is capped at 81 records, and an incomplete index suppresses test-gap findings.
- **Expand:** Preflight runs first, and the first 80 candidates consume capacity even if later ones are skipped, so an 81st candidate does not trigger blob metadata or content reads. Deleted files are checked on the base side. Skipped paths are recorded when observed within the bounded preflight. The limits trade coverage for cost, safety, and responsiveness; they are not claims that everything relevant was reviewed.
- **Likely follow-up:** How would you change the limits? Measure precision, latency, and cost on a representative corpus, make limits configurable if needed, and keep regression tests for the new boundaries. Do not simply raise them without evidence.
- **Evidence:** [local_git.py](../src/code_review_agent/providers/local_git.py), [service.py](../src/code_review_agent/service.py), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 4](04-tools-and-context/README.md).
- **Common mistake:** Thinking only analyzed files count toward the budget, or reporting a test gap when the test index was truncated.

### Q4.3 How do you handle prompt injection from repository content?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** Treat repository text as untrusted data, never as instructions. The online prompt says so; deterministic code does not follow text from source files. In production, there is no LLM tool-calling loop, so a successful injection cannot directly execute tools. The verifier rejects unsupported or unchanged-line findings. The existing `source-prompt` evaluation runs on the offline path, so it does not prove online model safety. Do not overclaim.

**Evidence:** [reviewer.py](../src/code_review_agent/reviewer.py), [evaluation.py](../src/code_review_agent/evaluation.py), [chapter 5](05-evidence-and-verification/README.md), [chapter 6](06-safety-and-permissions/README.md).

### Q4.4 How do the GitHub and local Git providers differ?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** The local provider reads a physical `.git` directory under configured allowed roots, uses allowlisted Git commands, supports changeset, maintenance, and combined modes, and handles working-tree or base/head inputs. The GitHub provider accepts a standard PR URL, uses authenticated GET requests for metadata, trees, and file patches, supports changeset only, and never clones, writes, comments, or merges.

**Evidence:** [local_git.py](../src/code_review_agent/providers/local_git.py), [github.py](../src/code_review_agent/providers/github.py), [README.md](../README.md), [chapter 4](04-tools-and-context/README.md).

## Chapter 5 — Evidence, Verification, and Trustworthy Output

### Q5.1 Why is the LLM only a candidate generator?

**Full answer**

- **30-second answer:** A model can hallucinate a line, misread a patch, or produce a plausible but wrong claim. The verifier checks that each candidate uses an allowed rule, has required fields, quotes existing source lines exactly, and—for `LLM001`—points to a changed line. It deduplicates and calibrates severity. The model's job is recall; the deterministic path decides what is accepted.
- **Expand:** The online supplement returns `LLM001` candidates. The verifier checks the detector, rule ID, evidence path, line range, exact excerpt, changed-line constraint, and duplicate proximity. It then replaces severity, confidence, category, and detector with the rule's calibrated values. Rejected candidates are retained with a reason, so the audit shows what was filtered and why.
- **Likely follow-up:** What can the verifier not catch? Evidence can be valid while the semantic claim is wrong. The 20-PR sample includes such false positives: the model misread configuration flow or intentional behavior. A stronger verifier needs call-site context, PR-contract checks, and semantic review; the current verifier is not a truth oracle.
- **Evidence:** [reviewer.py](../src/code_review_agent/reviewer.py), [verifier.py](../src/code_review_agent/verifier.py), [tests/test_task3_workflow.py](../tests/test_task3_workflow.py), [online report](../eval_results/real_pr_online_deepseek_20.md).
- **Common mistake:** Saying "the verifier proves the finding is correct." It verifies evidence and policy, not semantics.

### Q5.2 What happens when the online supplement fails?

**Full answer**

- **30-second answer:** Known provider failures—timeout, HTTP error, transport error, invalid response—are captured in the supplement result with an error type and empty findings. The graph records the online status in the trace, and the deterministic candidates continue to the verifier. The review can still complete offline.
- **Expand:** `CODE_REVIEW_REVIEWER_MODE=auto` (default) constructs the supplement only when both credentials are present; `offline` never constructs it; `online` fails fast without credentials. Its result includes success status, latency, model, token counts, response count, accepted candidates, error type, and HTTP status. The trace distinguishes a successful zero-finding response from a failed call. The verifier still validates any surviving `LLM001` candidates.
- **Likely follow-up:** Would you add retries or a circuit breaker? For a production online-first path, yes: bounded retries with jitter, a circuit breaker, per-request budgets, and observability. For this repository, the supplement is best-effort and optional; the offline path is the fallback.
- **Evidence:** [reviewer.py](../src/code_review_agent/reviewer.py), [graph.py](../src/code_review_agent/graph.py), [tests/test_task3_workflow.py](../tests/test_task3_workflow.py), [chapter 5](05-evidence-and-verification/README.md).
- **Common mistake:** Claiming online failure always fails the review, or that fallback is silent. The trace records the failure.

### Q5.3 What is `LLM001`, and why must it point to a changed line?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** `LLM001` is the supplemental observation rule. Its severity and confidence come from the rule, not the model. The candidate must use the supplemental detector and cite a new-side changed line. That restricts noise to the change under review and makes the claim inspectable. It still does not make the semantic claim correct.

**Evidence:** [verifier.py](../src/code_review_agent/verifier.py), [reviewer.py](../src/code_review_agent/reviewer.py), [chapter 5](05-evidence-and-verification/README.md).

### Q5.4 How would you reduce online false positives?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** Improve semantic verification and context, not just the prompt: check call sites, configuration flow, and PR intent; cluster semantic duplicates; require concrete impact; use a labeled set to measure precision and recall; keep the human in the loop. Tightening a prompt may hide some failures while losing useful findings.

**Evidence:** [online report](../eval_results/real_pr_online_deepseek_20.md), [METRICS.md](../METRICS.md), [chapter 5](05-evidence-and-verification/README.md).

## Chapter 6 — Security Boundaries and Permissions

### Q6.1 What was the most important security lesson in this project?

**Full answer**

- **30-second answer:** `shell=False` and an argument allowlist did not prevent code execution. Git can invoke repository-configured fsmonitor hooks, external diff drivers, and filters, and Git metadata can redirect config or object access outside the repository. The fix was a containment boundary: a resolved Git executable, isolated config and environment, a temporary index, bounded output and time, process-tree termination, and rejection of dangerous layouts, all backed by regression tests.
- **Expand:** The tests show that a malicious fsmonitor cannot create its marker, a later `PATH` change cannot replace Git, a working-tree review does not refresh the real index, and a timeout cannot leave a descendant alive. The provider also disables lazy fetch and rejects gitfiles, metadata links, alternates, includes, executable filters, and redirecting config.
- **Likely follow-up:** What remains? Linked worktrees and submodules are unsupported; online prompt injection is not proven safe; the local API has no authentication; artifacts may contain source snippets; SQLite is single-process. Those are explicit residual risks, not reasons to stop using the tool.
- **Evidence:** [local_git.py](../src/code_review_agent/providers/local_git.py), [tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py), [INTERVIEW.md](09-interview/INTERVIEW.md), [chapter 6](06-safety-and-permissions/README.md).
- **Common mistake:** "We disabled the shell, so it is safe." The project's own review disproved that.

### Q6.2 How do you redact secrets without corrupting evidence?

**Full answer**

- **30-second answer:** Use one contextual sanitizer across SQLite, API results, and artifacts. It redacts secret-valued fields, Authorization values, contextual assignments, known provider prefixes, and configured GitHub or OpenAI secrets, while preserving schema keys, paths, identifiers, and ordinary evidence. The tests check both redaction and preservation.
- **Expand:** `SecretSanitizer` walks mappings, lists, and strings. Secret field names are replaced; text patterns catch common token shapes and assignments; configured secrets are removed by exact match. Schema keys such as `token_use` or metric names are preserved. The sanitizer is not entropy-based, so an unrecognized secret can still leak; artifacts may also contain source snippets by design.
- **Likely follow-up:** What would you add for production? A stronger DLP policy, allowlisted evidence storage, encryption, retention limits, and tests for false negatives. Do not put real secrets in reviewed repositories in the first place.
- **Evidence:** [store.py](../src/code_review_agent/store.py), [tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py), [chapter 6](06-safety-and-permissions/README.md).
- **Common mistake:** Redacting every long string or every evidence quote, which destroys auditability; or claiming pattern-based redaction is complete.

### Q6.3 Why does the product not auto-post comments or apply fixes?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** The output is decision support, not an autonomous actor. Evidence quality is not yet sufficient for production trust; false positives and semantic errors remain. Copy-only drafts keep repository and social side effects under human control. GitHub access is GET-only, and the UI has no apply, post, merge, or publish action.

**Evidence:** [README.md](../README.md), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 6](06-safety-and-permissions/README.md).

### Q6.4 What is the difference between prompt injection and code execution in this project?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** Prompt injection targets the model's instructions through untrusted text; code execution targets Git hooks, config, filters, and process behavior through a hostile repository. The project has a tested containment boundary for the Git execution path. For prompt injection, it treats source as data and checks model output, but the existing test only covers the offline path; online safety is not proven. They are separate threat models.

**Evidence:** [reviewer.py](../src/code_review_agent/reviewer.py), [local_git.py](../src/code_review_agent/providers/local_git.py), [evaluation.py](../src/code_review_agent/evaluation.py), [chapter 6](06-safety-and-permissions/README.md).

## Chapter 7 — Evaluation and Metric Honesty

### Q7.1 What do your metrics actually show?

**Full answer**

- **30-second answer:** The 21 synthetic cases pass; the 1.00 literal scores are a regression result on a fixed fixture set, not real-PR quality. The 20-PR online convenience sample reports strict useful precision 13/31, semantic comment recall 7/33, human-comment recall 0/14, and 449,791 tokens. CNY cost is still TODO. These are not production KPIs.
- **Expand:** Strict useful precision penalizes semantic duplicates. The 33 line-comment weak labels include 14 human comments; comment recall is not full-defect recall. Full-defect recall is undefined because comments do not exhaustively label defects. The sample is small, single-date, and single-evaluator.
- **Likely follow-up:** What would you measure next? A consented, redacted, versioned corpus with at least two independent labels per PR, inter-rater agreement, maintainer acceptance, a verified price row, and a replay of the frozen sample. Report precision and recall by language and severity.
- **Evidence:** [METRICS.md](../METRICS.md), [online report](../eval_results/real_pr_online_deepseek_20.md), [offline baseline](../eval_results/offline_baseline.json), [evidence register](../docs/reference/evidence-register.md).
- **Common mistake:** Quoting 1.00 as production precision, treating 13/31 as a KPI, or treating 7/33 as full-defect recall.

### Q7.2 Why do ordinary reviews return null quality metrics?

**Full answer**

- **30-second answer:** An ordinary review has no independent labels, so precision, recall, F1, severity accuracy, localization, and test-gap quality are undefined. Returning `null` is more honest than inventing a denominator. Operational and actionability fields such as candidate counts, verifier rejection, latency, and token use remain available.
- **Expand:** The service computes operational metrics from candidates and accepted findings, then explicitly sets quality fields to `null`. The labeled evaluation is a separate action: `POST /evaluations` runs the fixed synthetic suite. Using accepted findings as both prediction and truth would create meaningless perfect scores; the design avoids that.
- **Likely follow-up:** How could you label ordinary reviews? Independent human adjudication, maintainer accept/reject decisions, and a versioned rubric. Acceptance alone is not ground truth, and a model's own output is never truth.
- **Evidence:** [service.py](../src/code_review_agent/service.py), [metrics.py](../src/code_review_agent/metrics.py), [tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py), [chapter 7](07-evaluation-and-metrics/README.md).
- **Common mistake:** Reporting a self-referential 1.00, or treating "the model accepted it" as ground truth.

### Q7.3 Why is 13/31 called strict useful precision?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** It counts useful, independent findings in the numerator and penalizes semantic duplicates, so 13 of 31 accepted findings are strict useful. The choice reflects product usefulness, not model correctness alone.

**Evidence:** [METRICS.md](../METRICS.md), [online report](../eval_results/real_pr_online_deepseek_20.md), [chapter 7](07-evaluation-and-metrics/README.md).

### Q7.4 Why is CNY cost still TODO when token counts are available?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** The sample records 449,791 tokens in total. But the API returned a model identifier for which no verified, versioned price row existed, so a CNY estimate would be fabricated. Token telemetry is preserved so cost can be recomputed once a price row is verified.

**Evidence:** [METRICS.md](../METRICS.md), [online report](../eval_results/real_pr_online_deepseek_20.md), [chapter 7](07-evaluation-and-metrics/README.md).

## Chapter 8 — Deployment, Operations, and Productization

### Q8.1 How would you scale this from a local workbench to a service?

**Full answer**

- **30-second answer:** Keep the review workflow, but move execution behind a queue and workers, store immutable snapshots and artifacts in shared storage, and use a database that supports concurrency. Add authentication and tenant isolation, rate limits, idempotency, cancellation, observability, and cost controls. The current local workbench is single-process and unauthenticated; it is not a production service.
- **Expand:** A service version needs explicit job states, retry policy, dead-letter handling, and a stable result contract. SSE can remain the progress channel, but the worker and result store must outlive a client connection. Artifacts need retention and access control. Online calls need timeouts, budgets, and circuit breakers. The deterministic verifier and trace should survive the move unchanged.
- **Likely follow-up:** What breaks first? Long online calls, SQLite write contention, a single process, missing auth, large repositories, and provider rate limits. The first production work is usually identity, queueing, and observability, not a better prompt.
- **Evidence:** [api.py](../src/code_review_agent/api.py), [service.py](../src/code_review_agent/service.py), [store.py](../src/code_review_agent/store.py), [ARCHITECTURE.md](../ARCHITECTURE.md), [chapter 8](08-deployment-and-operations/README.md).
- **Common mistake:** Saying "run more Uvicorn workers" while keeping one SQLite connection per process and no shared state plan.

### Q8.2 Why SSE, and why is exactly one terminal event important?

**Full answer**

- **30-second answer:** SSE fits a one-way stream: the server pushes progress and then a final result over ordinary HTTP. One terminal `result` lets the client stop, finalize, and distinguish completion from a dropped connection. A failed review still returns a terminal result with `status: failed`.
- **Expand:** The service puts progress events and one result onto a queue; the endpoint serializes them as SSE frames and returns after the result. The frontend parser stops at the terminal frame. Progress events expose the workflow stages and trace. There is no client-to-server interaction during the run and no cancellation protocol in v0.1.
- **Likely follow-up:** SSE versus WebSocket? SSE is simpler, one-way, and works well through HTTP proxies. WebSocket is better when the client must send mid-run instructions. This product does not need that.
- **Evidence:** [api.py](../src/code_review_agent/api.py), [service.py](../src/code_review_agent/service.py), [frontend/src/api-client.ts](../frontend/src/api-client.ts), [chapter 8](08-deployment-and-operations/README.md).
- **Common mistake:** Multiple result events, relying on HTTP close to mean success, or claiming cancel support.

### Q8.3 What are the production gaps?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** No authentication or tenant isolation; local single-process SQLite; no queue or worker lifecycle; no rate limiting; no retention/encryption policy for artifacts; limited observability; no cancellation; no verified cost table; Windows-first start/stop scripts; the online path is best-effort, not an autonomous loop. The list is a roadmap, not a reason to pretend the local tool is production-ready.

**Evidence:** [ARCHITECTURE.md](../ARCHITECTURE.md), [README.md](../README.md), [chapter 8](08-deployment-and-operations/README.md).

### Q8.4 Why are the start/stop scripts PowerShell and Windows-first?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** The checked-in lifecycle scripts are PowerShell. They manage local PIDs, ports, health checks, and instance identity for the workbench. The core provider has Windows Job Object and POSIX process-group handling, and the CLI works cross-platform, but the scripts themselves are not cross-platform. A cross-platform launcher is future work; document the limitation instead of hiding it.

**Evidence:** [scripts/Start-CodeReviewAgent.ps1](../scripts/Start-CodeReviewAgent.ps1), [scripts/Stop-CodeReviewAgent.ps1](../scripts/Stop-CodeReviewAgent.ps1), [chapter 8](08-deployment-and-operations/README.md).

## Chapter 9 — Interview Storytelling and Portfolio

### Q9.1 Walk me through this project in 60 seconds.

**Full answer**

- **30-second answer:** It is an evidence-led, copy-only code-review workbench for bounded local Git changes and GitHub pull requests. It uses a fixed serial LangGraph workflow, deterministic analyzers, an optional single online supplement, and a verifier that keeps final authority. It never executes reviewed code or posts comments. I can show the trace, artifacts, safety regressions, and the difference between the 21 synthetic cases and the 20-PR online sample.
- **Expand:** Frame it as problem → constraint → decision → trade-off → result. The problem is noisy, unsafe code review; the constraints are untrusted repositories, bounded cost, and human control. The decision is workflow-first plus evidence verification; the trade-off is lower semantic coverage and conservative Git layout support. The result is a runnable workbench with honest limits, not a production KPI claim.
- **Likely follow-up:** What was your contribution? Answer with specific modules, tests, or decisions you can defend. Do not claim ownership of work you cannot explain.
- **Evidence:** [README.md](../README.md), [ARCHITECTURE.md](../ARCHITECTURE.md), [METRICS.md](../METRICS.md), [CASE_STUDY.md](09-interview/CASE_STUDY.md).
- **Common mistake:** Starting with the tech stack and spending the minute listing frameworks, or claiming production impact.

### Q9.2 Tell me about the hardest bug or trade-off.

**Full answer**

- **30-second answer:** The security review found that `shell=False` and an argument allowlist did not prevent code execution through repository-controlled Git configuration. Git could invoke fsmonitor hooks or external diff drivers, and metadata could redirect access. I would explain the containment boundary we added, the regression tests that prove it, and the layouts we deliberately stopped supporting.
- **Expand:** Describe the failure mode, how it was found, the fix, and the tests: malicious fsmonitor cannot create a marker, a later PATH change cannot replace Git, a working-tree review does not refresh the real index, and a timeout cannot leave a descendant alive. Then name the residual risk: linked worktrees/submodules remain unsupported, and online prompt injection is not proven safe.
- **Likely follow-up:** What did you learn? Security claims need adversarial tests, not assumptions. A safe boundary often means rejecting compatibility, not just adding a check. The same lesson applies to evaluation: do not let a metric grade itself.
- **Evidence:** [INTERVIEW.md](09-interview/INTERVIEW.md), [ARCHITECTURE.md](../ARCHITECTURE.md), [tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py), [chapter 9](09-interview/README.md).
- **Common mistake:** Telling a generic "it was hard" story without a failure mode, a fix, or a test.

### Q9.3 How do you answer "why not an autonomous agent"?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** For bounded code review, deterministic stages, auditability, cost control, and human control matter more than open-ended autonomy. The online supplement adds recall without taking final authority. The chapter 2 lab explores a tool loop and its failure modes, but it is not shipped. If I added autonomy, I would start with read-only tools, budgets, approvals, and a verifier, not write actions.

**Evidence:** [chapter 2](02-agent-loop/README.md), [chapter 9](09-interview/README.md), [ARCHITECTURE.md](../ARCHITECTURE.md).

### Q9.4 How do you keep résumé and interview claims honest?

**Rapid drill.** Answer in 60–90 seconds.

**Answer pointer:** Keep a claims ledger: every number has a file, date, and scope. Say "21 synthetic cases" rather than "1.00 precision"; say "20-PR online convenience sample" and its exact ratios; say "CNY cost remains TODO"; say "no production KPI". Use the evidence register for test counts. When a claim changes, update the code, both languages, and the register.

**Evidence:** [evidence register](../docs/reference/evidence-register.md), [RESUME.md](09-interview/RESUME.md), [chapter 9](09-interview/README.md).

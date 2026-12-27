# Chapter 2 — The Agent Loop and Tool Calling

English | [简体中文](README.zh-CN.md)

**Time:** 4–6 hours · **Core chapter on all routes** · **Output:** an offline tool-using loop with a trace, failure cases, and a comparison with the production workflow.

## Learning objectives

By the end of this chapter you can:

- explain the observe → decide → act → observe cycle and when it is worth its cost;
- define a small tool surface with typed arguments, validation, and bounded results;
- add stop conditions, budgets, duplicate-action detection, and error handling to a loop;
- test a tool-calling loop without a live model or API key;
- explain why the production review path does not use this loop.

## Why it matters

Most “Agent” interviews eventually ask you to design a loop: what the model sees, what tools it can call, how observations return, how the loop stops, and how you test it. A workflow can be the right answer, but you should be able to build and defend the alternative.

This chapter is deliberately separate from the production path. Production has no LLM tool-calling loop: `OpenAICompatibleSupplement.review` makes one structured request and returns candidates. The four specialist nodes are filters. The lab in `course/labs/02_agent_loop/` is a teaching reference implementation that uses the repository's domain types and verifier but is not wired into the API, CLI, or review service. Do not describe it as a shipped feature.

## Core concepts

- **Agent loop:** a stateful cycle in which a model chooses an action, the runtime validates and executes it, the observation returns to the model, and a stop condition ends the run.
- **Model/tool separation:** the model proposes an action; trusted code decides whether the tool exists, validates arguments, enforces permissions, and formats the observation.
- **Tool schema:** a typed contract for a tool name and arguments. Invalid names or arguments should fail predictably, not crash the loop.
- **Budgets:** maximum steps, token or time limits, and bounded tool output. Without budgets, a loop can spend money or spin forever.
- **No-progress detection:** repeated calls with the same action and arguments should trigger a stop or escalation.
- **Human approval:** for side-effecting tools, the loop pauses for a human. The lab's tools are read-only or local; this is not a license to automate writes.
- **Offline mock:** a scripted model that returns a planned sequence of actions, so tests exercise the loop rather than the network.

## Code tour

First compare the production boundary. In [`src/code_review_agent/reviewer.py`](../../src/code_review_agent/reviewer.py), `OpenAICompatibleSupplement.review` builds one prompt, makes one HTTP request, parses JSON, and returns `LLM001` candidates. It never receives a tool list and never sees an observation. In [`src/code_review_agent/graph.py`](../../src/code_review_agent/graph.py), the online call happens once in `_context_collector`; the rest of the graph is fixed.

The supplement is mode-gated. `CODE_REVIEW_REVIEWER_MODE=auto` (default) constructs it only when both reviewer credentials are present; `offline` never constructs or calls it; `online` fails fast when credentials are missing. With no reviewer settings, the default path is offline.

Now open the lab under `course/labs/02_agent_loop/`. Start with `run_offline.py`, then read `agent_loop.py` and `test_agent_loop.py`. The lab is intentionally small. It defines `MockModel` and `ReviewAgentLoop` in one module, with three tools: list changed files, read a changed file, and submit findings. The loop owns the step and tool-call budgets plus the stop condition; the tools own argument validation and bounded output; the verifier still checks evidence before a finding is accepted.

## Runnable experiment

Run the offline loop from the repository root:

```bash
python course/labs/02_agent_loop/run_offline.py
```

Then run the lab's tests:

```bash
python -m pytest course/labs/02_agent_loop/test_agent_loop.py -q
```

The required path uses a mock model and makes no network request. It should show tool selection, recorded observations, and a final finding passing through the verifier. The tests cover the happy path plus an unknown tool, malformed arguments, and reaching a limit. Read [Lab 02](../../course/labs/02-agent-loop.md) for the exact commands.

While running, keep a simple trace of your own: action name, arguments, result, step count, and why the loop stopped. Compare it with the production trace from Lab 01.

## Common pitfalls

- **No stop condition.** “Please finish when done” is not a stop condition. Use step budgets, timeouts, and explicit termination states.
- **Trusting model-supplied arguments.** A tool must validate paths, limits, and schemas before doing anything.
- **Letting the model decide permissions.** The runtime enforces allowed tools and read-only boundaries; the model only proposes.
- **No-progress loops.** A model can call the same tool with slightly different arguments. Detect repeats and cap steps.
- **Testing only the final answer.** Test tool selection, observations, state transitions, and failure paths.
- **Confusing the lab with production.** The production path has no tool loop. Say so before an interviewer discovers it.
- **Using a real key in tests.** The required tests must run offline and deterministically.

## Exercises

1. Add a maximum-step test that returns a partial result instead of raising an uncaught error.
2. Add duplicate-action detection: if the same tool and arguments repeat consecutively, stop or ask for review.
3. Simulate an unknown tool and malformed arguments. Make the loop record the error and recover or stop cleanly.
4. Compare the loop's trace with the production graph trace. Which information is easier to audit, and what does the loop lose?
5. Write a short note: “I would use a loop for this task, but not for this repository, because …”

## Acceptance checklist

- [ ] I ran the offline loop and its tests without an API key.
- [ ] I can explain the model/tool separation and who validates arguments.
- [ ] I can point to the stop condition and at least two budgets or failure guards.
- [ ] I can describe what happens on an unknown tool, bad arguments, and a timeout.
- [ ] I can explain why the production path remains a fixed workflow.

## Interview questions

- How do you prevent an infinite loop?
- How do you design a tool schema and validate arguments?
- How do you test an agent without an API key?
- When would you not use an agent loop?
- What is the difference between a tool call and an ordinary function call?

## Further reading

- [Lab 02](../../course/labs/02-agent-loop.md) — commands, expected observations, and failure cases.
- [Chapter 1](../01-orientation/README.md) — the production workflow boundary.
- [reviewer.py](../../src/code_review_agent/reviewer.py) — the one-shot online supplement.
- [verifier.py](../../src/code_review_agent/verifier.py) — the deterministic final check.
- [ARCHITECTURE.md](../../ARCHITECTURE.md) — the production workflow and its contracts.

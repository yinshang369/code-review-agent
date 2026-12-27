# Lab 02 — Agent Loop

English | [简体中文](02-agent-loop.zh-CN.md)

**Goal:** run a small bounded plan → tool → observe → submit loop offline, inspect its trace, and see how the deterministic verifier still decides what is accepted. This is a teaching reference, not a production feature.

## Run it

From the repository root:

```bash
python course/labs/02_agent_loop/run_offline.py
```

Then run the offline tests:

```bash
python -m pytest course/labs/02_agent_loop/test_agent_loop.py -q
```

No API key is used. `run_offline.py` injects a scripted `MockModel`; the tests use the same pattern. The lab code lives in `agent_loop.py` and imports production domain types and `FindingVerifier`, but production code does not import the lab.

## What the runner does

The fixture is a one-file change to `src/app.py`, adding `value = eval(user_input)` on line 2. The scripted model makes three decisions:

1. `list_changed_files` with no arguments;
2. `read_changed_file` for `src/app.py`;
3. `submit_findings` with one valid finding on line 2 and one unchanged-line finding on line 1.

The allowed tools are exactly:

- `list_changed_files`
- `read_changed_file`
- `submit_findings`

The loop records `plan`, `tool_call`, `observe`, `submit`, and `verify` events. `max_tool_calls` counts every attempted tool invocation, including unknown tools, bad arguments, duplicates, and the terminal submit. A repeated tool call with the same arguments returns the cached observation and is counted as a duplicate rather than re-executed.

## Expected observations

A successful run prints:

```text
stop_reason: submitted
steps: 3, tool_calls: 3
accepted: 1, rejected: 1
  accepted: LLM001 src/app.py:2
  rejected: src/app.py:1 (supplement evidence is not on a changed line)
trace types: plan -> tool_call -> observe -> plan -> tool_call -> observe -> plan -> tool_call -> submit -> verify
```

The verifier accepts the changed-line candidate and rejects the unchanged-line candidate. The loop does not override that decision.

The test suite covers the successful loop, an unknown tool followed by recovery, malformed arguments followed by recovery, the maximum-step stop, the maximum-tool-call stop, verifier rejection of an unchanged line, and duplicate-call caching.

## Read the code

Open `agent_loop.py`. Find:

- `MockModel` — returns the next scripted action;
- `ReviewAgentLoop` — owns the loop, budgets, tool dispatch, cache, and final verifier call;
- `ALLOWED_TOOLS` — the three-tool allowlist;
- `ToolError` — controlled failures such as `unknown_tool` and `bad_arguments`;
- `AgentLoopResult` — accepted, rejected, trace, steps, tool calls, duplicates, stop reason, submitted.

Notice what the loop does not do: it does not publish, write to the repository, or call a real model. It is deliberately bounded.

## Extension exercise: add `run_rule_check`

The current lab has no rule-check tool. Add one on a branch as an exercise:

1. Add `run_rule_check` to `ALLOWED_TOOLS`.
2. Validate its arguments (for example, a snapshot path and optional focus) and reject unknown paths.
3. Call the deterministic analyzer on the supplied snapshot and return a bounded summary of candidate rules/locations.
4. Add tests for valid, malformed, and unknown-path arguments.
5. Explain why this tool is still read-only and why the verifier remains necessary.

Do not wire it into production. The point is to practice tool contracts and validation, not to expand the shipped surface.

## Questions to answer

1. Why does the loop stop after `submit_findings`?
2. What happens if the model asks for an unknown tool? How does the trace record it?
3. Why is the unchanged-line candidate rejected, even though it was submitted by the model?
4. Why does `max_tool_calls` count failed attempts?
5. How would you add a `run_rule_check` tool without giving the model write access?
6. What is the main trade-off between this loop and the production workflow?

## Windows and POSIX

The commands are identical on both platforms from the repository root. The lab does not use the network or platform-specific process controls. Use `python`, not `python3`.

## If it fails

- Run from the repository root; `run_offline.py` adds `src/` and its own directory to `sys.path`.
- Install the project with `python -m pip install -e .[dev]`.
- If pytest cannot find the module, use the exact test command above rather than running from inside the lab directory.
- If the trace or counts differ, read `agent_loop.py` before changing expectations. The lab's tests are the source of truth.

## Next

Read [chapter 2](../02-agent-loop/README.md). Compare this loop with the production one-shot supplement in [chapter 5](../05-evidence-and-verification/README.md) and the fixed workflow in [chapter 3](../03-state-graph/README.md).

# Task 5 delivery report

English | [简体中文](task-5-report.zh-CN.md)

Status: round 3 follow-up committed as `bb660f3` (`fix: restart managed review processes safely`).

Round 1 follow-up: CLI/API now share the configured runtime root; Vite honors a non-default backend target; PowerShell start/stop passed a real custom-port (8765/5178) lifecycle and strict PID identity test.

Round 2 follow-up: startup rejects occupied TCP ports and verifies a fresh instance ID through both backend and Vite-proxied health endpoints before recording PIDs.

Round 3 follow-up: an existing identity-checked PID file is stopped before port preflight, permitting a safe start-to-start restart while still rejecting external listeners.

Fresh synthetic offline evaluation: 21/21 cases passed; literal precision 0.5625, recall 1.0, F1 0.72; mean/p95 latency 90.1761/857.6581 ms; token use and CNY estimate are null/TODO.

Verification: 84 Python tests passed; `compileall` passed; 5 frontend tests passed; frontend production build passed; baseline JSON and both PowerShell scripts parsed; `npm audit` found 0 vulnerabilities; `git diff --check` passed.

Concern: pytest emitted 29 `LangGraphDeprecatedSinceV10` warnings from the installed dependency (`config_type` -> `context_schema`). No warning is suppressed; future dependency migration is documented.

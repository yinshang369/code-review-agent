# Glossary

English | [简体中文](GLOSSARY.zh-CN.md)

Shared vocabulary for the course. The definitions describe how the terms are used in this repository and in the course labs. They are not universal standards; other teams may use different names.

| Term | 中文 | Meaning in this course |
|---|---|---|
| **Agent** | 智能体 | A system that observes state, chooses actions, uses tools, and decides when to stop. The production review path is a workflow, not an autonomous agent; the chapter 2 lab is a loop. |
| **Agent loop** | 智能体循环 | A repeated observe → decide → act → observe cycle with explicit stop conditions, step/token/time budgets, and error handling. |
| **Workflow** | 工作流 | A process whose stages and control flow are fixed in code. `ReviewGraph` is an eight-node serial workflow. |
| **Tool call** | 工具调用 | A model-emitted request to run a typed tool with validated arguments. Production code has no LLM tool-calling loop. |
| **State graph** | 状态图 | A graph of nodes that read and update typed state. The review graph is built with LangGraph `StateGraph`. |
| **Provider** | 提供方 | A read-only adapter that produces a `RepositorySnapshot`. The repository has `LocalGitProvider` and `GitHubProvider`. |
| **Snapshot** | 快照 | A bounded view of changed files, patches, hunks, and optional source text for one review. |
| **Finding** | 发现 | A proposed review issue with title, message, severity, category, evidence, impact, recommendation, detector, and rule ID. |
| **Evidence** | 证据 | The file path, line range, and exact source excerpt attached to a finding and checked against the snapshot. |
| **Verifier** | 校验器 | The deterministic final authority that checks rule IDs, evidence, changed-line constraints, deduplication, and severity calibration. |
| **Specialist** | 专家节点 | In this repository, a filter node that selects candidates by category and focus. It is not an independent LLM call or a multi-agent actor. |
| **Trace** | 轨迹 | Ordered execution events with sequence, timestamp, node, status, metadata, state keys, and next node. Used for audit and SSE. |
| **Artifact** | 产物 | Files written under `runtime/artifacts/{id}/`: scope, diff, findings, verifier result, draft review, metrics, trace, and result. |
| **Draft comment** | 草稿评论 | A copy-only Markdown suggestion tied to a finding, path, and line. It is never posted automatically. |
| **Copy-only** | 仅复制 | A product boundary: the system produces drafts for a human but does not apply changes, post comments, merge, or publish. |
| **Bounded** | 有界 | Deliberately limited in files, diff lines, bytes, preview characters, steps, output, or time. Bounds trade coverage for cost and safety. |
| **Baseline** | 基线 | A fixed, reproducible reference run. The offline baseline contains 21 synthetic cases. |
| **Regression baseline** | 回归基线 | A baseline used to detect behavioral changes in tests and evaluation. It is not a claim about production quality. |
| **Online supplement** | 在线补充 | An optional single OpenAI-compatible structured call. It can add `LLM001` candidates only. `CODE_REVIEW_REVIEWER_MODE=auto` uses it only with both reviewer credentials; `offline` never constructs it; `online` fails fast without credentials. |
| **Prompt injection** | 提示注入 | Untrusted content that tries to alter a model's instructions. Existing tests cover the offline boundary only; they do not prove online model safety. |
| **Secret sanitizer / redaction** | 密钥脱敏 | Contextual removal of secret values while preserving schema keys, paths, identifiers, and ordinary evidence. Implemented by `SecretSanitizer`. |
| **Human-in-the-loop** | 人在回路 | A human reviews drafts and decides whether to act. The project keeps repository and social side effects under human control. |
| **Weak label** | 弱标签 | An incomplete or noisy proxy label, such as a PR review comment. It is not exhaustive ground truth. |
| **Ground truth** | 真值 | Independent, authoritative labels used for scoring. Model output and PR comments are not automatically ground truth. |
| **Strict useful Precision** | 严格有效精确率 | The online sample's primary precision: useful independent findings divided by all accepted online findings, with semantic duplicates penalized. Reported as 13/31. |
| **Semantic comment recall** | 语义评论召回率 | The online sample's coverage of observed line comments after semantic matching. Reported as 7/33; it is not full-defect recall. |
| **Human-comment recall** | 人工评论召回率 | Coverage of observed human comments in the online sample. Reported as 0/14; it is a weak-label measure, not full-defect recall. |
| **Evaluation** | 评测 | Systematic measurement against explicit labels and boundary cases. It is separate from an ordinary review, which has no independent labels. |

## Notes on scope

- **21 synthetic cases** are a regression and boundary suite. Passing all of them, with literal precision/recall/F1 of 1.00 on that fixed set, does not establish live-PR quality.
- **The 20-PR online sample** is a convenience sample with one evaluator. Its strict useful precision, semantic comment recall, and human-comment recall are directional evidence, not production KPIs.
- **Token use** is recorded for that sample: 449,791 tokens. **CNY cost remains TODO** because no verified, versioned price row exists for the API-returned model identifier.
- **Full-defect recall is undefined** because review comments do not exhaustively label every defect.
- **Verification evidence** is maintained in [docs/reference/evidence-register.md](../docs/reference/evidence-register.md). Do not copy test counts into the glossary or chapters.

# Three-minute demo script

English | [简体中文](DEMO_SCRIPT.zh-CN.md)

> This walkthrough runs the offline baseline. `CODE_REVIEW_REVIEWER_MODE` defaults to `auto`: if both reviewer base URL and API key are set, the online supplement is enabled; explicit `offline` disables it; explicit `online` requires both and fails fast when either is missing. When enabled, it is a single optional supplement: it can only add `LLM001` candidates, and the deterministic verifier still decides. The production path has no autonomous loop. For the full argument, see the [case study](CASE_STUDY.md).

## 0:00–0:25 — Frame the product

“This is a bounded, copy-only code-review workbench. It reads a local Git change or a GitHub pull request, runs an explicit workflow, and returns evidence-backed Markdown drafts for a human. The four specialist nodes filter candidates; the online LLM is an optional single-shot supplement; the verifier is authoritative. It never executes reviewed code, edits files, posts comments, merges, or publishes.”

Show the landing page and the source selector.

## 0:25–0:55 — Set safe scope

“Local paths must be inside `CODE_REVIEW_ALLOWED_ROOTS`; for this demo I use a prepared repository beneath that root. Local sources support changeset, maintenance and combined modes. GitHub v0.1 is deliberately changeset-only. Historical local comparisons require both base and head and cannot be mixed with working-tree mode.”

Enter the prepared local repository path, keep `changeset` and uncommitted changes enabled, then click **Start review**.

If asked about Git layout, add: “v0.1 accepts a physical in-repository `.git` directory only, disables lazy fetch, and rejects linked-worktree gitfiles, submodules, metadata links, `commondir`, alternates, config includes, filters, partial-clone helpers and external config redirects.”

## 0:55–1:35 — Explain the visible workflow

“The progress strip exposes the workflow: scope, context collection, four specialist filter nodes, verifier, and reporter. The specialists filter candidates by category and focus; they are not separate agents. The server streams node-level `progress` events over `/reviews/stream`, followed by exactly one terminal `result`, and stores the trace. When reviewer mode enables the online supplement, it is called once during context collection; it cannot bypass verification.”

While it runs, point to the stage progression. On completion, open **Trace** and then **Summary**.

## 1:35–2:15 — Inspect evidence and drafts

“Each accepted finding has a rule ID, confidence, changed-line indicator, source evidence, impact, and recommendation. The verifier rejects unsupported or duplicate candidates. The diff preview is bounded for responsiveness, and the UI can filter by severity, category, and confidence.”

Open **Findings**, choose one finding, then **Verifier rejected** and **Draft comments**. Copy the Markdown, but do not paste it into GitHub: emphasize that publication is intentionally outside the product.

## 2:15–2:40 — Show auditability and evaluation

“The same review is retrievable by ID, with SQLite metadata and files such as scope, patch, findings, verifier result, operational metrics, trace, and Markdown draft under `runtime/artifacts/{id}`. Single reviews do not invent precision or recall. In the Evaluation tab I explicitly run the independently labeled synthetic suite: this checked-in baseline has 21 cases, all passing.”

Open **Evaluation**, click **Run labeled evaluation**, then show [METRICS.md](../../METRICS.md) or the checked-in JSON.

## 2:40–3:00 — Be honest about limits

“The 1.0 precision/recall/F1 are results on a deliberately small fixed fixture set, not a real-PR claim. The 20-PR DeepSeek online convenience sample reports 13/31 strict useful Precision, 7/33 semantic review-comment Recall, 0/14 human-comment Recall, 449,791 tokens, and P95 latency 273.12 s. CNY cost is still TODO. It is not a production KPI: labels are weak, there was one evaluator, and 14 findings were false positives. The next step is an independently labeled, consented corpus plus repository-aware context.”

Close on the boundary: the verifier can reject unsupported evidence, but it cannot establish semantic correctness. The analyzed 20-PR false positives were semantic and architecture-context failures.

# Three-minute demo script

## 0:00–0:25 — Frame the product

“This is a copy-only code-review agent. It can inspect a local Git change or a GitHub pull request, but it never executes reviewed code, changes files, posts comments, merges, or publishes. The output is an evidence-backed Markdown draft for a human.”

Show the landing page and the source selector.

## 0:25–0:55 — Set safe scope

“Local paths must be inside `CODE_REVIEW_ALLOWED_ROOTS`; for this demo I use a prepared repository beneath that root. I can select changeset, maintenance, or combined mode and choose correctness, security, maintainability, and testing focus. Historical local comparisons require both base and head.”

Enter the prepared local repository path, keep `changeset` and uncommitted changes enabled, then click **Start review**.

## 0:55–1:35 — Explain visible workflow

“The progress strip exposes the pipeline: scope, context collection, the four specialists, verifier, and reporter. The server streams `progress` events over `/reviews/stream`, followed by one terminal `result`, and stores the trace.”

While it runs, point to the stage progression. On completion, open **Trace** and then **Summary**.

## 1:35–2:15 — Inspect evidence and drafts

“Each accepted finding has a rule ID, confidence, changed-line indicator, source evidence, impact, and recommendation. The verifier rejects unsupported or duplicate candidates. The diff preview is bounded for responsiveness, and the UI can filter by severity, category, and confidence.”

Open **Findings**, choose one finding, then **Verifier rejected** and **Draft comments**. Copy the Markdown, but do not paste it into GitHub: emphasize that publication is intentionally outside the product.

## 2:15–2:40 — Show auditability and evaluation

“The same review is retrievable by ID, with SQLite metadata and files such as scope, patch, findings, verifier result, metrics, trace, and Markdown draft under `runtime/artifacts/{id}`. The offline evaluation is synthetic and non-executing: this checked-in baseline has 21 cases, all passing.”

Open `METRICS.md` or run `python -m code_review_agent evaluation --output eval_results/offline_baseline.json`.

## 2:40–3:00 — Be honest about limits

“The 0.72 literal F1 and 1.0 recall are fixture results, not a real-PR claim. Real GitHub precision/recall, online-model quality, human acceptance, token usage, and CNY cost are TODO. Current trade-offs are regex/heuristic limitations and a parked large-repository historical-blob capacity debt; the next step is a redacted real-PR corpus plus AST/data-flow analysis.”

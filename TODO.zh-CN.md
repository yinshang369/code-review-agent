# Code Review Agent —— 最终验证记录

简体中文 | [English](TODO.md)

> 于 2026-09-06 恢复并验证。实现和在线评测已在 `feature/code-review-agent` 的提交 `13705b0` 中提交；本次翻译是后续文档变更。

## 已完成实现

### P0 —— Local Git 安全边界

- [x] 解析并保留可信的绝对路径 Git 可执行文件。
- [x] 禁用仓库 fsmonitor、hooks、external diff、继承/system/global config、prompt 和 optional index lock。
- [x] 断开 stdin，限制合并输出和时间，隔离 index，并终止完整进程树。
- [x] 拒绝 .git gitfile、Git metadata symlink/reparse point、commondir、config.worktree、object alternates、config include、现代/旧式 executable filter、partial-clone/promisor/helper 和外置 worktree/attribute/exclude redirect；关闭 lazy fetch。
- [x] 证明恶意 fsmonitor 无法创建 marker，工作区审查不会刷新 .git/index，后续 PATH 替换无法替换 Git。

### P0 —— 保留 Schema 的 secret 脱敏

- [x] 使用上下文 secret pattern 和精确配置的 GitHub/OpenAI-compatible secret 值。
- [x] 保留包括 `token_use`、`severity_macro_f1` 和 `line_localization_within_2` 在内的 schema key。
- [x] 保留普通路径、标识符和精确 evidence excerpt。
- [x] 证明配置的 secret 不会进入 SQLite 和审查产物。

### P1 —— 真实指标与评测

- [x] 没有独立真值的普通审查质量指标返回 `null`。
- [x] 普通审查保留运行计数和可操作性字段。
- [x] Vue Evaluation 页面显式调用 `POST /evaluations`。
- [x] 期望 severity 与生产规则独立。
- [x] false positive、duplicate、错误 severity 或超出 ±2 行的位置都会使 case 失败；同时评估 Verifier 输出。
- [x] 通过 CLI 重新生成 21-case 基线。

### P1 —— 源输入契约和受限采集

- [x] Local working tree：`uncommitted=true` 且不带 refs。
- [x] Local history：`uncommitted=false` 且同时带 base/head refs。
- [x] 在 API、service、CLI 和 UI 拒绝混合 local 选项。
- [x] GitHub v0.1 只接受 changeset，并省略 local Git 选项。
- [x] 使用有上限的 name/status preflight 和逐路径 diff read。
- [x] 只有前 80 个 candidate path 会消耗 collection capacity，后续 blob 不读取。
- [x] 检查 target/base blob size，包括 deleted file。
- [x] 强制 6000 行 Diff 和累计/单文件字节上限；覆盖 oversized、overlong 和 81-file 回归。

## 新鲜验证证据

于 2026-08-13 在 `E:\\秋招\\code-review-agent` 执行：

- [x] Python：`128 passed, 1 skipped, 41 warnings`，耗时 188.58 s。skip 是 Windows 上 POSIX-only 的进程组回归；warning 是 LangGraph `config_type` 弃用提示。
- [x] Python bytecode compilation：src 和 tests 均 exit 0。
- [x] Frontend：2 个 Vitest 文件，9 个测试通过。
- [x] Vue production build：exit 0；Vite 构建 13 个 modules。
- [x] Dependency audit：`--audit-level=high` 报告 `found 0 vulnerabilities`。
- [x] Offline evaluation：21/21 cases、`task_success=true`、precision/recall/F1 1.0、duplicate rate 0.0；仅代表合成 fixture。
- [x] Smoke start：后端 `:18080/health` 返回 `ok`；前端 `:15173` 返回 HTTP 200。
- [x] Smoke stop：两个记录的进程已终止，`runtime/processes.json` 已删除。
- [x] `git diff --check`：文档变更后 exit 0（Git for Windows 仅发出换行转换提示）。
- [x] Final scoped review：完成三轮 review；所有 Critical/Important 项已解决并有回归测试覆盖。

## 剩余真实世界测量 TODO

- [x] 在精确审查提交上运行并保存 one-PR weak-label pilot（`eval_results/real_pr_pilot_openshift_165.json`）；严格 Precision 0.25，人工评论 Recall 0.0。本结果不是 corpus KPI。
- [x] 对 20 个真实 PR 运行 DeepSeek online review，重试瞬时失败，保存最终 run telemetry，并手工裁决 31 条 accepted LLM Finding（`eval_results/real_pr_online_deepseek_20.json`）。
- [x] 报告严格有效 Precision（0.4194）、原始正确 Precision（0.5484）、语义评论 Recall（0.2121）、延迟和 token，并说明 weak-label 与单评估者限制。
- [ ] 建立获得同意、完成脱敏并有独立标签的真实 GitHub PR 语料。
- [ ] 增加第二名独立评估者，测量评估者一致性，并协调 20-PR 标签。
- [ ] 测量维护者采纳率；在 PR 获得完整标签前，完整缺陷 Recall 不可用。
- [x] 保存 20-PR 在线样本的 DeepSeek 输入/输出 token telemetry。
- [ ] 在报告人民币成本前，为 API 返回的模型标识配置版本化价格表。
- [ ] 决定是否值得通过更广泛的 Git metadata containment 设计安全支持 linked-worktree/submodule。

## 文档交接

- [README.md](README.md) —— setup、API、safety 和 verification。
- [METRICS.md](METRICS.md) —— 指标公式、真实合成基线和 TODO 边界。
- [ARCHITECTURE.md](ARCHITECTURE.md) —— graph、provider、持久化和安全模型。
- [INTERVIEW.md](INTERVIEW.md) —— 取舍和常见面试追问。
- [RESUME.md](RESUME.md) —— 不虚构生产 KPI 的简历版本。
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) —— 三分钟演示脚本。

# 三分钟演示脚本

简体中文 | [English](DEMO_SCRIPT.md)

## 0:00–0:25：介绍产品

“这是一个只生成草稿的代码审查 Agent。它可以检查本地 Git 改动或 GitHub Pull Request，但不会执行被审查代码、修改文件、发布评论、merge 或提交 Review。输出是给人工 reviewer 使用的、有证据支撑的 Markdown 草稿。”

展示首页和 source selector。

## 0:25–0:55：设置安全范围

“本地路径必须位于 `CODE_REVIEW_ALLOWED_ROOTS` 之下；演示使用该根目录下准备好的仓库。本地源支持 changeset、maintenance 和 combined 模式。GitHub v0.1 只支持 changeset。历史本地比较必须同时提供 base 和 head，不能与 working-tree 模式混用。”

输入准备好的本地仓库路径，保持 `changeset` 和未提交改动开启，然后点击 **Start review**。

如果被问到 Git 布局，可补充：“v0.1 只接受仓库内部的物理 `.git` 目录，关闭 lazy fetch，并拒绝 linked-worktree gitfile、submodule、metadata link、`commondir`、alternates、config include、filter、partial-clone helper 和外部 config redirect。”

## 0:55–1:35：解释可见工作流

“进度条暴露了完整流程：scope、context collection、四个 specialist、verifier 和 reporter。服务通过 `/reviews/stream` 发送 progress 事件，最后发送一个 terminal result，并保存 trace。”

运行时指向阶段变化；完成后打开 **Trace**，再打开 **Summary**。

## 1:35–2:15：查看证据和草稿

“每个 accepted Finding 都有 rule ID、confidence、是否位于变更行、源证据、影响和建议。Verifier 会拒绝无证据或重复候选。Diff 预览有边界以保证响应速度，UI 可以按 severity、category 和 confidence 筛选。”

打开 **Findings**，选择一个 Finding，再打开 **Verifier rejected** 和 **Draft comments**。复制 Markdown，但不要粘贴回 GitHub，强调发布动作有意留在产品之外。

## 2:15–2:40：展示审计和评测

“同一次审查可以按 ID 重新读取，SQLite 保存元数据，`runtime/artifacts/{id}` 保存 scope、patch、findings、verifier、运行指标、trace 和 Markdown draft。单次审查不会凭空生成 precision 或 recall。在 Evaluation 页面显式运行独立标注的合成套件；当前保留的基线有 21 个 case，全部通过。”

打开 **Evaluation**，点击 **Run labeled evaluation**，然后展示 `METRICS.md` 或提交进仓库的 JSON。

## 2:40–3:00：诚实说明限制

“1.0 的 precision/recall/F1 来自一个刻意缩小的固定 fixture 集合，不是现实 PR 的结论。真实 GitHub precision/recall、在线模型质量、人工采纳、token 使用量和人民币成本仍是 TODO。当前取舍是启发式规则的上下文局限，以及大型仓库的保守预算；下一步是经过脱敏的真实 PR 数据集和更深的 AST/data-flow 分析。”

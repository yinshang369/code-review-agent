# 三分钟演示脚本

简体中文 | [English](DEMO_SCRIPT.md)

> 本次演示运行离线基线。`CODE_REVIEW_REVIEWER_MODE` 默认为 `auto`：reviewer base URL 和 API key 都设置时启用在线补充；显式 `offline` 禁用；显式 `online` 要求两者齐全，缺失时 fail fast。启用后，它只是可选的单次补充：只能增加 `LLM001` 候选，最终仍由确定性 Verifier 裁决。生产路径没有自主 loop。完整论证见[案例研究](CASE_STUDY.zh-CN.md)。

## 0:00–0:25：介绍产品

“这是一个有边界的、只生成草稿的代码审查工作台。它读取本地 Git 改动或 GitHub Pull Request，运行显式工作流，输出给人工使用的、有证据支撑的 Markdown 草稿。四个专责节点过滤候选；在线 LLM 是可选的单次补充；Verifier 拥有最终裁决权。它不执行被审查代码、不修改文件、不发布评论、不 merge、不提交 Review。”

展示首页和 source selector。

## 0:25–0:55：设置安全范围

“本地路径必须位于 `CODE_REVIEW_ALLOWED_ROOTS` 之下；演示使用该根目录下准备好的仓库。本地源支持 changeset、maintenance 和 combined 模式。GitHub v0.1 只支持 changeset。历史本地比较必须同时提供 base 和 head，不能与 working-tree 模式混用。”

输入准备好的本地仓库路径，保持 `changeset` 和未提交改动开启，然后点击 **Start review**。

如果被问到 Git 布局，可补充：“v0.1 只接受仓库内部的物理 `.git` 目录，关闭 lazy fetch，并拒绝 linked-worktree gitfile、submodule、metadata link、`commondir`、alternates、config include、filter、partial-clone helper 和外部 config redirect。”

## 0:55–1:35：解释可见工作流

“进度条暴露了工作流：scope、context collection、四个专责过滤节点、verifier 和 reporter。专责节点按 category 和 focus 过滤候选，不是独立 Agent。服务通过 `/reviews/stream` 发送节点级 `progress` 事件，最后发送恰好一个终结 `result`，并保存 Trace。reviewer 模式启用在线补充时，它在 context collection 阶段只调用一次，不能绕过校验。”

运行时指向阶段变化；完成后打开 **Trace**，再打开 **Summary**。

## 1:35–2:15：查看证据和草稿

“每个 accepted Finding 都有 rule ID、confidence、是否位于变更行、源证据、影响和建议。Verifier 会拒绝无证据或重复候选。Diff 预览有边界以保证响应速度，UI 可以按 severity、category 和 confidence 筛选。”

打开 **Findings**，选择一个 Finding，再打开 **Verifier rejected** 和 **Draft comments**。复制 Markdown，但不要粘贴回 GitHub，强调发布动作有意留在产品之外。

## 2:15–2:40：展示审计和评测

“同一次审查可以按 ID 重新读取，SQLite 保存元数据，`runtime/artifacts/{id}` 保存 scope、patch、findings、verifier、运行指标、Trace 和 Markdown draft。单次审查不会凭空生成 precision 或 recall。在 Evaluation 页面显式运行独立标注的合成套件；当前保留的基线有 21 个 case，全部通过。”

打开 **Evaluation**，点击 **Run labeled evaluation**，然后展示 [METRICS.zh-CN.md](../../METRICS.zh-CN.md) 或提交进仓库的 JSON。

## 2:40–3:00：诚实说明限制

“1.0 的 precision/recall/F1 来自一个刻意缩小的固定 fixture 集合，不是现实 PR 的结论。20-PR DeepSeek 在线便利样本报告严格有效 Precision 13/31、语义审查评论 Recall 7/33、人工评论 Recall 0/14、449,791 tokens 和 P95 延迟 273.12 秒；人民币成本仍为 TODO。它不是生产 KPI：标签是弱标签，只有一名评估者，14 条是误报。下一步是独立标注、获得同意的语料，以及仓库级上下文。”

最后回到边界：Verifier 能拒绝没有证据支撑的内容，但不能证明语义正确；被分析的 20-PR 误报是语义和架构上下文失败。

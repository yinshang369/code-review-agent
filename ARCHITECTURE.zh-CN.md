# 架构说明

简体中文 | [English](ARCHITECTURE.md)

> 当前状态：实现以及安全/资源边界回归已经有新鲜验证证据，详见 `TODO.zh-CN.md`。

## 目标结果

系统把一个受限的仓库快照转换为有证据支撑的审查草稿。它定位为审查辅助工具，不是自动修改代码或自动发布评论的 Agent。

~~~text
Local Git 或 GitHub PR（仅 GET）
  -> 安全快照 + 资源限制
  -> LangGraph：scope -> context -> 四个 specialist -> verifier -> reporter
  -> SQLite + 文件产物 + HTTP/SSE 结果
  -> Vue 工作台（通过 Vite 本地开发代理）
~~~

## 组件与契约

- `LocalGitProvider` 检查路径是否位于 `CODE_REVIEW_ALLOWED_ROOTS`，验证 Git worktree，并在 `shell=False` 下只调用白名单 Git 子命令。它支持“未提交改动且不带 refs”或“经过校验的 base/head 对”两种模式。
- `GitHubProvider` 只接受标准 `https://github.com/{owner}/{repo}/pull/{number}` URL，需要 `GITHUB_TOKEN`，只使用 GitHub REST GET，并在 v0.1 只支持 changeset。
- `ReviewGraph` 是命名的串行 LangGraph 工作流：`scope_planner`、`context_collector`、`correctness`、`security`、`maintainability`、`testing`、`verifier` 和 `reporter`。事件包含序号、时间戳、节点、状态、元数据、状态 key 和下一个节点。
- 确定性 analyzer 产生候选 Finding。可选的 `OpenAICompatibleSupplement` 仅作为 best-effort 补充；候选必须使用已知 rule ID 和提供的变更证据。Verifier 负责去重和证据校验，始终拥有最终权限。
- `ReviewService` 把审查元数据、事件和评论保存到 SQLite，并将每次审查的文件写入 `runtime/artifacts/{id}`。它生成 `/reviews` 与 `/reviews/stream` 暴露的 `ReviewResult` 字段。
- `api.py` 暴露 FastAPI 接口。`/reviews/stream` 使用 SSE：先发 progress 事件，最后发一个 terminal result。Vue 客户端使用这些接口，并在完成后读取持久化评论和 trace。

## 数据与限制

源快照中的 `RepositoryFile` 包含路径、unified patch、hunk、可选文本、字节数和二进制标记。Finding 包含 title/message/severity/category/confidence/impact/recommendation/detector/rule ID、主证据和可选修复预览。API 将证据序列化为 `path`、`line_start`、`line_end` 和 `excerpt`。

硬限制包括：最多 80 个候选路径、6000 行 Diff、累计 1,000,000 字节 Diff、每个相关 blob/file 1,000,000 字节，以及 120,000 个预览字符。Git 的 NUL 分隔预检在第 81 条记录后停止并终止 producer；随后逐路径读取只使用前 80 条。即使前面的候选被跳过，后续 blob 也不会被查询。测试路径发现使用同样的 81 条上限，发生截断时设置 `test_index_complete=false`，从而抑制没有充分证据的 test-gap 结论。删除文件按 base revision 检查大小。二进制、生成物、vendor、distribution、压缩、minified 和 sourcemap 文件会被排除或跳过。只有在受限预检中实际观察到的跳过路径才会写入 `scope.json`。

## 安全模型

被审查源代码只是数据。服务不执行它，不通过 shell 调用 Git，API 校验也会拒绝额外请求字段。本地路径和历史选择器会被校验，Git ref 拒绝前导短横线和 range 语法，运行时存储会清理疑似敏感值。GitHub 操作是只读的。UI 和服务端都不提供 apply、post-comment、merge 或 publish；Markdown 只能复制。

单独使用 `shell=False` 和参数白名单并不足够，因为 Git 可能执行仓库配置的 `core.fsmonitor` 或 diff helper，Git 元数据也可能把对象/config 访问重定向到仓库外。因此 Provider 会一次性解析 Git 可执行文件，覆盖可执行 Git 配置，使用临时 index，禁用 optional locks/prompts，断开 stdin，限制时间/输出，使用 Windows Job Object 或 POSIX process group 终止超时进程树，并拒绝外置 Git metadata。测试证明恶意 fsmonitor 无法创建 marker，后续 PATH 改动无法替换 Git，真实 index 时间戳不变，超时也不会留下子进程。

v0.1 的信任证明只接受仓库内部的物理 `.git` 目录。它拒绝 `.git` gitfile、Git metadata symlink/reparse point、`commondir`、`config.worktree`、object alternates、配置 include、现代和旧式 dotted executable filter、partial-clone/promisor/external-helper 设置，以及重定向 worktree、attributes 或 excludes 的配置。`GIT_NO_LAZY_FETCH=1` 防止缺失对象触发隐式 fetch。这个保守的兼容边界避免 Git metadata、对象、网络 helper 或可执行配置逃出允许的仓库；若要放宽，必须重新设计 containment 并增加回归套件。

~~~text
不可信仓库
  -> 可信绝对路径 Git 可执行文件
  -> 强制安全配置 + 隔离环境 + 受限进程
  -> 受限路径/status 预检
  -> 逐路径 blob 大小检查和 diff 读取
  -> 快照
~~~

脱敏器使用上下文规则，而不是单纯的熵检测。映射 key 和普通数据保持精确；secret-value 字段、Authorization 字符串、已知 Provider 前缀、上下文赋值和精确配置的 Provider secret，会在同一个实例中被脱敏后再写入 SQLite/API/产物。

## SQLite Schema

- `reviews`：源身份、模式和生命周期元数据。
- `findings`：标准化 Finding 字段、Verifier 状态和拒绝原因。
- `evidence`：文件、行范围和精确 excerpt，与 Finding 关联。
- `draft_comments`：只读 Markdown 正文以及 GitHub 兼容的 path/line 元数据。
- `events`：用于 SSE/Trace 的节点级路由和状态摘要。
- `evaluations`：序列化的指标快照。

SQLite 被有意设计为单进程本地持久化，并非多租户生产数据库。

## 兼容性说明

项目使用 `langgraph>=0.2,<1`，当前通过 `START`、`END` 和 `compile()` 构造 `StateGraph`。如果已安装的 LangGraph 版本发出弃用警告，应在 CI 中记录确切版本和警告，并根据该版本的 release notes 迁移；项目不会隐藏警告，也不会声称已经修复。

# 第 6 章 — 安全边界与权限模型

[English](README.md) | 简体中文

**时间：** 4–6 小时 · **所有路线必修** · **产出：** 威胁模型、安全回归映射和残余风险清单。

## 学习目标

学完本章，你应该能够：

- 识别本地 Git、GitHub、在线模型、API 与 UI 周围的信任边界；
- 解释为什么对不可信仓库运行 Git 时，`shell=False` 和参数白名单还不够；
- 描述本地 provider 使用的进程、路径和元数据 containment；
- 解释密钥如何脱敏而不破坏审计 schema；
- 说明系统没有防住什么。

## 为什么重要

安全是本项目最强的差异点。仓库因为一个简单假设失败而被加固：不用 shell 并不能阻止 Git 执行仓库控制的配置。说出边界与残余风险，而不是声称“安全”。

## 核心概念

- **信任边界：** 数据或控制从低信任域进入高信任域的地方。
- **最小权限：** 本地仓库必须位于允许根目录下；GitHub 只用 GET；产品没有写入、应用、merge 或发布动作。
- **仓库控制的执行：** Git 可以调用仓库配置中的 hooks、fsmonitor 命令、外部 diff 驱动和 filters。
- **元数据逃逸：** gitfile、symlink/reparse point、`commondir`、`config.worktree`、alternates、includes 和重定向配置，都可能把 Git 访问移到目标仓库之外。
- **进程 containment：** 解析后的可执行文件、隔离环境、临时 index、有界输出、超时和进程树终止。`GIT_NO_LAZY_FETCH=1` 阻止隐式 fetch。
- **密钥脱敏：** `SecretSanitizer` 移除密钥值，同时保留 schema key、路径、标识符和普通证据。
- **仅复制与人在回路：** 系统只生成草稿，人决定是否行动。GitHub 只读，UI 没有发布动作。
- **残余风险：** 在线路径提示注入、本地 API 无认证、恶意或超大仓库导致的 DoS、产物中的源码片段、单进程 SQLite，都不是 Git 边界能解决的。

## 代码导览

先读 [`src/code_review_agent/providers/local_git.py`](../../src/code_review_agent/providers/local_git.py) 的顶层：`__init__`、`_resolve_repository`、`_validate_git_metadata`、`_run`、`_run_bounded_process` 和 allowlist 辅助函数。画出边界：解析一个 Git 可执行文件；检查允许根目录与物理 `.git`；隔离配置和环境；用临时 index 与限制运行白名单命令；超时终止进程树；拒绝元数据逃逸。

再读 [`src/code_review_agent/store.py`](../../src/code_review_agent/store.py) 中的 `SecretSanitizer`。它遍历 mapping、list 和字符串；脱敏密钥字段、上下文赋值、已知 provider 前缀和配置密钥；保留 schema key。SQLite、API 返回值和产物使用同一个脱敏器。

读 [`src/code_review_agent/reviewer.py`](../../src/code_review_agent/reviewer.py) 的模型边界。System prompt 声明仓库文本不可信，但模型仍会接收这些文本。生产路径没有给模型可调用的工具，这限制了直接行动，但并没有让模型免疫提示注入。

在线 reviewer 受模式控制：`CODE_REVIEW_REVIEWER_MODE=auto`（默认）只在凭据齐全时构造；`offline` 永不构造或调用；`online` 缺凭据时 fail fast。这是配置边界，不是提示注入防线。

回归套件是证据。读 [`tests/test_final_fix_wave.py`](../../tests/test_final_fix_wave.py) 中的恶意 fsmonitor、PATH 替换、真实 index 不变、超时、元数据逃逸和脱敏测试；读 [`tests/test_task2_fix_round1.py`](../../tests/test_task2_fix_round1.py) 中的脱敏和 diff-only 解析用例。

### 现场笔记：复制 index 的 stat 缓存

同一个 provider 还暴露了一个更隐蔽的正确性边界。`LocalGitProvider` 会把 `.git/index` 复制到隔离 index，避免审查刷新真实 index。但复制出的 index 带有 worktree stat 缓存；对于时间戳粒度内的同尺寸改写，Git 可能信任它，把实际变化看成未变更，导致它从审查中消失。

修复方式是在 snapshot 开始时、任何 diff 或 status 命令之前，先刷新复制出的 index：

```bash
git update-index --really-refresh
```

退出码 1 表示有条目需要更新——这对脏工作区是预期状态——因此 provider 允许这个退出码；刷新仍会更新副本。allowlist 包含这条命令，[`tests/test_final_fix_wave.py`](../../tests/test_final_fix_wave.py) 会断言 snapshot 在采集前发出它。

教训是：边界需要可执行的回归证据，不能只靠代码审查。

## 可运行实验

运行安全回归：

```bash
python -m pytest tests/test_final_fix_wave.py -q
```

测试证明：仓库 fsmonitor 不能创建 marker，后续 `PATH` 变化不能替换已解析的 Git 可执行文件，工作区审查不会刷新真实 index，超时不能留下子进程。

然后填写威胁模型表，列为：资产、攻击者、入口、现有控制、证据、残余风险。覆盖仓库内容、Git 配置与元数据、GitHub 响应、在线提示注入、本地 API/产物暴露和密钥。

## 常见坑

- **“`shell=False` 让 Git 安全。”** 项目自己的 review 发现了绕过这个假设的仓库控制执行路径。
- **过度脱敏。** 替换所有长字符串或所有证据摘录会破坏审计，还可能破坏指标。
- **以为脱敏完整。** 脱敏器是上下文式的，不是基于熵的；未识别的密钥仍可能泄漏。
- **声称提示注入安全。** 现有注入测试在未配置 reviewer 的离线路径运行。
- **拿真实恶意仓库或真实密钥做练习。** 使用测试套件里的合成 fixture。

## 练习

1. 画出本地 Git、GitHub、模型、API、UI 的信任边界，标出跨越边界的内容。
2. 用五句话解释恶意 fsmonitor 失败与修复，并指出回归测试。
3. 列 5 个残余风险及各自的缓解措施。你会先修哪个，为什么？
4. 把 3 个 `SecretSanitizer` 行为映射到测试，解释为什么必须保留 schema key。
5. 比较提示注入与代码执行：为什么它们是不同威胁模型？

## 验收清单

- [ ] 我能解释为什么对 Git 来说 `shell=False` 不够。
- [ ] 我能描述 containment 步骤和被拒绝的元数据布局。
- [ ] 我能复现至少 3 个安全回归测试并解释断言。
- [ ] 我能解释上下文脱敏及其限制。
- [ ] 我能列出残余风险，不声称系统已达到生产安全。
- [ ] 我能区分提示注入与仓库代码执行。

## 面试题

- 这个项目最重要的安全教训是什么？
- 如何安全地对不可信仓库运行 Git？
- 如何脱敏密钥而不破坏证据？
- 为什么产品不自动发评论或应用修复？
- 上线前你会先修什么？

## 延伸阅读

- [ARCHITECTURE.zh-CN.md](../../ARCHITECTURE.zh-CN.md) —— 安全模型与 trust proof。
- [README.zh-CN.md](../../README.zh-CN.md) —— 安全边界与不支持的 Git 布局。
- [tests/test_final_fix_wave.py](../../tests/test_final_fix_wave.py) —— 安全回归。
- [INTERVIEW.zh-CN.md](../09-interview/INTERVIEW.zh-CN.md) —— 项目级安全叙事。
- [第 4 章](../04-tools-and-context/README.zh-CN.md) —— 上下文与 provider 边界。

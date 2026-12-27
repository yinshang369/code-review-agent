# 第 4 章 — 受约束的工具与上下文

[English](README.md) | 简体中文

**时间：** 4–5 小时 · **所有路线必修** · **产出：** scope/预算检查、跳过文件解释和上下文取舍说明。

## 学习目标

学完本章，你应该能够：

- 解释本地 Git 与 GitHub 源如何变成有界的 `RepositorySnapshot`；
- 描述路径、ref 和 Git 布局边界，以及它们为什么存在；
- 读懂 unified diff，理解变更行、hunk 与测试索引；
- 解释 80 文件、6,000 行、1 MB 与 120k 预览限制及其取舍；
- 把仓库内容当作不可信数据，并说明现有提示注入测试的覆盖范围。

## 为什么重要

上下文是大多数 LLM demo 悄悄失败的地方。模型看不到代码就无法审查，但把整个仓库发进去又慢、贵且不安全。真实 Agent 需要返回足够证据、同时遵守权限、大小限制和不可信输入边界的工具。

审查工作台把这件事具体化：`LocalGitProvider` 和 `GitHubProvider` 产生快照；快照有界；跳过路径被记录；测试索引不完整时抑制无依据的测试缺口结论。这些细节正是 demo 与工程系统的区别。

## 核心概念

- **工具契约：** 带显式输入、输出和失败模式的只读适配器。Provider 返回 `RepositorySnapshot`，而不是任意文件访问。
- **最小权限：** 本地路径必须位于配置的允许根目录下；GitHub 只用 GET，且只支持 changeset 模式。
- **路径与 ref 边界：** 路径会被解析和检查；ref 拒绝不安全语法；本地 Git 布局必须是仓库内的物理 `.git` 目录。
- **Diff 与 hunk：** 变更文件带 unified patch 和 hunk 元数据。分析器需要把发现放在新侧的变更行上。
- **预算：** 80 个候选文件、6,000 行 diff、累计 1,000,000 字节 diff、单文件 1,000,000 字节、UI 预览 120,000 字符。二进制、生成物、vendor、分发包、压缩、minified 和 sourcemap 文件会被跳过。
- **测试索引完整性：** 测试路径发现上限为 81 条记录；索引不完整时抑制 `TEST001` 结论。
- **不可信内容：** 仓库文本是数据，可能包含针对模型的指令；系统不能遵循它们。

## 代码导览

从 [`src/code_review_agent/providers/local_git.py`](../../src/code_review_agent/providers/local_git.py) 开始。先读常量、`snapshot`、`_resolve_repository`、`_validate_git_metadata` 和 `_collect_changeset`，再深入细节。Provider 解析仓库、检查允许根目录与元数据、解析 ref、预检变更路径、逐路径读取 diff，并记录跳过路径。安全细节是第 6 章重点；这里关注什么进入快照、什么被排除。

读 [`src/code_review_agent/providers/github.py`](../../src/code_review_agent/providers/github.py)。它校验标准 PR URL，获取元数据与树，分页读取文件，应用大小与路径过滤，只支持 `changeset` 模式。它不 clone、不写入、不评论、不 merge。

[`src/code_review_agent/diff_parser.py`](../../src/code_review_agent/diff_parser.py) 展示 patch 与 hunk 如何解析。[`src/code_review_agent/service.py`](../../src/code_review_agent/service.py) 中的 `_snapshot`、`_hydrate_local_text`、`_available_test_paths` 和 `_bounded_diff_preview` 展示 provider 如何组合，以及额外限制加在哪里。

可选的在线 reviewer 受模式控制：`CODE_REVIEW_REVIEWER_MODE=auto`（默认）只在凭据齐全时使用；`offline` 永不构造；`online` 缺凭据时 fail fast。它读取有界快照，只增加 `LLM001` 候选，不能绕过 Verifier。

## 可运行实验

运行 [Lab 01](../../course/labs/01-baseline.zh-CN.md)，检查 `scope.json`、`diff.patch` 和打印出的 trace。找出变更路径与测试路径。然后运行 provider 测试：

```bash
python -m pytest tests/test_local_git_provider.py tests/test_github_provider.py -q
```

留意工作区与历史快照、未跟踪文件、maintenance 模式、大小与行数限制、路径穿越、GitHub 树截断、删除文件大小等测试。读断言，不只是读测试名。

再运行有界采集回归：

```bash
python -m pytest tests/test_final_fix_wave.py -q
```

找出第 81 个候选、跳过候选仍消耗容量、历史超大删除文件、GitHub 树截断等测试。解释每个测试证明了什么、没有证明什么。

## 常见坑

- **以为每个变更文件都会被读取。** 预算在后续 blob 读取前执行；跳过路径只在有界预检范围内被记录。
- **忽略 base 侧。** 删除文件必须在 base 修订上检查大小；只看目标侧是错的。
- **在测试索引截断时报告测试缺口。** 索引不完整时正确行为是抑制结论。
- **把 GitHub patch 当完整文件内容。** Provider 提供 patch 与树元数据，不 clone 仓库。
- **混淆提示注入的覆盖范围。** `source-prompt` 评测用例在未配置 reviewer 的离线路径运行，不能证明在线模型安全。
- **以为 `shell=False` 就够了。** Git 执行边界广得多；见第 6 章。

## 练习

1. 预测 81 个文件变更时会发生什么：哪些进入快照、哪些被跳过、`scope.json` 记录什么？
2. 解释测试索引不完整时为什么抑制 `TEST001`，并为该边界设计一个测试。
3. 构造一个包含“看起来像模型指令”的源文件，追踪离线路径中的行为；再用一句话说明在线路径需要什么更强的保护。
4. 提出修改一个预算的方案：修改前要收集什么证据？要加什么回归测试？
5. 比较 GitHub 与本地 provider：各自能看到什么，不能做什么？

## 验收清单

- [ ] 我能解释快照如何构建、如何被约束。
- [ ] 我能说出主要限制和跳过的文件类别。
- [ ] 我能解释 base 侧大小检查与测试索引完整性。
- [ ] 我能复现一个有界采集测试并解释其断言。
- [ ] 我能准确说明现有提示注入测试的覆盖范围，不夸大。

## 面试题

- 如何防路径穿越和符号链接逃逸？
- 为什么对 Git 来说 `shell=False` 还不够？
- 如何约束上下文，代价是什么？
- 测试索引不完整时为什么抑制测试缺口？
- 如何处理仓库内容中的提示注入？

## 延伸阅读

- [ARCHITECTURE.zh-CN.md](../../ARCHITECTURE.zh-CN.md) —— 数据与限制、安全模型。
- [tests/test_final_fix_wave.py](../../tests/test_final_fix_wave.py) —— 有界采集与边界回归。
- [tests/test_github_provider.py](../../tests/test_github_provider.py) —— GitHub 树、分页和失败测试。
- [第 5 章](../05-evidence-and-verification/README.zh-CN.md) —— 采集后的候选会经历什么。
- [第 6 章](../06-safety-and-permissions/README.zh-CN.md) —— 完整的 Git 执行边界。

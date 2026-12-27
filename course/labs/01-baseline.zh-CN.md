# Lab 01 — 基线审查与 trace

[English](01-baseline.md) | 简体中文

**目标：** 运行确定性基线，在一个很小的本地 Git fixture 上完成离线审查，并检查 trace 与产物。这是第 1、3、4 章的具体参照。

## 运行

在仓库根目录：

```bash
python course/labs/01_baseline/run.py
```

运行器做两件事：

1. 运行带标签评测，写出 `runtime/lab/evaluation.json`。
2. 在 `runtime/lab/` 下创建临时 Git 仓库，把 `src/app.py` 从 `value = 1` 改为 `value = eval(user_input)`，并用 `offline` reviewer 模式运行 `ReviewService`。

它不调用 API，不使用 GitHub token，也不覆盖 `eval_results/offline_baseline.json`。

## 预期观察

评测部分应打印 `cases: 21` 和 `task_success: True`；指标应与已提交离线基线在计时噪声范围内一致。审查部分应打印：

- `status: completed`；
- 两条发现，包括 `eval` 对应的 `PY001`，以及变更生产代码没有对应测试的 `TEST001`；
- `rejected candidates: 0`；
- trace 事件数（run 事件、8 个节点事件和完成事件）；
- `runtime/lab/runtime/artifacts/{id}` 下的产物目录。

具体耗时会有波动。如果临时审查 fixture 无法创建，审查演示可能被跳过；只要上面的评测输出已完成，它仍然有效。安装 Git 并重跑即可完成审查演示。

## 检查产物

打开打印出的产物目录，应该看到：

- `scope.json` —— 仓库、模式、审查文件、跳过文件、测试索引完整性；
- `diff.patch` —— 变更 patch；
- `findings.jsonl` —— 接受发现；
- `verifier.json` —— 接受与拒绝候选及原因；
- `draft_review.md` —— 仅复制的 Markdown；
- `metrics.json` —— 运行与质量字段；
- `trace.jsonl` —— 有序事件；
- `result.json` —— 完整 API 形状的结果。

打开 `trace.jsonl`，找出 `run`、`scope_planner`、`context_collector`、`correctness`、`security`、`maintainability`、`testing`、`verifier`、`reporter` 和最终 `run` 事件。解释为什么四个 specialist 事件是过滤阶段，不是四次模型调用。

## 需要回答的问题

1. 为什么评测报告 21 个用例、`task_success: True`，而这不是生产质量声明？
2. 产生了哪些发现，分别由什么 rule ID 解释？
3. 为什么测试缺口发现对这个 fixture 成立？如果测试索引不完整，会怎样变化？
4. 即使 shell 里恰好有 reviewer 环境变量，为什么这里没有在线调用？
5. 审计时你会先打开哪个产物，为什么？

## Windows 与 POSIX

在仓库根目录运行时，两个平台命令相同。运行器按自身位置解析路径，并使用本地 `git` 可执行文件。即使 shell 有 reviewer 环境变量，lab 仍构造离线设置，审查演示是确定性的。不要提交 `runtime/lab/` 下的文件。

## 如果失败

- 从仓库根目录运行；运行器需要本地 `src/` 和 `git`。
- 用 `python -m pip install -e .[dev]` 安装项目。
- 缺少 `git` 时安装后重跑；审查演示需要它。
- 如果审查演示被跳过，输出会说明。不要把跳过的演示当成完成 trace 练习。

## 下一步

阅读 [第 1 章](../01-orientation/README.zh-CN.md)，然后读 [第 3 章](../03-state-graph/README.zh-CN.md) 的 trace 与 SSE，以及 [第 4 章](../04-tools-and-context/README.zh-CN.md) 的快照限制。[Lab 02](02-agent-loop.zh-CN.md) 会把这个固定工作流与工具循环做对比。

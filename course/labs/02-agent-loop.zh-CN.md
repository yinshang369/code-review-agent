# Lab 02 — Agent 循环

[English](02-agent-loop.md) | 简体中文

**目标：** 离线运行一个小的有界 plan → tool → observe → submit 循环，检查 trace，并看到确定性 Verifier 仍然决定接受什么。这是教学参考，不是生产功能。

## 运行

在仓库根目录：

```bash
python course/labs/02_agent_loop/run_offline.py
```

然后运行离线测试：

```bash
python -m pytest course/labs/02_agent_loop/test_agent_loop.py -q
```

不需要 API key。`run_offline.py` 注入脚本化 `MockModel`；测试使用同样模式。实验代码在 `agent_loop.py`，导入生产领域类型和 `FindingVerifier`，但生产代码不导入 lab。

## 运行器做了什么

Fixture 是对 `src/app.py` 的单文件改动，在第 2 行加入 `value = eval(user_input)`。脚本化模型做三次决策：

1. 无参数调用 `list_changed_files`；
2. 读取 `src/app.py` 的 `read_changed_file`；
3. 调用 `submit_findings`，提交一条第 2 行的合法发现和一条第 1 行的未变更行发现。

允许工具恰好是：

- `list_changed_files`
- `read_changed_file`
- `submit_findings`

循环记录 `plan`、`tool_call`、`observe`、`submit` 和 `verify` 事件。`max_tool_calls` 统计每一次尝试的工具调用，包括未知工具、错误参数、重复调用和终结的 submit。相同参数重复调用会返回缓存观察，并计为重复，而不是重新执行。

## 预期观察

成功运行会打印：

```text
stop_reason: submitted
steps: 3, tool_calls: 3
accepted: 1, rejected: 1
  accepted: LLM001 src/app.py:2
  rejected: src/app.py:1 (supplement evidence is not on a changed line)
trace types: plan -> tool_call -> observe -> plan -> tool_call -> observe -> plan -> tool_call -> submit -> verify
```

Verifier 接受变更行候选，拒绝未变更行候选。循环不会覆盖这个决定。

测试套件覆盖成功循环、未知工具后恢复、错误参数后恢复、最大步数停止、最大工具调用停止、Verifier 拒绝未变更行、重复调用缓存。

## 阅读代码

打开 `agent_loop.py`，找到：

- `MockModel` —— 返回下一个脚本动作；
- `ReviewAgentLoop` —— 拥有循环、预算、工具分发、缓存和最终 Verifier 调用；
- `ALLOWED_TOOLS` —— 三工具 allowlist；
- `ToolError` —— 受控失败，例如 `unknown_tool`、`bad_arguments`；
- `AgentLoopResult` —— accepted、rejected、trace、steps、tool_calls、duplicates、stop_reason、submitted。

注意循环不做什么：不发布、不写仓库、不调用真实模型。它刻意有界。

## 扩展练习：增加 `run_rule_check`

当前 lab 没有规则检查工具。请在分支上增加它作为练习：

1. 把 `run_rule_check` 加入 `ALLOWED_TOOLS`。
2. 校验参数（例如快照路径和可选 focus），拒绝未知路径。
3. 对提供的快照调用确定性分析器，返回有界的候选规则/位置摘要。
4. 为合法、错误参数、未知路径增加测试。
5. 解释为什么这个工具仍然是只读的，以及为什么 Verifier 仍然必要。

不要接入生产。练习目标是工具契约与校验，不是扩大已发布功能面。

## 需要回答的问题

1. 为什么循环在 `submit_findings` 后停止？
2. 模型请求未知工具时会发生什么？Trace 如何记录？
3. 为什么未变更行候选会被拒绝，即使它是模型提交的？
4. 为什么 `max_tool_calls` 要统计失败尝试？
5. 如何增加 `run_rule_check` 而不给模型写权限？
6. 这个循环与生产工作流的主要取舍是什么？

## Windows 与 POSIX

在仓库根目录运行时，两个平台命令相同。Lab 不使用网络或平台相关进程控制。使用 `python`，不要用 `python3`。

## 如果失败

- 从仓库根目录运行；`run_offline.py` 会把 `src/` 和自身目录加入 `sys.path`。
- 用 `python -m pip install -e .[dev]` 安装项目。
- 如果 pytest 找不到模块，请使用上面的精确测试命令，不要进入 lab 目录再运行。
- 如果 trace 或计数不同，先读 `agent_loop.py`，不要直接改预期。Lab 测试是真源。

## 下一步

阅读 [第 2 章](../02-agent-loop/README.zh-CN.md)。把这个循环与 [第 5 章](../05-evidence-and-verification/README.zh-CN.md) 的生产单次补充、[第 3 章](../03-state-graph/README.zh-CN.md) 的固定工作流对比。

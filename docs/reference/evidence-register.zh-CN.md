# 证据登记表

简体中文 | [English](evidence-register.md)

> 本页记录 `feature/agent-tutorial` 工作树在 2026-12-27（Windows，Asia/Shanghai）的当前验证结果。当前测试数量与本地验证结果以本页为准。历史报告已归档到[归档说明](../archive/README.zh-CN.md)，不再代表当前状态。

## 范围与状态

当前 Python 全量测试为 **143 passed、1 skipped、1 warning**。离线评测为 **21/21 用例、task_success=true**；前端全量与生产依赖审计在采集时均为 **0 vulnerabilities**。前端测试 **9 passed**，生产构建成功。本次验证没有发起真实 LLM 或 GitHub API 调用。

GitHub Actions 工作流已写入 [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml)，包含 Windows 启停 smoke job。采集时它尚未在 GitHub 上运行；请查看仓库 Actions 页面获取当前运行结果。本地 Windows 启停 smoke 在停止脚本修复后已**通过**（见 [Smoke](#smoke)）。

本次验证的首轮全量测试暴露了一个时序相关失败；定位后已在 provider 层修复，最终复跑记录见下。首轮失败与当时的计数保留在[基线首跑异常](#基线首跑异常)中。

## 环境

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows，工作树位于 `C:\Users\WANG KEYU\Documents\deepseek-harness\default-workspace\code-review-agent` |
| 日期 | 2026-12-27（Asia/Shanghai） |
| Python | 3.12.10（`.venv`） |
| Node | 24.14.1 |
| npm | 11.11.0 |
| Git | 2.56.1.windows.1 |
| 后端测试栈 | pytest 8.4.2、langgraph 0.6.11 |

## 前端

在仓库根目录执行：

```powershell
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit --audit-level=high
npm --prefix frontend audit --omit=dev --audit-level=high
```

| 审计阶段 | 全量审计 | 仅生产依赖审计 |
| --- | --- | --- |
| 改动前 | 13（4 moderate、6 high、3 critical） | 5 high、0 critical |
| 非强制 `npm audit fix` 后 | 8（4 moderate、2 high、2 critical） | 未单独测量 |
| 显式升级后 | 0 | 0 |
| 最终验证 | 0 | 0 |

最终安装版本：Vite 6.4.6、Vue 3.5.48、Vitest 4.1.12、vue-tsc 3.4.5、TypeScript 5.9.3、nanoid 3.3.20。`frontend/package.json` 声明 Node `>=24.0.0`；lockfile 已更新，最终验证使用 `npm ci`。

首轮审计数量在同日不同运行间相差一个 high（本页为 13；另一名验证者为 12）。advisory 数据库会变化；本地最终结果为 0，但这只是快照，不是永久保证。

## Python 与离线评测

在仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\python.exe -m code_review_agent evaluation --output runtime\lab\offline_baseline_2026-12-27.json
.\.venv\Scripts\python.exe scripts\compare_offline_baseline.py runtime\lab\offline_baseline_2026-12-27.json
```

| 检查 | 结果 |
| --- | --- |
| 全量 pytest | 143 passed、1 skipped、1 warning，耗时 142.34 s；exit 0 |
| `compileall -q src tests` | exit 0 |
| 离线评测 | 21/21 用例；`task_success=true`；literal precision/recall/F1 = 1.0；boundary success = 1.0 |
| 确定性基线对比 | PASS；labels、expected/predicted findings、pass flags、boundaries、task_success 及非 latency 指标一致；忽略 latency |

被跳过的是 Windows 上的 POSIX-only 进程组回归测试。剩余 warning 是 LangGraph 依赖的弃用提示，不是测试失败。

## 课程实验

在仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe -m pytest course\labs\02_agent_loop\test_agent_loop.py -q
.\.venv\Scripts\python.exe course\labs\01_baseline\run.py
.\.venv\Scripts\python.exe course\labs\02_agent_loop\run_offline.py
.\.venv\Scripts\python.exe course\labs\05_verifier_probe\probe.py
```

Lab 02 测试：**7 passed**。Lab 01：exit 0，评测 `task_success=true`，离线审查完成并输出 2 个 finding、10 个 trace 事件。Lab 02：exit 0，3 步、3 次工具调用，accepted 1 / rejected 1。Lab 05：exit 0，6/6 个 verifier 探针通过。

## 文档与仓库检查

本地文档脚本为 `scripts/check_docs.py` 与 `scripts/check_bilingual.py`（仅使用标准库）。最终本地运行结果：

- `check_docs.py`：0 error（检查相对链接、图片和成对代码围栏；排除 archive 与旧 `docs/superpowers`）。
- `check_bilingual.py --require-course`：0 error（检查必需根文档配对、course 配对、语言切换、标题层级、围栏序列、表格/图片数量）。
- `git diff --check`：clean。

这些检查只验证结构与链接，不证明文案质量、Mermaid 渲染或外部 URL 可用性。

## Smoke

本地 Windows 启停 smoke 使用 18080/15173 端口与离线环境进行了实测。启动 exit 0；后端 `/health`、Vite 代理 `/health` 和前端 `/` 均返回 HTTP 200；两个健康响应携带同一个新 instance ID；PID 文件已写入。停止 exit 0，两个记录的进程均已终止，PID 文件已删除，18080 与 15173 均无监听。没有遗留 smoke 服务。

更早一次尝试暴露了停止脚本的 PowerShell 7 身份校验 bug：`ConvertFrom-Json` 把 ISO UTC 时间转成本地 `DateTime`，再转字符串时丢失 `Z` 和小数秒。维护者修复了时间处理，并让 Windows 终止逻辑覆盖进程树（记录的后端 PID 是 venv launcher，实际监听的是其子进程）。修复后的复跑如上通过。CI 工作流现在包含 Windows smoke job；采集时其首次 GitHub 运行仍待执行。

## 基线首跑异常

provider 修复前，全量测试失败了一个用例：`tests/test_final_fix_wave.py::test_combined_maintenance_excludes_changed_paths_before_its_budget`。本工作树的一次全量运行记录为 141 passed、1 skipped、1 failed；lead 更早一次运行记录为 131 passed、1 skipped、1 failed。单独复跑具有时序性：lead 曾看到通过一次，本验证者连续三次看到失败。

诊断：测试提交 40 个同尺寸文件后立即把它们改写成相同尺寸。本地 provider 把 `.git/index` 复制到隔离文件再执行 `git diff HEAD`；复制出的 index 可能携带过期 stat 数据，导致 Git 有时返回 0 个变更而不是 40 个。隔离实验复现了真实 index 返回 40、复制 index 返回 0。后端负责人增加了隔离 index 刷新（`update-index --really-refresh`，把 exit 1 视为正常的 “needs update”）及回归测试。该修复的中间版本曾把正常的 exit 1 当成错误，导致一次评测中两个边界用例失败（19/21，`task_success=false`）；修正退出码处理后，目标测试、评测（21/21）和最终全量测试均通过。本页记录最终结果；这些失败没有被隐藏，也没有被改写成产品质量通过。

## 在线评测边界

本登记表没有发起真实 DeepSeek/OpenAI-compatible 调用。[eval_results/real_pr_online_deepseek_20.md](../../eval_results/real_pr_online_deepseek_20.md) 中的 20-PR 便利样本是历史工程样本，不是当前 commit 的重跑。其严格有效 precision（13/31）、语义评论 recall（7/33）、token 总量（449,791）、延迟和单评估者局限定义在 [METRICS.zh-CN.md](../../METRICS.zh-CN.md) 中。full-defect recall 与经验证的人民币成本仍为 undefined/TODO；不要把合成 1.00 指标读成生产质量。

## 已作废记录

旧的 `task-4-report`、`task-5-report` 和旧实现计划已归档到 [`docs/archive/`](../archive/README.zh-CN.md)。它们包含旧测试数（82/83/84、128 等）、旧基线值（precision 0.5625）和旧的“零漏洞”声明，不能描述当前工作树。不要把旧报告当作当前证据。[TODO.zh-CN.md](../../TODO.zh-CN.md) 现在只是短跳转，不再是第二份验证日志。

## 剩余风险与 TODO

- CI 工作流（含 Windows smoke job）在采集时尚未在 GitHub 上执行；首次运行可能暴露环境或路径差异。
- 审计结果和外部链接会在采集后变化；应重跑，而不是把本页当作永久结论。
- 在线报告仍缺少仓库内 runner、原始模型响应、固定 PR commit SHA 和第二名独立评估者。
- 课程和其他文档仍在并行编辑；合并前应重跑文档检查。
- 新增测试可能让测试数量增长；本页记录的最新全量运行是该次验证的权威数字。

## 复现

在仓库根目录使用 Python 3.12 和 Node 24 执行上面的命令。安装与范围见 [README.zh-CN.md](../../README.zh-CN.md)；课程实验见 [course/README.zh-CN.md](../../course/README.zh-CN.md)；安全边界见 [SECURITY.md](../../SECURITY.md)。CI 工作流在 Ubuntu 上运行相同的 Python、前端和文档检查，并在 Windows 上运行 Python 与启停 smoke。

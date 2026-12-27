# 实验

[English](README.md) | 简体中文

这五份指南是课程可运行的主干。每个必修实验都可以离线完成，不需要 API key、GitHub token 或付费账号。在线实验是可选扩展。

## 开始之前

- 使用 Python 3.12+ 和 Git。Node.js 24+ 与 npm 只在第 8 章前端部分需要。
- 在仓库根目录运行命令。
- 所有文档命令使用 `python`，不要写成 `python3`。
- 如果你使用虚拟环境，请先激活它，让 `python` 指向安装了依赖的环境。
- 先安装一次项目：

```bash
python -m pip install -e .[dev]
```

- 实验输出写到 `runtime/lab/`。不要覆盖已提交的 `eval_results/offline_baseline.json`。
- 不要把真实密钥放进被审查仓库，也不要提交 `.env`。
- 实验运行器会自己把 `src/` 加入 `sys.path`，安装后可在干净 checkout 中运行。手动运行测试时，请从仓库根目录执行。

## 实验地图

| Lab | 指南 | 命令 | 你会观察到 |
|---|---|---|---|
| 00 | [离线 smoke](00-offline-smoke.zh-CN.md) | `python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json` | 21 个合成用例、`task_success: true`、环境就绪 |
| 01 | [基线审查与 trace](01-baseline.zh-CN.md) | `python course/labs/01_baseline/run.py` | 评测指标、一次离线审查、发现、拒绝数、trace 事件、产物目录 |
| 02 | [Agent 循环](02-agent-loop.zh-CN.md) | `python course/labs/02_agent_loop/run_offline.py` | 有界 mock 循环：list → read → submit → verify，一条接受、一条拒绝 |
| 05 | [Verifier 探针](05-verifier.zh-CN.md) | `python course/labs/05_verifier_probe/probe.py` | 六个 Verifier 用例：合法、错引用、错行号、错 detector、未变更行、重复 |
| 07 | [评测分析](07-evaluation.zh-CN.md) | `python -m code_review_agent evaluation --output runtime/lab/evaluation.json` | 21-case 报告与指标诚实性练习表 |

Lab 02 还有测试命令：

```bash
python -m pytest course/labs/02_agent_loop/test_agent_loop.py -q
```

## 代码布局

- `01_baseline/run.py` —— 创建临时 Git fixture，运行离线审查，并把评测写到 `runtime/lab/`。
- `02_agent_loop/agent_loop.py` —— 教学循环、`MockModel`、三个允许工具、预算、重复缓存和 Verifier 调用。
- `02_agent_loop/run_offline.py` —— 脚本化离线运行。
- `02_agent_loop/test_agent_loop.py` —— 成功与失败路径的离线测试。
- `05_verifier_probe/probe.py` —— 六个候选用例对 `FindingVerifier` 的探针。

实验代码位于生产包之外。它在实用处复用生产领域类型和 Verifier，但没有接入 API、CLI 或审查服务，生产代码也不 import 它。

## Windows 与 POSIX

在仓库根目录用 `python` 运行时，两个平台的实验命令相同。差异主要在 shell 语法和环境变量：

- Windows/PowerShell 上允许根目录用 `;` 分隔，POSIX 用 `:`。`scripts/` 下的启停脚本是 PowerShell、Windows-first。
- 使用相同的仓库相对路径；运行器会按自身位置解析路径。
- 如果提示缺包，请在仓库根目录重新运行 `python -m pip install -e .[dev]`。
- 如果缺少 `git`，Lab 01 的审查演示可能被跳过；评测结果仍可能有效。安装 Git 后即可完成审查演示。

## 在线实验

必修实验是离线的。生产 reviewer 由 `CODE_REVIEW_REVIEWER_MODE` 控制：`auto`（默认）只在 reviewer 凭据齐全时构造；`offline` 永不构造或调用；`online` 要求两者都存在，缺失时 fail fast。如果你之后设置模式和凭据，可以体验补充的在线路径，但任何验收清单都不要求它。已知 provider 失败会被捕获为空补充发现并记录到 trace，确定性结果继续。现有提示注入评测走离线路径，不能证明在线模型安全。

不要使用你不信任的真实仓库，也不要把密钥粘贴进 prompt 或被审查文件。实验使用合成 fixture 是有原因的。

## 每个实验之后

在笔记中记录三件事：运行的命令、观察到的输出、一条你能用该输出辩护的声明。这些笔记会成为第 9 章 claims ledger 的素材。

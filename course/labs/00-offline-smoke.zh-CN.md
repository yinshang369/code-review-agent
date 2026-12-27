# Lab 00 — 离线 smoke

[English](00-offline-smoke.md) | 简体中文

**目标：** 在开始章节前确认环境、安装和离线评测可用。不需要 API key、GitHub token 或网络服务。

## 运行

在仓库根目录：

```bash
python -m code_review_agent evaluation --output runtime/lab/smoke-evaluation.json
```

CLI 会创建父目录，运行 21 个合成用例与边界检查，并写出报告。它不会修改 `eval_results/offline_baseline.json`。

检查 smoke 测试最关键的两个字段：

```bash
python -c "import json; r=json.load(open('runtime/lab/smoke-evaluation.json', encoding='utf-8')); print(r['case_count'], r['task_success'])"
```

预期：

```text
21 True
```

也可以运行项目测试：

```bash
python -m pytest -q
```

这里刻意不写死 Python 测试数量；当前验证证据见 [docs/reference/evidence-register.zh-CN.md](../../docs/reference/evidence-register.zh-CN.md)。

## 这证明了什么

- Python 能导入本地包。
- 评测路径能创建临时 Git fixture 并运行确定性用例。
- 当前 checkout 上 21 个合成用例通过。
- CLI 写入 `runtime/lab/`，不触碰已提交基线。

它**不**证明真实 PR 质量、在线模型质量，也不证明提示注入测试能保护在线模型。评测是合成且非执行的。

## 如果失败

- `No module named code_review_agent` 或其他缺依赖：先激活虚拟环境，再在仓库根目录运行 `python -m pip install -e .[dev]`。
- 找不到 `git`：安装 Git 并确保在 `PATH` 中。评测边界 fixture 需要 Git。
- Python 版本不对：检查 `python --version`；项目要求 Python 3.12+。
- Windows 权限或路径错误：在仓库根目录使用相对输出路径 `runtime/lab/...`，运行器会创建目录。
- `task_success` 为 false：检查 `runtime/lab/smoke-evaluation.json` 并运行 Python 测试定位失败用例。不要改基线让它通过。

## Windows 与 POSIX

在仓库根目录运行时，两个平台命令相同。使用 `python`，不要用 `python3`。shell 差异（PowerShell 与 POSIX）只在设置环境变量或使用第 8 章启停脚本时出现。

## 下一步

运行 [Lab 01](01-baseline.zh-CN.md)，审查一个小 fixture 并检查 trace。完整设置路径见 [course/README.zh-CN.md](../README.zh-CN.md)。

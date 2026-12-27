# 验证

简体中文 | [English](VERIFICATION.md)

本页用于引导读者查看当前验证记录，不重复测试数字，也不单独宣称发布状态。权威的命令、环境、结果、失败与剩余风险见[证据登记表](docs/reference/evidence-register.zh-CN.md)。

## 当前状态

离线确定性路径、前端测试/构建/审计、课程实验、文档检查和本地 Windows 启停 smoke 已在 Windows 上运行。CI 工作流已写入 [`.github/workflows/ci.yml`](.github/workflows/ci.yml)，其中包含 Windows smoke job；采集时它尚未在 GitHub 上运行。请查看仓库 Actions 页面获取当前运行结果。本次证据没有发起真实 LLM 或 GitHub API 调用。

## 已验证内容

- 当前工作树的 Python 全量测试、Python 字节码编译和固定 21 用例离线评测；在忽略 latency 的前提下，评测的确定性字段与仓库内基线一致。
- 前端测试套件、生产构建，以及 high/critical 级别的全量与仅生产依赖 npm 审计。
- 离线课程实验（01、02、05）与 Lab 02 测试套件。
- 通过仓库检查脚本验证相对 Markdown 链接/图片、代码围栏配对、双语结构与必需章节配对。
- 本地 Windows 启停 smoke：健康检查、instance ID 一致、PID 清理和端口释放（CI smoke job 尚未在 GitHub 上运行）。
- [SECURITY.md](SECURITY.md) 描述的安全模型：被审查代码被视为数据，审查路径只读且只生成草稿，确定性 verifier 保持最终权威。

准确计数和命令输出属于证据登记表；这里不复制，避免本页变成第二份会过期的数字来源。

## 未验证内容

- 一次成功的 GitHub Actions 运行。工作流（含 Windows smoke job）已添加，但采集时尚未在 GitHub 上执行。
- Linux 启停 smoke。提供的脚本是 Windows PowerShell 脚本，不提供 Linux smoke。
- 一次新的真实 provider 运行。20-PR DeepSeek 报告是历史便利样本；其 runner、原始响应和固定 PR commit SHA 不在本仓库中。
- 生产质量、代表性 precision/recall、full-defect recall、维护者采纳率、生产延迟或实际人民币成本。
- Mermaid 图渲染和外部 URL 可用性。本地文档脚本只检查结构与相对目标。

## 测量边界

引用任何数字前请先读 [METRICS.zh-CN.md](METRICS.zh-CN.md)。21 用例合成基线是回归夹具，不是真实仓库证据。20-PR 在线样本是单日便利样本，标签不完整、包含 bot 评论，且只有一名裁决者。它的语义评论 recall 不是 full-defect recall，后者仍为 undefined。经验证的人民币成本在拿到带版本的价格前仍为 TODO。

## 安全

报告方式、只读/只生成草稿的边界、在线 provider 数据流、受支持的物理 `.git` 布局以及已知非目标见 [SECURITY.md](SECURITY.md)。本项目不宣称绝对安全，也不适合作为多租户服务。配置可选在线 reviewer 时，有界源码片段会发送给 provider；未经授权不要对机密材料启用。

## 历史记录

旧的交付报告与实现计划已归档到 [`docs/archive/`](docs/archive/README.zh-CN.md)。它们保留的旧测试数、旧基线值和旧“零漏洞”声明均已被取代，不能当作当前证据引用。[TODO.zh-CN.md](TODO.zh-CN.md) 刻意只是短跳转，不再是第二份验证日志。

## 复现

在仓库根目录使用 Python 3.12 与 Node 24，按证据登记表中的命令执行。安装与范围见 [README.zh-CN.md](README.zh-CN.md)；课程与实验入口见 [course/README.zh-CN.md](course/README.zh-CN.md)。CI 工作流在 Ubuntu 上运行相同的 Python、前端和文档检查，并在 Windows 上运行 Python 检查。

## 未关闭事项

- 提交并运行 CI 工作流（含 Windows smoke job）；处理首次运行暴露的环境问题。
- 合并前在并行课程改动完成后重跑文档检查。
- 为审计快照标注日期；不要把“零漏洞”快照当作永久声明。
- 在做出更强的质量声明前，改善在线评测可复现性（runner、脱敏原始输出、固定 commit、第二名裁决者）。

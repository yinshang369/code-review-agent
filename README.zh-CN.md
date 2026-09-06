# Code Review Agent

简体中文 | [English](README.md)

这是一个以证据为核心、只生成草稿的代码审查工作台，面向受限的本地 Git 改动和 GitHub Pull Request。它输出经过校验的 Finding、Markdown 审查草稿、可审计的工作流轨迹、SQLite 记录和运行产物；绝不执行被审查代码、修改仓库、发布评论或提交 PR Review。

仓库中保留的离线基线包含 21 个合成规则和边界用例，全部通过；在这个固定数据集上，字面 Precision、Recall 和 F1 均为 1.00。详见 METRICS.md 和 eval_results/offline_baseline.json。这些是合成夹具结果，不代表真实 GitHub PR、在线模型质量或人工采纳效果。

## 快速开始

需要 Python 3.12+、Git、Node.js 和 npm。

~~~powershell
python -m pip install -e .[dev]
npm --prefix frontend ci
Copy-Item .env.example .env
~~~

在 .env 中设置 CODE_REVIEW_ALLOWED_ROOTS，它应指向准备检查的仓库的父目录。Windows 使用分号分隔多个根目录，POSIX 使用冒号；不要配置过于宽泛的目录。CODE_REVIEW_RUNTIME_ROOT 控制 CLI 和 API 共用的 SQLite/产物目录。将 reviewer 配置留空即可使用确定性的离线模式。读取 GitHub PR 还需要对目标仓库具有访问权限的最小权限 GITHUB_TOKEN。

启动本地服务：

~~~powershell
.\scripts\Start-CodeReviewAgent.ps1
~~~

打开 http://127.0.0.1:5173。Vite 会把 /health、/reviews、/repositories 和 /evaluations 代理到启动脚本提供的 VITE_API_TARGET，默认后端地址是 http://127.0.0.1:8000。停止服务：

~~~powershell
.\scripts\Stop-CodeReviewAgent.ps1
~~~

启动脚本会处理已有的、经过身份校验的 PID 文件，拒绝外部占用端口，并在记录 PID 前等待带有新 CODE_REVIEW_INSTANCE_ID 的后端和 Vite 代理健康检查通过。FastAPI Schema 位于 http://127.0.0.1:8000/docs。

## 使用方式

审查本地工作区改动（默认包含未提交改动）：

~~~powershell
$env:CODE_REVIEW_ALLOWED_ROOTS = 'E:\projects'
python -m code_review_agent review local E:\projects\my-repo --mode changeset
~~~

比较两个本地提交：

~~~powershell
python -m code_review_agent review local E:\projects\my-repo --base main --head HEAD --no-uncommitted --mode combined
~~~

只读审查 GitHub PR：

~~~powershell
$env:GITHUB_TOKEN = 'set-this-in-your-shell-not-in-source-control'
python -m code_review_agent review github https://github.com/owner/repository/pull/42 --mode changeset
~~~

maintenance 和 combined 只支持本地仓库。GitHub v0.1 只接受 changeset，并且只发起经过认证的 GET 请求。

### HTTP 与 SSE

POST /reviews 和 POST /reviews/stream 接受同一份 JSON 请求。source 是带判别字段的对象，额外字段会被拒绝。

~~~json
{
  "source": {"kind": "local", "path": "E:\\\\projects\\\\my-repo"},
  "mode": "changeset",
  "focus_categories": ["correctness", "security", "maintainability", "testing"],
  "base_ref": null,
  "head_ref": null,
  "uncommitted": true
}
~~~

本地输入模式互斥：工作区模式使用 uncommitted=true 且不带 refs；历史比较使用 uncommitted=false 并同时提供 base/head refs。GitHub 请求使用 {"kind":"github","url":"https://github.com/owner/repository/pull/42"}，mode="changeset"，并省略所有本地选项。SSE 会发送零个或多个 progress 事件，最后恰好发送一个终结 result 事件。

其他接口：

- GET /health
- GET /reviews/{review_id}
- GET /reviews/{review_id}/draft-comments
- GET /reviews/{review_id}/trace，返回 {"events": [...]}
- POST /repositories/local/validate，请求体为 {"path":"..."}
- POST /evaluations，无请求体，写入 runtime/evaluation.json

## 产物与安全边界

被审查的代码只被当作数据，绝不执行。Local Git 边界会在 Provider 创建时解析一个绝对 Git 可执行文件，清理继承的 GIT_* 环境变量，禁用 system/global config，强制 core.fsmonitor=false、空的可信 hooks 目录和空的外部 diff，断开标准输入，限制输出和超时，终止整个进程树，并始终使用临时 index 副本执行命令，因此不会刷新仓库真实 index。

每次审查在 runtime/artifacts/{id}/ 下生成 scope.json、diff.patch、findings.jsonl、verifier.json、draft_review.md、metrics.json、trace.jsonl 和 result.json；SQLite 元数据位于 runtime/reviews.sqlite。运行时数据可能包含仓库片段，已被 Git 忽略。

Local Provider 会把路径约束在配置的允许根目录下，使用非 shell 的 Git 命令白名单，拒绝不安全 ref 和路径穿越，先做变更路径预检再逐文件读取。最多允许 80 个候选文件、6000 行 Diff、累计 1,000,000 字节 Diff，以及每个相关 blob/file 1,000,000 字节；跳过二进制、生成物、vendor、分发包、压缩、minified 和 sourcemap 文件。UI 预览最多 120,000 个字符。GitHub 只读取元数据、树和文件 patch，不 clone、不写入、不评论、不应用修改、不 merge、不发布。可选在线 reviewer 只能增加候选 Finding，最终权限仍属于确定性的 Verifier。

为了证明 v0.1 的边界，本地源必须在仓库内部使用物理的 .git 目录。会拒绝 .git gitfile（包括 linked worktree 和 submodule）、Git 元数据 symlink/reparse point、commondir、config.worktree、object alternates、include/includeIf、可执行 filter、partial-clone/promisor 或外部 helper 配置，以及重定向 worktree/attributes/excludes 的配置。每次 Git 调用还会设置 GIT_NO_LAZY_FETCH=1。安全支持这些布局需要新的 containment 设计，不是当前版本的隐含兼容承诺。

持久化使用一个统一配置的 SecretSanitizer：schema key、路径、标识符和普通证据保持原样；Authorization 值、上下文赋值、已知 Provider 前缀和配置中的 GitHub/OpenAI secret 会在 SQLite、API 返回值和产物中被脱敏。规则主要是 AST/regex/heuristic 检测，存在语言和上下文限制，因此 Finding 应被视为供人工复核的草稿。

## 评测与验证

评测数据集是非执行的合成数据，覆盖规则标签、Prompt Injection、本地路径穿越、GitHub 上游失败和 SSE 顺序边界。

~~~powershell
python -m code_review_agent evaluation --output eval_results/offline_baseline.json
python -m pytest
python -m compileall -q src tests
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit
~~~

最近一次 Windows 验证完成了 132 个 Python 测试（1 个 POSIX-only skip）、9 个前端测试、Vue 生产构建和 npm 高严重性审计，未发现漏洞。启动/停止 smoke 验证也检查了后端健康状态、前端 HTTP 200、进程终止和 PID 文件清理。

offline_baseline.json 是当前修订保留的新鲜运行结果，耗时会随机器变化。普通审查没有独立标签，因此 Precision、Recall、F1、severity、localization 和 test-gap quality 会返回 null；Evaluation 页面会显式调用 POST /evaluations。20 个 PR 的 DeepSeek 在线便利样本记录在 eval_results/real_pr_online_deepseek_20.md 中，报告严格有效 Precision 41.94%、语义评论 Recall 21.21%、449,791 tokens 和 P95 延迟 273.12 秒。这些不是生产 KPI；代表性标签、维护者采纳率和经核实的人民币价格仍为 TODO。

## 项目文档

- [架构说明](ARCHITECTURE.zh-CN.md)
- [面试讲解](INTERVIEW.zh-CN.md)
- [三分钟演示脚本](DEMO_SCRIPT.zh-CN.md)
- [简历描述](RESUME.zh-CN.md)
- [指标说明](METRICS.zh-CN.md)
- [最终 TODO/验证记录](TODO.zh-CN.md)

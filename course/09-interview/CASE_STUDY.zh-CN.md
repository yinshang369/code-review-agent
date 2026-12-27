# 案例研究：一个有边界、以证据为核心的代码审查工作台

简体中文 | [English](CASE_STUDY.md)

> 面试与作品集材料的一部分：[面试与作品集索引](README.zh-CN.md) · [面试讲解](INTERVIEW.zh-CN.md) · [三分钟演示](DEMO_SCRIPT.zh-CN.md) · [简历描述](RESUME.zh-CN.md)。课程入口见 [course/README.zh-CN.md](../README.zh-CN.md)。

## 30 秒版本

我实现了一个有边界的、只生成草稿的代码审查工作台：读取本地 Git 改动或 GitHub Pull Request，运行显式工作流，输出有证据支撑的草稿评论。四个专责节点过滤候选；可选的单次在线 LLM 可以增加 `LLM001` 候选；确定性 Verifier 保留最终裁决权。最有价值的不是某个头条准确率数字，而是边界：不可信仓库被安全读取，证据被机械校验，在线/离线路径明确，评测说清楚自己证明了什么、没有证明什么。

## 1. 问题

代码审查成本高，而通用 LLM reviewer 很容易演示、却很难信任。它可能引用不存在的行、错误摘录代码、漏掉跨文件上下文，或者自信地误读 PR 意图。让 Agent 执行仓库代码、修改文件或发布评论，会把这些质量问题变成安全和社交副作用。

因此项目瞄准一个更窄的任务：**把有界源快照转换为可供人工检查的、有证据支撑的草稿评论，并保留可审计 Trace；绝不应用或发布任何内容。** 产品是审查助手，不是自主编码 Agent。

## 2. 约束

- **只读、只生成草稿。** 不执行被审查代码、不修改仓库、不发布评论、不 merge、不提交 Review。
- **不可信输入。** 仓库、diff 文本和 PR 内容都只是数据。Git 配置可能执行 helper；源码文本可能包含提示注入。
- **有界暴露。** 快照最多 80 个候选路径、6,000 行 Diff、累计 1,000,000 字节 Diff、每个相关 blob/file 1 MB、120,000 个预览字符。候选预算先被消耗，之后才考虑后续 blob 元数据。
- **可证明的 v0.1 Git 边界。** 只接受仓库内部的物理 `.git` 目录；linked worktree、submodule、metadata link、`commondir`、alternates、config include、可执行 filter、partial-clone helper 和外部重定向都会被拒绝，而不是半支持。
- **离线基线。** 没有 API key 时确定性行为仍可运行，并产生可复现的回归证据。
- **受模式控制的在线补充。** `CODE_REVIEW_REVIEWER_MODE` 默认为 `auto`，只有 reviewer base URL 和 API key 都设置时才启用在线补充。显式 `offline` 永不构造或调用 reviewer；显式 `online` 要求两者齐全，缺失任一配置会在 `ReviewService` 初始化时失败。启用后，在线 LLM 只做单次 best-effort 调用，不是最终权威；失败不能阻断确定性路径。
- **本地原型范围。** SQLite 和产物文件是单进程本地持久化，不是多租户生产存储。

## 3. 架构

```text
本地 Git 或 GitHub PR（只读）
  -> 有界快照
  -> 串行 ReviewGraph：scope -> context -> 四个专责过滤节点 -> verifier -> reporter
  -> SQLite + 每次审查的产物 + HTTP/SSE
  -> Vue 工作台
```

关键边界：

- **源层：** `LocalGitProvider` 和 `GitHubProvider` 生成有界快照。Local Git 使用解析后的绝对可执行文件、隔离配置、临时 index、有界 I/O/超时和进程树终止；GitHub 只用认证 GET，且只支持 changeset。
- **工作流：** `ReviewGraph` 是命名的串行 LangGraph 工作流。四个专责节点按 category 和 focus 过滤候选，不发起独立模型调用；生产路径没有自主 loop。[Lab 02](../labs/02-agent-loop.zh-CN.md) 是 loop 形态 Agent 的教学参考，不是生产 loop。
- **在线补充：** `OpenAICompatibleSupplement` 受模式控制。默认 `auto` 只在 reviewer base URL 和 API key 都设置时构造；`offline` 永不构造或调用；`online` 要求两者齐全，缺失任一配置会在 `ReviewService` 初始化时失败。启用后，它在 `context_collector` 中调用一次，只增加 `LLM001` 候选，不能发布、应用或绕过校验。
- **Verifier：** `FindingVerifier` 校验规则支持、必填字段、路径/行号存在、精确 excerpt、`LLM001` 的变更行来源和重复候选，并按规则表校准 severity/confidence。
- **持久化与交付：** `ReviewService` 写入 SQLite 记录和每次审查的产物（scope、patch、findings、verifier、draft、metrics、trace、result），先流式发送节点级 SSE progress，再发送一个终结 result。Vue 工作台只复制草稿。

完整契约见 [ARCHITECTURE.zh-CN.md](../../ARCHITECTURE.zh-CN.md)，教学参考见 [Lab 02](../labs/02-agent-loop.zh-CN.md)。

## 4. 取舍

| 决策 | 替代方案 | 为什么这样选 | 代价 |
| --- | --- | --- | --- |
| 确定性规则 + 可选在线补充 | 让 LLM 直接产出最终 Finding | 基线可复现；证据可机械校验；在线失败不致命 | 启发式规则会漏掉更深的跨文件和语言相关缺陷 |
| 串行工作流 | 并行或自主多 Agent loop | 失败边界简单、Trace 可读、顺序确定 | 吞吐量较低；没有独立 Agent 辩论 |
| 只读、只生成草稿 | 自动修复、自动评论或发布 | 在证据质量尚未被证明时，把仓库和社交副作用留在人手中 | 没有端到端自动化；需要人工复制草稿 |
| 保守的 Git 布局支持 | 支持所有 worktree/submodule/partial-clone 布局 | 边界可测试、可推理 | 兼容性缺口明确，不隐藏 |
| 固定采集预算 | 读取整个仓库 | 限制暴露面和 UI 成本 | 覆盖不完整，通过跳过路径和 scope 产物记录 |
| SQLite + 产物 | 多租户数据库和队列 | 本地可检查、查询方便，产物不依赖 UI | 不是生产存储；没有并发/保留策略 |
| 单日便利样本 | 等到大规模独立标注语料 | 尽早获得方向性证据和失败分析 | 弱标签、单评估者、区间宽、不是生产 KPI |

更长的讨论见 [INTERVIEW.zh-CN.md](INTERVIEW.zh-CN.md)。

## 5. 证据

项目保留三组独立数据，不把它们合并成一个头条数字：

- **21/21 合成用例** —— 固定的规则与边界夹具；该集合上的字面 precision/recall/F1 为 1.0。这是回归与标签一致性检查，不是真实 PR 质量。
- **单 PR 试点** —— 离线确定性审查 `openshift/lightspeed-agentic-sandbox#165`（2 个文件、228 行 Diff）。严格 Finding precision 1/4；人工审查评论 recall 0/3。弱标签，只有一个 PR。
- **20-PR 在线便利样本** —— DeepSeek OpenAI-compatible endpoint；请求 `deepseek-chat`，API 返回 `deepseek-v4-flash`。31 条被接受的在线 Finding：13 条严格有效、4 条语义重复、14 条误报。严格有效 precision 13/31（41.94%）；语义审查评论 recall 7/33（21.21%）；语义人工评论 recall 0/14（0%）；449,791 tokens；P95 延迟 273.12 秒。**人民币成本仍为 TODO**，因为 API 返回模型没有经核实的版本化价格。

20-PR 样本是单日便利样本，偏向小规模、已有 change request 的开放 PR；标签是不完整的审查评论，由一名评估者裁决 Finding。它不是生产 KPI，也不能和合成基线或试点当作受控提升来比较。

详见 [METRICS.zh-CN.md](../../METRICS.zh-CN.md)、[证据登记表](../../docs/reference/evidence-register.zh-CN.md) 和 [评测数据索引](../../eval_results/README.zh-CN.md)。

## 6. 结果

交付物是一个可运行的本地原型：有安全边界、可审计工作流、只复制草稿和可复现离线基线。在 20-PR 在线样本中，31 条被接受 Finding 里有 13 条是严格有效的独立问题；4 条重复、14 条误报；人工评论语义 recall 为 0/14。这些结果本身就是故事最有价值的部分：Verifier 能拒绝没有证据支撑的行，但不能证明语义正确或仓库级意图。被分析的误报是语义和架构上下文失败，而不是行证据失败。

我不声称有生产用户、维护者采纳、经核实的人民币成本或生产准确率数字。项目没有生产部署、没有采纳数据、没有完整缺陷标签。合成的 1.0 和便利样本的 41.94% 描述的是不同东西，绝不能合并成一个“准确率”声明。

## 7. 反思

最后一轮审查改变了我对三件事的判断：`shell=False` 本身不是安全边界；激进 secret 脱敏可能破坏它本应保护的 schema 和证据；把 accepted Finding 同时当作预测和真值会产生无意义的 1.0 指标。后来一个边界测试又补充了第四个教训：把 `.git/index` 复制到临时文件时，Git 的 stat cache 也会被复制，因此同尺寸、在时间戳粒度内快速改写的文件可能被当成未变更而漏审。这些教训现在体现在测试、代码结构和评测规则里，而不只是文字里。

20-PR 失败分析指出了下一步工程重点：仓库级调用点和配置流校验、PR 契约检查、语义去重、独立双标注评测、经核实的价格表，以及队列/扩展性工作。如果重做，我会在模型升级前先建立独立标注样本，在结果和 UI 中显式展示在线/离线路径，并从第一天起把 schema 序列化和内容脱敏分开。

### 三个真实教训

1. **`shell=False` 不够。** Git 可能执行仓库配置的 `core.fsmonitor`、hooks、external diff helper 和 metadata 重定向。修复方案是一次性解析 Git 二进制、强制安全配置、使用空 hooks 目录和临时 index、断开 stdin、限制输出、强制超时、终止进程树，并拒绝外置 metadata。回归测试证明的是特定场景，不是所有 OS 上的所有 Git 配置都安全。
2. **激进脱敏会破坏证据。** 通用 key/熵脱敏可能改写 metric key、路径、标识符和精确 excerpt，让审计记录变错。修复方案是把 schema 序列化和上下文 secret 脱敏分开，并把配置的 secret 注入同一个 sanitizer。测试检查 schema key、路径、标识符和证据保持精确，同时配置的 secret 不进入 SQLite 或产物。
3. **自标注的 1.0 没有意义。** 把 accepted Finding 同时当作预测和真值，会构造出完美分数。修复方案是使用独立期望标签、严格一对一匹配，对误报、重复、错误 severity 或过远定位判失败，并让普通无标签审查的质量指标返回 `null`。

### 补充教训：复制的 index 可能掩盖同尺寸改写

把 `.git/index` 复制到临时文件能隔离真实 index，但也会复制 Git 的 stat cache。同尺寸文件在时间戳粒度内被快速改写时，Git 若信任过期的 stat 数据，就可能把它当成未变更，从而漏掉真实改动。修复是在采集前对复制的 index 执行 `git update-index --really-refresh`；exit code 1 表示条目需要更新，对脏工作区是正常结果。回归测试 `test_snapshot_refreshes_isolated_index_before_collection` 断言了这次刷新调用，combined maintenance 测试覆盖相关的采集路径。这是针对真实漏检问题的定向修复，不是对所有文件系统时间戳边界或 Git 版本的普遍保证。

## 证据矩阵

| 主张 | 证据 | 能支持什么 | 不能支持什么 |
| --- | --- | --- | --- |
| Local Git ingestion 对仓库控制的可执行路径做了加固 | fsmonitor、index 时间戳、可执行文件替换、超时、进程树终止等安全回归测试 | 特定攻击/配置回归 | 所有 Git 配置、所有 OS 或形式化安全证明 |
| Finding 需要可校验的证据 | [verifier.py](../../src/code_review_agent/verifier.py) 与 Verifier 测试 | 路径、行号、精确 excerpt、变更行来源、规则支持和重复的机械校验 | 语义正确、跨文件推理或 PR 意图理解 |
| 离线回归可复现 | [offline_baseline.json](../../eval_results/offline_baseline.json)：21/21，字面 P/R/F1 1.0 | 夹具覆盖与标签一致性 | 真实 PR 质量或生产泛化 |
| 在线审查有初步信号 | [real_pr_online_deepseek_20.zh-CN.md](../../eval_results/real_pr_online_deepseek_20.zh-CN.md)：严格有效 precision 13/31；语义评论 recall 7/33；人工评论 recall 0/14 | 小样本上的方向性证据和具体失败模式 | 代表性总体质量、维护者采纳、独立标签或生产 KPI |
| 启发式审查器有局限 | [real_pr_pilot_openshift_165.json](../../eval_results/real_pr_pilot_openshift_165.json)：严格 precision 1/4，人工评论 recall 0/3 | 一个真实 PR 弱标签试点 | 完整缺陷 recall 或总体质量 |
| 审查可在本地审计 | SQLite 记录、每次审查产物、Trace、SSE result | 本地可追溯和检查 | 防篡改审计、合规认证或多租户保留 |
| 采集前会刷新复制的 index | [`_snapshot_index`](../../src/code_review_agent/providers/local_git.py) 调用 `update-index --really-refresh`；[`test_snapshot_refreshes_isolated_index_before_collection`](../../tests/test_final_fix_wave.py) 断言该调用；combined maintenance 测试覆盖相关采集路径 | 针对真实同尺寸/快速改写漏检问题的定向修复 | 所有文件系统时间戳边界或所有 Git 版本 |

## 不要这样说

| 不要这样说 | 应改为 |
| --- | --- |
| 多 Agent / 多智能体协作 | 显式串行工作流 + 四个专责过滤节点；一次可选在线补充 |
| 实时审查 | 在线补充；节点级 SSE 进度；便利样本 P95 273.12 秒 |
| 准确率 41.94% | 20-PR 便利样本上的严格有效 precision 13/31 |
| 离线 F1 1.0 / 准确率 100% | 21 个固定合成夹具上的字面 F1 1.0；仅回归/标签一致性 |
| 人工评论召回 21.21% | 不完整弱标签上的语义审查评论 recall 7/33；人工评论 recall 0/14 |
| 成本低 / 成本已核实 | 已测 449,791 tokens；人民币成本仍为 TODO |
| 支持所有 Git 仓库 | v0.1 只接受物理 `.git` 目录；拒绝 worktree、submodule、partial clone、自定义 filter 等 |
| 生产级 / 高可用 | 本地单进程原型 + SQLite；无队列、多租户或生产 SLA |
| 自动修复 / 自动发布 | 只读、只生成草稿；不修改仓库、不评论、不 merge、不发布 Review |
| 临时 index 的 stat cache 问题已在所有环境彻底解决 | 定向的 `--really-refresh` 修复加回归测试；没有普遍的文件系统保证 |
| 默认是在线 | 默认 `auto` 在 reviewer URL 和 key 都设置时才启用在线，否则离线；显式 `offline` 禁用 reviewer；显式 `online` 要求两者齐全 |
| 旧报告里的某个测试数 | 当前测试数归口证据登记表；不要写死 |
| 不带范围的“完全安全”声明 | 说明当次审计的日期和范围；安全边界有明确威胁假设和未覆盖场景 |

## 延伸阅读

- [架构说明](../../ARCHITECTURE.zh-CN.md)
- [指标与测量边界](../../METRICS.zh-CN.md)
- [面试讲解](INTERVIEW.zh-CN.md)
- [三分钟演示](DEMO_SCRIPT.zh-CN.md)
- [评测数据索引](../../eval_results/README.zh-CN.md)
- [Lab 02：agent loop](../labs/02-agent-loop.zh-CN.md)

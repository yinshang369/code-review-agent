# 面试讲解

简体中文 | [English](INTERVIEW.md)

> 面试与作品集材料的一部分：[案例研究](CASE_STUDY.zh-CN.md) · [三分钟演示](DEMO_SCRIPT.zh-CN.md) · [简历描述](RESUME.zh-CN.md)。

## 一分钟说明

我实现了一个有边界的、只生成草稿的代码审查工作台：一个只读适配器读取允许目录下的本地 Git，另一个只读读取 GitHub PR。两类输入进入显式串行工作流。确定性 analyzer 和可选的单次在线 LLM 补充提出候选；确定性 Verifier 校验证据并保留最终裁决权。四个专责节点是过滤节点，不是独立 Agent；生产路径没有自主 loop。产品输出可追踪的草稿评论而不是直接发布，始终把仓库和社交副作用留给人工 reviewer。

## 取舍理由

- **离线基线优先，在线补充可选：** 可预测的离线行为和可复现测试比宽泛的语义覆盖更重要。`CODE_REVIEW_REVIEWER_MODE` 默认为 `auto`，只在 reviewer base URL 和 API key 都设置时启用在线补充；显式 `offline` 禁用，显式 `online` 在缺失任一配置时会在 `ReviewService` 初始化失败。启用后，在线补充只调用一次，只能增加 `LLM001` 候选，不能绕过证据和规则校验。代价是 regex/heuristic 规则会漏掉更深的跨文件和语言相关缺陷。
- **工作流优先，不是自主循环：** 命名节点让 SSE 进度和审计 Trace 易于解释。工作流是串行的，以吞吐量换取确定性和简单的失败边界；生产环境没有自主 loop。
- **只读源访问：** 本地 Git 使用白名单、非 shell、隔离配置；GitHub 只用 GET 且只支持 changeset。这刻意排除了 clone、代码执行、应用修复、评论、merge 和发布。
- **保守的 Git 布局支持：** v0.1 只接受仓库内部物理 `.git` 目录，并关闭 lazy fetch，拒绝 gitfile、metadata link/reparse point、`commondir`、alternates、config include、filter、partial-clone/promisor helper 以及外部 worktree/attribute/exclude 重定向。这样更容易测试边界，但不兼容 linked worktree、submodule、partial clone 和自定义 filter。
- **资源限制：** 80 个文件、6000 行 Diff、每文件 1 MB 和 120k 预览字符限制了暴露面和 UI 成本。代价是可能覆盖不完整，所以会在 scope 产物中记录跳过路径。
- **SQLite + 文件产物：** 数据库便于查询；JSON/JSONL/Markdown 产物让审查无需 UI 也可检查。这是本地运行时存储，不是多用户生产数据库。

## 评测结果意味着什么

固定的 21-case 合成套件全部通过，字面 precision/recall/F1、severity accuracy 和 ±2 行定位均为 1.0，duplicate rate 为 0；详见 [METRICS.zh-CN.md](../../METRICS.zh-CN.md)。它验证的是确定性 fixture 和边界行为，不是生产 GitHub PR 质量。

20-PR DeepSeek 在线便利样本报告严格有效 Precision 13/31（41.94%）、语义审查评论 Recall 7/33（21.21%）、语义人工评论 Recall 0/14（0%）。样本还记录了 449,791 tokens 和 P95 延迟 273.12 秒；**人民币成本仍为 TODO**，因为 API 返回的模型没有经核实的版本化价格。这是单日、弱标签、单评估者的便利样本，不是生产 KPI。普通审查没有独立标签，因此质量字段返回 `null`。当前验证状态见 [证据登记表](../../docs/reference/evidence-register.zh-CN.md)。

## 已知限制与下一步

1. 建立获得同意、完成脱敏并有独立标签的真实 PR 数据集，按语言和严重性报告 precision/recall。
2. 增加 AST/data-flow analyzer 和仓库级上下文，不再主要依赖文本规则。
3. 增加语义去重以及调用点/配置流校验；被分析的 20-PR 误报是语义和架构上下文失败，不是行证据失败。
4. 在保持当前预算的前提下增加 rename-aware 预检，以及面向大型仓库的流式/缓存 object 读取。
5. 增加可选 telemetry，记录 token/cost 和人工采纳，并提供脱敏与保留策略；在声称人民币成本前先补版本化价格。
6. 固定并定期测试 LangGraph 版本；处理真实弃用警告，而不是隐藏它们。

## 审查轮次中的关键发现

最重要的经验是：`shell=False` 和参数白名单本身不能证明安全，因为 Git 可能执行仓库配置的 fsmonitor hook，Git metadata 也可能把对象或配置访问重定向到仓库外。实现中解析 Git 二进制、覆盖可执行 Git 配置、使用临时 index、关闭 optional lock/prompt、断开 stdin、限制时间和输出、终止完整进程树，并拒绝外置 Git metadata。面试时我会展示恶意仓库、子进程终止和 index 未变化的回归测试，而不是只口头声称安全。

同一轮审查还发现，过于激进的 secret masking 会损坏 metric key、路径和精确证据，而把 accepted Finding 同时当作预测和真值会产生没有意义的 1.0 指标。最终设计把 schema 序列化和上下文脱敏分开，将配置中的 secret 注入同一个 sanitizer，对没有独立真值的普通审查返回 `null`，并让 Eval 对 false positive、duplicate、错误 severity 或错误定位失败。

后来一个边界测试又补充了第四个教训：把 `.git/index` 复制到临时文件时，Git 的 stat cache 也会被复制，因此同尺寸、在时间戳粒度内快速改写的文件可能被当成未变更而漏审。修复是在采集前对复制的 index 执行 `git update-index --really-refresh`，并用回归测试断言这次调用。这是针对真实漏检问题的定向修复，不是对所有文件系统的普遍保证。

## 常见追问

- **为什么需要 Verifier，而不是直接信任 reviewer？** 多个 detector 可能重叠，LLM 也可能 hallucinate。Verifier 会根据给定源校验路径、行范围、精确 excerpt、补充 Finding 的变更行证据、规则支持和重复候选，再报告。
- **为什么不叫多 Agent？** 四个专责节点只是候选过滤器，不是独立 Agent；在线补充也只有一次调用。叫多 Agent 会夸大实现。
- **`CODE_REVIEW_REVIEWER_MODE` 是做什么的？** `auto`（默认）只在 reviewer URL 和 key 都设置时启用补充；`offline` 永不构造或调用；`online` 要求两者齐全，缺失任一配置会在服务初始化时 fail fast。它不会把工作流变成自主 loop。
- **如何降低误报？** 限定 scope，能用 AST 时优先用 AST，要求可操作的证据，在仓库树不完整时抑制 test-gap 结论，并使用独立标签数据测量 precision，而不是自标注。
- **为什么不自动修复或发布评论？** 第一版先优化 decision support。只复制草稿，把仓库修改和社交副作用放在人手中，直到证据质量被充分测量。
- **如何扩展？** 引入 review queue，将不可变 snapshot 存储与 worker 分离，缓存 object metadata，按确定顺序并行独立 specialist，并维护获得同意且版本化的真实 PR 评测集。
- **如果重做，会改什么？** 先建立独立标注样本再做模型升级；在结果和 UI 中显式展示在线/离线路径；从一开始就把 schema 序列化和 secret 脱敏分开。

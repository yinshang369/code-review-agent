# 面试题库

[English](QUESTION_BANK.md) | 简体中文

每章 4 题：2 道完整面试题和 2 道快速练习。**完整题**给出 30 秒回答、展开、可能追问、证据链接和常见错误；**快速练习**给一个 60–90 秒的口头回答提示，并附答案要点与证据链接用于自检。

请在读完章节后使用题库，而不是用它代替实验。答案应结合你自己的项目经历调整，不要逐字背诵。证据链接指向单一真源，而不是另一份结论副本。

## 第 1 章 — 从一次离线审查开始：Agent 工程全景

### Q1.1 这个项目是自主 Agent 吗？

**完整题**

- **30 秒回答：** 不是。生产路径是固定串行的 LangGraph 工作流，加一个可选的单次结构化 LLM 补充。四个 specialist 节点只是按 category 和 focus 过滤候选；在线补充只调用一次；`FindingVerifier` 是最终权威。生产代码没有模型自主选择工具的循环。第 2 章的 lab 是独立教学实现。
- **展开：** `ReviewService.create_review` 收集快照、运行图、持久化产物并返回结果。图的边从 scope 到 reporter 都是确定的。在线补充只能增加 `LLM001` 候选。`CODE_REVIEW_REVIEWER_MODE` 可取 `auto`（默认）、`offline`、`online`：`offline` 永不构造，`auto` 只在凭据齐全时使用，`online` 缺凭据时 fail fast。这是为了可审计和有界行为而选择的工作流。
- **可能追问：** 什么情况下才算 Agent？模型能选择工具、观察结果、更新状态并决定何时停止，且有预算和审批边界。加一次 LLM 调用并不等于形成循环。
- **证据：** [graph.py](../src/code_review_agent/graph.py)、[reviewer.py](../src/code_review_agent/reviewer.py)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 1 章](01-orientation/README.zh-CN.md)。
- **常见错误：** 因为有四个 specialist 节点就称它为多智能体。它们是过滤器，不是独立模型调用。

### Q1.2 21/21 离线基线证明了什么？

**完整题**

- **30 秒回答：** 它证明了确定性分析器、Verifier 和服务契约在固定合成套件上的回归与边界覆盖，不证明真实 PR 质量。1.00 的 literal precision、recall、F1 只是 21 个合成用例上的夹具结果，不是生产指标。
- **展开：** 套件覆盖 Python/TypeScript 规则、维护类发现、测试缺口、重复校验、离线路径的提示注入、路径穿越、GitHub 上游失败和 SSE 顺序。出现额外误报、重复、错误严重级别或超出两行容差的位置都会让 case 失败。21 个用例全部通过，说明固定标签与边界仍符合约定。
- **可能追问：** 它不能证明什么？在线模型质量、代表性 PR 覆盖、人工采纳、成本、完整缺陷召回率。这些需要单独证据。
- **证据：** [evaluation.py](../src/code_review_agent/evaluation.py)、[offline_baseline.json](../eval_results/offline_baseline.json)、[METRICS.zh-CN.md](../METRICS.zh-CN.md)、[证据登记表](../docs/reference/evidence-register.zh-CN.md)。
- **常见错误：** 把 1.00 说成“Agent 的精确率”，却不说明“在 21 个合成用例上”。

### Q1.3 为什么先做离线基线，而不是直接上在线路径？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 确定性、无需 API key、反馈快、提供稳定回归参照。没有固定基线，就无法判断模型或 prompt 改动是否真的更好，也无法确认确定性降级路径仍然可用。本仓库的在线路径是可选补充，不是理解系统的前提。

**证据：** [README.zh-CN.md](../README.zh-CN.md)、[第 1 章](01-orientation/README.zh-CN.md)、[Lab 00](labs/00-offline-smoke.zh-CN.md)。

### Q1.4 项目的非目标是什么？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 不执行被审查代码、不修改仓库、不发布评论、不应用修复、不 merge、不 publish PR review。它只生成有证据支撑的草稿供人审阅。GitHub 只做 GET；本地审查只读。这些是产品边界，不是可以轻描淡写带过的缺失功能。

**证据：** [README.zh-CN.md](../README.zh-CN.md)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 1 章](01-orientation/README.zh-CN.md)。

## 第 2 章 — Agent 循环与工具调用

### Q2.1 如何防止 Agent 循环永远不结束？

**完整题**

- **30 秒回答：** 给循环加明确限制：最大步数、token/时间预算、停止条件、重复工具检测和错误处理。模型只提案；循环校验行动、执行工具、记录观察，然后判断能否停止。不要依赖模型自己记得停。
- **展开：** 最小循环包含状态、模型决策、工具 schema、观察和终止检查。未知工具和错误参数应产生结构化错误，让模型恢复或让循环停止。相同参数的重复调用应触发无进展保护。测试应覆盖成功路径、错误参数、超时、未知工具和达到步数上限。
- **可能追问：** 模型不断用不同参数调用同一个工具怎么办？对 action 和参数做哈希，限制连续重复工具，并限制总步数；返回部分结果或转人工，而不是无限循环。
- **证据：** [Lab 02 指南](labs/02-agent-loop.zh-CN.md)、[第 2 章](02-agent-loop/README.zh-CN.md)、[reviewer.py](../src/code_review_agent/reviewer.py)。
- **常见错误：** 在 prompt 里写“完成后请停止”，就把它当成停止条件。

### Q2.2 没有 API key 怎么测试工具调用 Agent？

**完整题**

- **30 秒回答：** 把模型接口和工具分开，注入脚本化 mock 模型，断言完整循环行为：工具选择、参数校验、观察、状态转换、最终输出和失败路径。使用确定性 fixture，并用 verifier 校验结果。测试不依赖网络。
- **展开：** mock 模型可以返回计划好的动作序列，工具在合成仓库快照上运行。测试覆盖成功提交、未知工具、错误参数、工具超时、重复调用和最大步数。对于真实 HTTP 解析器，可选 `MockTransport` 在无 key 情况下验证请求和响应处理。
- **可能追问：** 真实模型怎么测？使用小规模、版本化的在线评测，记录 prompt、模型 ID、token 数和失败。不要把实时模型调用设为必需 CI 门禁。
- **证据：** [Lab 02 指南](labs/02-agent-loop.zh-CN.md)、[test_agent_loop.py](../course/labs/02_agent_loop/test_agent_loop.py)、[第 2 章](02-agent-loop/README.zh-CN.md)。
- **常见错误：** 只测 prompt 字符串或只测最终答案；真正值得测的是循环行为。

### Q2.3 什么时候不该用 Agent 循环？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 当步骤已知、输出必须确定、延迟和成本紧张，或动作空间危险时，固定工作流更易审计、测试和约束。本仓库用工作流做审查，把循环留作教学实验。只有当下一步真正依赖模型观察到的内容，且你能承受其变异性时，才值得用循环。

**证据：** [第 2 章](02-agent-loop/README.zh-CN.md)、[graph.py](../src/code_review_agent/graph.py)、[Lab 02](labs/02-agent-loop.zh-CN.md)。

### Q2.4 工具调用和普通函数调用有什么区别？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 普通函数调用是代码调用代码；工具调用是模型发出的结构化请求，经过 schema、参数校验、授权、执行，再把观察返回模型。本仓库生产代码直接调用 provider 和分析器，没有模型工具调用循环。loop lab 才增加这一层。

**证据：** [reviewer.py](../src/code_review_agent/reviewer.py)、[Lab 02](labs/02-agent-loop.zh-CN.md)、[第 2 章](02-agent-loop/README.zh-CN.md)。

## 第 3 章 — 状态图与可观测执行

### Q3.1 既然不是四个 LLM Agent，为什么有四个 specialist 节点？

**完整题**

- **30 秒回答：** 它们是确定性过滤阶段。每个节点选择 category 匹配的候选，并在 trace 中记录该阶段事件。它们让职责和进度可见，但没有增加四次模型调用。在线补充在这些过滤之前只调用一次，其 `LLM001` 发现走 correctness 分支。
- **展开：** `_specialist(name, categories)` 读取共享候选，按 `name in focus_categories` 和 `item.category in categories` 过滤，并追加选中项。如果某个 focus 被排除，对应候选不会继续传递。这是路由与过滤，不是独立推理、工具使用或辩论。
- **可能追问：** 什么时候独立 Agent 才有价值？当每个角色需要不同上下文、工具集或并行调查，且协调成本可接受时。审查任务往往更需要确定性过滤和单一 verifier。
- **证据：** [graph.py](../src/code_review_agent/graph.py)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 3 章](03-state-graph/README.zh-CN.md)。
- **常见错误：** 为了显得高级，把流水线说成“多智能体”。

### Q3.2 流式 API 如何保证只有一个终结结果？

**完整题**

- **30 秒回答：** 服务从 worker 发出 progress 事件，最后发出恰好一个 `result` 事件。API 在 `result` 后停止迭代，评测边界检查 progress 在终结结果之前且只有一个 result。失败的审查也会返回 `status: failed` 的终结结果。
- **展开：** `stream_review` 在 worker 线程中运行 `create_review`，把 `("progress", event)` 或 `("result", result)` 放入队列。端点序列化为 SSE 帧，并在 result 后返回。前端解析器在终结帧停止。v0.1 没有取消协议；客户端断开不等于可靠取消。
- **可能追问：** worker 抛异常怎么办？`create_review` 有失败路径，会写入失败结果和 trace；worker 仍会入队 result。关键契约是“恰好一个终结事件”，不是“永远 completed”。
- **证据：** [api.py](../src/code_review_agent/api.py)、[service.py](../src/code_review_agent/service.py)、[tests/test_task3_workflow.py](../tests/test_task3_workflow.py)、[第 3 章](03-state-graph/README.zh-CN.md)。
- **常见错误：** 说成 WebSocket、多个 result，或声称支持可靠的客户端断开取消。

### Q3.3 为什么图是串行而不是并行？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 串行执行提供确定顺序、简单失败边界和易审计的 trace，代价是吞吐与延迟。独立的 specialist 未来可以用确定性 merge 顺序并行化，但当前 v0.1 优先可解释性。不要宣称代码里不存在的并行能力。

**证据：** [graph.py](../src/code_review_agent/graph.py)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 3 章](03-state-graph/README.zh-CN.md)。

### Q3.4 一个 trace 事件包含什么？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 序号、时间戳、节点、状态、元数据、排序后的 state key（排除 callback/trace）和下一个节点。服务会脱敏并持久化事件。Trace 支持审计与 SSE 进度，不是完整状态转储。新增节点还需要更新 next-node 映射，这是一个值得注意的维护点。

**证据：** [graph.py](../src/code_review_agent/graph.py)、[service.py](../src/code_review_agent/service.py)、[第 3 章](03-state-graph/README.zh-CN.md)。

## 第 4 章 — 受约束的工具与上下文

### Q4.1 为什么对不可信仓库跑 Git 时，`shell=False` 还不够？

**完整题**

- **30 秒回答：** Git 会执行仓库配置的 hooks、fsmonitor 命令、外部 diff 驱动和 filters；仓库元数据还可能把配置或对象访问重定向到仓库外。不用 shell 并不能阻止这些功能。Provider 会解析唯一的 Git 可执行文件、隔离配置和环境、强制安全设置、使用临时 index、限制时间与输出、终止进程树，并拒绝危险的元数据布局。
- **展开：** 边界会禁用继承的/system/global 配置、fsmonitor、hooks、外部 diff、prompt 和 optional index lock，并设置 `GIT_NO_LAZY_FETCH=1`。它拒绝 `.git` gitfile、元数据 symlink/reparse point、`commondir`、`config.worktree`、alternates、includes、可执行 filters、partial-clone helpers 和重定向配置。每项都有回归测试。
- **可能追问：** 还有什么不支持？linked worktree、submodule、partial clone 和自定义 filter 需要更广的 containment 设计，v0.1 明确拒绝。这是兼容性取舍，不是隐藏 bug。
- **证据：** [local_git.py](../src/code_review_agent/providers/local_git.py)、[tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 6 章](06-safety-and-permissions/README.zh-CN.md)。
- **常见错误：** “我们用了 `shell=False` 和参数白名单，所以安全。”仓库自己的 review 就推翻了这个假设。

### Q4.2 如何约束上下文，为什么是这些限制？

**完整题**

- **30 秒回答：** 本地 provider 限制最多 80 个候选文件、6,000 行 diff、累计 1 MB diff、单文件 1 MB；UI 预览最多 120,000 字符。它跳过二进制、生成物、vendor 等文件。测试路径发现最多 81 条记录，索引不完整时抑制 test-gap 发现。
- **展开：** 先做预检，前 80 个候选即使被跳过也消耗容量，因此第 81 个候选不会触发 blob 元数据或内容读取。删除文件在 base 侧检查大小。只有预检范围内观察到的跳过路径才会记录。限制用覆盖范围换成本、安全和响应速度，不代表所有相关内容都已审查。
- **可能追问：** 你会怎么改限制？在代表性语料上测 precision、延迟和成本；必要时让限制可配置，并为新边界保留回归测试。不要没有证据就调大。
- **证据：** [local_git.py](../src/code_review_agent/providers/local_git.py)、[service.py](../src/code_review_agent/service.py)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 4 章](04-tools-and-context/README.zh-CN.md)。
- **常见错误：** 以为只有最终分析的文件才计入预算，或在测试索引被截断时仍报告测试缺口。

### Q4.3 如何处理仓库内容中的提示注入？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 把仓库文本当作不可信数据，永远不要当指令。在线 prompt 会这样声明；确定性代码不会遵循源文件中的文字。生产没有 LLM 工具调用循环，因此成功注入不能直接执行工具。Verifier 会拒绝不支持或不在变更行上的发现。现有 `source-prompt` 评测走离线路径，所以不能证明在线模型安全。不要夸大。

**证据：** [reviewer.py](../src/code_review_agent/reviewer.py)、[evaluation.py](../src/code_review_agent/evaluation.py)、[第 5 章](05-evidence-and-verification/README.zh-CN.md)、[第 6 章](06-safety-and-permissions/README.zh-CN.md)。

### Q4.4 GitHub provider 和本地 Git provider 有什么区别？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 本地 provider 读取配置的允许根目录下的物理 `.git` 目录，使用白名单 Git 命令，支持 changeset、maintenance、combined，以及工作区或 base/head 输入。GitHub provider 接受标准 PR URL，用认证 GET 读取元数据、树和文件 patch，只支持 changeset，且从不 clone、写入、评论或 merge。

**证据：** [local_git.py](../src/code_review_agent/providers/local_git.py)、[github.py](../src/code_review_agent/providers/github.py)、[README.zh-CN.md](../README.zh-CN.md)、[第 4 章](04-tools-and-context/README.zh-CN.md)。

## 第 5 章 — 证据、验证与可信输出

### Q5.1 为什么 LLM 只能作为候选生成器？

**完整题**

- **30 秒回答：** 模型可能幻觉行号、误读 patch，或给出看似合理但错误的结论。Verifier 检查每个候选是否使用允许的 rule、是否包含必需字段、是否逐字引用存在的源码行，并要求 `LLM001` 指向变更行。它还会去重并校准严重级别。模型负责提高召回，确定性路径决定是否接受。
- **展开：** 在线补充返回 `LLM001` 候选。Verifier 检查 detector、rule ID、证据路径、行范围、精确摘录、变更行约束和重复邻近度，然后用规则值替换严重级别、置信度、category 和 detector。被拒绝的候选会带原因保留，审计能看到过滤了什么、为什么。
- **可能追问：** Verifier 抓不到什么？证据可以合法但语义结论错误。20-PR 样本里就有这种误报：模型误读配置流或有意行为。更强的 Verifier 需要调用点上下文、PR 契约检查和语义复核；当前 Verifier 不是真值 oracle。
- **证据：** [reviewer.py](../src/code_review_agent/reviewer.py)、[verifier.py](../src/code_review_agent/verifier.py)、[tests/test_task3_workflow.py](../tests/test_task3_workflow.py)、[在线报告](../eval_results/real_pr_online_deepseek_20.zh-CN.md)。
- **常见错误：** 说“Verifier 证明发现一定正确”。它验证证据与策略，不验证语义。

### Q5.2 在线补充失败时会发生什么？

**完整题**

- **30 秒回答：** 已知的 provider 失败（超时、HTTP 错误、传输错误、无效响应）会被记录到补充结果中，带错误类型和空 findings。图会把在线状态写入 trace，确定性候选继续进入 Verifier。审查仍可离线完成。
- **展开：** `CODE_REVIEW_REVIEWER_MODE=auto`（默认）只在凭据齐全时构造补充；`offline` 永不构造；`online` 缺凭据时 fail fast。结果包含成功状态、延迟、模型、token 数、响应数、接受候选数、错误类型和 HTTP 状态。Trace 能区分“成功但零发现”和“调用失败”。存活的 `LLM001` 候选仍由 Verifier 校验。
- **可能追问：** 会加重试或熔断吗？如果要做生产级在线主路径，会：带抖动的有限重试、熔断、单请求预算和可观测性。本仓库的补充是 best-effort 可选路径，离线路径是降级路径。
- **证据：** [reviewer.py](../src/code_review_agent/reviewer.py)、[graph.py](../src/code_review_agent/graph.py)、[tests/test_task3_workflow.py](../tests/test_task3_workflow.py)、[第 5 章](05-evidence-and-verification/README.zh-CN.md)。
- **常见错误：** 说在线失败一定让审查失败，或说降级是静默的。Trace 会记录失败。

### Q5.3 `LLM001` 是什么，为什么必须指向变更行？

**快速练习。** 用 60–90 秒回答。

**答案要点：** `LLM001` 是补充观察规则。严重级别和置信度来自规则，不来自模型。候选必须使用补充 detector，并引用新侧变更行。这把噪声限制在正在审查的改动上，也让结论可检查。它仍不能保证语义正确。

**证据：** [verifier.py](../src/code_review_agent/verifier.py)、[reviewer.py](../src/code_review_agent/reviewer.py)、[第 5 章](05-evidence-and-verification/README.zh-CN.md)。

### Q5.4 如何降低在线误报？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 改进语义验证和上下文，而不只是改 prompt：检查调用点、配置流和 PR 意图；对语义重复聚类；要求具体影响；用有标签数据同时测 precision 和 recall；保留人工复核。单纯收紧 prompt 可能掩盖一些失败，同时损失有用发现。

**证据：** [在线报告](../eval_results/real_pr_online_deepseek_20.zh-CN.md)、[METRICS.zh-CN.md](../METRICS.zh-CN.md)、[第 5 章](05-evidence-and-verification/README.zh-CN.md)。

## 第 6 章 — 安全边界与权限模型

### Q6.1 这个项目最重要的安全教训是什么？

**完整题**

- **30 秒回答：** `shell=False` 和参数白名单并不能阻止代码执行。Git 可以调用仓库配置的 fsmonitor hooks、外部 diff 驱动和 filters，Git 元数据还可以把配置或对象访问重定向到仓库外。修复方式是建立 containment 边界：解析唯一 Git 可执行文件、隔离配置与环境、使用临时 index、限制输出与时间、终止进程树、拒绝危险布局，并用回归测试证明。
- **展开：** 测试证明恶意 fsmonitor 不能创建 marker，后续 `PATH` 变化不能替换 Git，工作区审查不会刷新真实 index，超时不能留下子进程。Provider 还关闭 lazy fetch，并拒绝 gitfile、元数据链接、alternates、includes、可执行 filters 和重定向配置。
- **可能追问：** 还剩下什么？linked worktree 和 submodule 不支持；在线提示注入没有被证明安全；本地 API 无认证；产物可能包含源码片段；SQLite 是单进程。这些是明确的残余风险，不是停止使用工具的理由。
- **证据：** [local_git.py](../src/code_review_agent/providers/local_git.py)、[tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py)、[INTERVIEW.zh-CN.md](09-interview/INTERVIEW.zh-CN.md)、[第 6 章](06-safety-and-permissions/README.zh-CN.md)。
- **常见错误：** “我们禁用了 shell，所以安全。”项目自己的 review 已经推翻了这个假设。

### Q6.2 如何脱敏密钥而不破坏证据？

**完整题**

- **30 秒回答：** 在 SQLite、API 返回值和产物中使用同一个上下文脱敏器。它脱敏密钥字段、Authorization 值、上下文赋值、已知 provider 前缀和配置的 GitHub/OpenAI 密钥，同时保留 schema key、路径、标识符和普通证据。测试同时检查脱敏和保留。
- **展开：** `SecretSanitizer` 遍历 mapping、list 和字符串。密钥字段名会被替换；文本模式捕获常见 token 形态和赋值；配置的密钥按精确匹配移除。`token_use`、指标名等 schema key 会保留。它不是基于熵的检测，因此未识别的密钥仍可能泄漏；产物按设计也可能包含源码片段。
- **可能追问：** 生产还要加什么？更强的 DLP 策略、证据白名单存储、加密、保留期限和漏检测试。最重要的是不要把真实密钥放进被审查仓库。
- **证据：** [store.py](../src/code_review_agent/store.py)、[tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py)、[第 6 章](06-safety-and-permissions/README.zh-CN.md)。
- **常见错误：** 把所有长字符串或所有证据摘录都脱敏，破坏审计能力；或声称基于模式的脱敏是完整的。

### Q6.3 为什么产品不自动发评论或应用修复？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 输出是决策支持，不是自主行动者。证据质量还不足以支撑生产信任，误报和语义错误仍然存在。仅复制的草稿把仓库和社交副作用留在人工控制下。GitHub 只做 GET，UI 没有 apply、post、merge 或 publish 动作。

**证据：** [README.zh-CN.md](../README.zh-CN.md)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 6 章](06-safety-and-permissions/README.zh-CN.md)。

### Q6.4 在这个项目里，提示注入和代码执行有什么区别？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 提示注入通过不可信文本攻击模型指令；代码执行通过恶意仓库攻击 Git hooks、配置、filters 和进程行为。项目对 Git 执行路径有经过测试的 containment 边界；对提示注入，它把源文本当数据并校验模型输出，但现有测试只覆盖离线路径，在线安全没有被证明。两者是不同威胁模型。

**证据：** [reviewer.py](../src/code_review_agent/reviewer.py)、[local_git.py](../src/code_review_agent/providers/local_git.py)、[evaluation.py](../src/code_review_agent/evaluation.py)、[第 6 章](06-safety-and-permissions/README.zh-CN.md)。

## 第 7 章 — 评测与指标诚实性

### Q7.1 你的指标实际说明了什么？

**完整题**

- **30 秒回答：** 21 个合成用例全部通过；1.00 的 literal 分数是固定夹具集上的回归结果，不是真实 PR 质量。20-PR 在线便利样本报告严格有效精确率 13/31、语义评论召回率 7/33、人工评论召回率 0/14、449,791 tokens；人民币成本仍为 TODO。这些都不是生产 KPI。
- **展开：** 严格有效精确率惩罚语义重复。33 条行评论弱标签包含 14 条人工评论；评论召回不是完整缺陷召回。评论没有穷尽标注所有缺陷，所以完整缺陷召回率无法定义。样本小、单日期、单评估者。
- **可能追问：** 下一步测什么？获得同意、脱敏、版本化的语料；每个 PR 至少两名独立标注者；评估者一致性；维护者采纳；经核实的价格行；在冻结样本上重放。按语言和严重级别报告 precision/recall。
- **证据：** [METRICS.zh-CN.md](../METRICS.zh-CN.md)、[在线报告](../eval_results/real_pr_online_deepseek_20.zh-CN.md)、[离线基线](../eval_results/offline_baseline.json)、[证据登记表](../docs/reference/evidence-register.zh-CN.md)。
- **常见错误：** 把 1.00 当生产精确率，把 13/31 当 KPI，或把 7/33 当完整缺陷召回率。

### Q7.2 为什么普通审查的质量指标返回 null？

**完整题**

- **30 秒回答：** 普通审查没有独立标签，precision、recall、F1、严重级别准确率、定位和 test-gap 质量都无定义。返回 `null` 比编造分母更诚实。候选数、Verifier 拒绝率、延迟和 token 使用等运行与可操作性字段仍然保留。
- **展开：** 服务从候选和接受发现计算运行指标，然后显式把质量字段设为 `null`。带标签评测是单独动作：`POST /evaluations` 运行固定合成套件。把接受发现同时当作预测和真值会制造无意义的满分；设计避免了这一点。
- **可能追问：** 普通审查怎么获得标签？独立人工裁决、维护者接受/拒绝决定和版本化 rubric。接受本身不是真值，模型自己的输出永远不是真值。
- **证据：** [service.py](../src/code_review_agent/service.py)、[metrics.py](../src/code_review_agent/metrics.py)、[tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py)、[第 7 章](07-evaluation-and-metrics/README.zh-CN.md)。
- **常见错误：** 报告自指的 1.00，或把“模型接受了”当真值。

### Q7.3 为什么 13/31 叫严格有效精确率？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 分子是有用且独立的发现，并惩罚语义重复，因此 31 条接受发现中严格有效的是 13 条。这个选择反映产品有用性，而不只是模型正确性。

**证据：** [METRICS.zh-CN.md](../METRICS.zh-CN.md)、[在线报告](../eval_results/real_pr_online_deepseek_20.zh-CN.md)、[第 7 章](07-evaluation-and-metrics/README.zh-CN.md)。

### Q7.4 有 token 数为什么人民币成本还是 TODO？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 样本共记录了 449,791 tokens。但 API 返回的模型标识没有经过核实、版本化的价格行，给人民币估算就是编造。Token 遥测已保存，价格行核实后可直接重算。

**证据：** [METRICS.zh-CN.md](../METRICS.zh-CN.md)、[在线报告](../eval_results/real_pr_online_deepseek_20.zh-CN.md)、[第 7 章](07-evaluation-and-metrics/README.zh-CN.md)。

## 第 8 章 — 部署、运维与产品化

### Q8.1 如何把这个本地工作台扩展成服务？

**完整题**

- **30 秒回答：** 保留审查工作流，但把执行放到队列和 worker 后面，把不可变快照与产物放到共享存储，使用支持并发的数据库。增加认证与租户隔离、限流、幂等、取消、可观测性和成本控制。当前本地工作台是单进程、无认证的，不是生产服务。
- **展开：** 服务版本需要明确的 job 状态、重试策略、死信处理和稳定结果契约。SSE 可以继续作为进度通道，但 worker 和结果存储必须比客户端连接活得更久。产物需要保留策略和访问控制。在线调用需要超时、预算和熔断。确定性 Verifier 与 trace 应原样保留。
- **可能追问：** 最先坏的是什么？长在线调用、SQLite 写竞争、单进程、缺少认证、大仓库和 provider 限流。生产化第一件事通常是身份、队列和可观测性，而不是更好的 prompt。
- **证据：** [api.py](../src/code_review_agent/api.py)、[service.py](../src/code_review_agent/service.py)、[store.py](../src/code_review_agent/store.py)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[第 8 章](08-deployment-and-operations/README.zh-CN.md)。
- **常见错误：** 说“多开几个 Uvicorn worker”就行，却保留每进程一个 SQLite 连接且没有共享状态方案。

### Q8.2 为什么用 SSE，为什么恰好一个终结事件很重要？

**完整题**

- **30 秒回答：** SSE 适合单向流：服务器通过普通 HTTP 推送进度，最后发送最终结果。一个终结 `result` 让客户端停止、收尾，并区分完成和连接断开。失败的审查也返回 `status: failed` 的终结结果。
- **展开：** 服务把 progress 事件和一个 result 放入队列；端点序列化为 SSE 帧，并在 result 后返回。前端解析器在终结帧停止。Progress 事件暴露工作流阶段与 trace。运行期间没有客户端到服务器的交互，v0.1 也没有取消协议。
- **可能追问：** SSE 和 WebSocket 怎么选？SSE 更简单、单向，在 HTTP 代理下通常更省事。WebSocket 适合客户端需要在运行中发送指令的场景。这个产品不需要。
- **证据：** [api.py](../src/code_review_agent/api.py)、[service.py](../src/code_review_agent/service.py)、[frontend/src/api-client.ts](../frontend/src/api-client.ts)、[第 8 章](08-deployment-and-operations/README.zh-CN.md)。
- **常见错误：** 多个 result 事件、把 HTTP 连接关闭当成功，或声称支持取消。

### Q8.3 生产缺口有哪些？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 无认证与租户隔离；本地单进程 SQLite；无队列与 worker 生命周期；无限流；产物无保留/加密策略；可观测性有限；无取消；无经核实成本表；启停脚本是 Windows-first；在线路径是 best-effort，不是自主循环。这张清单是路线图，不是把本地工具伪装成生产系统的理由。

**证据：** [ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[README.zh-CN.md](../README.zh-CN.md)、[第 8 章](08-deployment-and-operations/README.zh-CN.md)。

### Q8.4 为什么启停脚本是 PowerShell、Windows-first？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 仓库里的生命周期脚本是 PowerShell，用于本地工作台的 PID、端口、健康检查和实例身份管理。核心 provider 同时有 Windows Job Object 和 POSIX 进程组处理，CLI 也可跨平台，但脚本本身不是跨平台的。跨平台启动器是后续工作；应记录限制，而不是隐藏。

**证据：** [scripts/Start-CodeReviewAgent.ps1](../scripts/Start-CodeReviewAgent.ps1)、[scripts/Stop-CodeReviewAgent.ps1](../scripts/Stop-CodeReviewAgent.ps1)、[第 8 章](08-deployment-and-operations/README.zh-CN.md)。

## 第 9 章 — 面试表达与作品集

### Q9.1 用 60 秒介绍这个项目。

**完整题**

- **30 秒回答：** 这是一个有证据支撑、仅生成草稿的代码审查工作台，面向有界本地 Git 改动和 GitHub PR。它使用固定串行 LangGraph 工作流、确定性分析器、可选单次在线补充，以及保持最终权威的 Verifier。它不执行被审查代码，也不发评论。我可以展示 trace、产物、安全回归，以及 21 个合成用例和 20-PR 在线样本的区别。
- **展开：** 按“问题 → 约束 → 决策 → 取舍 → 结果”讲。问题是噪声大且不安全的代码审查；约束是不可信仓库、有界成本和人工控制；决策是工作流优先加证据验证；取舍是语义覆盖较低、Git 布局支持保守。结果是一个可运行、边界诚实的工作台，而不是生产 KPI 声明。
- **可能追问：** 你的贡献是什么？用你能辩护的具体模块、测试或决策回答，不要声称自己无法解释的工作。
- **证据：** [README.zh-CN.md](../README.zh-CN.md)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[METRICS.zh-CN.md](../METRICS.zh-CN.md)、[CASE_STUDY.zh-CN.md](09-interview/CASE_STUDY.zh-CN.md)。
- **常见错误：** 一开口就列技术栈，一分钟都在报框架名；或声称生产影响。

### Q9.2 讲一个最难的 bug 或取舍。

**完整题**

- **30 秒回答：** 安全 review 发现，`shell=False` 和参数白名单并不能阻止通过仓库控制的 Git 配置执行代码。Git 可以调用 fsmonitor hooks 或外部 diff 驱动，元数据还能重定向访问。我会讲我们加的 containment 边界、证明它的回归测试，以及刻意停止支持的布局。
- **展开：** 描述失败模式、如何发现、修复和测试：恶意 fsmonitor 不能创建 marker，后续 PATH 变化不能替换 Git，工作区审查不刷新真实 index，超时不能留下子进程。然后说明残余风险：linked worktree/submodule 仍不支持，在线提示注入没有被证明安全。
- **可能追问：** 你学到了什么？安全声明需要对抗性测试，而不是假设。安全边界往往意味着拒绝兼容性，而不只是加一个检查。同样的教训也适用于评测：不要让指标给自己打分。
- **证据：** [INTERVIEW.zh-CN.md](09-interview/INTERVIEW.zh-CN.md)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)、[tests/test_final_fix_wave.py](../tests/test_final_fix_wave.py)、[第 9 章](09-interview/README.zh-CN.md)。
- **常见错误：** 讲一个泛泛的“很难”故事，没有失败模式、修复或测试。

### Q9.3 怎么回答“为什么不用自主 Agent”？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 对有界代码审查，确定性阶段、可审计、成本控制和人工控制比开放式自主更重要。在线补充提高召回，但不取得最终权威。第 2 章 lab 探索了工具循环及其失败模式，但它没有上线。如果加自主性，我会从只读工具、预算、审批和 Verifier 开始，而不是写操作。

**证据：** [第 2 章](02-agent-loop/README.zh-CN.md)、[第 9 章](09-interview/README.zh-CN.md)、[ARCHITECTURE.zh-CN.md](../ARCHITECTURE.zh-CN.md)。

### Q9.4 如何保证简历和面试中的说法诚实？

**快速练习。** 用 60–90 秒回答。

**答案要点：** 维护 claims ledger：每个数字都有文件、日期和范围。说“21 个合成用例”，而不是“1.00 精确率”；说“20-PR 在线便利样本”及准确比例；说“人民币成本仍为 TODO”；说“不是生产 KPI”。测试数量看证据登记表。声明变化时，同时更新代码、两种语言和登记表。

**证据：** [证据登记表](../docs/reference/evidence-register.zh-CN.md)、[RESUME.zh-CN.md](09-interview/RESUME.zh-CN.md)、[第 9 章](09-interview/README.zh-CN.md)。

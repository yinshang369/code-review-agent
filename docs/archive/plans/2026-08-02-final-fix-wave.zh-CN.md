# 最终修复波实施方案

简体中文 | [English](2026-08-02-final-fix-wave.md)

> 面向 Agent worker：本方案要求逐任务执行；建议使用 subagent-driven-development 或 executing-plans。步骤使用复选框（- [ ]）跟踪。

**目标：** 通过可观察的回归测试、真实指标、受限源采集和同步证据，解决最终 review 中全部 Critical、Important 和 Minor Finding。

**架构：** 保持源采集、脱敏、评测和请求校验为独立边界。LocalGitProvider 负责加固的 Git process runner 和 preflight-first 逐路径采集；ReviewStore 负责配置化 exact-secret sanitizer；请求模型和 UI utility 编码 source-specific contract；评测标签独立于生产 analyzer 规则。

**技术栈：** Python 3.12、subprocess/Git、Pydantic 2/FastAPI、SQLite、pytest、Vue 3/TypeScript/Vitest/Vite。

## 全局约束

- Local Git 使用可信可执行文件、固定命令白名单、可信空 hooks 目录、隔离 Git 配置、关闭 optional lock/prompt、DEVNULL stdin、timeout、进程终止和输出上限。
- 采集最多 80 个文件、6000 行 Diff、每个相关 blob/file 1,000,000 字节和有界 Git 输出；删除文件按 base-side 检查。
- schema key、路径、标识符、证据和指标名称保持原样；只脱敏上下文赋值、Authorization 值、已知 Provider 前缀和精确配置的 GitHub/OpenAI secret。
- 没有独立真值的普通审查质量指标返回 null；只填充运行计数、延迟、token 和成本等 operational 值。
- Local request 只能二选一：uncommitted=true 且无 refs，或 uncommitted=false 且同时有 base/head refs。
- GitHub v0.1 在 API、service、CLI、provider、UI 和文档层只接受 changeset。

---

### 任务 1：加固 Git 进程边界

**文件：**
- 修改：src/code_review_agent/providers/local_git.py
- 测试：tests/test_final_fix_wave.py

**接口：**
- 输入：Settings.allowed_roots 和白名单子命令/参数。
- 输出：_run(repo, command, *arguments, text=False, allow_failure=False, max_output_bytes=...)，带确定性的安全环境和受限执行。

- [ ] 步骤 1：编写失败的集成测试

~~~python
def test_repo_fsmonitor_config_is_not_executed_and_status_does_not_touch_index(...):
    # 配置真实仓库级 core.fsmonitor marker script，记录快照，
    # 断言 marker 不存在且 index st_mtime_ns 未变化。

def test_git_runner_uses_resolved_executable_safe_config_env_devnull_timeout_and_cap(...):
    # 捕获 subprocess 边界参数，断言固定 -c 选项、
    # 隔离环境、DEVNULL stdin、timeout 和输出上限。
~~~

- [ ] 步骤 2：运行测试，确认它们会因仓库配置被执行或进程选项缺失而失败

运行：E:\\秋招\\mot-insight-agent\\.venv\\Scripts\\python.exe -m pytest tests/test_final_fix_wave.py -k "fsmonitor or git_runner" -vv

- [ ] 步骤 3：解析 Git 并加入纵深防御的进程隔离

~~~python
argv = [git_executable, "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={hooks_dir}", "-c", "diff.external=", command, *arguments]
env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
           GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
~~~

- [ ] 步骤 4：运行聚焦测试和已有 Local Provider 套件

运行：E:\\秋招\\mot-insight-agent\\.venv\\Scripts\\python.exe -m pytest tests/test_final_fix_wave.py tests/test_local_git_provider.py -vv

### 任务 2：保留 schema 的 secret 脱敏

**文件：**
- 修改：src/code_review_agent/store.py
- 修改：src/code_review_agent/service.py
- 测试：tests/test_final_fix_wave.py

**接口：**
- 产出：SecretSanitizer(configured_secrets=())；ReviewStore(..., sanitizer=...)；兼容辅助函数 sanitize_value(value, configured_secrets=...)。

- [ ] 步骤 1：为 key/path/identifier 和 exact configured secret 编写失败测试
- [ ] 步骤 2：针对通用 token/key 改写运行 RED
- [ ] 步骤 3：用上下文和 exact-value 脱敏替换通用 entropy/key 删除，并将一个 sanitizer 注入 service/store/artifact writer
- [ ] 步骤 4：运行聚焦 sanitizer、service 和 store 测试

### 任务 3：让普通指标真实且评测严格

**文件：**
- 修改：src/code_review_agent/service.py
- 修改：src/code_review_agent/evaluation.py
- 修改：frontend/src/api-client.ts
- 修改：frontend/src/App.vue
- 修改：frontend/src/review-utils.ts
- 测试：tests/test_final_fix_wave.py
- 测试：frontend/src/review-utils.test.ts

**接口：**
- 产出：质量字段为 null 且保留 operational 计数的普通审查指标；包含 severity 和行容差的字面标签评测报告；reviewApi.runEvaluation()；独立 UI evaluation state。

- [ ] 步骤 1：为 null review quality、字面 expected severity、FP/duplicate/severity 错误和 UI request 分离编写 RED 测试
- [ ] 步骤 2：运行聚焦 Python/Vitest 测试并观察 false 1.0/subset 行为
- [ ] 步骤 3：实现无虚假真值的 operational review metrics；硬编码 evaluation severity；按 ±2 行和 severity 比较精确 multiset；让 task_success 依赖 case/precision 阈值
- [ ] 步骤 4：增加显式 Run evaluation 按钮，Evaluation 页面只渲染 /evaluations 输出
- [ ] 步骤 5：重跑聚焦 Python 和前端测试

### 任务 4：强制 source-specific 输入契约

**文件：**
- 修改：src/code_review_agent/api.py
- 修改：src/code_review_agent/service.py
- 修改：src/code_review_agent/__main__.py
- 修改：src/code_review_agent/providers/github.py
- 修改：frontend/src/api-client.ts
- 修改：frontend/src/App.vue
- 修改：frontend/src/review-utils.ts
- 测试：tests/test_final_fix_wave.py
- 测试：frontend/src/review-utils.test.ts

**接口：**
- 产出：Pydantic model-level 422 校验；CLI parser error；buildReviewRequest(...) utility，工作区输入省略 refs，GitHub 输入省略 local fields。

- [ ] 步骤 1：为混合 refs 和 GitHub 非 changeset 编写 API/service/CLI/UI utility RED 测试
- [ ] 步骤 2：确认失败暴露出静默歧义和不受支持的 UI/CLI 模式
- [ ] 步骤 3：增加 model validator 和 service/provider defense-in-depth；收窄 GitHub CLI/UI 模式；uncommitted 时禁用并省略 refs
- [ ] 步骤 4：重跑后端和前端聚焦测试

### 任务 5：按路径采集有界 Diff

**文件：**
- 修改：src/code_review_agent/providers/local_git.py
- 修改：src/code_review_agent/service.py
- 测试：tests/test_final_fix_wave.py

**接口：**
- 产出：最多 81 条的 path/status preflight；target/base cat-file -s 检查；每个准入路径一次白名单 git diff ... -- <path>；提前停止于文件、行和字节预算；maintenance metadata/read 也在容量到达时停止。

- [ ] 步骤 1：为 oversized deletion、overlong diff 和 81+ 历史文件编写真实仓库 RED 测试，并用 spy 证明跳过路径从未展示/读取
- [ ] 步骤 2：确认当前实现会捕获完整 Diff 并在超出容量后继续读取
- [ ] 步骤 3：将整仓库 Diff 解析替换为有界 name/status preflight 和逐路径读取；强制 base-side deletion size 及累计字节/行预算
- [ ] 步骤 4：重跑 Local Provider 和 workflow 套件

### 任务 6：刷新测量证据和交接

**文件：**
- 修改：eval_results/offline_baseline.json
- 修改：README.md
- 修改：METRICS.md
- 修改：INTERVIEW.md
- 修改：RESUME.md
- 修改：DEMO_SCRIPT.md
- 创建：.superpowers/sdd/implementation/final-fix-report.md

- [ ] 步骤 1：运行新鲜离线评测，只复制真实输出指标
- [ ] 步骤 2：同步所有数字/文档契约，并移除 GitHub maintenance/combined 声明
- [ ] 步骤 3：运行完整验证

~~~powershell
& 'E:\\秋招\\mot-insight-agent\\.venv\\Scripts\\python.exe' -m pytest -q
npm test
npm run build
npm audit --audit-level=high
& 'E:\\秋招\\mot-insight-agent\\.venv\\Scripts\\python.exe' -m compileall -q src tests
powershell -ExecutionPolicy Bypass -File scripts/Start-CodeReviewAgent.ps1
powershell -ExecutionPolicy Bypass -File scripts/Stop-CodeReviewAgent.ps1
git diff --check
~~~

- [ ] 步骤 4：写入被忽略的证据报告，审查完整 Diff，并提交最终修复波

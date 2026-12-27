# Task 4 交付报告

简体中文 | [English](task-4-report.md)

- 构建 Vue 3 / TypeScript / Vite 单页审查工作台，支持本地 Git 与 GitHub PR 源、审查模式和本地 ref 控件、实时 SSE 进度、最终结果加载、响应式无障碍控件和已清理的错误显示。
- 增加统一的 API 类型和客户端，包括缓冲 SSE frame 处理，以及完成后的 detail、comments 和 trace 查询。
- 增加 Summary、Evidence/Diff preview、可过滤 Findings、Rejected items、Maintenance debt、只复制 Markdown 草稿、Trace 和 Evaluation metrics 视图。不提供 publish 或 source-apply 控件。
- 通过 TDD 增加 finding summary、组合过滤器和拆分 SSE/error frame 的纯工具覆盖。先让测试因工具模块缺失而失败，再以最小实现使其通过。
- 在现有序列化响应上窄范围增加 finding evidence/remediation，以及 reviewed-file、diff-line 和 risk-file dashboard 字段；后端回归测试覆盖该契约。

## 验证

- `npm test`：3 passed。
- `npm run build`：`vue-tsc -b && vite build` 成功。
- `E:\\秋招\\mot-insight-agent\\.venv\\Scripts\\python.exe -m pytest -q`：82 passed。LangGraph 发出 28 条上游弃用警告。
- `compileall -q src` 和 `git diff --check` 成功。

## 备注

- 工作台使用服务端有上限、经过清理的逐文件 `diff_preview`，不会请求无限制的原始仓库内容。

## 第 1 轮修复

- 增加 correctness、security、maintainability、testing 的默认全选 focus 控件。选中集合会经过 Vue request、FastAPI payload、domain scope、graph 和 analyzer；LLM supplemental findings 仍归入 correctness。
- 增加有上限且经过清理的逐文件 `diff_preview`，因此没有 Finding 的改动文件也可以检查。Dashboard 现在暴露实际 risk-file 路径，Finding 显示所有 evidence，复制回退会检查 `execCommand`，tabs 实现 tablist/panel 键盘语义。
- 将 stream 对不断增长响应的重复解析替换为增量缓冲 SSE parser。
- 验证：前端工具测试 5 passed；生产 `vue-tsc`/Vite build 通过；后端套件 83 passed（29 条上游 LangGraph 弃用警告）。

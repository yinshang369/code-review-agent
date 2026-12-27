# Task 5 交付报告

简体中文 | [English](task-5-report.md)

状态：第 3 轮后续修复已在提交 `bb660f3`（`fix: restart managed review processes safely`）中提交。

第 1 轮后续：CLI/API 共用配置的 runtime root；Vite 遵循非默认 backend target；PowerShell 启停通过真实 custom-port（8765/5178）生命周期和严格 PID identity 测试。

第 2 轮后续：启动拒绝已占用 TCP 端口，并通过后端和 Vite proxy health endpoint 验证新的 instance ID 后才记录 PID。

第 3 轮后续：在端口预检前停止已有且通过 identity 校验的 PID 文件，从而支持安全的 start-to-start restart，同时仍拒绝外部 listener。

新鲜的合成离线评测：21/21 cases 通过；literal precision 0.5625、recall 1.0、F1 0.72；平均/P95 延迟 90.1761/857.6581 ms；token 使用和人民币估算为 null/TODO。

验证：84 个 Python 测试通过；compileall 通过；5 个前端测试通过；前端 production build 通过；baseline JSON 和两份 PowerShell 脚本解析成功；`npm audit` 发现 0 个漏洞；`git diff --check` 通过。

注意：pytest 发出 29 条已安装依赖的 `LangGraphDeprecatedSinceV10` 警告（`config_type` -> `context_schema`）。没有抑制 warning；未来依赖迁移已记录。

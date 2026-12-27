# Lab 05 — Verifier 探针

[English](05-verifier.md) | 简体中文

**目标：** 看清确定性 `FindingVerifier` 到底接受和拒绝什么。这是第 5 章的具体参照。

## 运行

在仓库根目录：

```bash
python course/labs/05_verifier_probe/probe.py
```

探针是离线的。它构造一个小型 `src/app.py` patch 和六个候选用例，逐个交给 `FindingVerifier`，打印 `PASS` 或 `FAIL`。只有所有用例的计数和原因都符合预期时，退出码才是 0。

## 预期观察

```text
== Lab 05: FindingVerifier probe ==
[PASS] legal: accepted=1, rejected=0
[PASS] wrong_quote: accepted=0, rejected=1
  rejected reason: evidence quote does not match source
[PASS] wrong_line_number: accepted=0, rejected=1
  rejected reason: evidence line does not exist
[PASS] wrong_detector: accepted=0, rejected=1
  rejected reason: unsupported supplement detector
[PASS] unchanged_line: accepted=0, rejected=1
  rejected reason: supplement evidence is not on a changed line
[PASS] duplicate_candidate: accepted=1, rejected=1
  rejected reason: duplicate finding
```

## 每个用例说明什么

- **legal：** `LLM001` 候选使用补充 detector、真实变更行和精确摘录，被接受并按规则校准。
- **wrong_quote：** 摘录与快照不同，被拒绝。
- **wrong_line_number：** 行号不存在，被拒绝。
- **wrong_detector：** 使用 `LLM001` 但 detector 是确定性的，被拒绝；补充不能冒充确定性规则。
- **unchanged_line：** 行存在但不在变更行上，被拒绝。
- **duplicate_candidate：** 第一条被接受；第二条 rule、path 相同且行号相差不超过 2，作为重复拒绝。

## 阅读代码

打开 `probe.py`，再读 `src/code_review_agent/verifier.py`。在 `FindingVerifier._rejection_reason` 中按顺序跟踪检查：补充 detector、rule ID、必需字段、每条证据、`LLM001` 的变更行规则、重复邻近度。然后看接受发现如何用规则的严重级别、置信度、category 和 detector 重建。

Verifier 检查证据与策略，不证明关于行为的结论在语义上正确。候选可以引用真实变更行，却仍然误读代码。

## 扩展练习

1. 增加一个缺少必需字段的用例，例如空 recommendation。
2. 增加一个合法确定性 rule ID 但 detector 错误的用例，说明哪项检查应该拒绝它。
3. 检查 [Lab 01](01-baseline.zh-CN.md) 生成的 `verifier.json`，对比 accepted 与 rejected 条目。
4. 阅读 `tests/test_task3_workflow.py` 中的在线补充测试，识别“成功但零发现”如何与 provider 失败区分。
5. 可选：把 `CODE_REVIEW_REVIEWER_MODE` 设为 `online`（或 `auto`）并配置 reviewer 凭据，检查一次在线调用的 trace 元数据。必修路径保持离线。

## 需要回答的问题

1. 为什么合法候选被接受？Verifier 校准了哪些字段？
2. 错误引用和错误行号有什么区别？
3. 为什么补充不能使用确定性规则？
4. 为什么两行内的重复会被拒绝？
5. Verifier 抓不到什么？从在线报告中举一个例子。
6. 这个 lab 能证明提示注入安全吗？为什么？

## Windows 与 POSIX

在仓库根目录运行时，两个平台命令相同。探针不使用网络或真实 API key。使用 `python`，不要用 `python3`。

## 如果失败

- 从仓库根目录运行；探针会把 `src/` 加入 `sys.path`。
- 用 `python -m pip install -e .[dev]` 安装项目。
- 如果某个用例打印 `FAIL`，先读实际 accepted/rejected 计数和原因，不要在没有检查 `verifier.py` 的情况下改预期。
- 新增用例必须使用 fixture 中真实的变更行。

## 下一步

阅读 [第 5 章](../05-evidence-and-verification/README.zh-CN.md) 和 [第 6 章](../06-safety-and-permissions/README.zh-CN.md)。[Lab 02](02-agent-loop.zh-CN.md) 展示 Verifier 如何接收教学循环提交的候选。

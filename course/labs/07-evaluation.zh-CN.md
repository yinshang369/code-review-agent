# Lab 07 — 评测分析

[English](07-evaluation.md) | 简体中文

**目标：** 把带标签评测运行到 lab 目录，检查指标，并练习解释证据支持什么、不支持什么。这是第 7 章的具体参照。

## 运行

在仓库根目录：

```bash
python -m code_review_agent evaluation --output runtime/lab/evaluation.json
```

它把新报告写到 `runtime/lab/evaluation.json`，不覆盖 `eval_results/offline_baseline.json`。评测是合成且非执行的，不调用在线模型，不需要 API key。

快速摘要：

```bash
python -c "import json; r=json.load(open('runtime/lab/evaluation.json', encoding='utf-8')); print(r['case_count'], r['task_success']); print({k: r['metrics'][k] for k in ('case_pass_rate','boundary_success_rate','literal_precision','literal_recall','literal_f1','duplicate_rate','verifier_rejection_rate')})"
```

核心预期值：21 个用例、`task_success: True`、case pass rate 1.0、boundary success rate 1.0、literal precision/recall/F1 1.0、duplicate rate 0.0。延迟随机机器变化。不要手改已提交基线；如需更新，用 CLI 重新生成。

## 阅读证据

打开：

- [`METRICS.zh-CN.md`](../../METRICS.zh-CN.md) —— 定义、合成基线、真实 PR 试点、在线样本、口径。
- [`eval_results/offline_baseline.json`](../../eval_results/offline_baseline.json) —— 已提交基线报告。
- [`eval_results/real_pr_online_deepseek_20.zh-CN.md`](../../eval_results/real_pr_online_deepseek_20.zh-CN.md) —— 在线样本分析。
- [`docs/reference/evidence-register.zh-CN.md`](../../docs/reference/evidence-register.zh-CN.md) —— 当前验证证据；不要写死测试数量。

保持两类证据分开：

1. **21 个合成用例：** 全部通过；固定集合上 literal 分数 1.00；回归与边界信号。
2. **在线 20-PR 便利样本：** 严格有效精确率 13/31、语义评论召回率 7/33、人工评论召回率 0/14、449,791 tokens、人民币成本 TODO；方向性证据，不是生产 KPI。

## 练习表

先写简短回答，再对照报告。

1. **分母。** 严格有效精确率的分子和分母是什么？为什么是 13/31，而不是原始正确计数？
2. **召回。** 7/33 测什么？为什么 0/14 人工评论召回率不能证明没有发现人工关心的问题？为什么完整缺陷召回率无法定义？
3. **基线。** 21/21 证明了什么、不证明什么？为什么 1.00 是回归结果？
4. **Null 指标。** 为什么普通审查的 precision、recall、F1、severity、localization 和 test-gap 质量返回 `null`？
5. **成本。** 样本记录了 449,791 tokens，为什么人民币成本仍是 TODO？报告数字前还需要什么？
6. **敏感性。** 如果 13 条严格有效发现中有一条变成误报，严格有效精确率会变成多少？如果多一条误报呢？

可以用以下命令检查比例：

```bash
python -c "print(round(13/31, 4), round(7/33, 4), round(0/14, 4)); print(round(12/31, 4), round(13/32, 4))"
```

## 建立 claims ladder

建一张五列表：

| 声明 | 证据 | 范围 | 不能证明什么 | 下一步测量 |
|---|---|---|---|---|
| 21 个合成用例通过 | 离线基线 | 固定合成套件 | 真实 PR 质量 | 代表性语料 |
| 严格有效精确率 13/31 | 在线报告 | 20-PR 便利样本，单一评估者 | 生产 KPI | 独立标签与采纳率 |
| 语义评论召回率 7/33 | 在线报告 | 弱行评论标签 | 完整缺陷召回率 | 穷尽标签 |
| 449,791 tokens | 在线报告 | 该样本与模型响应 | 人民币成本 | 经核实价格行 |
| 提示注入测试通过 | 评测边界 | 仅离线路径 | 在线模型安全 | 在线对抗评测 |

再加入至少两行，例如安全回归覆盖或延迟。

## 误差分析

在在线报告中选一条语义误报。它是否被证据检查拒绝？如果没有，为什么证据合法的输出仍然误导？什么额外上下文（调用点、配置流、PR 意图）会有帮助？你会改 Verifier 还是评测？会引入什么漏报风险？

## 需要回答的问题

1. 为什么普通审查不用 precision/recall 打分？
2. 为什么 21/21 不是生产声明？
3. 什么是弱标签？它如何限制 recall？
4. 为什么严格有效精确率惩罚重复？
5. 有 token 遥测，为什么人民币成本还是 TODO？
6. 有代表性的评测语料需要什么？

## Windows 与 POSIX

在仓库根目录运行时，两个平台命令相同。评测使用本地临时 Git fixture。使用 `python`，不要用 `python3`。延迟会变化，不要把不同机器的延迟当 SLA 比较。

## 下一步

阅读 [第 7 章](../07-evaluation-and-metrics/README.zh-CN.md)，再读 [第 9 章](../09-interview/README.zh-CN.md)，把 claims ladder 变成面试回答。

# 第 7 章 — 评测与指标诚实性

[English](README.md) | 简体中文

**时间：** 4–5 小时 · **所有路线必修** · **产出：** 指标分析、误差分析和 claims ladder。

## 学习目标

学完本章，你应该能够：

- 区分合成回归套件和在线便利样本；
- 计算并解释 precision、recall、F1、重复率、定位和运行指标；
- 解释普通审查为什么对质量指标返回 `null`；
- 解释为什么 13/31、7/33、0/14 和 449,791 tokens 不是生产 KPI；
- 写出区分“证据支持什么”和“不支持什么”的 claims ladder。

## 为什么重要

评测是很多漂亮 demo 变得含糊的地方。测试套件 21/21 全过，也可能对真实 PR 毫无说明力。面试官会追问分母、标签、样本，以及“有用”和“正确”之间的差距。

两类证据刻意分开：

1. **离线基线：** 21 个合成规则与边界用例，全部通过；在该固定集合上 literal precision、recall、F1 为 1.00。它是回归信号，不是真实 PR 质量。
2. **在线 20-PR 便利样本：** 严格有效精确率 13/31、语义评论召回率 7/33、人工评论召回率 0/14、449,791 tokens，人民币成本仍为 TODO。它是单日期、单评估者样本的方向性证据，不是生产 KPI。

## 核心概念

- **真值与弱标签：** 真值独立且权威；PR 评论是不完整的弱标签，没有列出所有缺陷。
- **Precision 与 recall：** precision 是真阳性除以预测数；recall 是真阳性除以应有发现数。
- **严格有效精确率：** 在线主指标的分子是有用且独立的发现，并惩罚语义重复，得到 13/31。
- **语义评论召回率：** 语义匹配后覆盖 7/33 条已有行评论；人工评论召回率 0/14。两者都不是完整缺陷召回率。
- **完整缺陷召回率无法定义：** 评论不是穷尽标签，真实分母未知。
- **质量指标为 null：** 普通审查没有独立标签，所以 precision、recall、F1、严重级别准确率、定位和 test-gap 质量为 `null`。
- **成本：** Token 使用量已知（样本共 449,791），但人民币成本仍为 TODO，因为 API 返回的模型标识没有经核实、版本化的价格行。

## 代码导览

读 [`src/code_review_agent/evaluation.py`](../../src/code_review_agent/evaluation.py)。21 个用例覆盖规则、维护、测试缺口、重复校验、离线路径提示注入、路径穿越、GitHub 失败和 SSE 顺序。Finding 用例要求 rule、path、severity 精确一一匹配，行号在两行容差内。边界用例检查状态码、失败结果和事件顺序。

读 [`src/code_review_agent/metrics.py`](../../src/code_review_agent/metrics.py)。它计算 literal precision/recall/F1、高严重级别召回、行定位、严重级别准确率与 macro F1、重复率、Verifier 拒绝率、可操作性率、test-gap 召回、延迟、token 和可选成本；分母无定义时返回 `None`。

读 [`src/code_review_agent/service.py`](../../src/code_review_agent/service.py)，看普通审查如何计算运行指标并显式把质量字段设为 null。带标签评测是单独动作：`POST /evaluations` 或 CLI。

然后读 [`METRICS.zh-CN.md`](../../METRICS.zh-CN.md)、[`eval_results/offline_baseline.json`](../../eval_results/offline_baseline.json) 和 [`eval_results/real_pr_online_deepseek_20.zh-CN.md`](../../eval_results/real_pr_online_deepseek_20.zh-CN.md)。[证据登记表](../../docs/reference/evidence-register.zh-CN.md) 是当前验证证据的单一真源；不要在本章写死测试数量。

## 可运行实验

运行 [Lab 07](../../course/labs/07-evaluation.zh-CN.md)：

```bash
python -m code_review_agent evaluation --output runtime/lab/evaluation.json
```

检查输出，不要覆盖已提交基线。快速检查：

```bash
python -c "import json; r=json.load(open('runtime/lab/evaluation.json', encoding='utf-8')); print(r['case_count'], r['task_success'], r['metrics']['literal_precision'])"
```

然后书面回答：

1. 为什么 21/21 和 1.00 是回归结果，而不是生产声明？
2. 为什么在线样本用 13/31 作为严格有效精确率，而不是原始正确计数？
3. 7/33 测的是什么，不测什么？
4. 为什么 0/14 人工评论召回率不能证明模型没有发现人工关心的问题？
5. 要报告人民币成本，必须先满足什么？

完整练习表见 [Lab 07](../../course/labs/07-evaluation.zh-CN.md)。

## 常见坑

- **把 1.00 当生产精确率。** 它是固定合成套件的结果。
- **把 13/31 当 KPI。** 它是 20-PR 便利样本，不是代表性基准。
- **把评论召回当完整缺陷召回。** 评论是不完整弱标签。
- **混用分母。** 严格有效精确率（13/31）回答的是另一个问题，与原始正确性不同。
- **忽略重复。** 四条语义重复但正确的发现在主指标中被惩罚。
- **忽略评估者偏差。** Precision 标签来自单一评估者；评估者一致性和维护者采纳仍缺失。
- **声称成本。** Token 数有记录；经核实的价格行没有。

## 练习

1. 用一个小例子计算 precision、recall、F1；再算如果 13/31 中一条接受发现变成误报，结果会怎样。
2. 写一个五列 claims ladder：声明、证据、适用范围、不能证明什么、下一步测量。
3. 分析在线报告中的一条语义误报：是证据无效，还是证据合法但解释错误？
4. 设计更好的评测语料：同意、脱敏、版本化、标注 rubric、两名独立评估者、分歧协调、维护者采纳和价格行。
5. 解释为什么普通审查不应显示 1.00 精确率。

## 验收清单

- [ ] 我能计算核心指标并指出分母。
- [ ] 我能解释合成证据和便利样本证据的区别。
- [ ] 我能解释普通审查为什么返回 `null` 质量字段。
- [ ] 我能说明 13/31、7/33、0/14 和 449,791 tokens 为什么不是生产 KPI。
- [ ] 我能说明完整缺陷召回率无法定义、人民币成本仍为 TODO。
- [ ] 我有一份带证据链接的 claims ladder。

## 面试题

- 你的指标实际说明了什么？
- 为什么普通审查的质量指标返回 null？
- 为什么 13/31 叫严格有效精确率？
- 有 token 数为什么人民币成本还是 TODO？
- 如何建立有代表性的评测语料？

## 延伸阅读

- [METRICS.zh-CN.md](../../METRICS.zh-CN.md) —— 定义、基线和口径。
- [eval_results/real_pr_online_deepseek_20.zh-CN.md](../../eval_results/real_pr_online_deepseek_20.zh-CN.md) —— 在线样本与误报。
- [docs/reference/evidence-register.zh-CN.md](../../docs/reference/evidence-register.zh-CN.md) —— 当前验证证据。
- [Lab 07](../../course/labs/07-evaluation.zh-CN.md) —— 评测练习表。
- [第 5 章](../05-evidence-and-verification/README.zh-CN.md) —— 证据检查与语义真值的区别。

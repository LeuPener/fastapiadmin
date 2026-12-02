# generation-evaluation Specification

## Purpose

为 RAG 端到端回答提供可重复的生成评测：在固定题集上生成答案，支持参考答案对照，并可选用 Judge Model 产出 Faithfulness / Relevancy / Correctness 等分数。

## Requirements

### Requirement: 生成评测跑批可复用线上检索与生成链路语义

系统 MUST 在生成评测中按与线上一致的语义完成「检索 → 拼上下文 → 调用对话模型生成答案」（实现可复用现有服务，但 MUST NOT 另写一套不一致的检索规则）。生成评测 MUST 不修改知识库文档。用户 MUST 能选择仅跑生成、或与检索评测同次运行。

#### Scenario: 跑批写出模型答案

- **WHEN** 授权用户发起含生成的评测且题集非空、模型配置可用
- **THEN** 每题落库生成答案文本及所用检索上下文摘要（或等价引用信息）

#### Scenario: 模型不可用时明确失败

- **WHEN** 生成评测启动时对话/生成模型不可用
- **THEN** 运行标记失败并给出可读错误，已完成的题目明细 MAY 部分保留但汇总 MUST 标明未成功完成

### Requirement: 参考答案参与生成评测

题集中的参考答案（reference_answer）为可选。当某题存在参考答案且启用了 Judge 时，系统 MUST 让 Judge 产出相对参考答案的正确性相关分数（Correctness 或等价维度）并写入该题明细。当存在参考答案但未启用 Judge 时，系统 MUST 仍保存生成答案与参考答案供人工对照，数值型生成分数 MAY 为空。

#### Scenario: 有参考答案且开启 Judge

- **WHEN** 用例含 reference_answer 且跑批启用 Judge
- **THEN** 该题明细包含 Correctness（或等价）分数

#### Scenario: 有参考答案但未开 Judge

- **WHEN** 用例含 reference_answer 且跑批未启用 Judge
- **THEN** 明细保存 generated_answer 与 reference_answer，不强制填写 Judge 分数

### Requirement: 可选 Judge Model 打分

系统 MUST 支持在跑批时可选启用 Judge Model。启用后，对每题 MUST 至少尝试产出：相对检索上下文的 Faithfulness（忠实度）、相对问题的 Answer Relevancy（相关性）；有参考答案时 MUST 另含 Correctness。Judge 调用失败时该题 MUST 记录错误信息且 MUST NOT 静默当作满分。整集 MUST 提供各维度可用分数的平均值（跳过失败题或按明确规则标注）。

#### Scenario: 开启 Judge 写入维度分

- **WHEN** 授权用户启用 Judge 跑生成评测且 Judge 调用成功
- **THEN** 运行汇总与逐题明细包含 Faithfulness、Answer Relevancy（及适用时的 Correctness）

#### Scenario: Judge 单题失败可观测

- **WHEN** 某题 Judge 调用失败
- **THEN** 该题明细标记 judge 失败原因，且不影响其他题继续评测（除非整次运行被配置为遇错即停——首期默认继续）

### Requirement: 管理端可配置生成评测选项

管理端 MUST 允许授权用户在跑批时选择是否执行生成评测、是否启用 Judge，并查看生成答案与 Judge 分数。界面 MUST 提示生成与 Judge 会产生额外模型费用。

#### Scenario: 跑批表单含生成与 Judge 开关

- **WHEN** 具备执行权限的用户打开跑批选项
- **THEN** 可见「生成评测」「启用 Judge」选项，并在结果中看到对应字段

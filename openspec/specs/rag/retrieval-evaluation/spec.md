# retrieval-evaluation Specification

## Purpose

为知识库检索提供可重复的离线评测：用固定题集与标注命中目标，批量调用现有检索并产出 Hit@K / MRR 等指标，支撑调参对比。

## Requirements

### Requirement: 授权用户可维护检索评测题集

系统 MUST 允许具备评测权限的用户创建、更新、删除与列表查询评测用例。每条用例 MUST 至少包含问题文本，以及一个或多个 gold 命中目标（文档 id，可选 chunk_index）。用例 MAY 附带参考答案文本供生成评测使用。无权限用户 MUST 被拒绝。

#### Scenario: 创建带 gold 文档的用例

- **WHEN** 授权用户提交含 question 与至少一个 document_id 的用例
- **THEN** 系统持久化该用例并可在列表中查询到

#### Scenario: 创建可附带参考答案

- **WHEN** 授权用户在用例中填写 reference_answer
- **THEN** 系统一并持久化，且不影响仅跑检索评测

#### Scenario: 无权限拒绝

- **WHEN** 用户缺少评测相关权限却调用题集写接口
- **THEN** 系统拒绝请求且不写入数据

### Requirement: 授权用户可对题集执行检索评测跑批

系统 MUST 提供跑批接口：对选定题集（或默认全部启用用例）按配置的 top_k 调用与线上一致的知识库检索，逐题判定是否命中 gold，并落库一次运行结果。跑批 MUST 不修改知识库文档内容。用户 MUST 能选择仅跑检索、或与生成评测同一次运行中一并执行检索部分。

#### Scenario: 跑批产出汇总与明细

- **WHEN** 授权用户发起含检索的评测且题集非空、知识库可检索
- **THEN** 系统创建或更新一条评测运行记录，包含用例总数、Hit@K、MRR，以及每题的命中结果与 Top-K 摘要

#### Scenario: 空题集不可跑

- **WHEN** 授权用户在无启用用例时发起跑批
- **THEN** 系统返回明确业务错误且不创建空成功报告

### Requirement: 命中判定与指标定义

对每个用例，若检索返回的 Top-K 结果中存在任一条与该用例任一 gold 匹配（至少匹配 document_id；若 gold 指定了 chunk_index 则 MUST 同时匹配），则该题计为 Hit。系统 MUST 计算整集 Hit@K（命中题数 / 题数）与 MRR（各题首次命中排名倒数的平均，未命中为 0）。K MUST 取跑批时的 top_k。

#### Scenario: Top-K 内命中计 Hit

- **WHEN** 某题 gold 文档出现在检索 Top-K 中
- **THEN** 该题 Hit 为真，并对 MRR 贡献 1/rank（rank 为首次匹配位置，从 1 起）

#### Scenario: Top-K 未命中

- **WHEN** 某题所有 gold 均不在 Top-K 中
- **THEN** 该题 Hit 为假，MRR 贡献为 0

### Requirement: 授权用户可查询评测运行结果

系统 MUST 允许授权用户查看历史评测运行列表与单次运行详情（汇总指标 + 逐题明细，含检索相关字段）。

#### Scenario: 查看最近一次运行

- **WHEN** 授权用户请求运行列表或指定 run id 详情
- **THEN** 系统返回已落库的汇总与明细，不含其他用户不可见的敏感闭包数据

### Requirement: 管理端可操作检索评测

系统 MUST 提供管理端入口：维护题集、触发含检索的跑批、查看 Hit@K/MRR 与逐题结果。菜单与按钮 MUST 受评测权限控制。

#### Scenario: 有权限可见评测页

- **WHEN** 用户具备评测查询权限进入 RAG 评测页
- **THEN** 可查看题集与运行结果；具备执行权限时可触发跑批

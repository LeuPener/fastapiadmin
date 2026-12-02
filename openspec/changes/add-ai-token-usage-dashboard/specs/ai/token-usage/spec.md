# Spec Delta

## Purpose

记录并汇总大模型与 Embedding 调用的 token 用量，并按可配置单价估算费用，供运维查询与费用看板使用。

## ADDED Requirements

### Requirement: AI 调用必须落账 token 用量

系统 MUST 在聊天补全与 Embedding 调用完成后持久化一条用量记录，至少包含：用户标识、模型标识、场景（chat 或 embedding）、输入 token、输出 token、合计 token、发生时间；若厂商未返回用量，MUST 使用可说明的估算值并标记为估算。

#### Scenario: 聊天完成后产生用量记录

- **WHEN** 用户完成一次聊天补全（流式或非流式）
- **THEN** 系统持久化对应 chat 场景用量记录
- **AND** 记录关联到该用户与所用模型

#### Scenario: Embedding 索引产生用量记录

- **WHEN** 文档索引完成一批 Embedding 调用
- **THEN** 系统持久化对应 embedding 场景用量记录
- **AND** 计量失败不得导致索引主流程失败

#### Scenario: 计量失败不阻断主业务

- **WHEN** 用量写入失败（存储异常等）
- **THEN** 主业务（聊天或索引）仍按原逻辑完成或失败
- **AND** 系统记录可读错误日志

### Requirement: 费用按配置单价估算

系统 MUST 根据模型单价配置估算费用；单价缺失时 MUST 仍返回 token 汇总，并将费用标为不可用或零，同时在查询结果中给出可识别的提示字段。

#### Scenario: 已配置单价时返回估算费用

- **WHEN** 运维查询某时间范围内的用量汇总且该模型已配置单价
- **THEN** 返回 token 合计与估算费用
- **AND** 费用计算口径与配置单价一致（如按每百万 token）

#### Scenario: 未配置单价时仍可看 token

- **WHEN** 运维查询用量但某模型无单价配置
- **THEN** 仍返回该模型的 token 汇总
- **AND** 费用字段标明不可用或为零并带提示

### Requirement: 提供用量查询接口

授权用户 MUST 能按时间范围查询：总览 KPI、按日趋势、按模型拆分、按用户拆分、分页明细；默认仅返回调用方有权查看的数据范围（至少本人；具备管理权限时可查看全局）。

#### Scenario: 总览 KPI

- **WHEN** 授权用户请求指定日期范围内的用量总览
- **THEN** 返回调用次数、合计 token、估算费用（若可算）
- **AND** 区分 chat 与 embedding 的合计或占比

#### Scenario: 按日与拆分

- **WHEN** 授权用户请求趋势或拆分数据
- **THEN** 返回按日序列以及按模型、按用户的聚合结果
- **AND** 空数据时返回空列表而非错误

#### Scenario: 无权限拒绝

- **WHEN** 未授权用户访问用量查询接口
- **THEN** 系统拒绝并返回权限错误

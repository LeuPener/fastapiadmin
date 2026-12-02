# pgvector-storage Specification

## Purpose

在 PostgreSQL 上以 pgvector 持久化知识库分块向量，并支持数据库内 Top-K 相似检索与向量索引加速。

## Requirements

### Requirement: Postgres 上分块向量以 pgvector 类型存储

当系统使用 PostgreSQL 作为主库时，分块向量 MUST 以 pgvector 的 `vector` 类型持久化，维度 MUST 与配置的 Embedding 维度一致；维度不一致的写入 MUST 失败并给出可读错误。

#### Scenario: 索引成功写入定长向量

- **WHEN** 在 Postgres 环境下对文档完成切分与 Embedding
- **THEN** 每个分块的 embedding 以定长向量形式入库
- **AND** 维度等于当前配置的 Embedding 维度

#### Scenario: 维度不匹配拒绝写入

- **WHEN** Embedding 返回向量长度与库列维度不一致
- **THEN** 索引失败并记录可读错误
- **AND** 文档不得标记为就绪

### Requirement: 向量检索在数据库内完成 Top-K

系统 MUST 使用数据库侧相似度排序返回 Top-K 分块（余弦距离语义），MUST NOT 再以应用层全表拉取所有 embedding 后排序作为 Postgres 上的主路径。检索 MUST 仅包含未删除且就绪文档的分块。

#### Scenario: 相似问题命中相关分块

- **WHEN** 用户查询与某就绪文档分块语义相关
- **THEN** 返回的 Top-K 结果按相似度优先包含该分块（或同等更优分块）
- **AND** 不返回已删除或未就绪文档的分块

#### Scenario: 非 Postgres 环境的向量检索约束

- **WHEN** 主库不是 PostgreSQL
- **THEN** 系统不得假装 pgvector 可用
- **AND** 向量检索不可用时回退关键字检索或给出明确不可用说明

### Requirement: 向量列具备可用的相似检索索引

在 PostgreSQL 上，系统 MUST 为分块 embedding 提供面向余弦相似检索的向量索引（如 HNSW），使 Top-K 查询可使用该索引路径（数据量极小时允许优化器选择顺序扫，但索引 MUST 存在）。

#### Scenario: 扩展与索引就绪

- **WHEN** 迁移在 Postgres 上成功应用
- **THEN** `vector` 扩展可用
- **AND** embedding 列上存在余弦相似检索所需索引

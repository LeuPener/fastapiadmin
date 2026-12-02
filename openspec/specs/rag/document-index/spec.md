# document-index Specification

## Purpose

TBD - Update Purpose after archive.

## Requirements

### Requirement: 索引流水线在 Postgres 上写入 pgvector

在 PostgreSQL 环境下，文档索引在向量化之后 MUST 将分块 embedding 写入 pgvector 列；成功就绪的文档 MUST 可被库内向量检索命中。

#### Scenario: 新上传文档可被向量检索

- **WHEN** 用户在 Postgres 环境上传并成功索引一篇文档
- **THEN** 文档状态为就绪
- **AND** 对该文档主题的查询可通过向量检索返回其分块

#### Scenario: 存量 JSON 向量迁移后可检索

- **WHEN** 迁移将既有 JSON 向量转为 pgvector（或要求重索引后完成）
- **THEN** 原就绪文档在转换/重索引成功后仍可被向量检索命中
- **AND** 失败项有可读错误或保持失败状态而非假就绪

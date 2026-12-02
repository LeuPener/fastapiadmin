# Proposal

## Why

知识库源文件与切块向量已打通，但向量存在 `JSONB` 并由应用层全量算余弦，数据量上升后会变慢且无法使用数据库侧 ANN 索引。需要改为 **PostgreSQL + pgvector**，在库内完成 Top-K 相似检索。

## What Changes

- Docker Postgres 镜像切换为带 **pgvector** 的镜像，并启用 `CREATE EXTENSION vector`
- `rag_document_chunk.embedding` 从 JSON/JSONB 迁移为 **`vector(n)`**（`n` 与 `EMBEDDING_DIMENSIONS` 对齐，当前 1024）
- 索引写入走 pgvector 类型；向量检索改为 SQL `ORDER BY embedding <=> query LIMIT k`（余弦距离）
- 为 embedding 建立 **HNSW**（`vector_cosine_ops`）；检索仍只命中未删除且就绪文档
- 存量 JSON 向量迁移或强制重索引策略（见 design）
- **BREAKING（相对多方言）**：向量 RAG **要求** `DATABASE_TYPE=postgres`；MySQL/SQLite 不再作为向量检索目标（可保留源文件管理，向量检索明确不可用或回退关键字）
- **明确不做**：专用向量库（Milvus/Qdrant）、跨库（MySQL 权限 + Postgres 向量）拆分、查询侧 rerank 模型

## Capabilities

### New Capabilities

- `rag/pgvector-storage`: 分块向量以 pgvector 持久化，并支持库内相似检索与索引

### Modified Capabilities

- `rag/document-index`: 索引写入与检索路径 MUST 在 Postgres 上使用 pgvector，不再依赖应用层全表扫余弦作为主路径

## Impact

- **基础设施**：`docker-compose` Postgres 镜像与（可能）数据卷重建/扩展安装
- **后端**：`rag_document_chunk` 模型、Alembic 迁移、`_vector_search`、写入 pipeline
- **依赖**：已有 `pgvector` Python 包；需运行时 DB 扩展可用
- **运维**：更换 Embedding 维度需新迁移 + 全量重索引
- **前置**：建立在 `add-rag-source-file-manage`、解析向量化与清洗能力之上

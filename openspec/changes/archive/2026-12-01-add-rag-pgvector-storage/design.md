# Design

## Context

见 `proposal.md`。当前：`rag_document_chunk.embedding` 为 JSON/JSONB；`_vector_search` 拉取全部候选后在 Python 算余弦。Docker 使用 `postgres:16-alpine`（无 pgvector）。Python 依赖已含 `pgvector`。源文件管理见 `add-rag-source-file-manage`。

## Goals / Non-Goals

**Goals:**

- Postgres 上用 `vector(n)` + HNSW（cosine）承载 RAG 向量检索
- 写入与检索路径切换到 pgvector，去掉全表应用层打分为主路径
- 给出可执行的镜像、迁移与存量数据处理步骤

**Non-Goals:**

- 不引入 Milvus/Qdrant
- 不实现 MySQL 上的向量类型替代方案
- 不在本期做多租户隔离索引或 rerank

## Decisions

### 1. 运行时前提：Postgres + 带扩展镜像

- Compose 将 `postgres` 镜像改为 `pgvector/pgvector:pg16`（或等价）
- 迁移 `upgrade`：`CREATE EXTENSION IF NOT EXISTS vector`
- **已有 alpine 数据卷**：扩展无法装上时需换镜像；若数据目录不兼容，按备份 → 新卷 → 恢复 / 重索引处理（写进 tasks）

**备选**：自行编译 alpine+pgvector — 拒绝，维护成本高。

### 2. 列类型与维度

- `embedding: Mapped[list[float] | None]` 改为使用 `pgvector.sqlalchemy.Vector(dim)`
- `dim = settings.EMBEDDING_DIMENSIONS`（当前 1024，与 Qwen3-Embedding-0.6B 一致）
- Alembic 迁移中维度写死为迁移时约定值（从配置读取生成），并在注释/文档声明：**改维度 = 新迁移 + 全量重索引**

非 Postgres 方言：模型可用 JSON 变体或条件列；**向量检索主路径仅实现 Postgres**。

### 3. 存量数据迁移策略

推荐两步，稳健优先：

1. 新增 `embedding_vec vector(n)`（或改名替换）  
2. 用 SQL 将合法 JSON 数组转为 vector（维度不对的置 NULL，文档标失败或待重索引）  
3. 切换应用读写到新列，删除旧 JSON 列  

若转换风险高：**清空向量列 + 批量 reindex**（数据量小时可接受）。Design 默认：**能转则转，失败则标记需重索引**。

### 4. 检索 SQL

- 使用余弦距离：`embedding <=> :q`（越小越近）
- 分数对外仍用「相似度」：`score = 1 - distance`（与现阈值逻辑兼容，可微调）
- `ORDER BY embedding <=> :q LIMIT :k`
- `WHERE`：文档未删除、`status=就绪`、embedding IS NOT NULL  
- Partial index（可选增强）：`WHERE embedding IS NOT NULL`；第一期用整列 HNSW 即可

```sql
CREATE INDEX ix_rag_chunk_embedding_hnsw
  ON rag_document_chunk
  USING hnsw (embedding vector_cosine_ops);
```

### 5. 应用层改动点

| 模块 | 改动 |
|------|------|
| `model.py` | Vector 列 |
| Alembic | extension + 改列 + 索引 + 数据转换 |
| `pipeline` | 写入 Vector；维度校验 |
| `service._vector_search` | SQL 排序 Top-K，去掉全表 Python 打分主路径 |
| docker-compose | pgvector 镜像 |

### 6. 非 Postgres

- 源文件 CRUD 可继续（若整库是 MySQL）  
- 向量索引/检索：明确不可用 → 关键字回退（保持现有 fallback），日志警告  

## Risks / Trade-offs

- [换镜像导致本地数据卷不兼容] → 备份 SQL；文档说明重建步骤  
- [维度锁死] → 配置与迁移对齐；换模型维度走显式迁移  
- [HNSW 近似召回] → 可接受；小数据量优化器可能不用索引，行为仍正确  
- [JSON→vector 脏数据] → 转换失败置空并提示重索引  

## Migration Plan

1. 备份 Postgres  
2. 切换 compose 镜像并确认 `CREATE EXTENSION vector`  
3. 应用 Alembic：改列 + 索引 + 数据转换  
4. 部署应用：写入/检索走 pgvector  
5. 抽检检索；失败文档手动 reindex  
6. 回滚：恢复备份或降级应用并恢复 JSON 列（downgrade 迁移）

## Open Questions

- 无（维度取当前 `EMBEDDING_DIMENSIONS=1024`；存量以「转换 + 失败重索引」为准）

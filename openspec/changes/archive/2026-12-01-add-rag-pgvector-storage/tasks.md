# Tasks

## 1. 基础设施

- [x] 1.1 将 `docker/docker-compose.yaml` 中 Postgres 镜像改为带 pgvector 的镜像（如 `pgvector/pgvector:pg16`），启动后在库内执行 `CREATE EXTENSION IF NOT EXISTS vector` 成功（或迁移内创建）
- [x] 1.2 更新 `.env.example` / 运维说明：向量 RAG 需要 Postgres+pgvector；记录本地数据卷不兼容时的备份与重建步骤

## 2. 模型与迁移

- [x] 2.1 将 `RagDocumentChunkModel.embedding` 改为 pgvector `Vector(EMBEDDING_DIMENSIONS)`（Postgres）；补充 Alembic：启用 extension、JSONB→vector 转换、删除旧 JSON 列、创建 HNSW `vector_cosine_ops` 索引；`alembic upgrade` 在 Postgres 成功
- [x] 2.2 转换失败或维度不符的行置空并保证对应文档不会假就绪（脚本或迁移后检查查询可验证）

## 3. 写入与检索

- [x] 3.1 更新索引 pipeline：写入 Vector，维度不一致抛可读错误；用单测或集成测验证就绪文档 embedding 可被 SQL 读取为定长向量
- [x] 3.2 重写 `_vector_search`：Postgres 上用 `<=>` + `LIMIT` 取 Top-K，分数与现阈值兼容；用样例查询验证命中就绪文档且不扫全表到应用层打分
- [x] 3.3 非 Postgres 路径：向量检索不可用时回退关键字并打日志；用测试或分支断言确认

## 4. 回归

- [x] 4.1 对至少一篇现有/样例文档 reindex 后，聊天或 search API 能向量命中，且 `EXPLAIN`/`pg_indexes` 可见 HNSW 索引存在
- [x] 4.2 确认源文件上传/列表/删除（`add-rag-source-file-manage` 能力）在迁移后仍可用

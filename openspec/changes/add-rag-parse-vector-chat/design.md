# Design

## Context

见 `proposal.md` 的动机。当前已落地：

- `rag_document` 源文件元数据 + `/api/v1/rag/document/{list,upload,delete}`；`status` 字段已预留 `0已上传 / 1处理中 / 2就绪 / 3失败`
- AI 对话经 WebSocket 流式输出纯文本 chunk，结束标记 `[DONE]` / `[STOPPED]`（见 `ai/chat/controller.py`）
- 本地/Docker 使用 PostgreSQL；Embedding 需 OpenAI 兼容 HTTP API（当前 `.env.dev` 配的是 DeepSeek **chat**，不一定提供 embedding）
- 早期 `add-rag-document-knowledge` 未实现，以其设计思路为参考但不照搬「仅工具注入」方案——本变更按产品要求采用 **retrieve-first**

## Goals / Non-Goals

**Goals:**

- 在现有源文件管理之上接入 LangChain 解析与切分、pgvector 存储、异步索引流水线
- 文档列表可查看解析内容；失败可重试
- 对话前检索；命中则 grounded 回答，并通过可解析的 WS 控制帧下发源文件引用供前端查看

**Non-Goals:**

- 把知识检索做成可选 Agno 工具（可作为后续增强，本变更不依赖 `use_tools`）
- OCR、扫描件、音视频
- Milvus/Qdrant 等独立向量集群
- 改造为完整 JSON Lines 协议（仅增量控制帧，保持现有文本流兼容）

## Decisions

### 1. 解析与切分栈

- 依赖：`langchain-core`、`langchain-community`、`langchain-text-splitters`、`pypdf`、`docx2txt`（md/txt/html 用社区 loader 或直接读文本）
- 切分：`RecursiveCharacterTextSplitter`，默认 **`chunk_size=800`、`chunk_overlap=120`**（按字符，偏中文场景；可用 settings 覆盖）
- 解析入口集中在 `rag/document` 内的 pipeline 模块，避免散落在 controller

**备选**：自写正则切分 —— 否决，维护成本高且用户明确要求 LangChain 生态。

### 2. 向量存储与模型

- 表 `rag_document_chunk`：`document_id`、`chunk_index`、`content`、`embedding`（**JSON 数组**）、`token_count?`、审计字段
- **实现调整（相对初稿）**：本地 Docker 拉取 `pgvector/pgvector` 镜像超时失败，首期改为 JSON/JSONB 存向量，检索时在应用层算余弦相似度；依赖中仍保留 `pgvector` 便于后续切回原生向量列
- Embedding：OpenAI 兼容 `embeddings.create`；配置项：
  - `OPENAI_EMBEDDING_MODEL`（必填才能索引）
  - 可选 `OPENAI_EMBEDDING_BASE_URL`（缺省回退 `OPENAI_BASE_URL`）
- 向量维度以所选 embedding 模型为准，settings 声明 `EMBEDDING_DIMENSIONS`（默认 1536），写入前校验维度一致

**备选**：把向量塞进 Agno `agno_knowledge` —— 否决，业务要自有文档生命周期与删除级联，独立表更清晰。

**说明**：若当前 DeepSeek 仅 chat、无 embedding，需另配兼容 embedding 的 Base URL/模型；未配置时索引进入 `failed` 并写明原因，不阻塞上传。

### 3. 索引触发与状态机

```
0 uploaded →（upload/reindex 投递任务）→ 1 processing → 2 ready | 3 failed
```

- 上传成功后 `BackgroundTasks` / `asyncio.create_task` 异步跑：parse → split → embed → upsert chunks
- `POST /document/reindex/{id}`：仅 `failed`（或允许 `uploaded`）可重试；清旧 chunk 再跑
- 卡住在 `processing` 超过阈值（如 30 分钟）允许运维重试或启动时回收为 `failed`（简单策略即可）

### 4. 文档 API 增量

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| `GET` | `/document/content/{id}` | query | 返回解析文本（优先已存 `parsed_text`；就绪时也可由 chunk 拼接兜底） |
| `POST` | `/document/reindex/{id}` | reindex（或 create） | 失败重试 |
| `POST` | `/document/search` | query | `{ query, top_k? }` 向量检索就绪分块 |

列表字段补充：`status`、`error_message`、`chunk_count`。删除时级联删 chunk + 源文件（延续现有 delete）。

`parsed_text`：解析成功后写入 `rag_document`（大文本），供「查看」稳定读取，避免每次重解析。

### 5. 对话 retrieve-first 与引用协议

在 `ChatService.chat_query` / `chat_non_stream` 中：

1. 对用户问题做向量检索（`top_k` 默认 4～6，分数阈值可配置）
2. **有命中**：将分块拼成上下文，注入本轮输入（或临时 system 附加说明：「仅依据下列资料回答，并保持中文」），再调用现有 Agno 流式生成
3. **无命中**：走原有对话逻辑，不发送源引用帧
4. 流式文本仍按现有方式 `send_text(chunk)`；在 `[DONE]` **之前**发送一行控制帧：

```text
[RAG_SOURCES]{"sources":[{"document_id":1,"title":"...","filename":"...","chunk_indices":[0,2]}]}
```

前端识别此前缀：解析 JSON，在助手消息上挂载「源文件」模块；点击调用已有/新建 `content` API 弹层展示。

**备选**：改为 Agno 工具由模型自行决定是否检索 —— 否决为本期主路径（用户要求「先检索」）；工具方案可后续叠加。

### 6. 前端

- 文档管理：列表增加状态列、查看抽屉/对话框、失败重试按钮；权限对齐 `module_rag:document:query|create|delete|reindex`
- AI 聊天：`ChatMessage` 增加可选 `sources`；`FaMessageItem` 渲染源文件芯片；点击打开内容查看（复用文档 content API）

## Risks / Trade-offs

- [DeepSeek 无 embedding] → 配置独立 embedding 端点；未配置时明确失败原因，避免静默空库
- [大文件解析阻塞] → 异步任务 + 大小上限沿用现有 `MAX_FILE_SIZE`；超大文档可后续再加队列
- [WS 控制帧被当成正文] → 前端必须识别 `[RAG_SOURCES]` 前缀并剥离；后端不把它写入助手可见正文流
- [pgvector 未开扩展] → 迁移脚本创建扩展；Docker Postgres 需确认权限允许
- [热重载丢调度锁] → 与本变更无关，但异步索引任务应绑定请求生命周期外的 task，避免重载中断后状态卡在 processing（配合超时回收）

## Migration Plan

1. 增加 Python 依赖与 env 示例（`OPENAI_EMBEDDING_MODEL` 等）
2. Alembic：`vector` 扩展、`rag_document` 增列（`parsed_text`、`chunk_count`）、新建 `rag_document_chunk`
3. 发布后端 API → 前端文档页 → 聊天引用 UI
4. 回滚：回退迁移（掉 chunk 表/列）；前端隐藏查看/引用；对话去掉检索注入即可退化

## Open Questions

- Embedding 具体模型名与维度以部署环境为准（DeepSeek-only 时需另选兼容供应商）；实现时以 settings 为准，不写死单一厂商模型 ID

# Proposal

## Why

`add-rag-source-file-manage` 已打通源文件上传/列表/关键字检索/删除，但文档仍无法解析入库，AI 对话也无法基于知识库回答。需要补齐「解析 → 切分 → 向量化 → 检索增强对话」闭环，并在对话中可追溯查看源文件。

## What Changes

- **文档解析**：用 LangChain 生态（`langchain-core` / `langchain-community` / `langchain-text-splitters`）及 `pypdf`、`docx2txt` 等解析已上传源文件文本
- **列表查看**：文档管理列表增加「查看」，可预览解析后的文本内容（及处理状态）
- **切分与向量化**：合理 chunk 切分后 embedding，分块向量写入数据库；支持失败重试；删除源文件时级联清理分块
- **AI 对话检索增强**：用户提问时先检索知识库分块；命中则基于上下文作答，并在对话中展示可点击的源文件查看入口
- **明确不做**：OCR/扫描件、音视频转写、独立向量库集群（Milvus/Qdrant）、多知识库租户空间

说明：早期未落地的 `add-rag-document-upload` / `add-rag-document-knowledge` 仍可忽略；本变更在 `add-rag-source-file-manage` 之上继续。

## Capabilities

### New Capabilities

- `rag/document-index`: 源文件解析、内容查看、chunk 切分、向量化入库、处理状态与失败重试
- `rag/chat-grounding`: 对话前知识检索、命中后 grounded 回答，以及对话内源文件查看入口

### Modified Capabilities

- （无；主规格库尚无已归档能力。源文件 CRUD 行为由既有变更覆盖，本变更仅扩展索引与对话）

## Impact

- **后端**：扩展 `rag/document`（解析流水线、chunk 表、查看/重试/检索 API）；改造 `ai/chat` 在回答前检索并返回引用元数据
- **前端**：文档管理增加查看/状态/重试；AI 聊天消息增加源文件引用与内容查看模块
- **依赖**：`langchain-core`、`langchain-community`、`langchain-text-splitters`、`pypdf`、`docx2txt`；Postgres `pgvector`；Embedding 使用 OpenAI 兼容配置（新增 `OPENAI_EMBEDDING_MODEL`）
- **运维**：需启用 Postgres `vector` 扩展；大文件向量化异步执行，避免阻塞上传请求

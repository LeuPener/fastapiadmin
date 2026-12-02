# Proposal

## Why

企业需要把内部文档沉淀为可检索的知识库，供 AI 对话按需引用。当前项目已有通用文件上传与 AI 聊天能力，但缺少「上传源文件 → 解析切分 → 向量化 → 检索供给 AI」的完整链路。侧栏已预留 RAG / 文档管理入口，需要补齐后端接口与前端管理页。

## What Changes

- 新增 RAG 文档管理后端模块：上传源文件、列表/详情/删除、向量化状态查询与失败重试
- 新增文档处理流水线：解析文本 → 分块 → 调用 Embedding → 写入向量存储
- 新增知识库语义检索接口，并作为只读工具注入 AI 对话（可选开关）
- 完善前端页面 `frontend/web/src/views/module_rag/document/index.vue`：上传、列表、状态、删除/重试
- 补充菜单按钮权限（创建/删除/重试等）与路由注册

## Capabilities

### New Capabilities

- `rag/document`: 企业知识库文档生命周期——上传源文件、元数据管理、解析/分块/向量化状态与失败重试
- `rag/retrieval`: 基于向量的知识检索，以及向 AI 对话暴露只读检索工具

### Modified Capabilities

- （无）项目尚无既有 OpenSpec 能力规格

## Impact

- **后端**：新增 `backend/app/modules/rag/`（model/schema/crud/service/controller）；`api/v1/routers.py` 注册 `/rag` 域；可能扩展 `ai/tools/registry.py` 注入检索工具；Alembic 迁移与种子菜单权限
- **前端**：重写 `module_rag/document/index.vue`，新增 API 封装与权限点
- **依赖**：Embedding 复用现有 OpenAI 兼容配置（`OPENAI_*`）；向量存储优先采用当前 Postgres + `pgvector`（与现有 DATABASE_TYPE=postgres 一致）；解析库按文件类型引入（如 pdf/docx/markdown/txt）
- **运维**：需启用 Postgres `vector` 扩展；大文件向量化建议异步任务，避免阻塞请求

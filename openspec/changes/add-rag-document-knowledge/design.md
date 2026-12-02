# Design

## Context

见 `proposal.md` 的动机。当前约束：

- 后端模块约定：`controller / service / schema / crud / model`，经 `DOMAIN_CONTROLLERS` 挂到 `/api/v1`
- 已有通用上传：`/api/v1/common/file/upload`（权限 `module_common:file:upload`），可复用存储工具 `UploadUtil`，但 RAG 文档需要独立业务表与状态机，不宜只记文件路径
- AI 已用 Agno + OpenAI 兼容接口（`OPENAI_*`），只读工具经 `build_readonly_tools` 注入
- 本地/Docker 已使用 PostgreSQL；侧栏菜单 RAG / 文档管理已存在（权限前缀 `module_rag:document:*`）
- 前端目标页：`frontend/web/src/views/module_rag/document/index.vue`（当前占位）

## Goals / Non-Goals

**Goals:**

- 设计并落地 RAG 文档 CRUD + 异步向量化流水线 + 语义检索 API
- 将检索能力接入 AI 只读工具
- 文档管理页可上传、查看状态、删除与失败重试

**Non-Goals:**

- 多租户隔离的独立知识库空间 / 文件夹树（首期单库扁平列表）
- OCR、扫描件图片深度解析、音视频转写
- 自建 Embedding 模型服务或独立向量库集群（Milvus/Qdrant）
- 引用溯源 UI（高亮原文页码）与复杂评测面板

## Decisions

### 1. 模块与路由前缀

- 新建 `backend/app/modules/rag/`，子域 `document`
- 路由挂载：`/api/v1/rag` → `DocumentRouter`（prefix `/document`）
- 权限标识延续菜单约定：
  - `module_rag:document:query`
  - `module_rag:document:create`
  - `module_rag:document:delete`
  - `module_rag:document:reindex`
  - 检索复用 `module_rag:document:query`（避免权限碎片）

**备选**：塞进 `modules/ai` —— 否决，知识库是独立域，避免 chat 模块膨胀。

### 2. 后端 API 一览（首期）

统一响应包装沿用 `SuccessResponse` / `ResponseSchema`。

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| `POST` | `/api/v1/rag/document/upload` | create | multipart 上传源文件，创建记录并触发异步向量化 |
| `GET` | `/api/v1/rag/document/list` | query | 分页列表；支持 `filename` like、`status` 精确筛选 |
| `GET` | `/api/v1/rag/document/detail/{id}` | query | 详情（含错误摘要、分块数） |
| `DELETE` | `/api/v1/rag/document/delete` | delete | Body: `ids: number[]`；删记录 + 分块向量 + 源文件 |
| `POST` | `/api/v1/rag/document/reindex/{id}` | reindex | 仅 `failed` 可重试 |
| `POST` | `/api/v1/rag/document/search` | query | Body: `{ query, top_k? }`；返回分块命中 |

**上传请求**：`multipart/form-data`，字段 `file`；可选 `title`（默认取文件名）。

**文档状态枚举**：`pending` → `processing` → `ready` | `failed`。

**search 响应条目**（示意）：

```json
{
  "document_id": 1,
  "filename": "员工手册.pdf",
  "chunk_index": 3,
  "content": "...",
  "score": 0.82
}
```

### 3. 数据模型

**`rag_document`**

- 元数据：`title`, `filename`, `content_type`, `file_size`, `storage_path`, `file_url`
- 状态：`status`, `error_message`, `chunk_count`
- 审计：沿用 `ModelMixin`（uuid / created_time / is_deleted 等）
- `created_by`（可选，关联上传用户）

**`rag_document_chunk`**

- `document_id` FK
- `chunk_index`, `content`, `token_count?`
- `embedding`：`VECTOR(dim)`（pgvector）
- `meta`：JSONB（页码、标题路径等，可空）

索引：`(document_id, chunk_index)` 唯一；向量索引使用 HNSW/IVFFlat（按数据量在迁移中选定，首期 HNSW）。

### 4. 向量存储与 Embedding

- **存储**：Postgres + `pgvector`（与现有库同实例，运维简单）
- **Embedding**：OpenAI 兼容 `embeddings` 接口，配置复用/扩展 `OPENAI_BASE_URL` / `OPENAI_API_KEY`，新增 `OPENAI_EMBEDDING_MODEL`（默认如 `text-embedding-3-small` 或供应商等价模型）
- **维度**：以所选 embedding 模型为准，迁移中写死常量并在 settings 暴露；更换模型需重建向量（记入风险）

**备选**：独立 Qdrant —— 运维多一套服务，首期不取。

### 5. 处理流水线

上传成功后 `BackgroundTasks`（或轻量内部队列）执行：

1. 按扩展名解析文本（txt/md 直读；pdf/docx 用专用解析库）
2. 按字符/语义窗口分块（默认约 500–800 字，重叠约 10%–15%）
3. 批量调用 embedding
4. 写入 `rag_document_chunk`，更新 `chunk_count` 与 `status=ready`
5. 任一步失败 → `status=failed` + `error_message`

删除时：先删 chunk（或级联），再删存储文件，再软删/硬删文档行（与项目其它模块删除策略对齐，优先软删文档 + 物理清理向量与文件）。

### 6. AI 检索工具

在 `build_readonly_tools` 增加 `knowledge_search(query: str, top_k: int = 5)`：

- 闭包捕获 `auth`，自行开短生命周期 DB session
- 仅检索 `ready` 且未删除文档的分块
- 异常转 `{"error": "..."}`，符合现有工具守卫

对话侧沿用 `use_tools` 开关，不新增第二套开关（首期）；若后续要独立「仅知识库」开关，再扩展 `ChatQuerySchema`。

### 7. 前端页面

`module_rag/document/index.vue` 对齐现有 `FaTablePage` 模式：

- 顶部：上传按钮（`module_rag:document:create`）
- 表格列：文件名、大小、状态 Tag、分块数、更新时间、错误摘要
- 行操作：详情、失败重试、删除
- 轮询或手动刷新查看 `processing` 状态（首期手动刷新 + 列表刷新即可）

### 8. 文件类型与大小

- 白名单：`.txt` `.md` `.pdf` `.docx`
- 大小上限：复用/对齐现有上传限制（建议 ≤ 20MB，可配置）
- 超出类型或大小：400 业务错误

## Risks / Trade-offs

- [Embedding 供应商不可用] → 文档进入 `failed`，支持重试；上传本身仍成功落库
- [pgvector 未启用] → 迁移前检测/文档说明 `CREATE EXTENSION vector`；启动失败给出明确日志
- [大 PDF 解析耗时长] → 异步处理；必要时后续改任务队列（APScheduler/独立 worker）
- [更换 embedding 模型维度不兼容] → settings 固定模型；变更需清空重建向量（运维手册说明）
- [BackgroundTasks 随进程消失] → 进程重启后 `processing` 可能卡死；启动时可将超时的 `processing` 标记 `failed` 或自动重入队（实现任务中包含）

## Migration Plan

1. Alembic：启用 `vector` 扩展；建 `rag_document` / `rag_document_chunk`
2. 补充菜单按钮权限到种子与现网（create/delete/reindex）
3. 注册路由与前端 API；发布后端后再发前端
4. 回滚：下线路由与菜单；表可保留；扩展 `vector` 保留无害

## Open Questions

- Embedding 默认模型名以部署环境供应商为准（DeepSeek / OpenAI / 其它兼容网关），实现时在 `.env.example` 给出占位并在 README/部署说明注明
- 是否需要「仅本人可见」的数据范围：首期按系统公共知识库（有权限即可见）；若产品要按部门隔离，另开变更

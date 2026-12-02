# Design

## Context

见 `proposal.md`。菜单已有 RAG / 文档管理与 `module_rag:document:query`；前端页为占位。本变更聚焦**源文件管理**，不做向量化。

## Goals / Non-Goals

**Goals:**

- 上传、列表展示、关键字检索、删除形成可用闭环
- 前端文档页可直接操作源文件

**Non-Goals:**

- 向量化 / chunk / pgvector / 语义检索 / AI 工具

## Decisions

### 1. API

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| `POST` | `/api/v1/rag/document/upload` | create | multipart 上传 |
| `GET` | `/api/v1/rag/document/list` | query | 分页；`title`/`filename` like 检索 |
| `DELETE` | `/api/v1/rag/document/delete` | delete | Body: `ids: number[]` |

模块：`backend/app/modules/rag/document/`，挂载 `/api/v1/rag`。

### 2. 表 `rag_document`

字段：`title`、`filename`、`stored_name`、`content_type`、`file_size`、`storage_path`、`file_url`、`status`（固定 0=已上传）、审计字段。  
存储目录：`static/upload/rag/YYYY/MM/DD/`。  
白名单：`.pdf` `.docx` `.doc` `.md` `.txt`；大小对齐 `MAX_FILE_SIZE`。

### 3. 删除策略

软删元数据（`is_deleted`）+ 尽力删除磁盘文件；列表默认不展示已删记录。

### 4. 前端

`module_rag/document/index.vue`：

- 顶部搜索（文件名/标题）+ 刷新
- 上传按钮（create）
- 表格展示源文件；批量/行删除（delete）
- 对齐现有 `FaTablePage` 风格即可

### 5. 权限按钮

- `module_rag:document:create`（上传）
- `module_rag:document:query`（已有，查询/列表）
- `module_rag:document:delete`（删除）

## Risks / Trade-offs

- [磁盘删除失败但库已软删] → 记日志；列表已不可见，可后续补偿清理
- [与通用 `/common/file/upload` 并存] → RAG 走独立接口与表，避免和无业务含义的通用上传混淆

## Migration Plan

1. 建表迁移 → 注册路由 → 补菜单权限 → 前端页
2. 回滚：下线路由与菜单；表可保留

## Open Questions

- 无（「检索」按列表关键字筛选实现，不做向量检索）

# Proposal

## Why

「RAG → 文档管理」需要先能管理知识库**源文件**：上传入库、列表展示、按条件检索、删除。这是后续向量化之前的基础能力；当前页面仍是占位，缺少可用闭环。

## What Changes

- **上传**：授权用户上传源文件（类型/大小校验 → 落盘 → 写元数据）
- **展示列表**：分页展示已上传源文件（文件名、大小、上传时间等）
- **检索**：按标题/文件名关键字筛选列表（非向量语义检索）
- **删除**：删除选中源文件记录，并清理磁盘上的源文件
- 前端完善 `module_rag/document/index.vue`（上传 + 表格展示 + 搜索 + 删除）
- 补充权限：create / query / delete

**明确不做**：解析切分、embedding、向量库、语义检索 API、AI 对话工具注入。

## Capabilities

### New Capabilities

- `rag/source-file`: 知识库源文件的上传、列表展示、关键字检索与删除

### Modified Capabilities

- （无）

## Impact

- **后端**：`rag` 文档模块 + `rag_document` 表；路由 `/api/v1/rag/document/*`
- **前端**：文档管理页从占位改为可上传/可浏览的管理页
- **说明**：此前 `add-rag-document-upload`（仅上传）与 `add-rag-document-knowledge`（含向量化）可忽略，以本变更为准
